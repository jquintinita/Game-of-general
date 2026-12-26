import { memo, useEffect, useMemo, useRef } from 'react';
import { useFrame, type ThreeEvent } from '@react-three/fiber';
import * as THREE from 'three';
import { AVATAR_IDS, Rank, cleanAvatar, type Player } from '@gog/shared';
import { useGame, type GameStore } from '../store.ts';
import { geo, squareTexture, blobTexture } from './assets.ts';
import {
  anim,
  CLASH_FRAC,
  FIRE_DUR,
  SHOTS,
  DEFENDER_DELAY,
  MELEE_FRAC,
  WALK_IN,
  meleeBlows,
  type FightStyle,
  GAITS,
  SALUTE_DUR,
  STRIDE,
  T_DEATH,
  T_END,
  T_IMPACT,
  clamp01,
  easeIn,
  easeInOut,
  easeOut,
  easeOutBounce,
  easeWalk,
  hash01,
  now,
  setHover,
} from './anim.ts';
import { clickSquare, isClickable, pieceClickTarget, targetUnderRay } from './interaction.ts';
import { LOW_QUALITY } from './quality.ts';
import { fx } from './Particles.tsx';
import {
  FLAG_CLOTH,
  MODEL,
  TEAM_ACCENT,
  flagTexture,
  makeClothGeometry,
  makePieceMaterial,
  pieceGeometry,
  variantCount,
  waveCloth,
} from './models.ts';
import { makeLabelSprite, sizeLabelSprite } from './labels.ts';
import { useViewMode } from './viewMode.ts';
import { preloadArmy, useGlbPiece, type ClipName } from './glbPieces.ts';

/**
 * The uniform a side wears: the branch of the commander its player picked. The lobby's backdrop
 * shows the player's own pick against the next branch.
 */
function uniformOf(s: GameStore, owner: Player) {
  if (s.view) return cleanAvatar(s.view.seats[owner]?.avatar);
  const mine = AVATAR_IDS.indexOf(s.avatar);
  return AVATAR_IDS[(mine + owner) % AVATAR_IDS.length];
}

// Download the player's own army first, and the opponent's once a game has both players.
void preloadArmy(useGame.getState().avatar);
let armies = '';
useGame.subscribe((s) => {
  if (!s.view) return;
  const { seats, you } = s.view;
  if (!seats[0] || !seats[1]) return;
  const mine = uniformOf(s, you);
  const theirs = uniformOf(s, you === 0 ? 1 : 0);
  if (armies === mine + theirs) return;
  armies = mine + theirs;
  void preloadArmy(mine).then(() => preloadArmy(theirs, true)); // their ranks only show at the end
});

export interface PieceItem {
  key: string;
  owner: Player;
  rank: Rank | null;
  x: number;
  y: number;
  /** Removed from the game; rendered only for its death animation. */
  ghost?: boolean;
  /** Stagger index for the setup drop-in, or undefined for none. */
  drop?: number;
  interactive: boolean;
  /** May salute now: see `maySalute` in Pieces.tsx. */
  salutes?: boolean;
  /** Size multiplier (captured pieces stand smaller beside the board). */
  size?: number;
}

interface Props {
  item: PieceItem;
  selected: boolean;
  /** The local player's side. At rest every figure turns to face this player's camera. */
  viewer?: Player;
}

const FLIP_DUR = 0.9;
/** Pivot distance for leaning/toppling: the base rim. */
const RIM = MODEL.baseR - 0.01;
const TURN_SPEED = 11;
/** The attacker's blow starts this long before it lands, and the winner walks in for this long. */
const STRIKE = 0.2;
const STEP_IN = 0.6;

/** Shortest signed angle from a to b. */
function angleTo(a: number, b: number): number {
  let d = (b - a) % (Math.PI * 2);
  if (d > Math.PI) d -= Math.PI * 2;
  if (d < -Math.PI) d += Math.PI * 2;
  return d;
}

/** Facing that looks toward the enemy side: player 0 advances toward -z, player 1 toward +z. */
const homeYaw = (owner: Player): number => (owner === 0 ? Math.PI : 0);
/** Resting facing: every figure faces the opponent's side of the board. */
const restYaw = (owner: Player, _viewer: Player | undefined): number => homeYaw(owner);

// Shared hit cylinder for pointer picking (cheaper and steadier than raycasting the model).
const hitGeo = new THREE.CylinderGeometry(0.36, 0.36, MODEL.height, 10).translate(0, MODEL.height / 2, 0);
const hitMat = new THREE.MeshBasicMaterial({ visible: false });
// Thin team-colored ring on the board under each blocky figure, so both sides stay readable.
const teamRingGeo = new THREE.RingGeometry(0.27, 0.35, 32).rotateX(-Math.PI / 2);
const teamRingMat: Record<Player, THREE.MeshBasicMaterial> = {
  0: new THREE.MeshBasicMaterial({ color: TEAM_ACCENT[0], transparent: true, opacity: 0.85, depthWrite: false }),
  1: new THREE.MeshBasicMaterial({ color: TEAM_ACCENT[1], transparent: true, opacity: 0.85, depthWrite: false }),
};

type Melee = Exclude<FightStyle, 'shoot'>;
const BLOWS: Record<Melee, [number, boolean][]> = {
  box: meleeBlows('box'),
  kick: meleeBlows('kick'),
  brawl: meleeBlows('brawl'),
  knife: meleeBlows('knife'),
};

/** The close-combat clip a piece plays: a Spy stabs, its opponent boxes back. */
function fightClip(style: Melee, rank: Rank | null): ClipName {
  if (style === 'knife') return rank === Rank.Spy ? 'Stab' : 'Punch';
  return style === 'box' ? 'Punch' : style === 'kick' ? 'Kick' : 'Brawl';
}

/** The model a hidden opponent piece wears: a Private has no rank marks. */
const HIDDEN_RANK = Rank.Private;

/** Small things idle soldiers do now and then, so the armies feel alive. */
type Fidget = 'look' | 'salute' | 'hop' | 'march';
const FIDGETS: [Fidget, number, number][] = [
  // kind, weight, seconds
  ['look', 0.35, 2.4],
  ['salute', 0.25, 1.6],
  ['hop', 0.2, 0.7],
  ['march', 0.2, 1.2],
];

/** 3D toy-soldier piece on a bronze base, animated from shared `anim` state. */
export const Piece = memo(function Piece({ item, selected, viewer }: Props) {
  const { key, owner, rank } = item;
  const root = useRef<THREE.Group>(null);
  const face = useRef<THREE.Group>(null);
  const topple = useRef<THREE.Group>(null);
  const inner = useRef<THREE.Group>(null);
  const spin = useRef<THREE.Group>(null);
  const bodyRef = useRef<THREE.Mesh>(null);
  const clothRef = useRef<THREE.Mesh>(null);
  const ringRef = useRef<THREE.Mesh>(null);
  const blobRef = useRef<THREE.Mesh>(null);

  // Deterministic per-piece variation; only repeated ranks get tint/scale/pose changes.
  const variant = useMemo(() => {
    const h = hash01(key);
    const repeated = rank === Rank.Private || rank === Rank.Spy;
    const tint = new THREE.Color(1, 1, 1);
    if (repeated) tint.lerp(new THREE.Color().setHSL(hash01(key + 't'), 0.45, 0.72), 0.12);
    return {
      tint,
      scale: repeated ? 0.97 + h * 0.06 : 1,
      phase: h * Math.PI * 2,
      model: Math.floor(hash01(key + 'v') * variantCount(rank)),
      yawJitter: (hash01(key + 'y') - 0.5) * 0.24,
    };
  }, [key, rank]);

  // Soldiers wear the uniform of the commander their player picked.
  const uniform = useGame((s) => uniformOf(s, item.owner));
  const glb = useGlbPiece(rank, uniform);
  const glbRef = useRef(glb);
  glbRef.current = glb;
  // Opponent pieces whose rank is hidden show as a plain soldier (no rank marks) in their uniform;
  // kept through the game-over flip so the reveal turns it into the real piece.
  const hiddenGlb = useGlbPiece(
    rank === null || (viewer !== undefined && owner !== viewer) ? HIDDEN_RANK : null,
    uniform,
  );
  const hiddenGlbRef = useRef(hiddenGlb);
  hiddenGlbRef.current = hiddenGlb;
  const teamRingRef = useRef<THREE.Mesh>(null);
  // Floating rank label: only for pieces whose rank this player can see (never hidden enemies).
  const labelsOn = useViewMode((s) => s.labels);
  const label = useMemo(
    () => (rank === null || !labelsOn ? null : makeLabelSprite(rank, owner)),
    [rank, owner, labelsOn],
  );
  useEffect(() => () => label?.material.dispose(), [label]);
  const labelSize = useViewMode((s) => s.labelSize);
  useEffect(() => {
    if (label) sizeLabelSprite(label, labelSize);
  }, [label, labelSize]);
  const labelRef = useRef(label);
  labelRef.current = label;

  const hiddenGeo = useMemo(() => pieceGeometry(null, owner), [owner]);
  const realGeo = useMemo(
    () => (rank === null ? null : pieceGeometry(rank, owner, variant.model)),
    [rank, owner, variant.model],
  );

  // Per-piece materials so each can tint, flash and fade independently (one shared shader program).
  const mats = useMemo(
    () => ({
      body: makePieceMaterial(),
      cloth: new THREE.MeshStandardMaterial({
        map: flagTexture(owner),
        side: THREE.DoubleSide,
        roughness: 0.8,
      }),
      blob: new THREE.MeshBasicMaterial({ map: blobTexture(), transparent: true, depthWrite: false }),
      ring: new THREE.MeshBasicMaterial({
        map: squareTexture(),
        color: TEAM_ACCENT[owner],
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        toneMapped: false,
      }),
    }),
    [owner],
  );
  useEffect(() => () => Object.values(mats).forEach((m) => m.dispose()), [mats]);

  const isFlag = rank === Rank.Flag;
  const cloth = useMemo(() => {
    if (!isFlag) return null;
    const g = makeClothGeometry();
    return { g, rest: (g.attributes.position.array as Float32Array).slice() };
  }, [isFlag]);
  useEffect(() => () => cloth?.g.dispose(), [cloth]);

  // Animation bookkeeping (mutable, never triggers renders).
  const st = useRef({
    cx: NaN,
    cz: NaN,
    yaw: NaN,
    lift: 0,
    epoch: anim.epoch,
    prevRank: rank,
    flipStart: -10,
    landed: false,
    hovered: false,
    transparent: false,
    /** Next idle fidget time (0 = not scheduled yet), and the one playing now. */
    fidgetAt: 0,
    /** The walk to a new square that this piece is on (setup swaps). */
    trip: null as null | { fx: number; fz: number; tx: number; tz: number; start: number; dur: number },
    fidget: null as null | { kind: Fidget; start: number; dur: number; dir: number },
  }).current;

  // Hidden token becoming a known rank (game over): spin-reveal, staggered per piece.
  if (st.prevRank === null && rank !== null) st.flipStart = now() + 0.2 + hash01(key) * 0.7;
  st.prevRank = rank;

  const props = useRef(item);
  props.current = item;
  const selRef = useRef(selected);
  selRef.current = selected;
  const geoRef = useRef({ hiddenGeo, realGeo });
  geoRef.current = { hiddenGeo, realGeo };

  useFrame((_, delta) => {
    const r = root.current;
    if (!r) return;
    const it = props.current;
    const t = now();
    const dt = Math.min(delta, 0.05);
    // Same mapping as squareToWorld, inlined to avoid a per-frame array allocation.
    const tx = it.x - 4;
    const tz = -(it.y - 3.5);
    const home = restYaw(it.owner, viewer) + variant.yawJitter;
    if (Number.isNaN(st.cx)) {
      st.cx = tx;
      st.cz = tz;
      st.yaw = home;
    }

    // A new event set replaced ours: snap to the authoritative square.
    const ev = anim.events.get(it.key);
    if (st.epoch !== anim.epoch) {
      st.epoch = anim.epoch;
      if (!ev) {
        st.trip = null;
        st.cx = tx;
        st.cz = tz;
      }
    }

    let y = 0;
    let tilt = 0; // + leans forward, - falls backward
    let roll = 0;
    let fade = 1;
    let flash = 0;
    let yawTarget = home;
    let clip: ClipName = 'Idle';
    let pace = 1; // of the Move clip

    if (ev && t >= ev.start) {
      const e = t - ev.start;
      const moveYaw = Math.atan2(ev.tx - ev.fx, ev.tz - ev.fz);
      if (ev.kind === 'move') {
        const gait = ev.gait ?? 'walk';
        const { dur } = GAITS[gait];
        const u = clamp01(e / dur);
        const k = gait === 'jump' ? easeInOut(u) : easeWalk(u);
        st.cx = ev.fx + (ev.tx - ev.fx) * k;
        st.cz = ev.fz + (ev.tz - ev.fz) * k;
        const s = Math.sin(Math.PI * u);
        if (gait === 'jump') {
          y = s * 0.34 + Math.abs(Math.sin(u * Math.PI * 3)) * 0.04 * s;
          roll = Math.sin(u * Math.PI * 3) * 0.14 * s;
          tilt = s * 0.12;
        } else {
          pace = 1 / dur / STRIDE;
          if (gait === 'run') tilt = Math.min(1, s * 2) * 0.16;
        }
        if (e < dur) {
          clip = 'Move';
          yawTarget = moveYaw;
        } else if (gait === 'salute' && it.salutes && e < dur + SALUTE_DUR) clip = 'Salute';
      } else {
        flash = Math.max(0, 1 - Math.abs(e - T_IMPACT) / 0.16);
        const style = ev.style ?? 'shoot';
        const melee = style === 'shoot' ? null : style;
        const self = ev.kind === 'attack';
        // Recoil for each shot this piece fires, or a lunge for each blow it throws; a jolt when hit.
        let kick = 0;
        let hit = 0;
        for (const [at, byAttacker] of melee ? BLOWS[melee] : SHOTS) {
          const d = e - at;
          if (d < 0 || d >= 0.2) continue;
          if (byAttacker === self) kick = Math.max(kick, 1 - d / 0.2);
          else if (melee) hit = Math.max(hit, Math.sin((Math.PI * d) / 0.2));
        }
        if (e < FIRE_DUR && !melee) {
          // Firefight: both stand their ground facing each other, rifles up, trading shots.
          const step = self ? 0.12 * easeOut(clamp01(e / 0.25)) : 0;
          st.cx = (self ? ev.fx : ev.tx) + (ev.tx - ev.fx) * (self ? step : 0);
          st.cz = (self ? ev.fz : ev.tz) + (ev.tz - ev.fz) * (self ? step : 0);
          tilt = -kick * 0.09;
          yawTarget = self ? moveYaw : moveYaw + Math.PI;
          clip = 'Attack';
        } else if (e < FIRE_DUR && melee) {
          // Close combat: the attacker walks up, then both trade blows face to face.
          const f = self ? MELEE_FRAC * easeInOut(clamp01(e / WALK_IN)) : 0;
          const bx = self ? ev.fx : ev.tx;
          const bz = self ? ev.fz : ev.tz;
          const sgn = self ? 1 : -1;
          // Step into each blow, rock back when hit.
          const shove = (kick * 0.06 - hit * 0.07) * sgn;
          st.cx = bx + (ev.tx - ev.fx) * (f + shove);
          st.cz = bz + (ev.tz - ev.fz) * (f + shove);
          tilt = kick * 0.16 - hit * 0.16;
          if (e > WALK_IN) y = Math.abs(Math.sin(e * 8 + (self ? 0 : 1))) * 0.025;
          yawTarget = self ? moveYaw : moveYaw + Math.PI;
          if (self && e < WALK_IN) {
            clip = 'Move';
            pace = MELEE_FRAC / WALK_IN / STRIDE;
          } else if (!self && e < WALK_IN + DEFENDER_DELAY) clip = 'Idle';
          else clip = fightClip(melee, it.rank);
        } else if (ev.kind === 'attack') {
          // Run in leaning forward, strike, recoil, then either take the square or fall where it stands.
          let f: number;
          const charge = clamp01((e - FIRE_DUR) / (T_IMPACT - FIRE_DUR));
          const f0 = melee ? MELEE_FRAC : 0.12;
          if (e < T_IMPACT) f = f0 + (CLASH_FRAC - f0) * charge * charge;
          else if (e < T_DEATH) f = CLASH_FRAC - 0.08 * easeOut(clamp01((e - T_IMPACT) / 0.15));
          else if (ev.survives)
            f = CLASH_FRAC - 0.08 + (1 - CLASH_FRAC + 0.08) * easeWalk(clamp01((e - T_DEATH) / STEP_IN));
          else f = CLASH_FRAC - 0.08;
          st.cx = ev.fx + (ev.tx - ev.fx) * f;
          st.cz = ev.fz + (ev.tz - ev.fz) * f;
          if (e < T_IMPACT) tilt = easeIn(charge) * 0.42;
          else
            tilt =
              0.42 * (1 - easeOut(clamp01((e - T_IMPACT) / 0.3))) -
              Math.sin(Math.PI * clamp01((e - T_IMPACT) / 0.3)) * 0.1;
          if (e < T_END + 0.3) yawTarget = moveYaw;
          if (e < T_IMPACT - STRIKE) {
            clip = 'Move';
            pace = 2.4;
          } else if (e < T_DEATH || !ev.survives) clip = fightClip(melee ?? 'box', it.rank);
          else if (e < T_DEATH + STEP_IN) {
            clip = 'Move'; // walks onto the square it won
            pace = (1 - CLASH_FRAC + 0.08) / STEP_IN / STRIDE;
          }
        } else {
          // Defender: turns to face the attacker, braces, knocked back slightly at impact.
          const kb = e > T_IMPACT ? Math.sin(Math.PI * clamp01((e - T_IMPACT) / 0.3)) * 0.12 : 0;
          const dx = ev.tx - ev.fx;
          const dz = ev.tz - ev.fz;
          st.cx = ev.tx + dx * kb;
          st.cz = ev.tz + dz * kb;
          tilt = e > T_IMPACT ? -kb * 1.4 : Math.min(1, e / 0.3) * 0.08;
          if (e < T_END + 0.3) yawTarget = moveYaw + Math.PI;
        }
        if (!ev.survives && e > T_DEATH) {
          // Loser topples backward onto the board, then fades as it shatters.
          const d = clamp01((e - T_DEATH) / (T_END - T_DEATH));
          const fall = clamp01(d * 1.9);
          const bounce = fall >= 1 ? Math.sin(Math.PI * clamp01((d - 0.53) / 0.2)) * 0.12 : 0;
          tilt = -(easeIn(fall) * (Math.PI / 2 - 0.08) - bounce);
          fade = 1 - easeIn(clamp01((d - 0.45) / 0.55));
          y = 0;
        }
      }
    } else if (it.ghost) {
      fade = 0; // dead and its event is gone
    } else {
      // Walk to a new square (setup swaps), a little to the right so that two soldiers pass each other.
      let trip = st.trip;
      const way = Math.hypot(tx - st.cx, tz - st.cz);
      if (trip ? trip.tx !== tx || trip.tz !== tz : way > 0.02)
        st.trip = trip = { fx: st.cx, fz: st.cz, tx, tz, start: t, dur: Math.min(1.3, 0.35 + way * 0.4) };
      if (trip) {
        const dxs = tx - trip.fx;
        const dzs = tz - trip.fz;
        const len = Math.hypot(dxs, dzs) || 1;
        const u = clamp01((t - trip.start) / trip.dur);
        const k = easeWalk(u);
        const side = (Math.sin(Math.PI * k) * 0.28) / len;
        st.cx = trip.fx + dxs * k - dzs * side;
        st.cz = trip.fz + dzs * k + dxs * side;
        if (u < 1) {
          clip = 'Move';
          pace = Math.min(4, len / trip.dur / STRIDE);
          yawTarget = Math.atan2(dxs, dzs);
        } else st.trip = null;
      } else {
        st.cx = tx;
        st.cz = tz;
      }

      // Now and then an idle soldier looks around, salutes, hops or marks time.
      if (st.fidgetAt === 0) st.fidgetAt = t + 2 + Math.random() * 10;
      const busy = !!st.trip || selRef.current || st.hovered;
      if (!st.fidget && !busy && t >= st.fidgetAt) {
        let r = Math.random();
        let pick = FIDGETS[0];
        for (const fdg of FIDGETS) {
          pick = fdg;
          if ((r -= fdg[1]) < 0) break;
        }
        if (pick[0] === 'salute' && !it.salutes) pick = FIDGETS[0];
        st.fidget = { kind: pick[0], start: t, dur: pick[2], dir: Math.random() < 0.5 ? -1 : 1 };
      }
      const fg = st.fidget;
      if (fg) {
        const u = clamp01((t - fg.start) / fg.dur);
        if (busy || u >= 1) {
          st.fidget = null;
          st.fidgetAt = t + 5 + Math.random() * 12;
        } else if (fg.kind === 'look') {
          yawTarget = home + Math.sin(Math.PI * u) * 0.75 * fg.dir;
        } else if (fg.kind === 'salute') {
          clip = 'Salute';
          if (!glbRef.current) tilt = Math.sin(Math.PI * u) * 0.08;
        } else if (fg.kind === 'hop') {
          y += Math.abs(Math.sin(u * Math.PI * 2)) * 0.12;
        } else {
          clip = 'Move';
          y += Math.abs(Math.sin(u * Math.PI * 4)) * 0.03;
          roll = Math.sin(u * Math.PI * 4) * 0.05;
        }
      }
    }

    // Setup drop-in from above with a bounce.
    if (it.drop !== undefined && anim.dropStart > 0) {
      const e = t - anim.dropStart - it.drop * 0.035;
      const u = clamp01(e / 0.75);
      y += (1 - easeOutBounce(u)) * 6;
      r.visible = e >= 0;
      // First touchdown kicks up a little dust (every other piece, to keep it light).
      if (!st.landed && u > 0.37 && e < 2) {
        st.landed = true;
        if (it.drop % 2 === 0) fx.dust(st.cx, st.cz);
      }
    } else {
      r.visible = fade > 0.001;
    }
    if (!r.visible) {
      if (labelRef.current) labelRef.current.visible = false;
      return;
    }

    // Selection lift and hover nudge.
    const sel = selRef.current;
    const targetLift = sel ? 0.28 + Math.sin(t * 4) * 0.04 : st.hovered && it.interactive ? 0.08 : 0;
    // Put the feet down at once before walking off.
    st.lift += (targetLift - st.lift) * Math.min(1, dt * (clip === 'Move' ? 24 : 10));

    r.position.set(st.cx, y + st.lift, st.cz);

    // Turn smoothly toward the target facing.
    st.yaw += angleTo(st.yaw, yawTarget) * Math.min(1, dt * TURN_SPEED);
    face.current!.rotation.y = st.yaw;

    // Lean/topple about the base rim (front rim for leaning in, back rim for falling).
    const pivot = tilt >= 0 ? RIM : -RIM;
    const tp = topple.current!;
    tp.position.z = pivot;
    tp.rotation.set(tilt, 0, roll);
    inner.current!.position.z = -pivot;

    // Flip reveal at game over: the cloaked figure shows until edge-on, then the real soldier.
    const sg = spin.current!;
    let spinAngle = 0;
    let flipLift = 0;
    if (st.flipStart > 0) {
      const u = clamp01((t - st.flipStart) / FLIP_DUR);
      spinAngle = easeInOut(u) * Math.PI * 2;
      flipLift = Math.sin(Math.PI * u) * 0.45;
      if (u >= 1) st.flipStart = -10;
    }
    const { hiddenGeo: hg, realGeo: rg } = geoRef.current;
    const showHidden = !rg || (st.flipStart > 0 && spinAngle < Math.PI / 2);
    const body = bodyRef.current!;
    const want = showHidden ? hg : rg!;
    if (body.geometry !== want) body.geometry = want;
    const g0 = glbRef.current;
    const hg0 = hiddenGlbRef.current;
    const useGlb = !!g0 && !showHidden;
    const useHiddenGlb = !!hg0 && showHidden;
    // The old code-built figure only stands in when a model can't be downloaded, not while it loads.
    body.visible = !useGlb && !useHiddenGlb && (showHidden ? hg0 : g0) !== undefined;
    if (g0) g0.root.visible = useGlb;
    if (hg0) hg0.root.visible = useHiddenGlb;
    const g = useGlb ? g0 : useHiddenGlb ? hg0 : null;
    if (g) {
      if (clip === 'Idle' && sel && !ev && it.salutes) clip = 'Salute';
      g.play(clip, { once: clip === 'Attack' || clip === 'Salute', speed: clip === 'Move' ? pace : 1 });
      g.mixer.update(dt);
      g.tick(t, variant.phase);
    }
    if (teamRingRef.current) teamRingRef.current.visible = !!g;
    const lab = labelRef.current;
    if (lab) {
      lab.visible = !showHidden && fade > 0.01;
      lab.material.opacity = fade;
    }
    const cl = clothRef.current;
    if (cl) cl.visible = !showHidden && body.visible;

    // Idle: gentle breathing and sway, desynced per piece.
    const breathe = 1 + Math.sin(t * 2.2 + variant.phase) * 0.012;
    sg.rotation.set(0, spinAngle, Math.sin(t * 1.3 + variant.phase) * 0.015);
    sg.position.y = flipLift;
    const k = variant.scale * (item.size ?? 1);
    sg.scale.set(k, k * breathe, k);

    // Flag cloth flutters (only when visible).
    if (cloth && cl?.visible) waveCloth(cloth.g, cloth.rest, t, variant.phase, 1);

    // Materials: tint, impact flash, selection glow, fade.
    const m = mats.body;
    m.color.copy(variant.tint);
    const glow = sel ? 0.12 + 0.08 * Math.sin(t * 5) : 0;
    const ec = TEAM_ACCENT_RGB[it.owner];
    m.emissive.setRGB(flash * 0.4 + ec[0] * glow, flash * 0.36 + ec[1] * glow, flash * 0.28 + ec[2] * glow);
    const wantTransparent = fade < 0.999;
    if (wantTransparent !== st.transparent) {
      st.transparent = wantTransparent;
      m.transparent = wantTransparent;
      mats.cloth.transparent = wantTransparent;
      m.needsUpdate = true;
      mats.cloth.needsUpdate = true;
    }
    m.opacity = fade;
    if (g) {
      for (const gm of g.materials) {
        gm.emissive.setRGB(flash * 0.4 + ec[0] * glow, flash * 0.36 + ec[1] * glow, flash * 0.28 + ec[2] * glow);
        if (gm.transparent !== wantTransparent) {
          gm.transparent = wantTransparent;
          gm.needsUpdate = true;
        }
        gm.opacity = fade;
      }
    }
    mats.cloth.opacity = fade;
    mats.cloth.emissive.setRGB(flash * 0.6, flash * 0.6, flash * 0.5);
    if (blobRef.current) mats.blob.opacity = fade * (1 - Math.min(0.6, (y + st.lift) * 0.5));

    const ring = ringRef.current;
    if (ring) {
      ring.visible = sel;
      if (sel) {
        const p = 0.5 + 0.5 * Math.sin(t * 5);
        ring.scale.setScalar(0.97); // fill the square, like the move targets
        mats.ring.opacity = 0.6 + p * 0.4;
        ring.position.y = 0.015 - r.position.y; // stay on the board while the piece lifts
      }
    }
  });

  const handlers = item.interactive
    ? {
        onClick: (e: ThreeEvent<MouseEvent>) => {
          if (e.delta > 8) return;
          e.stopPropagation();
          const sq = pieceClickTarget(props.current.x, props.current.y, e.ray);
          clickSquare(sq.x, sq.y);
        },
        onPointerOver: (e: ThreeEvent<PointerEvent>) => {
          e.stopPropagation();
          st.hovered = true;
          setHover(key, isClickable(props.current.x, props.current.y) || !!targetUnderRay(e.ray));
        },
        onPointerMove: (e: ThreeEvent<PointerEvent>) => {
          e.stopPropagation();
          setHover(key, isClickable(props.current.x, props.current.y) || !!targetUnderRay(e.ray));
        },
        onPointerOut: () => {
          st.hovered = false;
          setHover(key, false);
        },
      }
    : {};
  useEffect(() => () => setHover(key, false), [key]);

  const noRay = () => null;
  return (
    <group ref={root}>
      {item.interactive && <mesh geometry={hitGeo} material={hitMat} {...handlers} />}
      {LOW_QUALITY && (
        <mesh
          ref={blobRef}
          geometry={geo.flat()}
          material={mats.blob}
          position-y={0.008}
          scale={0.95}
          renderOrder={1}
          raycast={noRay}
        />
      )}
      {label && <primitive object={label} position={[0, MODEL.height + 0.16, 0]} />}
      <mesh ref={ringRef} geometry={geo.flat()} material={mats.ring} visible={false} renderOrder={3} raycast={noRay} />
      <group ref={face}>
        <group ref={topple}>
          <group ref={inner}>
            <group ref={spin}>
              <mesh
                ref={bodyRef}
                geometry={realGeo ?? hiddenGeo}
                material={mats.body}
                castShadow={!LOW_QUALITY}
                receiveShadow={!LOW_QUALITY}
                raycast={noRay}
              />
              {glb && <primitive object={glb.root} />}
              {hiddenGlb && <primitive object={hiddenGlb.root} />}
              {glb && (
                <mesh
                  ref={teamRingRef}
                  geometry={teamRingGeo}
                  material={teamRingMat[owner]}
                  position-y={0.012}
                  renderOrder={2}
                  raycast={noRay}
                />
              )}
              {cloth && (
                <mesh
                  ref={clothRef}
                  geometry={cloth.g}
                  material={mats.cloth}
                  position={[FLAG_CLOTH.x, MODEL.baseH + FLAG_CLOTH.top, 0]}
                  castShadow={!LOW_QUALITY}
                  raycast={noRay}
                />
              )}
            </group>
          </group>
        </group>
      </group>
    </group>
  );
});

const TEAM_ACCENT_RGB: Record<Player, [number, number, number]> = {
  0: new THREE.Color(TEAM_ACCENT[0]).toArray() as [number, number, number],
  1: new THREE.Color(TEAM_ACCENT[1]).toArray() as [number, number, number],
};

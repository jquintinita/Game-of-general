import { memo, useEffect, useMemo, useRef } from 'react';
import { useFrame, useThree, type ThreeEvent } from '@react-three/fiber';
import * as THREE from 'three';
import { Rank, type Player } from '@gog/shared';
import { emblemTexture, geo, ringTexture, TEAM_COLOR, TEAM_DARK, blobTexture } from './assets.ts';
import {
  anim,
  CLASH_FRAC,
  HOP_DUR,
  T_DEATH,
  T_END,
  T_IMPACT,
  clamp01,
  easeIn,
  easeInOut,
  easeOut,
  easeOutBounce,
  hash01,
  now,
  setHover,
} from './anim.ts';
import { clickSquare, isClickable } from './interaction.ts';
import { LOW_QUALITY } from './quality.ts';
import { fx } from './Particles.tsx';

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
}

interface Props {
  item: PieceItem;
  texture: THREE.Texture | null;
  selected: boolean;
}

const FIG_H = 1.1;
const BASE_TOP = 0.1;
const FLIP_DUR = 0.9;
/** Fraction of the camera pitch the sprite leans toward the camera. */
const LEAN = 0.35;

/** Figurine billboard (or sealed token) on a team-colored base, animated from shared `anim` state. */
export const Piece = memo(function Piece({ item, texture, selected }: Props) {
  const { key, owner, rank } = item;
  const camera = useThree((s) => s.camera);
  const root = useRef<THREE.Group>(null);
  const yaw = useRef<THREE.Group>(null);
  const spin = useRef<THREE.Group>(null);
  const figRef = useRef<THREE.Mesh>(null);
  const tokenRef = useRef<THREE.Group>(null);
  const ringRef = useRef<THREE.Mesh>(null);

  // Deterministic per-piece variation; only repeated ranks get tint/scale changes.
  const variant = useMemo(() => {
    const h = hash01(key);
    const repeated = rank === Rank.Private || rank === Rank.Spy;
    const tint = new THREE.Color(1, 1, 1);
    if (repeated) tint.lerp(new THREE.Color().setHSL(hash01(key + 't'), 0.5, 0.75), 0.14);
    return { tint, scale: repeated ? 0.97 + h * 0.06 : 1, phase: h * Math.PI * 2 };
  }, [key, rank]);

  const aspect = useMemo(() => {
    const img = texture?.image as { width: number; height: number } | undefined;
    return img && img.height ? img.width / img.height : 0.45;
  }, [texture]);

  // Per-piece materials so each can flash and fade independently.
  const mats = useMemo(
    () => ({
      fig: new THREE.MeshBasicMaterial({
        transparent: true,
        alphaTest: 0.35,
        side: THREE.DoubleSide,
        toneMapped: false,
      }),
      base: new THREE.MeshStandardMaterial({
        color: TEAM_COLOR[owner],
        metalness: 0.45,
        roughness: 0.45,
        transparent: true,
      }),
      token: new THREE.MeshStandardMaterial({
        color: TEAM_DARK[owner],
        roughness: 0.6,
        metalness: 0.2,
        transparent: true,
      }),
      emblem: new THREE.MeshStandardMaterial({
        map: emblemTexture(owner),
        roughness: 0.55,
        emissive: new THREE.Color(TEAM_COLOR[owner]),
        emissiveIntensity: 0.08,
        transparent: true,
      }),
      blob: new THREE.MeshBasicMaterial({ map: blobTexture(), transparent: true, depthWrite: false }),
      ring: new THREE.MeshBasicMaterial({
        map: ringTexture(),
        color: TEAM_COLOR[owner],
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        toneMapped: false,
      }),
    }),
    [owner],
  );
  useEffect(() => () => Object.values(mats).forEach((m) => m.dispose()), [mats]);
  if (mats.fig.map !== texture) {
    mats.fig.map = texture;
    mats.fig.needsUpdate = true;
  }

  // Animation bookkeeping (mutable, never triggers renders).
  const st = useRef({
    cx: NaN,
    cz: NaN,
    lift: 0,
    epoch: anim.epoch,
    prevRank: rank,
    flipStart: -10,
    landed: false,
    hovered: false,
  }).current;

  // Hidden token becoming a known rank (game over): spin-reveal, staggered per piece.
  if (st.prevRank === null && rank !== null) st.flipStart = now() + 0.2 + hash01(key) * 0.7;
  st.prevRank = rank;

  const props = useRef(item);
  props.current = item;
  const selRef = useRef(selected);
  selRef.current = selected;

  useFrame((_, delta) => {
    const r = root.current;
    if (!r) return;
    const it = props.current;
    const t = now();
    const dt = Math.min(delta, 0.05);
    // Same mapping as squareToWorld, inlined to avoid a per-frame array allocation.
    const tx = it.x - 4;
    const tz = -(it.y - 3.5);
    if (Number.isNaN(st.cx)) {
      st.cx = tx;
      st.cz = tz;
    }

    // A new event set replaced ours: snap to the authoritative square.
    const ev = anim.events.get(it.key);
    if (st.epoch !== anim.epoch) {
      st.epoch = anim.epoch;
      if (!ev) {
        st.cx = tx;
        st.cz = tz;
      }
    }

    let y = 0;
    let tilt = 0;
    let fade = 1;
    let flash = 0;
    let shrink = 1;

    if (ev && t >= ev.start) {
      const e = t - ev.start;
      if (ev.kind === 'hop') {
        const u = clamp01(e / HOP_DUR);
        const k = easeInOut(u);
        st.cx = ev.fx + (ev.tx - ev.fx) * k;
        st.cz = ev.fz + (ev.tz - ev.fz) * k;
        y = Math.sin(Math.PI * u) * 0.38;
      } else {
        flash = Math.max(0, 1 - Math.abs(e - T_IMPACT) / 0.16);
        if (ev.kind === 'attack') {
          // Charge in, recoil, then either take the square or fall where it stands.
          let f: number;
          if (e < T_IMPACT) f = CLASH_FRAC * easeIn(e / T_IMPACT);
          else if (e < T_DEATH) f = CLASH_FRAC - 0.08 * easeOut(clamp01((e - T_IMPACT) / 0.15));
          else if (ev.survives)
            f = CLASH_FRAC - 0.08 + (1 - CLASH_FRAC + 0.08) * easeInOut(clamp01((e - T_DEATH) / 0.4));
          else f = CLASH_FRAC - 0.08;
          st.cx = ev.fx + (ev.tx - ev.fx) * f;
          st.cz = ev.fz + (ev.tz - ev.fz) * f;
          y = e < T_IMPACT ? Math.sin(Math.PI * clamp01(e / T_IMPACT)) * 0.18 : 0;
        } else {
          // Defender: brace, knocked back slightly at impact.
          const kb = e > T_IMPACT ? Math.sin(Math.PI * clamp01((e - T_IMPACT) / 0.3)) * 0.12 : 0;
          const dx = ev.tx - ev.fx;
          const dz = ev.tz - ev.fz;
          st.cx = ev.tx + dx * kb;
          st.cz = ev.tz + dz * kb;
        }
        if (!ev.survives && e > T_DEATH) {
          const d = clamp01((e - T_DEATH) / (T_END - T_DEATH));
          tilt = -easeIn(Math.min(1, d * 1.6)) * 1.45;
          fade = 1 - easeIn(d);
          shrink = 1 - d * 0.35;
          y = -d * 0.15;
        }
      }
    } else if (it.ghost) {
      fade = 0; // dead and its event is gone
    } else {
      const k = Math.min(1, dt * 9);
      st.cx += (tx - st.cx) * k;
      st.cz += (tz - st.cz) * k;
      // Arc over other pieces while sliding to a new square (setup swaps).
      const dist = Math.hypot(tx - st.cx, tz - st.cz);
      y = Math.min(dist, 1.2) * 0.45;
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

    // Selection lift and hover nudge.
    const targetLift = selRef.current ? 0.28 + Math.sin(t * 4) * 0.04 : st.hovered && it.interactive ? 0.08 : 0;
    st.lift += (targetLift - st.lift) * Math.min(1, dt * 10);

    r.position.set(st.cx, y + st.lift, st.cz);

    // Yaw toward the camera (Y axis), then lean back (like an easel) so steep views don't flatten the sprite.
    const yg = yaw.current!;
    const dx = camera.position.x - st.cx;
    const dz = camera.position.z - st.cz;
    yg.rotation.set(Math.atan2(camera.position.y, Math.hypot(dx, dz)) * -LEAN, Math.atan2(dx, dz), 0, 'YXZ');

    // Flip reveal at game over: hidden token shows until edge-on, then the figurine.
    const sg = spin.current!;
    let spinAngle = 0;
    let flipLift = 0;
    if (st.flipStart > 0) {
      const u = clamp01((t - st.flipStart) / FLIP_DUR);
      spinAngle = easeInOut(u) * Math.PI * 2;
      flipLift = Math.sin(Math.PI * u) * 0.45;
      if (u >= 1) st.flipStart = -10;
    }
    const showToken = it.rank === null || (st.flipStart > 0 && spinAngle < Math.PI / 2);
    if (figRef.current) figRef.current.visible = !showToken;
    if (tokenRef.current) tokenRef.current.visible = showToken;
    sg.rotation.set(tilt, spinAngle, Math.sin(t * 1.3 + variant.phase) * 0.02);
    sg.position.y = BASE_TOP + flipLift;
    sg.scale.setScalar(variant.scale * shrink);

    // Materials: mood-lit tint, impact flash, fade.
    const L = anim.light;
    mats.fig.color.setRGB(
      variant.tint.r * L + flash * 2.5,
      variant.tint.g * L + flash * 2.5,
      variant.tint.b * L + flash * 2,
    );
    mats.fig.opacity = fade;
    mats.base.opacity = fade;
    mats.token.opacity = fade;
    mats.emblem.opacity = fade;
    mats.emblem.emissiveIntensity = 0.08 + flash * 3;
    mats.token.emissiveIntensity = flash * 2;
    mats.blob.opacity = fade * (1 - Math.min(0.6, (y + st.lift) * 0.5));

    const ring = ringRef.current;
    if (ring) {
      ring.visible = selRef.current;
      if (selRef.current) {
        const p = 0.5 + 0.5 * Math.sin(t * 5);
        ring.scale.setScalar(1.05 + p * 0.15);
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
          clickSquare(props.current.x, props.current.y);
        },
        onPointerOver: (e: ThreeEvent<PointerEvent>) => {
          e.stopPropagation();
          st.hovered = true;
          setHover(key, isClickable(props.current.x, props.current.y));
        },
        onPointerOut: () => {
          st.hovered = false;
          setHover(key, false);
        },
      }
    : {};
  useEffect(() => () => setHover(key, false), [key]);

  const w = FIG_H * aspect;
  return (
    <group ref={root} {...handlers}>
      <mesh geometry={geo.flat()} material={mats.blob} position-y={0.008} scale={0.95} renderOrder={1} />
      <mesh geometry={geo.base()} material={mats.base} position-y={0.05} castShadow={!LOW_QUALITY} receiveShadow />
      <mesh ref={ringRef} geometry={geo.flat()} material={mats.ring} visible={false} renderOrder={3} />
      <group ref={yaw}>
        <group ref={spin} position-y={BASE_TOP}>
          {texture && (
            <mesh
              ref={figRef}
              geometry={geo.plane()}
              material={mats.fig}
              scale={[w, FIG_H, 1]}
              position-y={FIG_H / 2}
              castShadow={!LOW_QUALITY}
            />
          )}
          {(rank === null || st.flipStart > 0 || !texture) && (
            <group ref={tokenRef} position-y={0.45}>
              <mesh geometry={geo.token()} material={mats.token} castShadow={!LOW_QUALITY} />
              <mesh geometry={geo.plane()} material={mats.emblem} position-z={0.071} scale={[0.62, 0.82, 1]} />
            </group>
          )}
        </group>
      </group>
    </group>
  );
});

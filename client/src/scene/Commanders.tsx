import { useEffect, useMemo, useRef, useState } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { clone as cloneSkinned } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { cleanAvatar, type AvatarId, type Player } from '@gog/shared';
import { tracked } from '../loading.ts';
import { useGame } from '../store.ts';
import { lighten } from './glbPieces.ts';
import { LOW_QUALITY } from './quality.ts';
import { T_DEATH } from './anim.ts';
import { heads } from './heads.ts';
import { fx } from './Particles.tsx';
import { sfx } from '../ui/sound.ts';
import { TEAM_COLOR } from './assets.ts';

/**
 * Each player's commander in chief (the avatar they picked) on a pedestal beside the board,
 * overseeing the battle. Fidgets now and then, shoots the other commander when its side
 * eliminates a piece (and staggers when shot), cheers or slumps at the end.
 */
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const cache = new Map<AvatarId, Promise<GLTF>>();
export function loadCommander(a: AvatarId): Promise<GLTF> {
  let p = cache.get(a);
  if (!p) {
    p = tracked(540_000, (onProgress) =>
      loader.loadAsync(`${import.meta.env.BASE_URL}models/${a}/commander.glb`, onProgress),
    ).then(async (gltf) => {
      if (LOW_QUALITY) await lighten(gltf, true);
      return gltf;
    });
    // A failed download may be tried again the next time the commander is needed.
    p.catch(() => cache.delete(a));
    cache.set(a, p);
  }
  return p;
}

/** Model units (a commander is about 2.1 tall with the cap) to board units. */
const SCALE = 0.76;
/** Bigger in the lobby, where the player's own commander stands on the ground in front. */
export const LOBBY_SCALE = 1.1;
/**
 * Spots in the viewer's frame (player 0's world): yours just outside the near-left corner of the
 * board, the opponent's outside the far-right corner, facing each other across the battle.
 * Player 1's camera looks from the other side, so their frame is turned half a circle.
 */
const SPOTS = {
  wide: { own: [-5.6, 3.7], opp: [5.75, -4.35] },
  // Tall screens have no room beside the board: below its near-left and above its far-right.
  tall: { own: [-3.3, 5.6], opp: [3.3, -5.6] },
} as const;
export const spotFor = (player: Player, viewer: Player, tall = false): [number, number] => {
  const set = tall ? SPOTS.tall : SPOTS.wide;
  const [x, z] = player === viewer ? set.own : set.opp;
  return viewer === 0 ? [x, z] : [-x, -z];
};

type Clip = 'Idle' | 'Salute' | 'Victory' | 'Defeat' | 'Shoot' | 'Hit' | 'Look' | 'Point' | 'Nod' | 'Shift';
const LOOPING: Clip[] = ['Idle', 'Victory'];
const FIDGETS: Clip[] = ['Look', 'Point', 'Nod', 'Shift', 'Salute'];

/** Shoot clip timing (24 fps): shots on frames 10 and 19, back to rest by frame 40. */
const SHOOT_DUR = 40 / 24;
const SHOT_TIMES = [9 / 24, 18 / 24];
/** The commander draws once the losing piece has fallen. */
const SHOOT_DELAY = T_DEATH + 0.15;
const HIT_DUR = 30 / 24;
const BULLET_SPEED = 16; // same as fx.shot's tracer
/** Height of the command platform the commander stands on. */
const PLAT_H = 0.36;
/** Chest height of a commander, board units. */
const CHEST = PLAT_H + 0.95 * SCALE;

/** Just above the cap, board units. */
const HEAD = PLAT_H + 2.15 * SCALE;

const nowS = () => performance.now() / 1000;

/** Which players lost a piece in this challenge (their commander is shot at by the other one). */
function losers(lm: NonNullable<ReturnType<typeof useGame.getState>['view']>['lastMove']): Player[] {
  const o = lm?.challenge?.outcome;
  if (!lm || !o) return [];
  const other = (1 - lm.player) as Player;
  if (o === 'attacker') return [other];
  if (o === 'defender') return [lm.player];
  return [lm.player, other];
}

/** A commander's figure and a way to play its clips. */
function useFigure(avatar: AvatarId) {
  const [gltf, setGltf] = useState<GLTF | null>(null);
  useEffect(() => {
    let alive = true;
    loadCommander(avatar)
      .then((g) => alive && setGltf(g))
      .catch((err) => console.warn('commander model failed to load', err));
    return () => {
      alive = false;
    };
  }, [avatar]);

  const inst = useMemo(() => {
    if (!gltf) return null;
    const model = cloneSkinned(gltf.scene) as THREE.Group;
    model.traverse((o) => {
      const m = o as THREE.Mesh;
      if (!m.isMesh) return;
      m.castShadow = !LOW_QUALITY;
      m.receiveShadow = !LOW_QUALITY;
      m.frustumCulled = false;
      m.raycast = () => {};
    });
    const mixer = new THREE.AnimationMixer(model);
    const actions = new Map(gltf.animations.map((c) => [c.name, mixer.clipAction(c)]));
    return {
      model,
      mixer,
      actions,
      propR: model.getObjectByName('PropR') ?? null,
      pistol: model.getObjectByName('Pistol') ?? null,
      muzzle: model.getObjectByName('Muzzle') ?? null,
      current: null as Clip | null,
      /** A one-shot clip running until this time (seconds), then back to idle. */
      busyUntil: 0,
      nextFidget: nowS() + 3 + Math.random() * 6,
    };
  }, [gltf]);
  useEffect(
    () => () => {
      inst?.mixer.stopAllAction();
    },
    [inst],
  );

  const play = (name: Clip) => {
    if (!inst) return;
    const next = inst.actions.get(name);
    if (!next) return;
    const restart = !LOOPING.includes(name);
    if (inst.current === name && !restart) return;
    const prev = inst.current ? inst.actions.get(inst.current) : undefined;
    next.reset();
    next.setLoop(restart ? THREE.LoopOnce : THREE.LoopRepeat, Infinity);
    next.clampWhenFinished = restart;
    next.play();
    if (prev && prev !== next) prev.crossFadeTo(next, 0.2, false);
    inst.current = name;
    if (restart) inst.busyUntil = nowS() + next.getClip().duration;
    if (inst.propR) inst.propR.visible = name !== 'Shoot';
    if (inst.pistol) inst.pistol.visible = name === 'Shoot';
  };
  useEffect(() => {
    if (inst?.pistol) inst.pistol.visible = false;
  }, [inst]);

  return { inst, play };
}

/** Idle, now and then a random fidget. */
function idle({ inst, play }: ReturnType<typeof useFigure>, t: number) {
  if (!inst || t < inst.busyUntil) return;
  if (t >= inst.nextFidget && inst.current === 'Idle') {
    play(FIDGETS[Math.floor(Math.random() * FIDGETS.length)]);
    inst.nextFidget = inst.busyUntil + 4 + Math.random() * 7;
  } else play('Idle');
}

/** Where the player's own commander stands in the lobby: on the board, facing the camera. */
export const LOBBY_SPOT = new THREE.Vector3(-2.3, 0, 2.2);
/** The camera looks at them from here (relative to the spot). */
export const LOBBY_VIEW = new THREE.Vector3(0.7, 1.9, 4.1);

function LobbyCommander({ avatar }: { avatar: AvatarId }) {
  const figure = useFigure(avatar);
  useFrame((_, dt) => {
    idle(figure, nowS());
    figure.inst?.mixer.update(Math.min(dt, 0.05));
  });
  if (!figure.inst) return null;
  return (
    <primitive
      object={figure.inst.model}
      position={LOBBY_SPOT}
      rotation-y={Math.atan2(LOBBY_VIEW.x, LOBBY_VIEW.z)}
      scale={LOBBY_SCALE}
    />
  );
}

function Commander({ player, avatar, viewer }: { player: Player; avatar: AvatarId; viewer: Player }) {
  const figure = useFigure(avatar);
  const { inst, play } = figure;

  // When a piece is eliminated, the commander whose side won the challenge shoots the other
  // commander once the loser has fallen; on a split both fire. Times are fixed per move.
  const view = useGame((s) => s.view);
  const tall = useThree((s) => s.size.width < s.size.height);
  // seq starts as the move already on the board when this commander appeared (not replayed).
  const fight = useRef({ seq: view?.lastMove?.seq ?? -1, shootAt: -1, shots: 0, hitAt: -1 });
  const lm = view?.lastMove;
  if (lm && lm.seq !== fight.current.seq) {
    fight.current.seq = lm.seq;
    const lost = losers(lm);
    const other = (1 - player) as Player;
    const t = nowS() + SHOOT_DELAY;
    fight.current.shootAt = lost.includes(other) ? t : -1;
    fight.current.shots = 0;
    if (lost.includes(player)) {
      const [x, z] = spotFor(player, viewer, tall);
      const [ox, oz] = spotFor(other, viewer, tall);
      fight.current.hitAt = t + SHOT_TIMES[0] + Math.hypot(ox - x, oz - z) / BULLET_SPEED;
    } else fight.current.hitAt = -1;
  }

  const [x, z] = spotFor(player, viewer, tall);
  const [ox, oz] = spotFor((1 - player) as Player, viewer, tall);
  const muzzlePos = useMemo(() => new THREE.Vector3(), []);

  // Where this commander's head is on the screen, for the speech bubbles (see ui/SpeechBubble.tsx).
  const head = useMemo(() => new THREE.Vector3(), []);
  useFrame(({ camera, size }) => {
    head.set(x, HEAD, z).project(camera);
    heads[player] = head.z < 1 ? { x: ((head.x + 1) / 2) * size.width, y: ((1 - head.y) / 2) * size.height } : null;
  });
  useEffect(
    () => () => {
      heads[player] = null;
    },
    [player],
  );

  useFrame((_, dt) => {
    if (!inst) return;
    const v = useGame.getState().view;
    const t = nowS();
    const f = fight.current;
    const shooting = f.shootAt > 0 && t >= f.shootAt && t < f.shootAt + SHOOT_DUR;
    const hit = f.hitAt > 0 && t >= f.hitAt && t < f.hitAt + HIT_DUR;
    if (shooting) {
      if (inst.current !== 'Shoot') play('Shoot');
      while (f.shots < SHOT_TIMES.length && t >= f.shootAt + SHOT_TIMES[f.shots]) {
        f.shots++;
        inst.model.updateMatrixWorld(true);
        if (inst.muzzle) inst.muzzle.getWorldPosition(muzzlePos);
        else muzzlePos.set(x, CHEST, z);
        fx.shot(muzzlePos.x, muzzlePos.y, muzzlePos.z, ox, oz);
        sfx.shot(player !== v?.you);
      }
    } else if (hit) {
      if (inst.current !== 'Hit') play('Hit');
    } else if (v?.phase === 'finished' && v.winner !== null) {
      // Once only: replaying a one-shot clip every frame would hold it on its first pose.
      const end = v.winner === player ? 'Victory' : 'Defeat';
      if (inst.current !== end) play(end);
    } else idle(figure, t);
    inst.mixer.update(Math.min(dt, 0.05));
  });

  const yaw = Math.atan2(ox - x, oz - z); // face the other commander, across the board
  return (
    <group position={[x, 0, z]} rotation-y={yaw}>
      <Platform player={player} />
      {inst && <primitive object={inst.model} position-y={PLAT_H} scale={SCALE} />}
    </group>
  );
}

/** Shared materials for the platforms. */
const PLAT_MAT = {
  stone: new THREE.MeshStandardMaterial({ color: '#6f675c', roughness: 0.9 }),
  stoneDk: new THREE.MeshStandardMaterial({ color: '#4d4740', roughness: 0.95 }),
  wood: new THREE.MeshStandardMaterial({ color: '#6b4325', roughness: 0.7 }),
  gold: new THREE.MeshStandardMaterial({ color: '#e0b04a', metalness: 0.8, roughness: 0.3 }),
};
const carpetMats = new Map<string, THREE.MeshStandardMaterial>();
const carpet = (c: string) => {
  let m = carpetMats.get(c);
  if (!m) carpetMats.set(c, (m = new THREE.MeshStandardMaterial({ color: c, roughness: 0.95 })));
  return m;
};

/**
 * A raised command platform: a stone plinth with a plank deck, a carpet in the team colour,
 * gold-capped corner posts and a front step toward the board.
 */
function Platform({ player }: { player: Player }) {
  const shadow = !LOW_QUALITY;
  const posts: [number, number][] = [
    [-0.66, -0.66],
    [0.66, -0.66],
    [-0.66, 0.66],
    [0.66, 0.66],
  ];
  return (
    <group>
      <mesh material={PLAT_MAT.stoneDk} position-y={0.06} receiveShadow={shadow} castShadow={shadow}>
        <boxGeometry args={[1.7, 0.12, 1.7]} />
      </mesh>
      <mesh material={PLAT_MAT.stone} position-y={0.2} receiveShadow={shadow} castShadow={shadow}>
        <boxGeometry args={[1.54, 0.2, 1.54]} />
      </mesh>
      <mesh material={PLAT_MAT.wood} position-y={PLAT_H - 0.03} receiveShadow={shadow} castShadow={shadow}>
        <boxGeometry args={[1.46, 0.06, 1.46]} />
      </mesh>
      <mesh material={PLAT_MAT.gold} position-y={PLAT_H - 0.035}>
        <boxGeometry args={[1.5, 0.03, 1.5]} />
      </mesh>
      <mesh material={carpet(TEAM_COLOR[player])} position-y={PLAT_H + 0.004} receiveShadow={shadow}>
        <boxGeometry args={[1.12, 0.008, 1.12]} />
      </mesh>
      {/* front step, toward the board */}
      <mesh material={PLAT_MAT.stone} position={[0, 0.09, 0.96]} receiveShadow={shadow} castShadow={shadow}>
        <boxGeometry args={[0.7, 0.18, 0.3]} />
      </mesh>
      {posts.map(([px, pz]) => (
        <group key={`${px},${pz}`} position={[px, PLAT_H, pz]}>
          <mesh material={PLAT_MAT.wood} position-y={0.16} castShadow={shadow}>
            <boxGeometry args={[0.09, 0.32, 0.09]} />
          </mesh>
          <mesh material={PLAT_MAT.gold} position-y={0.35}>
            <sphereGeometry args={[0.06, 10, 8]} />
          </mesh>
        </group>
      ))}
    </group>
  );
}

export function Commanders() {
  const seats = useGame((s) => s.view?.seats);
  const viewer = useGame((s) => s.view?.you ?? 0);
  const phase = useGame((s) => s.view?.phase);
  const mine = useGame((s) => s.avatar);
  if (!seats) return <LobbyCommander key={mine} avatar={mine} />;
  if (!phase || phase === 'waiting') return null;
  return (
    <>
      {([0, 1] as Player[]).map((p) =>
        seats[p] ? (
          <Commander
            key={`${p}:${cleanAvatar(seats[p]!.avatar)}`}
            player={p}
            viewer={viewer}
            avatar={cleanAvatar(seats[p]!.avatar)}
          />
        ) : null,
      )}
    </>
  );
}

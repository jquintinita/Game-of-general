import { useEffect, useMemo, useRef, useState } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone as cloneSkinned } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { cleanAvatar, type AvatarId, type Player } from '@gog/shared';
import { useGame } from '../store.ts';
import { LOW_QUALITY } from './quality.ts';
import { T_DEATH } from './anim.ts';

/**
 * Each player's commander in chief (the avatar they picked) on a pedestal at a far corner of
 * the board, overseeing the battle. Salutes when its side wins a challenge,
 * cheers or slumps at the end.
 */
const loader = new GLTFLoader();
const cache = new Map<AvatarId, Promise<GLTF>>();
function load(a: AvatarId): Promise<GLTF> {
  let p = cache.get(a);
  if (!p) {
    p = loader.loadAsync(`${import.meta.env.BASE_URL}avatars/${a}.glb`);
    cache.set(a, p);
  }
  return p;
}

/** Model units (about 2.1 tall with the pedestal) to board units. */
const SCALE = 0.72;
/**
 * Both commanders stand at the far corners of the board as the viewer sees it, facing the
 * battle: yours on the left, the opponent's on the right. Spots are in the viewer's frame
 * (player 0's world); player 1's camera looks from the other side, so theirs are mirrored.
 */
const OWN_SPOT: [number, number] = [-5.75, -4.35];
const spotFor = (player: Player, viewer: Player): [number, number] => {
  const [x, z] = OWN_SPOT;
  const mine = player === viewer;
  const vx = mine ? x : -x;
  return viewer === 0 ? [vx, z] : [-vx, -z];
};

type Clip = 'Idle' | 'Salute' | 'Victory' | 'Defeat';

function Commander({ player, avatar, viewer }: { player: Player; avatar: AvatarId; viewer: Player }) {
  const [gltf, setGltf] = useState<GLTF | null>(null);
  useEffect(() => {
    let alive = true;
    load(avatar)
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
    return { model, mixer, actions, current: null as Clip | null };
  }, [gltf]);
  useEffect(
    () => () => {
      inst?.mixer.stopAllAction();
    },
    [inst],
  );

  const play = (name: Clip) => {
    if (!inst || inst.current === name) return;
    const next = inst.actions.get(name);
    if (!next) return;
    const prev = inst.current ? inst.actions.get(inst.current) : undefined;
    const once = name === 'Salute' || name === 'Defeat';
    next.reset();
    next.setLoop(once ? THREE.LoopOnce : THREE.LoopRepeat, Infinity);
    next.clampWhenFinished = once;
    next.play();
    if (prev && prev !== next) prev.crossFadeTo(next, 0.25, false);
    inst.current = name;
  };

  // Salute when this side wins a challenge (after the fight plays out), back to idle after.
  const view = useGame((s) => s.view);
  const salute = useRef({ seq: -1, until: 0 });
  const lm = view?.lastMove;
  if (lm && lm.seq !== salute.current.seq) {
    salute.current.seq = lm.seq;
    const o = lm.challenge?.outcome;
    const winner = o === 'attacker' ? lm.player : o === 'defender' ? ((1 - lm.player) as Player) : null;
    if (winner === player) salute.current.until = performance.now() / 1000 + T_DEATH + 1.9;
  }

  useFrame((_, dt) => {
    if (!inst) return;
    const v = useGame.getState().view;
    let clip: Clip = 'Idle';
    if (v?.phase === 'finished' && v.winner !== null) clip = v.winner === player ? 'Victory' : 'Defeat';
    else if (performance.now() / 1000 < salute.current.until && performance.now() / 1000 > salute.current.until - 1.9)
      clip = 'Salute';
    play(clip);
    inst.mixer.update(Math.min(dt, 0.05));
  });

  if (!inst) return null;
  const [x, z] = spotFor(player, viewer);
  const yaw = Math.atan2(-x, -z); // face the board centre
  return <primitive object={inst.model} position={[x, 0, z]} rotation-y={yaw} scale={SCALE} />;
}

export function Commanders() {
  const seats = useGame((s) => s.view?.seats);
  const viewer = useGame((s) => s.view?.you ?? 0);
  const phase = useGame((s) => s.view?.phase);
  if (!seats || !phase || phase === 'waiting') return null;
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

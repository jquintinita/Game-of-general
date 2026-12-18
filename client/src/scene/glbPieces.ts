import { useEffect, useMemo, useState } from 'react';
import * as THREE from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone as cloneSkinned } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { Rank } from '@gog/shared';
import { LOW_QUALITY } from './quality.ts';

/**
 * Blocky low-poly soldier models made in Blender (one rigged, animated GLB per rank).
 * Each file has the clips Idle, Move, Attack, Salute and Death.
 */
const FILE: Record<Rank, string> = {
  [Rank.Flag]: 'flag',
  [Rank.Private]: 'private',
  [Rank.Sergeant]: 'sergeant',
  [Rank.SecondLieutenant]: 'lt2',
  [Rank.FirstLieutenant]: 'lt1',
  [Rank.Captain]: 'captain',
  [Rank.Major]: 'major',
  [Rank.LieutenantColonel]: 'ltcolonel',
  [Rank.Colonel]: 'colonel',
  [Rank.OneStarGeneral]: 'general1',
  [Rank.TwoStarGeneral]: 'general2',
  [Rank.ThreeStarGeneral]: 'general3',
  [Rank.FourStarGeneral]: 'general4',
  [Rank.FiveStarGeneral]: 'general5',
  [Rank.Spy]: 'spy',
};

/** Model units (about 1.95 tall, cap included) to board units (a square is 1). */
export const GLB_SCALE = 0.56;

export type ClipName = 'Idle' | 'Move' | 'Attack' | 'Salute' | 'Death';

const loader = new GLTFLoader();
const cache = new Map<Rank, Promise<GLTF>>();

function load(rank: Rank): Promise<GLTF> {
  let p = cache.get(rank);
  if (!p) {
    p = loader.loadAsync(`${import.meta.env.BASE_URL}models/${FILE[rank]}.glb`);
    cache.set(rank, p);
  }
  return p;
}

/** Start downloading every model (about 2.6 MB total) so pieces appear without pop-in. */
export function preloadGlbPieces(): void {
  for (const r of Object.values(Rank)) if (typeof r === 'number') load(r).catch(() => {});
}

export interface GlbInstance {
  root: THREE.Group;
  mixer: THREE.AnimationMixer;
  materials: THREE.MeshStandardMaterial[];
  play(name: ClipName, opts?: { once?: boolean; fade?: number }): void;
  current: ClipName | null;
  dispose(): void;
}

function instantiate(gltf: GLTF): GlbInstance {
  const model = cloneSkinned(gltf.scene) as THREE.Group;
  const materials: THREE.MeshStandardMaterial[] = [];
  const matCopies = new Map<THREE.Material, THREE.MeshStandardMaterial>();
  model.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    mesh.castShadow = !LOW_QUALITY;
    mesh.receiveShadow = !LOW_QUALITY;
    // Skinned meshes animate outside their bind-pose bounds; skip culling (pieces are always on screen).
    mesh.frustumCulled = false;
    mesh.raycast = () => {};
    const swap = (m: THREE.Material) => {
      let c = matCopies.get(m);
      if (!c) {
        c = (m as THREE.MeshStandardMaterial).clone();
        // Without the environment map (low quality) full metals read as black: tone them down.
        if (LOW_QUALITY && c.metalness > 0.5) c.metalness = 0.45;
        matCopies.set(m, c);
        materials.push(c);
      }
      return c;
    };
    mesh.material = Array.isArray(mesh.material) ? mesh.material.map(swap) : swap(mesh.material);
  });
  const root = new THREE.Group();
  root.scale.setScalar(GLB_SCALE);
  root.add(model);

  const mixer = new THREE.AnimationMixer(model);
  const actions = new Map<string, THREE.AnimationAction>();
  for (const clip of gltf.animations) actions.set(clip.name, mixer.clipAction(clip));

  const inst: GlbInstance = {
    root,
    mixer,
    materials,
    current: null,
    play(name, opts = {}) {
      if (inst.current === name) return;
      const next = actions.get(name);
      if (!next) return;
      const prev = inst.current ? actions.get(inst.current) : undefined;
      next.reset();
      next.setLoop(opts.once ? THREE.LoopOnce : THREE.LoopRepeat, Infinity);
      next.clampWhenFinished = !!opts.once;
      next.play();
      const fade = opts.fade ?? 0.18;
      if (prev && prev !== next) prev.crossFadeTo(next, fade, false);
      inst.current = name;
    },
    dispose() {
      mixer.stopAllAction();
      materials.forEach((m) => m.dispose());
    },
  };
  inst.play('Idle', { fade: 0 });
  return inst;
}

/** A per-piece animated model for a known rank, or null while loading / for hidden pieces. */
export function useGlbPiece(rank: Rank | null): GlbInstance | null {
  const [gltf, setGltf] = useState<GLTF | null>(null);
  useEffect(() => {
    if (rank === null) {
      setGltf(null);
      return;
    }
    let alive = true;
    load(rank)
      .then((g) => alive && setGltf(g))
      .catch((err) => console.warn('piece model failed to load', err));
    return () => {
      alive = false;
    };
  }, [rank]);
  const inst = useMemo(() => (gltf ? instantiate(gltf) : null), [gltf]);
  useEffect(() => () => inst?.dispose(), [inst]);
  return inst;
}

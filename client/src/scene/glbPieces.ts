import { useEffect, useMemo, useState } from 'react';
import * as THREE from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone as cloneSkinned } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { Rank, type AvatarId } from '@gog/shared';
import { LOW_QUALITY } from './quality.ts';

/**
 * Blocky low-poly soldier models made in Blender (one rigged, animated GLB per rank).
 * Each file has the clips Idle, Move, Attack, Salute and Death, plus the close-combat clips Punch,
 * Kick, Stab and Brawl. The Flag has a "FlagCloth" anchor where a waving cloth is added here, and
 * the Spy carries a "Knife" that is only shown while it stabs.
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

export type ClipName = 'Idle' | 'Move' | 'Attack' | 'Salute' | 'Death' | 'Punch' | 'Kick' | 'Stab' | 'Brawl';

/** Flag cloth in model units; its top-left corner sits at the FlagCloth anchor by the pole. */
const CLOTH = { w: 1.0, h: 0.62, segW: 18, segH: 9 };

/** White field, team-coloured bands, gold fly edge and a gold star, like the old modelled flag. */
function clothTexture(band: THREE.Color): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 160;
  const ctx = c.getContext('2d')!;
  ctx.fillStyle = '#f2f0ea';
  ctx.fillRect(0, 0, 256, 160);
  ctx.fillStyle = `#${band.getHexString(THREE.SRGBColorSpace)}`;
  ctx.fillRect(0, 0, 256, 18);
  ctx.fillRect(0, 142, 256, 18);
  ctx.fillStyle = '#e0a526';
  ctx.fillRect(244, 0, 12, 160);
  ctx.beginPath();
  for (let i = 0; i < 10; i++) {
    const r = i % 2 === 0 ? 34 : 14;
    const a = -Math.PI / 2 + (i * Math.PI) / 5;
    ctx.lineTo(122 + r * Math.cos(a), 80 + r * Math.sin(a));
  }
  ctx.fill();
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

/** Wave a cloth plane in the wind: still at the pole, rippling more toward the fly end. */
function waveFlag(g: THREE.BufferGeometry, rest: Float32Array, t: number, phase: number): void {
  const pos = g.attributes.position as THREE.BufferAttribute;
  const a = pos.array as Float32Array;
  const gust = 0.75 + 0.25 * Math.sin(t * 0.7 + phase) + 0.12 * Math.sin(t * 1.9 + phase * 2);
  for (let i = 0; i < pos.count; i++) {
    const x = rest[i * 3];
    const y = rest[i * 3 + 1];
    const u = x / CLOTH.w;
    const k = Math.min(1, u * 1.15) * gust;
    const wave = Math.sin(u * 7.5 - t * 6.2 + phase + y * 2.5);
    a[i * 3] = x - k * 0.05 * (1 + Math.sin(t * 2.3 + phase)) - Math.abs(wave) * 0.025 * k;
    a[i * 3 + 1] = y - u * u * 0.06 * (1.2 - gust) + Math.sin(t * 3.7 - u * 5 + phase) * 0.015 * k;
    a[i * 3 + 2] = wave * 0.09 * k + Math.sin(u * 3 - t * 2.4 + phase) * 0.04 * k;
  }
  pos.needsUpdate = true;
  g.computeVertexNormals();
}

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
  /** Per-frame extras: the flag cloth waving, the knife shown only while stabbing. */
  tick(t: number, phase: number): void;
  dispose(): void;
}

type Rgb = [number, number, number];
/**
 * Uniform colours (linear RGB, like the Blender materials) for a side's soldiers, following the
 * commander the player picked. Army is the models' own olive; the Spy keeps its civilian black.
 */
const UNIFORMS: Record<AvatarId, Partial<Record<string, Rgb>>> = {
  army: {},
  navy: {
    Coat: [0.9, 0.9, 0.88],
    'Coat Dark': [0.62, 0.64, 0.66],
    Trouser: [0.01, 0.015, 0.06],
    Shirt: [0.95, 0.95, 0.95],
    Tie: [0.01, 0.01, 0.015],
    Helmet: [0.03, 0.05, 0.12],
  },
  marines: {
    Coat: [0.02, 0.06, 0.03],
    'Coat Dark': [0.012, 0.035, 0.018],
    Trouser: [0.018, 0.05, 0.025],
    Shirt: [0.3, 0.26, 0.15],
    Tie: [0.01, 0.02, 0.01],
    Helmet: [0.035, 0.07, 0.03],
  },
  airforce: {
    Coat: [0.02, 0.06, 0.26],
    'Coat Dark': [0.012, 0.035, 0.15],
    Trouser: [0.018, 0.05, 0.22],
    Shirt: [0.6, 0.72, 0.92],
    Tie: [0.01, 0.02, 0.08],
    Helmet: [0.018, 0.05, 0.22],
  },
};

function instantiate(gltf: GLTF, uniform: AvatarId, rank: Rank): GlbInstance {
  const colours = rank === Rank.Spy ? {} : UNIFORMS[uniform];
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
        const rgb = colours[c.name];
        if (rgb) c.color.setRGB(rgb[0], rgb[1], rgb[2]);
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

  // Waving cloth on the Flag's pole.
  let cloth: { g: THREE.PlaneGeometry; rest: Float32Array; mat: THREE.MeshStandardMaterial } | null = null;
  const anchor = model.getObjectByName('FlagCloth');
  if (anchor) {
    const g = new THREE.PlaneGeometry(CLOTH.w, CLOTH.h, CLOTH.segW, CLOTH.segH);
    g.translate(CLOTH.w / 2, -CLOTH.h / 2, 0);
    const band = (materials.find((m) => m.name === 'Coat')?.color ?? new THREE.Color('#2a3a12')).clone();
    const mat = new THREE.MeshStandardMaterial({ map: clothTexture(band), side: THREE.DoubleSide, roughness: 0.85 });
    materials.push(mat);
    const mesh = new THREE.Mesh(g, mat);
    mesh.castShadow = !LOW_QUALITY;
    mesh.frustumCulled = false;
    mesh.raycast = () => {};
    anchor.add(mesh);
    cloth = { g, rest: (g.attributes.position.array as Float32Array).slice(), mat };
  }
  const knife = model.getObjectByName('Knife') ?? null;
  if (knife) knife.visible = false;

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
    tick(t, phase) {
      if (cloth) waveFlag(cloth.g, cloth.rest, t, phase);
      if (knife) knife.visible = inst.current === 'Stab';
    },
    dispose() {
      mixer.stopAllAction();
      materials.forEach((m) => m.dispose());
      cloth?.mat.map?.dispose();
      cloth?.g.dispose();
    },
  };
  inst.play('Idle', { fade: 0 });
  return inst;
}

/** A per-piece animated model for a known rank, or null while loading / for hidden pieces. */
export function useGlbPiece(rank: Rank | null, uniform: AvatarId = 'army'): GlbInstance | null {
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
  const inst = useMemo(() => (gltf && rank !== null ? instantiate(gltf, uniform, rank) : null), [gltf, uniform, rank]);
  useEffect(() => () => inst?.dispose(), [inst]);
  return inst;
}

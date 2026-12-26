import { useEffect, useMemo, useState } from 'react';
import * as THREE from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { MeshoptSimplifier } from 'three/examples/jsm/libs/meshopt_simplifier.module.js';
import { clone as cloneSkinned } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { Rank, type AvatarId } from '@gog/shared';
import { tracked } from '../loading.ts';
import { LOW_QUALITY } from './quality.ts';

/**
 * Chibi soldiers made in Blender (assets/blender/chibi): one rigged, animated GLB for each
 * rank in each branch, so a side's army wears the uniform of the commander its player picked.
 * Each file has the clips Idle, Move, Attack, Salute and Death, plus the close-combat clips Punch,
 * Kick, Stab and Brawl. The Flag has a "FlagCloth" anchor where a waving cloth is added here. The
 * "Pistol" (every rank without a rifle) and the Spy's "Knife" are only shown while they are used.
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

/** Flag cloth in model units; its top corner at the pole sits at the FlagCloth anchor. */
const CLOTH = { w: 0.87, h: 0.5, segW: 18, segH: 9 };

let flagCloth: THREE.CanvasTexture | null = null;

/** The Philippine flag: blue over red, a white triangle at the pole, a gold sun and three stars. */
function clothTexture(): THREE.CanvasTexture {
  if (flagCloth) return flagCloth;
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 296;
  const ctx = c.getContext('2d')!;
  const h = c.height;
  ctx.fillStyle = '#1443a6';
  ctx.fillRect(0, 0, c.width, h / 2);
  ctx.fillStyle = '#c4161c';
  ctx.fillRect(0, h / 2, c.width, h / 2);
  const tip = (h * Math.sqrt(3)) / 2;
  ctx.fillStyle = '#f7f4ea';
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.lineTo(tip, h / 2);
  ctx.lineTo(0, h);
  ctx.fill();
  ctx.fillStyle = '#f2b51d';
  const star = (x: number, y: number, points: number, outer: number, inner: number, turn: number) => {
    ctx.beginPath();
    for (let i = 0; i < points * 2; i++) {
      const r = i % 2 === 0 ? outer : inner;
      const a = turn + (i * Math.PI) / points;
      ctx.lineTo(x + r * Math.cos(a), y + r * Math.sin(a));
    }
    ctx.fill();
  };
  const sun = tip / 3 + 4;
  star(sun, h / 2, 8, 50, 25, 0);
  ctx.beginPath();
  ctx.arc(sun, h / 2, 29, 0, Math.PI * 2);
  ctx.fill();
  star(25, 42, 5, 16, 6.5, 0);
  star(25, h - 42, 5, 16, 6.5, 0);
  star(tip - 42, h / 2, 5, 16, 6.5, 0);
  flagCloth = new THREE.CanvasTexture(c);
  flagCloth.colorSpace = THREE.SRGBColorSpace;
  flagCloth.anisotropy = 4;
  return flagCloth;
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

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const cache = new Map<string, Promise<GLTF>>();

/** `quiet` downloads are not waited for by the loading screen. */
function load(rank: Rank, uniform: AvatarId, quiet = false): Promise<GLTF> {
  const path = `${uniform}/${FILE[rank]}`;
  let p = cache.get(path);
  if (!p) {
    const run = async (onProgress?: (e: ProgressEvent) => void) => {
      const gltf = await loader.loadAsync(`${import.meta.env.BASE_URL}models/${path}.glb`, onProgress);
      if (LOW_QUALITY) await lighten(gltf);
      return gltf;
    };
    p = quiet ? run() : tracked(441_000, run);
    // A failed download may be tried again the next time the piece is needed.
    p.catch(() => cache.delete(path));
    cache.set(path, p);
  }
  return p;
}

/** Triangles kept per piece on phones and other low-quality devices. */
const LOW_TRIANGLES = 4500;

/** Smaller texture for low quality; the full-size picture is released. */
function shrink(t: THREE.Texture, size: number): THREE.Texture {
  const img = t.image as ImageBitmap | HTMLImageElement;
  if (img.width <= size) return t;
  const c = document.createElement('canvas');
  c.width = c.height = size;
  c.getContext('2d')!.drawImage(img, 0, 0, size, size);
  const small = new THREE.CanvasTexture(c);
  small.colorSpace = t.colorSpace;
  small.flipY = t.flipY;
  small.wrapS = t.wrapS;
  small.wrapT = t.wrapT;
  t.dispose();
  if ('close' in img) img.close();
  return small;
}

/**
 * Cut a model down for phones: about half the triangles, small textures and no normal map. The two
 * commanders are seen up close, so they keep their shape and a sharper picture (`closeUp`).
 */
export async function lighten(gltf: GLTF, closeUp = false): Promise<void> {
  await MeshoptSimplifier.ready;
  const seen = new Set<THREE.Material>();
  gltf.scene.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    const { index, attributes } = mesh.geometry;
    if (!closeUp && index && index.count > LOW_TRIANGLES * 3) {
      const pos = attributes.position;
      const xyz = new Float32Array(pos.count * 3);
      for (let i = 0; i < pos.count; i++) {
        xyz[i * 3] = pos.getX(i);
        xyz[i * 3 + 1] = pos.getY(i);
        xyz[i * 3 + 2] = pos.getZ(i);
      }
      const [thin] = MeshoptSimplifier.simplify(new Uint32Array(index.array), xyz, 3, LOW_TRIANGLES * 3, 0.03);
      mesh.geometry.setIndex(new THREE.BufferAttribute(new Uint16Array(thin), 1));
    }
    const m = mesh.material as THREE.MeshStandardMaterial;
    if (seen.has(m)) return;
    seen.add(m);
    if (m.map) m.map = shrink(m.map, closeUp ? 1024 : 512);
    if (m.metalnessMap) m.metalnessMap = m.roughnessMap = shrink(m.metalnessMap, 256);
    m.normalMap?.dispose();
    m.normalMap = null;
  });
}

const RANKS = Object.values(Rank).filter((r): r is Rank => typeof r === 'number');

/**
 * Start downloading an army (about 6 MB) so its pieces appear without pop-in. The plain soldier
 * that stands in for hidden pieces comes first.
 */
export async function preloadArmy(uniform: AvatarId, quiet = false): Promise<void> {
  await loadStandIn(uniform).catch(() => {});
  await Promise.all(RANKS.map((r) => load(r, uniform, quiet).catch(() => {})));
}

/** The plain soldier that stands in for the opponent's hidden pieces. */
export const loadStandIn = (uniform: AvatarId): Promise<GLTF> => load(Rank.Private, uniform);

export interface GlbInstance {
  root: THREE.Group;
  mixer: THREE.AnimationMixer;
  materials: THREE.MeshStandardMaterial[];
  /** `speed` is the pace of the clip (1 = as made in Blender). */
  play(name: ClipName, opts?: { once?: boolean; fade?: number; speed?: number }): void;
  current: ClipName | null;
  /** Per-frame extras: the flag cloth waving, the pistol and knife shown only while used. */
  tick(t: number, phase: number): void;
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

  // Waving cloth on the Flag's pole.
  let cloth: { g: THREE.PlaneGeometry; rest: Float32Array } | null = null;
  const anchor = model.getObjectByName('FlagCloth');
  if (anchor) {
    const g = new THREE.PlaneGeometry(CLOTH.w, CLOTH.h, CLOTH.segW, CLOTH.segH);
    g.translate(CLOTH.w / 2, -CLOTH.h / 2, 0);
    const mat = new THREE.MeshStandardMaterial({ map: clothTexture(), side: THREE.DoubleSide, roughness: 0.85 });
    materials.push(mat);
    const mesh = new THREE.Mesh(g, mat);
    // Fly away from the head, or the cap hides the flag from the player behind it.
    mesh.rotation.y = Math.PI;
    mesh.castShadow = !LOW_QUALITY;
    mesh.frustumCulled = false;
    mesh.raycast = () => {};
    anchor.add(mesh);
    cloth = { g, rest: (g.attributes.position.array as Float32Array).slice() };
  }
  // Things in the hand that only show during their own move.
  const props: [THREE.Object3D, ClipName][] = [];
  for (const [name, clip] of [
    ['Knife', 'Stab'],
    ['Pistol', 'Attack'],
  ] as const) {
    const o = model.getObjectByName(name);
    if (!o) continue;
    o.visible = false;
    props.push([o, clip]);
  }

  const mixer = new THREE.AnimationMixer(model);
  const actions = new Map<string, THREE.AnimationAction>();
  for (const clip of gltf.animations) actions.set(clip.name, mixer.clipAction(clip));

  const inst: GlbInstance = {
    root,
    mixer,
    materials,
    current: null,
    play(name, opts = {}) {
      const next = actions.get(name);
      if (next) next.timeScale = opts.speed ?? 1;
      if (!next || inst.current === name) return;
      const prev = inst.current ? actions.get(inst.current) : undefined;
      next.reset(); // keeps the pace
      next.setLoop(opts.once ? THREE.LoopOnce : THREE.LoopRepeat, Infinity);
      next.clampWhenFinished = !!opts.once;
      next.play();
      const fade = opts.fade ?? 0.18;
      if (prev && prev !== next) prev.crossFadeTo(next, fade, false);
      inst.current = name;
    },
    tick(t, phase) {
      if (cloth) waveFlag(cloth.g, cloth.rest, t, phase);
      for (const [o, clip] of props) o.visible = inst.current === clip;
    },
    dispose() {
      mixer.stopAllAction();
      materials.forEach((m) => m.dispose());
      cloth?.g.dispose();
    },
  };
  inst.play('Idle', { fade: 0 });
  return inst;
}

/**
 * A per-piece animated model for a known rank. Undefined while it is still loading; null for no
 * rank, or when the download failed.
 */
export function useGlbPiece(rank: Rank | null, uniform: AvatarId = 'army'): GlbInstance | null | undefined {
  const [gltf, setGltf] = useState<GLTF | null | undefined>(undefined);
  useEffect(() => {
    if (rank === null) {
      setGltf(null);
      return;
    }
    let alive = true;
    setGltf(undefined);
    load(rank, uniform)
      .then((g) => alive && setGltf(g))
      .catch((err) => {
        console.warn('piece model failed to load', err);
        if (alive) setGltf(null);
      });
    return () => {
      alive = false;
    };
  }, [rank, uniform]);
  const inst = useMemo(() => gltf && instantiate(gltf), [gltf]);
  useEffect(() => () => inst?.dispose(), [inst]);
  return inst;
}

import { useEffect, useMemo, useState } from 'react';
import * as THREE from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import type { Player } from '@gog/shared';
import { LOW_QUALITY } from './quality.ts';
import { upgradeThemeMaterial } from './themeMaterials.ts';
import { setBattleAmbience } from '../ui/ambience.ts';
import type { ThemeId } from './themes.ts';

/**
 * An army camp around the board on the landmark maps: barracks, tents, sandbags, a watchtower,
 * a campfire, supplies, a field gun. Props come from client/public/themes/camp.glb (built by
 * assets/blender/gog_camp.py); spots are in the viewer's frame like the commanders (x to the
 * right, +z toward the camera, board squares 1 unit), so the camp turns with the scenery.
 */
type Prop =
  | 'barracks'
  | 'tent'
  | 'command_tent'
  | 'sandbags'
  | 'sandbags_line'
  | 'crates'
  | 'drums'
  | 'watchtower'
  | 'campfire'
  | 'ammo'
  | 'field_gun'
  | 'hedgehogs'
  | 'camp_flag';

/** [prop, x, z, facing (radians, 0 = toward the camera), scale, footprint radius cleared of scenery] */
type Spot = [Prop, number, number, number, number?, number?];

const LEFT = Math.PI / 2; // facing +x (toward the board from the left)
const RIGHT = -Math.PI / 2;
const AWAY = Math.PI;

/**
 * The common layout: barracks and a campfire on the left, the command tent and a pup tent on
 * the right, watchtowers at the far corners, sandbag lines and tank traps behind the enemy's
 * back row, supplies here and there. Clear of the commanders (near-left, far-right), the
 * captured-pieces grid (near-right) and the strip between the camera and the board.
 */
const BASE: Spot[] = [
  ['barracks', -8.4, -2.0, LEFT, 1, 2.0],
  ['campfire', -6.1, -1.3, 0, 0.9, 1.0],
  ['tent', -7.4, 0.6, LEFT, 0.9, 1.0],
  ['crates', -7.4, -4.4, 0.4, 1, 0.7],
  ['drums', -7.6, -5.6, 0, 1, 0.6],
  ['watchtower', -7.9, -7.0, 0.5, 1, 1.3],
  ['camp_flag', -3.7, -7.0, 0, 1, 0.6],
  ['sandbags_line', -2.3, -5.6, 0, 1, 1.1],
  ['hedgehogs', 0.2, -6.4, 0, 1, 0.9],
  ['sandbags_line', 2.6, -5.6, 0, 1, 1.1],
  ['command_tent', 8.0, 0.2, RIGHT, 0.8, 1.4],
  ['tent', 7.6, -2.5, RIGHT, 0.85, 1.0],
  ['ammo', 6.6, -5.6, RIGHT, 1, 0.9],
  ['watchtower', 8.4, -6.8, -0.5, 1, 1.3],
  ['field_gun', 7.9, 3.2, AWAY + 0.35, 0.75, 1.1],
  ['sandbags', 7.4, 2.7, AWAY + 0.35, 0.8, 0.8],
  ['drums', 5.4, -6.4, 0.3, 1, 0.6],
];

/** Per-map tweaks: spots dropped (by index into BASE) or moved where the scenery needs it. */
const LAYOUTS: Partial<Record<ThemeId, { drop?: number[]; move?: Record<number, Partial<Spot>> }>> = {};

/**
 * The War Room table: the camera sits closer and higher, so the camp is pulled in around the
 * table and scaled down a little to stay in view.
 */
const CLASSIC: Spot[] = [
  ['barracks', -7.3, -1.6, LEFT, 0.8, 2.0],
  ['tent', -6.6, 1.2, LEFT, 0.75, 1.0],
  ['campfire', -5.6, -0.2, 0, 0.75, 1.0],
  ['crates', -6.0, -3.9, 0.4, 0.85, 0.7],
  ['drums', -6.9, -4.6, 0, 0.85, 0.6],
  ['watchtower', -7.2, -6.2, 0.5, 0.85, 1.3],
  ['sandbags_line', -2.4, -5.3, 0, 0.85, 1.1],
  ['hedgehogs', 0.2, -5.9, 0, 0.85, 0.9],
  ['sandbags_line', 2.6, -5.3, 0, 0.85, 1.1],
  ['camp_flag', -3.6, -6.4, 0, 0.9, 0.6],
  ['command_tent', 7.1, 0.3, RIGHT, 0.7, 1.4],
  ['tent', 6.9, -2.3, RIGHT, 0.75, 1.0],
  ['ammo', 6.4, -5.6, RIGHT, 0.85, 0.9],
  ['watchtower', 7.4, -6.3, -0.5, 0.85, 1.3],
  ['field_gun', 7.0, 3.0, AWAY + 0.35, 0.65, 1.1],
  ['sandbags', 6.6, 2.6, AWAY + 0.35, 0.7, 0.8],
];

function layoutFor(theme: ThemeId): Spot[] {
  if (theme === 'classic') return CLASSIC;
  const t = LAYOUTS[theme];
  return BASE.flatMap((s, i) => {
    if (t?.drop?.includes(i)) return [];
    const m = t?.move?.[i];
    if (!m) return [s];
    const out = [...s] as Spot;
    m.forEach((v, k) => {
      if (v !== undefined) (out as unknown[])[k] = v;
    });
    return [out];
  });
}

const loader = new GLTFLoader();
let campPromise: Promise<GLTF> | null = null;
function loadCamp(): Promise<GLTF> {
  if (!campPromise) {
    campPromise = loader.loadAsync(`${import.meta.env.BASE_URL}themes/camp.glb`).then((g) => {
      g.scene.traverse((o) => {
        const m = o as THREE.Mesh;
        if (!m.isMesh) return;
        for (const mat of Array.isArray(m.material) ? m.material : [m.material]) upgradeThemeMaterial(mat);
      });
      return g;
    });
    campPromise.catch(() => (campPromise = null));
  }
  return campPromise;
}

/**
 * Removes scenery that stands where a camp prop goes (benches, planters, chairs), keeping the
 * ground. Scenery model space is the viewer's frame turned half a circle: (x, z) -> (-x, -z).
 */
const cleared = new WeakSet<THREE.BufferGeometry>();
function clearFootprints(scene: THREE.Object3D, spots: Spot[], groundY: number): void {
  const circles = spots.map(([, x, z, , , r]) => [-x, -z, (r ?? 1) ** 2] as const);
  scene.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh || cleared.has(mesh.geometry)) return;
    cleared.add(mesh.geometry);
    const g = mesh.geometry;
    const pos = g.getAttribute('position');
    const index = g.getIndex();
    const count = index ? index.count : pos.count;
    const at = (i: number) => (index ? index.getX(i) : i);
    const keep: number[] = [];
    for (let i = 0; i < count; i += 3) {
      const a = at(i);
      const b = at(i + 1);
      const c = at(i + 2);
      const x = (pos.getX(a) + pos.getX(b) + pos.getX(c)) / 3;
      const z = (pos.getZ(a) + pos.getZ(b) + pos.getZ(c)) / 3;
      const y = Math.max(pos.getY(a), pos.getY(b), pos.getY(c));
      const inside = y > groundY + 0.12 && circles.some(([cx, cz, r2]) => (x - cx) ** 2 + (z - cz) ** 2 < r2);
      if (!inside) keep.push(a, b, c);
    }
    if (keep.length < count) g.setIndex(keep);
  });
}

/** Loudness of the battle layer, on top of the map's own background audio. */
const BATTLE_LEVEL = 0.4;

export function Camp({
  theme,
  side,
  scenery,
  ground = 0,
  y = 0,
}: {
  theme: ThemeId;
  side: Player | null;
  /** Landmark scenery to clear under the props; none on the War Room table. */
  scenery?: THREE.Object3D;
  ground?: number;
  /** Height of the floor the props stand on. */
  y?: number;
}) {
  const [gltf, setGltf] = useState<GLTF | null>(null);
  useEffect(() => {
    let alive = true;
    loadCamp()
      .then((g) => alive && setGltf(g))
      .catch((err) => console.warn('camp failed to load', err));
    return () => {
      alive = false;
    };
  }, []);

  const spots = useMemo(() => layoutFor(theme), [theme]);
  useEffect(() => {
    if (scenery) clearFootprints(scenery, spots, ground);
  }, [scenery, spots, ground]);
  // The camp brings its own sound: distant artillery, gunfire, wind and flapping canvas.
  useEffect(() => {
    setBattleAmbience(BATTLE_LEVEL);
    return () => setBattleAmbience(0);
  }, []);

  const group = useMemo(() => {
    if (!gltf) return null;
    const g = new THREE.Group();
    for (const [prop, x, z, yaw, s = 1] of spots) {
      const src = gltf.scene.getObjectByName(prop);
      if (!src) continue;
      const o = src.clone();
      o.position.set(x, 0, z);
      o.rotation.set(0, yaw, 0);
      o.scale.setScalar(s);
      o.traverse((c) => {
        const m = c as THREE.Mesh;
        if (!m.isMesh) return;
        m.castShadow = !LOW_QUALITY;
        m.receiveShadow = !LOW_QUALITY;
        m.raycast = () => {};
      });
      g.add(o);
    }
    return g;
  }, [gltf, spots]);

  if (!group) return null;
  return <primitive object={group} position-y={y} rotation-y={side === 1 ? Math.PI : 0} />;
}

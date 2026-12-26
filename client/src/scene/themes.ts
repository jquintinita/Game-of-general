import { tracked } from '../loading.ts';
import * as THREE from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import type { MapId } from '@gog/shared';
import { LOW_QUALITY } from './quality.ts';
import { upgradeThemeMaterial, type FloorStyle, type OpenGround, type PavedArea } from './themeMaterials.ts';

/** Each map's main floor, drawn in detail by the scenery shader. */
const FLOORS: Partial<Record<string, FloorStyle>> = {
  mayon: 'pavers',
  intramuros: 'pavers',
  rizal_park: 'pavers',
  banaue: 'pavers',
  chocolate_hills: 'planks',
  boracay: 'sand',
  el_nido: 'pavers',
};

/** Maps whose pavers stop at the edge of the built part, with open ground beyond (see BEYOND). */
const PAVED: Partial<Record<string, PavedArea[]>> = {
  // The walled terrace, and the park with the Cagsawa ruins behind it (Joseph's outline, 2026-12-24).
  mayon: [
    [-10.1, -10.2, 10.1, 9.4],
    [-16, -34, 16, -9.6],
  ],
  // The stone landing on the beach, wider on the truck's side.
  el_nido: [
    [-7.6, -8.7, 7.0, 5.6],
    [-10.4, -5.4, -7.6, 1.8],
    [-5.0, 5.6, 5.4, 7.0],
  ],
};

/** What lies past the pavers on those maps; soil and grass unless listed. */
const BEYOND: Partial<Record<string, OpenGround>> = { el_nido: 'sand' };

/** How strongly the sun glares off the water (1 = as built). A cove facing the sun needs less. */
const GLINT: Partial<Record<string, number>> = { el_nido: 0.2 };

/** Board themes: the classic war-room table, or a blocky Philippine landmark around the board. */
export type ThemeId = MapId;

export interface ThemeInfo {
  id: ThemeId;
  name: string;
  place: string;
}

export const THEMES: ThemeInfo[] = [
  { id: 'classic', name: 'War Room', place: 'The original wooden table' },
  { id: 'mayon', name: 'Mayon Volcano', place: 'Albay' },
  { id: 'chocolate_hills', name: 'Chocolate Hills', place: 'Bohol' },
  { id: 'banaue', name: 'Banaue Rice Terraces', place: 'Ifugao' },
  { id: 'intramuros', name: 'Intramuros', place: 'Manila' },
  { id: 'rizal_park', name: 'Rizal Park', place: 'Manila' },
  { id: 'boracay', name: 'Boracay', place: 'Aklan' },
  { id: 'el_nido', name: 'El Nido', place: 'Palawan' },
];

/** Name and place of a map, for labels. */
export const themeInfo = (id: ThemeId): ThemeInfo => THEMES.find((t) => t.id === id) ?? THEMES[0];

export const isThemeId = (v: unknown): v is ThemeId => THEMES.some((t) => t.id === v);

/** Look of a landmark theme, from the .json written next to each scenery .glb. */
export interface ThemeLook {
  sky: string;
  fog: string;
  sun: string;
  hideTable: boolean;
  /** Optional: scales the sky fill light (1 = default); lower gives more contrast from the sun. */
  fill?: number;
  /** Optional: colour of the sky fill light. */
  skyLight?: string;
  /** Height of the scenery's ground (model units); the scenery is lifted so it sits at y = 0. */
  ground?: number;
  /**
   * Optional: set the board into the floor instead of the wooden table. The squares become flush
   * stone tiles with painted lines, and the scenery is lifted so its ground is level with them.
   */
  board?: { light: string; dark: string; line: string; corner?: string };
  /**
   * Optional: where the map paints its sun, as Blender ground coordinates [x, y] (the same numbers
   * the builder uses). The key light then shines from that side, so highlights and shadows match.
   */
  sunAt?: [number, number];
  /** Optional: loudness of the map's background audio (client/public/audio/<id>.mp3), 0 to 1. */
  audioVolume?: number;
}

export interface LoadedTheme {
  look: ThemeLook;
  scene: THREE.Group;
}

const loader = new GLTFLoader();

/**
 * The scenery is turned so its landmark (modelled at +Z) is on the far side; the near side (-Z
 * in model space) is between the fixed camera and the board. Drop anything standing there
 * (trees, huts, umbrellas) so it never blocks the board; flat ground stays.
 */
const NEAR = { xHalf: 13, zFrom: -36, zTo: -6.2, yAbove: 0.35 };

function clearCameraCorridor(geometry: THREE.BufferGeometry): void {
  const pos = geometry.getAttribute('position');
  const index = geometry.getIndex();
  const count = index ? index.count : pos.count;
  const keep: number[] = [];
  const at = (i: number) => (index ? index.getX(i) : i);
  for (let i = 0; i < count; i += 3) {
    const a = at(i);
    const b = at(i + 1);
    const c = at(i + 2);
    const x = (pos.getX(a) + pos.getX(b) + pos.getX(c)) / 3;
    const y = Math.max(pos.getY(a), pos.getY(b), pos.getY(c));
    const z = (pos.getZ(a) + pos.getZ(b) + pos.getZ(c)) / 3;
    const blocks = y > NEAR.yAbove && Math.abs(x) < NEAR.xHalf && z > NEAR.zFrom && z < NEAR.zTo;
    if (!blocks) keep.push(a, b, c);
  }
  if (keep.length !== count) geometry.setIndex(keep);
}
const cache = new Map<ThemeId, Promise<LoadedTheme>>();

/** Loads (once) the scenery and look for a landmark theme. */
export function loadTheme(id: Exclude<ThemeId, 'classic'>): Promise<LoadedTheme> {
  let p = cache.get(id);
  if (!p) {
    const base = `${import.meta.env.BASE_URL}themes/${id}`;
    p = Promise.all([
      fetch(`${base}.json`).then((r) => {
        if (!r.ok) throw new Error(`theme ${id}: ${r.status}`);
        return r.json() as Promise<ThemeLook>;
      }),
      tracked(7_000_000, (onProgress) => loader.loadAsync(`${base}.glb`, onProgress)),
    ]).then(([look, gltf]: [ThemeLook, GLTF]) => {
      gltf.scene.traverse((o) => {
        const m = o as THREE.Mesh;
        if (!m.isMesh) return;
        m.castShadow = !LOW_QUALITY;
        m.receiveShadow = !LOW_QUALITY;
        m.raycast = () => {};
        clearCameraCorridor(m.geometry);
        for (const mat of Array.isArray(m.material) ? m.material : [m.material])
          upgradeThemeMaterial(mat, FLOORS[id], PAVED[id], BEYOND[id], GLINT[id]);
      });
      return { look, scene: gltf.scene };
    });
    p.catch(() => cache.delete(id));
    cache.set(id, p);
  }
  return p;
}

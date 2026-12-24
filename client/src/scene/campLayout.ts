import type { ThemeId } from './themes.ts';

/**
 * An army camp around the board on the landmark maps: barracks, tents, sandbags, a watchtower,
 * a campfire, supplies, a field gun. Props come from client/public/themes/camp.glb (built by
 * assets/blender/gog_camp.py); spots are in the viewer's frame like the commanders (x to the
 * right, +z toward the camera, board squares 1 unit), so the camp turns with the scenery.
 */
type Prop =
  | 'barracks'
  | 'truck'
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
export type Spot = [Prop, number, number, number, number?, number?];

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

/** Changed spots, by index into BASE. */
type Moves = Record<number, Spot>;
/** Scenery below head height removed whole to make room, in the viewer's frame: [x0, z0, x1, z1]. */
export type ClearArea = [number, number, number, number];

/** Rizal Park and Intramuros: walls stand 8 units out on both sides, so the camp sits closer in. */
const NARROW: Moves = {
  0: ['barracks', -7.15, -2.6, LEFT, 0.76, 0],
  1: ['campfire', -5.95, 0.05, 0, 0.8, 0],
  2: ['tent', -7.25, 1.0, LEFT, 0.85, 0],
  3: ['crates', -7.1, -5.0, 0.4, 0.9, 0],
  4: ['drums', -5.5, -5.4, 0, 0.95, 0],
  5: ['watchtower', -6.6, -7.2, 0.5, 0.95, 0],
  10: ['command_tent', 6.9, -0.3, RIGHT, 0.72, 0],
  11: ['tent', 7.2, -2.6, RIGHT, 0.8, 0],
  12: ['ammo', 7.4, -5.3, RIGHT, 0.9, 0],
  13: ['watchtower', 6.7, -7.3, -0.5, 0.95, 0],
  14: ['field_gun', 7.45, 3.15, AWAY + 0.35, 0.6, 0],
  15: ['sandbags', 7.15, 2.75, AWAY + 0.35, 0.65, 0],
  16: ['drums', 4.7, -6.9, 0.3, 1, 0],
};

/**
 * Per-map tweaks. A spot's footprint cuts the scenery at its edge, so near walls, huts and
 * lamps the props move clear of them (footprint 0) and small things in the way go whole (`clear`).
 */
const LAYOUTS: Partial<Record<ThemeId, { move?: Moves; clear?: ClearArea[] }>> = {
  // The nipa pavilion fills the far-right corner: the watchtower stands behind the enemy line,
  // clear of the bunting, and the supplies in front of the pavilion leave its roof uncut.
  chocolate_hills: {
    move: {
      12: ['ammo', 6.6, -5.6, RIGHT, 1, 0],
      13: ['watchtower', 3.2, -8.7, -0.3, 1, 0],
      16: ['drums', 4.8, -6.3, 0.3, 1, 0],
    },
  },
  // The bale on stilts stands in the far-right corner; jars and ferns line the left wall.
  banaue: {
    move: {
      0: ['barracks', -7.8, -1.6, LEFT, 0.95, 0],
      1: ['campfire', -5.9, -1.1, 0, 0.85, 0],
      2: ['tent', -7.4, 1.1, LEFT, 0.9, 0],
      5: ['watchtower', -7.4, -7.1, 0.5, 1, 0],
      13: ['watchtower', 3.4, -7.8, -0.3, 1, 0],
    },
  },
  intramuros: { move: NARROW },
  // Three of the four park benches make room for the barracks, the tents and the field gun.
  rizal_park: {
    move: NARROW,
    clear: [
      [-7.9, -3.1, -6.9, -0.6],
      [6.9, -3.1, 7.9, -0.6],
      [6.9, 1.9, 7.9, 4.4],
    ],
  },
  // The benches and the potted plants in the far corners make room.
  mayon: {
    move: {
      0: ['barracks', -8.0, -2.0, LEFT, 0.95, 0],
      1: ['campfire', -5.9, -1.3, 0, 0.85, 1.0],
      13: ['watchtower', 8.0, -6.8, -0.5, 1, 0],
      5: ['watchtower', -7.9, -7.0, 0.5, 1, 0],
      10: ['command_tent', 8.0, 0.2, RIGHT, 0.8, 0],
    },
    clear: [
      [-9.2, -9.3, -7.0, -7.5],
      [7.0, -9.3, 9.2, -7.5],
      [-7.9, -0.3, -6.8, 2.9],
      [6.7, -0.3, 7.8, 2.9],
      // Leftovers of two potted plants by the near corners.
      [-9.2, 5.6, -7.1, 7.6],
      [7.1, 5.6, 9.2, 7.6],
    ],
  },
  // Between the beach umbrellas, torches and sandcastles.
  boracay: {
    move: {
      0: ['barracks', -7.5, -1.6, LEFT, 0.88, 0],
      1: ['campfire', -5.85, -1.0, 0, 0.8, 0],
      2: ['tent', -7.4, 1.0, LEFT, 0.9, 0],
      3: ['crates', -6.7, -5.0, 0.4, 0.85, 0],
      4: ['drums', -5.3, -6.0, 0, 1, 0],
      5: ['watchtower', -6.6, -7.8, 0.5, 1, 0],
      10: ['command_tent', 8.0, 0.6, RIGHT, 0.8, 0],
      12: ['ammo', 6.6, -5.6, RIGHT, 1, 0],
      13: ['watchtower', 7.3, -8.1, -0.5, 1, 0],
    },
    clear: [[-8.5, -3.0, -7.6, -0.6]],
  },
  // An army truck instead of the barracks, and a second pup tent instead of the camp flag: the
  // Philippine flag flies by the sea wall. The nipa hut stands beyond the tents on the right.
  // Truck and fire stand clear of the captured pieces at the board's far-left corner.
  el_nido: {
    move: {
      0: ['truck', -8.65, -2.75, 2.25, 1, 0],
      1: ['campfire', -7.4, -0.75, 0, 0.85, 0],
      2: ['tent', -7.1, 1.4, LEFT + 0.3, 0.85, 0],
      3: ['crates', -9.3, 0.2, 0.4, 0.95, 0],
      4: ['drums', -7.0, -5.3, 0, 1, 0],
      5: ['watchtower', -7.5, -7.3, 0.5, 1, 0],
      6: ['tent', 8.45, -3.85, RIGHT - 0.2, 0.85, 0],
      7: ['sandbags_line', -2.8, -6.1, 0, 1, 0],
      8: ['hedgehogs', -0.3, -7.2, 0, 1, 0],
      9: ['sandbags_line', 2.8, -6.1, 0, 1, 0],
      10: ['command_tent', 8.2, 0.4, RIGHT, 0.8, 0],
      11: ['tent', 7.7, -1.9, RIGHT, 0.85, 0],
      12: ['ammo', 6.9, -6.3, RIGHT, 1, 0],
      13: ['watchtower', 7.9, -7.6, -0.5, 1, 0],
      14: ['field_gun', 7.9, 3.2, AWAY + 0.35, 0.75, 0],
      15: ['sandbags', 7.4, 2.7, AWAY + 0.35, 0.8, 0],
      16: ['drums', 4.6, -7.4, 0.3, 1, 0],
    },
  },
};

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

export function layoutFor(theme: ThemeId): Spot[] {
  if (theme === 'classic') return CLASSIC;
  return BASE.map((s, i) => LAYOUTS[theme]?.move?.[i] ?? s);
}

export const clearAreasFor = (theme: ThemeId): ClearArea[] => LAYOUTS[theme]?.clear ?? [];

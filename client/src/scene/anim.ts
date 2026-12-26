/**
 * Shared, mutable animation state. Lives outside React so useFrame hot paths can read it
 * without re-renders or allocations. Pieces.tsx writes events; Piece.tsx and effects read them.
 */

export type PieceEventKind = 'move' | 'attack' | 'defend';

/** How a piece gets to its new square. Picked at random for each move. */
export type Gait = 'walk' | 'run' | 'salute' | 'jump';

/** How a challenge is fought before the decisive blow. Picked at random per challenge. */
export type FightStyle = 'shoot' | 'box' | 'kick' | 'brawl' | 'knife';
/** Styles picked at random when no Spy is involved (a Spy always uses its knife). */
export const RANDOM_STYLES: FightStyle[] = ['shoot', 'box', 'kick', 'brawl'];

export interface PieceEvent {
  kind: PieceEventKind;
  /** World-space start / end (x, z). */
  fx: number;
  fz: number;
  tx: number;
  tz: number;
  /** performance.now() seconds. */
  start: number;
  /** Attacker survives (attack) / defender survives (defend). */
  survives: boolean;
  /** Fight style of a challenge. */
  style?: FightStyle;
  /** How the piece travels (moves without a challenge). */
  gait?: Gait;
}

/**
 * Challenge timeline in seconds from event start. First a short firefight (both pieces face each
 * other and trade shots), then the attacker charges in, the pieces clash and the loser falls.
 */
export const FIRE_DUR = 1.3;
/** Shots of the firefight: [seconds from start, shooter is the attacker]. */
export const SHOTS: [number, boolean][] = [
  [0.3, true],
  [0.45, false],
  [0.6, true],
  [0.72, false],
  [0.86, true],
  [1.0, false],
  [1.1, true],
];
/** Melee: the attacker walks up for this long, then both fight. */
export const WALK_IN = 0.35;
/** Melee: the defender starts swinging this much after the attacker. */
export const DEFENDER_DELAY = 0.25;
/** Melee: how far along from -> to the attacker stands while fighting. */
export const MELEE_FRAC = 0.3;
/** Blows in each fight clip, in seconds from the clip start (Blender frames at 24 fps). */
const CLIP_BLOWS: Record<Exclude<FightStyle, 'shoot'>, number[]> = {
  box: [5, 13, 21, 31].map((f) => f / 24),
  kick: [8, 24].map((f) => f / 24),
  brawl: [6, 15, 23].map((f) => f / 24),
  knife: [6, 20].map((f) => f / 24),
};
/** Close-combat blows during the first FIRE_DUR seconds: [seconds from start, by the attacker]. */
export function meleeBlows(style: Exclude<FightStyle, 'shoot'>): [number, boolean][] {
  const out: [number, boolean][] = [];
  for (const c of CLIP_BLOWS[style]) {
    out.push([WALK_IN + c, true]);
    out.push([WALK_IN + DEFENDER_DELAY + c, false]);
  }
  return out.filter(([t]) => t < FIRE_DUR - 0.05).sort((x, y) => x[0] - y[0]);
}

export const T_IMPACT = FIRE_DUR + 0.5;
export const T_DEATH = FIRE_DUR + 0.85;
export const T_END = FIRE_DUR + 1.6;
/** Fight close-up: the camera flies in as the fight starts and back out once the loser has shattered. */
export const ZOOM_IN = 0.5;
export const ZOOM_HOLD = T_DEATH + 0.55;
export const ZOOM_OUT = 0.8;
/**
 * Seconds each gait takes to the next square, and its share of the moves. 'salute' walks, then
 * salutes if the piece may (see `maySalute` in Pieces.tsx).
 */
export const GAITS: Record<Gait, { dur: number; share: number }> = {
  walk: { dur: 1.15, share: 0.45 },
  run: { dur: 0.65, share: 0.2 },
  salute: { dur: 1.15, share: 0.2 },
  jump: { dur: 0.45, share: 0.15 },
};
/** The salute after the walk, in seconds. */
export const SALUTE_DUR = 1.3;
/** Board units a soldier covers in one run of the Move clip (two steps), so that its feet don't slide. */
export const STRIDE = 0.39;

/** The gait for one move. The same `seed` gives both players the same one. */
export function pickGait(seed: string): Gait {
  let r = hash01(seed);
  for (const g of Object.keys(GAITS) as Gait[]) if ((r -= GAITS[g].share) < 0) return g;
  return 'walk';
}

/** How far along from -> to the attacker gets before the clash. */
export const CLASH_FRAC = 0.6;

export const anim = {
  /** Active per-piece events keyed by render key (piece id). */
  events: new Map<string, PieceEvent>(),
  /** Bumped whenever the event set is replaced, so pieces can snap. */
  epoch: 0,
  /** Camera/world shake. */
  shakeStart: -10,
  shakeDur: 0.35,
  shakeAmp: 0,
  /** Debug/testing: fight every challenge in this style (null = random). */
  forceStyle: null as FightStyle | null,
  /** Debug/testing: make every move in this gait (null = random). */
  forceGait: null as Gait | null,
  /** The fight the camera closes in on: its middle, its direction (x, z) and when it started. */
  fight: null as { x: number; z: number; dx: number; dz: number; start: number } | null,
  /** Setup drop-in start time (or -10 when none). */
  dropStart: -10,
  /** Mood 1 = normal, >1 victory, <1 defeat. Lights lerp toward it. */
  mood: 1,
  /** Brightness multiplier for unlit figurine sprites, follows the mood. */
  light: 1,
};

export const now = (): number => performance.now() / 1000;

export const clamp01 = (v: number): number => (v < 0 ? 0 : v > 1 ? 1 : v);
export const easeInOut = (t: number): number => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2);
/** Steady pace with a short start and stop, for walking. */
export const easeWalk = (t: number): number => {
  const a = 0.15;
  const v = 1 / (1 - a);
  if (t < a) return (v * t * t) / (2 * a);
  if (t > 1 - a) return 1 - (v * (1 - t) ** 2) / (2 * a);
  return v * (t - a / 2);
};
export const easeIn = (t: number): number => t * t * t;
export const easeOut = (t: number): number => 1 - (1 - t) ** 3;
/** Bouncy landing for the setup drop. */
export function easeOutBounce(t: number): number {
  const n = 7.5625;
  const d = 2.75;
  if (t < 1 / d) return n * t * t;
  if (t < 2 / d) return n * (t -= 1.5 / d) * t + 0.75;
  if (t < 2.5 / d) return n * (t -= 2.25 / d) * t + 0.9375;
  return n * (t -= 2.625 / d) * t + 0.984375;
}

/** Stable 0..1 hash of a string (FNV-1a). */
export function hash01(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return (h >>> 0) / 4294967295;
}

/** Cursor feedback: any hovered interactive thing sets a pointer cursor. */
const hovered = new Set<string>();
export function setHover(key: string, on: boolean): void {
  if (on) hovered.add(key);
  else hovered.delete(key);
  document.body.style.cursor = hovered.size ? 'pointer' : '';
}

// Test hook: `?debug` exposes the animation state (e.g. to force a fight style).
if (typeof window !== 'undefined' && new URLSearchParams(window.location.search).has('debug')) {
  (window as unknown as { __gogAnim: typeof anim }).__gogAnim = anim;
}

/**
 * Shared, mutable animation state. Lives outside React so useFrame hot paths can read it
 * without re-renders or allocations. Pieces.tsx writes events; Piece.tsx and effects read them.
 */

export type PieceEventKind = 'hop' | 'attack' | 'defend';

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
export const T_IMPACT = FIRE_DUR + 0.5;
export const T_DEATH = FIRE_DUR + 0.85;
export const T_END = FIRE_DUR + 1.6;
export const HOP_DUR = 0.45;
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

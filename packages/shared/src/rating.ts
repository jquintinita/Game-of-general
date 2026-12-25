import { Rank, type EndReason } from './types.ts';

/** Everyone starts here. */
export const START_RATING = 1200;
/** Most points one game can move. */
export const RATING_K = 32;
/** Nobody drops below this. */
export const MIN_RATING = 100;
/** Ranked games the same two players can count in any 24 hours, so friends cannot trade wins. */
export const PAIR_LIMIT = 3;
/** Quitting before both players have made 10 moves is an early quit. */
export const EARLY_MOVES = 20;
/** Early quits are remembered this long. */
export const QUIT_MEMORY_MS = 7 * 24 * 60 * 60 * 1000;
/** Time away from ranked games for the first, second, and every later early quit within that time. */
const BLOCK_MINUTES = [5, 30, 24 * 60];

/** How long an early quit keeps a player out of ranked games, given their earlier ones. */
export function quitBlockMs(earlier: number): number {
  return BLOCK_MINUTES[Math.min(earlier, BLOCK_MINUTES.length - 1)] * 60_000;
}

/** Whether the losing side of a finished game quit it early: resigned, left, or let the clock run out. */
export function isEarlyQuit(endReason: EndReason, moves: number): boolean {
  return moves < EARLY_MOVES && ['resigned', 'abandoned', 'timeout'].includes(endReason);
}

/** "5 minutes", "1 hour": rounded up. */
export function waitText(ms: number): string {
  const minutes = Math.max(1, Math.ceil(ms / 60_000));
  const [n, unit] = minutes < 60 ? [minutes, 'minute'] : [Math.ceil(minutes / 60), 'hour'];
  return `${n} ${unit}${n === 1 ? '' : 's'}`;
}

/** Points needed for each military rank, lowest first. A new player is a Private. */
export const LADDER: { rank: Rank; from: number }[] = [
  { rank: Rank.Private, from: 0 },
  { rank: Rank.Sergeant, from: 1250 },
  { rank: Rank.SecondLieutenant, from: 1300 },
  { rank: Rank.FirstLieutenant, from: 1350 },
  { rank: Rank.Captain, from: 1400 },
  { rank: Rank.Major, from: 1450 },
  { rank: Rank.LieutenantColonel, from: 1500 },
  { rank: Rank.Colonel, from: 1550 },
  { rank: Rank.OneStarGeneral, from: 1600 },
  { rank: Rank.TwoStarGeneral, from: 1700 },
  { rank: Rank.ThreeStarGeneral, from: 1800 },
  { rank: Rank.FourStarGeneral, from: 1900 },
  { rank: Rank.FiveStarGeneral, from: 2000 },
];

/** The military rank for a rating, and the next one up (null at the top). */
export function ladderStep(rating: number): { rank: Rank; from: number; next: { rank: Rank; from: number } | null } {
  let i = LADDER.length - 1;
  while (i > 0 && rating < LADDER[i].from) i--;
  return { ...LADDER[i], next: LADDER[i + 1] ?? null };
}

/** Elo: new ratings for both players. `score` is the first player's result: 1 win, 0.5 draw, 0 loss. */
export function rate(a: number, b: number, score: 0 | 0.5 | 1): [number, number] {
  const expected = 1 / (1 + 10 ** ((b - a) / 400));
  const change = Math.round(RATING_K * (score - expected));
  return [Math.max(MIN_RATING, a + change), Math.max(MIN_RATING, b - change)];
}

/** How far apart two ratings may be to meet, after the longer of their waits. */
export function matchWindow(waitedMs: number): number {
  return 150 + 15 * Math.max(0, waitedMs / 1000);
}

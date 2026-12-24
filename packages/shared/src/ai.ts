import { COLS, RANKS, ROWS, Rank, type Placement, type Player, type Square, type VisiblePiece } from './types.ts';
import type { LastMove } from './protocol.ts';
import { thinkHard } from './aiHard.ts';
import { farRow, homeRows, neighbors, other, randomPlacement, resolveChallenge } from './rules.ts';

/**
 * Computer opponent. It plays fair: it only sees what a human in its seat would see
 * (its own ranks, enemy positions, and who survived each challenge) and deduces what it can.
 */

/** Rough worth of each rank when trading pieces. */
const VALUE: Record<Rank, number> = {
  [Rank.Flag]: 1000,
  [Rank.Private]: 1,
  [Rank.Sergeant]: 2,
  [Rank.SecondLieutenant]: 3,
  [Rank.FirstLieutenant]: 3.5,
  [Rank.Captain]: 4,
  [Rank.Major]: 4.5,
  [Rank.LieutenantColonel]: 5,
  [Rank.Colonel]: 5.5,
  [Rank.OneStarGeneral]: 6,
  [Rank.TwoStarGeneral]: 7,
  [Rank.ThreeStarGeneral]: 8,
  [Rank.FourStarGeneral]: 9,
  [Rank.FiveStarGeneral]: 10,
  [Rank.Spy]: 7.5,
};

const ALL_RANKS = RANKS.map((r) => r.rank);
const COUNT = new Map(RANKS.map((r) => [r.rank, r.count]));

export const DIFFICULTIES = ['easy', 'normal', 'hard'] as const;
export type Difficulty = (typeof DIFFICULTIES)[number];
export const cleanDifficulty = (v: unknown): Difficulty => DIFFICULTIES.find((d) => d === v) ?? 'normal';

/** What the computer has worked out about each enemy piece: the ranks it could still be. */
export interface AiMemory {
  possible: Record<string, Rank[]>;
  /** Enemy pieces that have moved at least once (so they are not the Flag... usually). */
  moved: Record<string, true>;
  /** Squares the computer's own pieces left lately, so it does not walk in circles. */
  trail?: { pieceId: string; cell: number }[];
}

export function newMemory(): AiMemory {
  return { possible: {}, moved: {} };
}

/**
 * Updates memory after any move. `myRanks` maps the computer's piece ids to ranks as they were
 * before the move, so it knows its own piece even if that piece was just removed.
 */
export function observe(memory: AiMemory, me: Player, move: LastMove, myRanks: Map<string, Rank>): void {
  if (move.player !== me) memory.moved[move.pieceId] = true;
  else {
    const cell = move.from.y * COLS + move.from.x;
    memory.trail = [...(memory.trail ?? []), { pieceId: move.pieceId, cell }].slice(-12);
  }
  const c = move.challenge;
  if (!c) return;
  const mine = move.player === me ? move.pieceId : c.defenderId;
  const theirs = move.player === me ? c.defenderId : move.pieceId;
  const myRank = myRanks.get(mine);
  if (myRank === undefined) return;
  const before = memory.possible[theirs] ?? ALL_RANKS;
  memory.possible[theirs] = before.filter((r) =>
    move.player === me ? resolveChallenge(myRank, r) === c.outcome : resolveChallenge(r, myRank) === c.outcome,
  );
  if (memory.possible[theirs].length === 0) memory.possible[theirs] = ALL_RANKS; // never get stuck on bad data
}

/** Probability distribution over an enemy piece's rank, weighted by how many of each rank exist. */
function distribution(memory: AiMemory, id: string): [Rank, number][] {
  let ranks = memory.possible[id] ?? ALL_RANKS;
  // A piece that has moved is very unlikely to be the Flag, unless nothing else fits.
  if (memory.moved[id] && ranks.length > 1) ranks = ranks.filter((r) => r !== Rank.Flag);
  const weights = ranks.map((r) => [r, COUNT.get(r) ?? 1] as [Rank, number]);
  const total = weights.reduce((n, [, w]) => n + w, 0);
  return weights.map(([r, w]) => [r, w / total]);
}

/** A move Easy makes without thinking, this often. */
const EASY_SLIP = 0.3;

/** Easy sets its army out at random, often with an open Flag. The others use `aiPlacement`. */
export function computerPlacement(
  player: Player,
  difficulty: Difficulty,
  rand: () => number = Math.random,
): Placement[] {
  return difficulty === 'easy' ? randomPlacement(player, rand) : aiPlacement(player, rand);
}

/** A sensible hidden layout: Flag at the back, guarded; Spies and Privates spread through the front. */
export function aiPlacement(player: Player, rand: () => number = Math.random): Placement[] {
  const [back, mid, front] = player === 0 ? [0, 1, 2] : [7, 6, 5];
  const free = new Set<string>();
  for (const y of [back, mid, front]) for (let x = 0; x < COLS; x++) free.add(`${x},${y}`);
  const out: Placement[] = [];
  const take = (rank: Rank, x: number, y: number) => {
    free.delete(`${x},${y}`);
    out.push({ rank, x, y });
  };
  const pick = (rows: number[]) => {
    const options = [...free].map((k) => k.split(',').map(Number)).filter(([, y]) => rows.includes(y));
    return options[Math.floor(rand() * options.length)];
  };

  const flagX = 1 + Math.floor(rand() * (COLS - 2));
  take(Rank.Flag, flagX, back);
  // Guards next to the Flag, so a lone attacker is not enough.
  const guards = [Rank.Private, Rank.Sergeant];
  for (const [i, x] of [flagX - 1, flagX + 1].entries()) take(guards[i], x, back);
  take(Rank.Private, flagX, mid);

  const rest = RANKS.flatMap((r) => Array<Rank>(r.count).fill(r.rank));
  for (const r of [Rank.Flag, Rank.Private, Rank.Sergeant, Rank.Private]) rest.splice(rest.indexOf(r), 1);
  // Strong pieces and spies prefer the middle and front; leave six gaps wherever.
  rest.sort(() => rand() - 0.5);
  for (const rank of rest) {
    const strong = rank >= Rank.Colonel || rank === Rank.Spy || rank === Rank.Private;
    const [x, y] = pick(strong && rand() < 0.75 ? [mid, front] : [back, mid, front]);
    take(rank, x, y);
  }
  return out;
}

interface Candidate {
  pieceId: string;
  to: Square;
  score: number;
}

/** Picks the computer's move from its own view of the board. */
export function chooseMove(
  pieces: VisiblePiece[],
  me: Player,
  memory: AiMemory,
  difficulty: Difficulty = 'normal',
  rand: () => number = Math.random,
): { pieceId: string; to: Square } | null {
  if (difficulty === 'hard') {
    const thinking = thinkHard(pieces, me, memory, rand);
    for (;;) {
      const step = thinking.next();
      if (step.done) return step.value;
    }
  }
  // Easy forgets what past challenges showed.
  if (difficulty === 'easy') memory = { ...memory, possible: {} };
  const at = new Map(pieces.map((p) => [`${p.x},${p.y}`, p]));
  const mine = pieces.filter((p) => p.owner === me && p.rank !== null);
  const enemies = pieces.filter((p) => p.owner !== me);
  const forward = me === 0 ? 1 : -1;
  const goal = farRow(me);
  const myFlag = mine.find((p) => p.rank === Rank.Flag);
  const flagThreats = myFlag
    ? neighbors(myFlag)
        .map((s) => at.get(`${s.x},${s.y}`))
        .filter((p) => p && p.owner !== me)
    : [];

  /** Chance an enemy piece beats ours when it attacks, and its expected worth. */
  const threatOf = (enemyId: string, myRank: Rank) =>
    distribution(memory, enemyId).reduce((n, [r, p]) => n + (resolveChallenge(r, myRank) === 'attacker' ? p : 0), 0);
  const enemyWorth = (id: string) =>
    distribution(memory, id).reduce((n, [r, p]) => n + p * (r === Rank.Flag ? 0 : VALUE[r]), 0);

  const candidates: Candidate[] = [];
  for (const piece of mine) {
    const rank = piece.rank as Rank;
    for (const to of neighbors(piece)) {
      const target = at.get(`${to.x},${to.y}`);
      if (target?.owner === me) continue;
      let score = 0;

      if (target) {
        // Expected result of the challenge.
        for (const [r, p] of distribution(memory, target.id)) {
          const outcome = resolveChallenge(rank, r);
          if (r === Rank.Flag && outcome === 'attacker') score += p * 2000;
          else if (outcome === 'attacker') score += p * VALUE[r];
          else if (outcome === 'defender') score -= p * VALUE[rank] * (rank === Rank.Flag ? 1 : 0.9);
          else score += p * 0.1;
        }
        if (flagThreats.some((t) => t?.id === target.id)) score += 40; // clear attackers off our Flag
      } else {
        // Positional value of an empty square.
        const advance = (to.y - piece.y) * forward;
        if (rank === Rank.Flag) {
          const safeAt = (s: Square) => !neighbors(s).some((n) => at.get(`${n.x},${n.y}`)?.owner === other(me));
          if (to.y === goal && safeAt(to))
            score += 5000; // immediate win
          else score += advance > 0 && safeAt(to) && enemies.length < 6 ? 2 : -0.5;
        } else {
          const role = rank === Rank.Private || rank === Rank.Sergeant ? 0.6 : rank === Rank.Spy ? 0.25 : 0.4;
          score += advance * role;
          // Do not wander too far from the centre lanes.
          score -= Math.abs(to.x - 4) * 0.03;
        }
      }

      // Risk of being challenged where we land.
      const landing = target ? null : to;
      if (landing) {
        let risk = 0;
        for (const n of neighbors(landing)) {
          const e = at.get(`${n.x},${n.y}`);
          if (e && e.owner !== me) risk = Math.max(risk, threatOf(e.id, rank));
        }
        score -= risk * VALUE[rank] * (rank === Rank.Flag ? 1 : 0.7);
      }
      // Moving the Flag away from attackers.
      if (rank === Rank.Flag && flagThreats.length && !target) score += 30;

      // Walking back and forth wastes moves.
      const cell = to.y * COLS + to.x;
      if (!target) score -= 0.4 * (memory.trail?.filter((s) => s.pieceId === piece.id && s.cell === cell).length ?? 0);

      score += (difficulty === 'easy' ? 3 : 0.35) * rand();
      candidates.push({ pieceId: piece.id, to, score });
    }
  }
  if (!candidates.length) return null;
  if (difficulty === 'easy' && rand() < EASY_SLIP) {
    // Any move at all, except throwing its own Flag away.
    const safe = candidates.filter((c) => c.pieceId !== myFlag?.id);
    if (safe.length) return pickMove(safe[Math.floor(rand() * safe.length)]);
  }
  candidates.sort((a, b) => b.score - a.score);
  return pickMove(candidates[0]);
}

const pickMove = ({ pieceId, to }: Candidate) => ({ pieceId, to });

/** Rows the computer uses when it is player `p` (exported for tests). */
export const aiHomeRows = (p: Player) => homeRows(p);
export const BOARD = { COLS, ROWS };

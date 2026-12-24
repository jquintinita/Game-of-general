import { COLS, RANKS, ROWS, Rank, type Player, type Square, type VisiblePiece } from './types.ts';
import type { AiMemory } from './ai.ts';
import { farRow, neighbors, resolveChallenge } from './rules.ts';

/**
 * The hard computer opponent. It is as fair as the others: it never sees a hidden rank. It
 * imagines many complete enemy armies that fit everything seen so far, looks a few moves ahead
 * in each one, and plays the move that does best on average.
 */

/** Moves looked ahead: its own and the reply. Challenges are followed further. */
const DEPTH = 2;
/** Armies imagined for each move. */
const WORLDS = 40;
const WIN = 10_000;
const CELLS = COLS * ROWS;
const EMPTY = -1;

const NEAR: number[][] = Array.from({ length: CELLS }, (_, c) =>
  neighbors({ x: c % COLS, y: Math.floor(c / COLS) }).map((s) => s.y * COLS + s.x),
);
const DIST: Int8Array[] = Array.from({ length: CELLS }, (_, a) =>
  Int8Array.from(
    { length: CELLS },
    (_, b) => Math.abs((a % COLS) - (b % COLS)) + Math.abs(Math.floor(a / COLS) - Math.floor(b / COLS)),
  ),
);

/** Worth of each rank, by its number. The Flag is not traded, so it has none. */
const WORTH = [0, 1.6, 1.6, 2, 2.4, 2.8, 3.3, 3.9, 4.6, 5.4, 6.3, 7.3, 8.4, 9.6, 8];

/** BEATS[a][d]: 1 if the attacker survives, -1 if the defender does, 0 if both fall. */
const BEATS: number[][] = Array.from({ length: 15 }, (_, a) =>
  Array.from({ length: 15 }, (_, d) => {
    const outcome = resolveChallenge(a, d);
    return outcome === 'attacker' ? 1 : outcome === 'defender' ? -1 : 0;
  }),
);

/** One imagined board. Pieces are numbers; those of `me` come first. */
interface World {
  rank: Int8Array;
  owner: Int8Array;
  cell: Int8Array;
  alive: Uint8Array;
  board: Int8Array;
  flag: [number, number];
}

/** Guesses every hidden rank in a way that fits what is known. */
function imagine(enemies: VisiblePiece[], me: Player, memory: AiMemory, rand: () => number): Map<string, Rank> {
  // Fallen enemies count too: what they were is no longer on the board.
  const alive = new Set(enemies.map((e) => e.id));
  const fallen = Object.keys(memory.possible).filter((id) => !alive.has(id));
  const ids = [...alive, ...fallen];
  const back = me === 0 ? ROWS - 1 : 0;
  const allowed = (id: string, r: Rank) => memory.possible[id]?.includes(r) ?? true;

  const flagWeights = enemies.map((e) => {
    if (!allowed(e.id, Rank.Flag)) return 0;
    if (memory.moved[e.id]) return 0.02;
    return [1, 0.3, 0.08][Math.abs(e.y - back)] ?? 0.02;
  });
  const flag = enemies[pickWeighted(flagWeights, rand)]?.id;

  for (let attempt = 0; attempt < 20; attempt++) {
    const left = new Map(RANKS.map((r) => [r.rank, r.count]));
    left.set(Rank.Flag, 0);
    const out = new Map<string, Rank>([[flag, Rank.Flag]]);
    const rest = ids
      .filter((id) => id !== flag)
      .map((id) => ({ id, order: (memory.possible[id]?.length ?? 99) + rand() }))
      .sort((a, b) => a.order - b.order);
    let stuck = false;
    for (const { id } of rest) {
      const options = RANKS.map((r) => r.rank).filter((r) => left.get(r)! > 0 && allowed(id, r));
      if (!options.length) {
        stuck = true;
        if (attempt < 19) break;
        out.set(id, memory.possible[id]?.[0] ?? Rank.Captain); // cannot happen with sound memory
        continue;
      }
      const r =
        options[
          pickWeighted(
            options.map((o) => left.get(o)!),
            rand,
          )
        ];
      left.set(r, left.get(r)! - 1);
      out.set(id, r);
    }
    if (!stuck || attempt === 19) return out;
  }
  return new Map();
}

function pickWeighted(weights: number[], rand: () => number): number {
  let x = rand() * weights.reduce((n, w) => n + w, 0);
  let last = 0;
  for (let i = 0; i < weights.length; i++) {
    if (weights[i] <= 0) continue;
    last = i;
    x -= weights[i];
    if (x < 0) break;
  }
  return last;
}

function build(pieces: VisiblePiece[], guess: Map<string, Rank>): World {
  const n = pieces.length;
  const w: World = {
    rank: new Int8Array(n),
    owner: new Int8Array(n),
    cell: new Int8Array(n),
    alive: new Uint8Array(n).fill(1),
    board: new Int8Array(CELLS).fill(EMPTY),
    flag: [-1, -1],
  };
  pieces.forEach((p, i) => {
    w.rank[i] = p.rank ?? guess.get(p.id) ?? Rank.Captain;
    w.owner[i] = p.owner;
    w.cell[i] = p.y * COLS + p.x;
    w.board[w.cell[i]] = i;
    if (w.rank[i] === Rank.Flag) w.flag[p.owner] = i;
  });
  return w;
}

/** How good a quiet position is for `side`. */
function evaluate(w: World, side: number): number {
  let score = 0;
  const n = w.rank.length;
  for (let s = 0; s < 2; s++) {
    const foeFlag = w.flag[1 - s];
    const foeFlagCell = w.cell[foeFlag];
    let sum = 0;
    let near1 = 20;
    let near2 = 20;
    for (let i = 0; i < n; i++) {
      if (!w.alive[i] || w.owner[i] !== s) continue;
      const r = w.rank[i];
      const c = w.cell[i];
      if (r === Rank.Flag) continue;
      sum += WORTH[r];
      const d = DIST[c][foeFlagCell];
      sum -= d * 0.035;
      if (d < near1) {
        near2 = near1;
        near1 = d;
      } else if (d < near2) near2 = d;
    }
    // Pieces closing in on the Flag, more when its guards are outnumbered.
    sum -= near1 * 0.16 + near2 * 0.08;
    if (near1 <= 2) {
      let guards = 0;
      for (const c of NEAR[foeFlagCell]) if (w.board[c] !== EMPTY && w.owner[w.board[c]] !== s) guards++;
      sum += (3 - near1) * (guards >= 2 ? 0.4 : 1.2);
    }
    score += s === side ? sum : -sum;
  }
  return score;
}

/** Best score `side` can reach, looking `depth` moves ahead (alpha-beta). */
function search(w: World, side: number, depth: number, alpha: number, beta: number, pending: number): number {
  const quiet = depth <= 0;
  let best = -Infinity;
  if (quiet) {
    best = evaluate(w, side);
    if (pending === EMPTY) {
      if (best >= beta || depth <= -2) return best;
      if (best > alpha) alpha = best;
    }
  }
  const n = w.rank.length;
  // Challenges first: they decide most positions, so the rest can be skipped sooner.
  for (let pass = 0; pass < (quiet ? 1 : 2); pass++) {
    for (let i = 0; i < n; i++) {
      if (!w.alive[i] || w.owner[i] !== side) continue;
      for (const to of NEAR[w.cell[i]]) {
        const t = w.board[to];
        if (pass === 0 ? t === EMPTY || w.owner[t] === side : t !== EMPTY) continue;
        if (quiet && (w.rank[i] === Rank.Flag || BEATS[w.rank[i]][w.rank[t]] < 0)) continue;
        const score = play(w, i, to, depth, alpha, beta, pending);
        if (score > best) best = score;
        if (best > alpha) alpha = best;
        if (alpha >= beta) return best;
      }
    }
  }
  return best === -Infinity ? -WIN - depth : best;
}

/** Score for the mover of one move, after the opponent's best reply. The board is left as it was. */
function play(w: World, i: number, to: number, depth: number, alpha: number, beta: number, pending: number): number {
  const side = w.owner[i];
  const from = w.cell[i];
  const t = w.board[to];
  let moverLives = true;
  if (t !== EMPTY) {
    if (w.rank[t] === Rank.Flag) return WIN + depth;
    const result = BEATS[w.rank[i]][w.rank[t]];
    if (result < 0 && w.rank[i] === Rank.Flag) return -WIN - depth;
    if (result >= 0) w.alive[t] = 0;
    if (result <= 0) moverLives = false;
  }
  w.board[from] = EMPTY;
  if (moverLives) {
    w.board[to] = i;
    w.cell[i] = to;
  } else {
    w.alive[i] = 0;
    if (t !== EMPTY && !w.alive[t]) w.board[to] = EMPTY;
  }

  let score: number;
  if (pending !== EMPTY && w.alive[pending]) {
    score = -WIN - depth; // their Flag stood on the far row and was not taken
  } else {
    let waiting = EMPTY;
    let home = false;
    if (w.rank[i] === Rank.Flag && Math.floor(to / COLS) === farRow(side as Player)) {
      home = NEAR[to].every((c) => w.board[c] === EMPTY || w.owner[w.board[c]] === side);
      waiting = i;
    }
    score = home ? WIN + depth : -search(w, 1 - side, depth - 1, -beta, -alpha, waiting);
  }

  w.alive[i] = 1;
  w.cell[i] = from;
  w.board[from] = i;
  w.board[to] = t;
  if (t !== EMPTY) w.alive[t] = 1;
  return score;
}

/**
 * Chooses a move. It yields after each imagined army, so the caller can spread the work out and
 * keep the picture moving. Answering `true` makes it decide with what it has.
 */
export function* thinkHard(
  pieces: VisiblePiece[],
  me: Player,
  memory: AiMemory,
  rand: () => number = Math.random,
  worlds = WORLDS,
): Generator<void, { pieceId: string; to: Square } | null, boolean | void> {
  const enemies = pieces.filter((p) => p.owner !== me);
  const moves: { index: number; to: number; score: number }[] = [];
  const taken = new Map(pieces.map((p) => [p.y * COLS + p.x, p]));
  pieces.forEach((p, index) => {
    if (p.owner !== me) return;
    for (const to of NEAR[p.y * COLS + p.x]) {
      if (taken.get(to)?.owner !== me) moves.push({ index, to, score: 0 });
    }
  });
  if (!moves.length) return null;

  let seen = 0;
  while (seen < worlds) {
    const world = build(pieces, imagine(enemies, me, memory, rand));
    for (const m of moves) {
      // Certain wins and losses weigh a lot, but one unlucky guess must not decide everything.
      const s = play(world, m.index, m.to, DEPTH, -Infinity, Infinity, EMPTY);
      m.score += Math.max(-60, Math.min(60, s));
    }
    seen++;
    if (yield) break;
  }
  for (const m of moves) {
    const id = pieces[m.index].id;
    // Walking back and forth gives the other side free moves.
    const steps = memory.trail?.filter((s) => s.pieceId === id && s.cell === m.to).length ?? 0;
    m.score = m.score / seen + rand() * 0.05 - steps * 0.3;
  }
  moves.sort((a, b) => b.score - a.score);
  const { index, to } = moves[0];
  return { pieceId: pieces[index].id, to: { x: to % COLS, y: Math.floor(to / COLS) } };
}

import { describe, expect, it } from 'vitest';
import {
  Rank,
  applyMove,
  aiPlacement,
  chooseMove,
  computerPlacement,
  createGame,
  newMemory,
  observe,
  randomPlacement,
  validatePlacement,
  viewFor,
  type Difficulty,
  type GameState,
  type Player,
} from './index.ts';

function seeded(seed: number) {
  return () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296;
    return seed / 4294967296;
  };
}

/** Plays the AI (as `ai`) against a random mover. Returns the finished state. */
function playVsRandom(seed: number, ai: Player): GameState {
  const rand = seeded(seed);
  const setups: [any, any] = [null, null];
  setups[ai] = aiPlacement(ai, rand);
  setups[ai === 0 ? 1 : 0] = randomPlacement(ai === 0 ? 1 : 0, rand);
  let s = createGame(
    setups,
    seed % 2 === 0 ? 0 : 1,
    (() => {
      let i = 0;
      return () => `p${i++}`;
    })(),
  );
  const memory = newMemory();
  for (let i = 0; i < 1500 && s.phase === 'playing'; i++) {
    const myRanks = new Map(s.pieces.filter((p) => p.owner === ai).map((p) => [p.id, p.rank]));
    let move: { pieceId: string; to: { x: number; y: number } };
    if (s.turn === ai) {
      // The AI only ever receives its own filtered view.
      const view = viewFor(s, ai);
      expect(view.filter((p) => p.owner !== ai).every((p) => p.rank === null)).toBe(true);
      move = chooseMove(view, ai, memory, 'normal', rand)!;
    } else {
      const own = s.pieces.filter((p) => p.owner === s.turn);
      const opts = own
        .flatMap((p) =>
          [
            [1, 0],
            [-1, 0],
            [0, 1],
            [0, -1],
          ].map(([dx, dy]) => ({ pieceId: p.id, to: { x: p.x + dx, y: p.y + dy } })),
        )
        .filter((o) => typeof applyMove(s, s.turn, o.pieceId, o.to) !== 'string');
      move = opts[Math.floor(rand() * opts.length)];
    }
    const r = applyMove(s, s.turn, move.pieceId, move.to);
    if (typeof r === 'string') throw new Error(`illegal move: ${r}`);
    if (r.record) observe(memory, ai, { seq: i, ...r.record }, myRanks);
    s = r.state;
  }
  return s;
}

/** Two levels against each other, each with its own view and memory. */
function playLevels(seed: number, levels: [Difficulty, Difficulty]): GameState {
  const rand = seeded(seed);
  let id = 0;
  let s = createGame(
    [computerPlacement(0, levels[0], rand), computerPlacement(1, levels[1], rand)],
    (seed >> 1) % 2 === 0 ? 0 : 1,
    () => `p${id++}`,
  );
  const memories = [newMemory(), newMemory()];
  for (let i = 0; i < 600 && s.phase === 'playing'; i++) {
    const { turn, pieces } = s;
    const move = chooseMove(viewFor(s, turn), turn, memories[turn], levels[turn], rand)!;
    const r = applyMove(s, turn, move.pieceId, move.to);
    if (typeof r === 'string') throw new Error(`illegal move: ${r}`);
    for (const p of [0, 1] as Player[]) {
      const ranks = new Map(pieces.filter((q) => q.owner === p).map((q) => [q.id, q.rank]));
      observe(memories[p], p, { seq: i, ...r.record }, ranks);
    }
    s = r.state;
  }
  return s;
}

describe('computer opponent', () => {
  it('makes legal setups', () => {
    for (let i = 0; i < 40; i++) {
      expect(validatePlacement(0, aiPlacement(0, seeded(i)))).toBeNull();
      expect(validatePlacement(1, aiPlacement(1, seeded(i + 99)))).toBeNull();
    }
  });

  it('deduces enemy ranks from challenge results', () => {
    const memory = newMemory();
    const mine = new Map([['m', Rank.Captain]]);
    observe(
      memory,
      0,
      {
        seq: 1,
        player: 0,
        pieceId: 'm',
        from: { x: 0, y: 0 },
        to: { x: 0, y: 1 },
        challenge: { defenderId: 'e', outcome: 'split' },
      },
      mine,
    );
    expect(memory.possible.e).toEqual([Rank.Captain]);
    const spy = new Map([['s', Rank.Spy]]);
    observe(
      memory,
      0,
      {
        seq: 2,
        player: 1,
        pieceId: 'x',
        from: { x: 0, y: 2 },
        to: { x: 0, y: 1 },
        challenge: { defenderId: 's', outcome: 'attacker' },
      },
      spy,
    );
    expect(memory.possible.x).toEqual([Rank.Private]);
  });

  it('beats a random player most of the time, from either side', () => {
    let wins = 0;
    const games = 40;
    for (let g = 0; g < games; g++) {
      const ai: Player = g % 2 === 0 ? 0 : 1;
      const end = playVsRandom(g + 1, ai);
      if (end.winner === ai) wins++;
    }
    expect(wins / games).toBeGreaterThan(0.75);
  });

  it('plays better on each level', () => {
    const score = (strong: Difficulty, weak: Difficulty, games: number) => {
      let wins = 0;
      for (let g = 0; g < games; g++) {
        const side = (g % 2) as Player;
        if (playLevels(g + 1, side === 0 ? [strong, weak] : [weak, strong]).winner === side) wins++;
      }
      return wins / games;
    };
    expect(score('normal', 'easy', 60)).toBeGreaterThan(0.55);
    expect(score('hard', 'normal', 6)).toBeGreaterThan(0.6);
  }, 60_000);

  it('hard takes a Flag it has worked out, and defends its own', () => {
    const piece = (id: string, owner: Player, x: number, y: number, rank: Rank | null) => ({ id, owner, x, y, rank });
    const memory = newMemory();
    memory.possible = { f: [Rank.Flag], a: [Rank.Captain] };
    const board = [piece('mine', 1, 4, 1, Rank.Sergeant), piece('flag', 1, 0, 7, Rank.Flag), piece('f', 0, 4, 0, null)];
    const attacker = piece('a', 0, 0, 6, null);
    expect(chooseMove([...board, attacker], 1, memory, 'hard', seeded(1))).toEqual({
      pieceId: 'mine',
      to: { x: 4, y: 0 },
    });
    const far = [
      piece('guard', 1, 1, 6, Rank.Major),
      piece('flag', 1, 0, 7, Rank.Flag),
      piece('f', 0, 8, 0, null),
      attacker,
    ];
    expect(chooseMove(far, 1, memory, 'hard', seeded(1))).toEqual({ pieceId: 'guard', to: { x: 0, y: 6 } });
  });
});

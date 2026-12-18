import { describe, expect, it } from 'vitest';
import {
  Rank,
  applyMove,
  aiPlacement,
  chooseMove,
  createGame,
  newMemory,
  observe,
  randomPlacement,
  validatePlacement,
  viewFor,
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
});

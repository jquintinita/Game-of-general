import { describe, expect, it } from 'vitest';
import {
  Rank,
  RANKS,
  applyMove,
  createGame,
  randomPlacement,
  resolveChallenge,
  validatePlacement,
  viewFor,
  type GameState,
  type Piece,
  type Player,
} from './index.ts';

/** Builds a playing state from an explicit piece list (bypasses setup validation). */
function stateWith(pieces: Omit<Piece, 'id'>[], turn: Player = 0): GameState {
  return {
    phase: 'playing',
    pieces: pieces.map((p, i) => ({ ...p, id: `id${i}` })),
    turn,
    pendingFlag: null,
    winner: null,
    endReason: null,
    history: [],
  };
}

function seeded(seed: number) {
  return () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296;
    return seed / 4294967296;
  };
}

describe('resolveChallenge', () => {
  const officers = RANKS.filter((r) => r.rank >= Rank.Sergeant && r.rank <= Rank.FiveStarGeneral).map((r) => r.rank);

  it('higher rank wins, equal ranks split', () => {
    expect(resolveChallenge(Rank.FiveStarGeneral, Rank.FourStarGeneral)).toBe('attacker');
    expect(resolveChallenge(Rank.Captain, Rank.Major)).toBe('defender');
    expect(resolveChallenge(Rank.Sergeant, Rank.Private)).toBe('attacker');
    for (const r of RANKS) if (r.rank !== Rank.Flag) expect(resolveChallenge(r.rank, r.rank)).toBe('split');
  });

  it('spy beats sergeant through 5-star general, both ways', () => {
    for (const r of officers) {
      expect(resolveChallenge(Rank.Spy, r)).toBe('attacker');
      expect(resolveChallenge(r, Rank.Spy)).toBe('defender');
    }
  });

  it('private beats spy, loses to everything else', () => {
    expect(resolveChallenge(Rank.Private, Rank.Spy)).toBe('attacker');
    expect(resolveChallenge(Rank.Spy, Rank.Private)).toBe('defender');
    for (const r of officers) expect(resolveChallenge(Rank.Private, r)).toBe('defender');
  });

  it('flag is taken by anything; attacking flag only beats the enemy flag', () => {
    for (const r of RANKS) expect(resolveChallenge(r.rank, Rank.Flag)).toBe('attacker');
    expect(resolveChallenge(Rank.Flag, Rank.Private)).toBe('defender');
    expect(resolveChallenge(Rank.Flag, Rank.Spy)).toBe('defender');
  });
});

describe('setup', () => {
  it('random placement is always valid for both players', () => {
    for (let i = 0; i < 50; i++) {
      expect(validatePlacement(0, randomPlacement(0, seeded(i)))).toBeNull();
      expect(validatePlacement(1, randomPlacement(1, seeded(i + 100)))).toBeNull();
    }
  });

  it('rejects wrong rows, duplicates and wrong counts', () => {
    const p = randomPlacement(0, seeded(1));
    expect(validatePlacement(1, p)).toMatch(/home rows/);
    expect(validatePlacement(0, p.slice(1))).toMatch(/exactly 21/);
    const dup = p.map((q, i) => (i === 1 ? { ...q, x: p[0].x, y: p[0].y } : q));
    expect(validatePlacement(0, dup)).toMatch(/Two pieces/);
    const wrong = p.map((q) => (q.rank === Rank.Flag ? { ...q, rank: Rank.Private } : q));
    expect(validatePlacement(0, wrong)).toMatch(/Need/);
  });

  it('createGame builds 42 pieces with unique ids', () => {
    const g = createGame([randomPlacement(0, seeded(3)), randomPlacement(1, seeded(4))]);
    expect(g.pieces).toHaveLength(42);
    expect(new Set(g.pieces.map((p) => p.id)).size).toBe(42);
  });
});

describe('moves', () => {
  it('allows one orthogonal step and alternates turns', () => {
    const s = stateWith([
      { owner: 0, rank: Rank.Major, x: 4, y: 2 },
      { owner: 1, rank: Rank.Major, x: 0, y: 7 },
      { owner: 0, rank: Rank.Flag, x: 0, y: 0 },
      { owner: 1, rank: Rank.Flag, x: 8, y: 7 },
    ]);
    expect(applyMove(s, 0, 'id0', { x: 5, y: 3 })).toMatch(/one square/);
    expect(applyMove(s, 0, 'id0', { x: 4, y: 4 })).toMatch(/one square/);
    expect(applyMove(s, 1, 'id1', { x: 0, y: 6 })).toBe('Not your turn');
    expect(applyMove(s, 0, 'id1', { x: 0, y: 6 })).toBe('Not your piece');
    const r = applyMove(s, 0, 'id0', { x: 4, y: 3 });
    if (typeof r === 'string') throw new Error(r);
    expect(r.state.turn).toBe(1);
    expect(r.state.pieces.find((p) => p.id === 'id0')).toMatchObject({ x: 4, y: 3 });
  });

  it('cannot move onto own piece', () => {
    const s = stateWith([
      { owner: 0, rank: Rank.Major, x: 4, y: 2 },
      { owner: 0, rank: Rank.Captain, x: 4, y: 3 },
      { owner: 1, rank: Rank.Flag, x: 8, y: 7 },
      { owner: 0, rank: Rank.Flag, x: 0, y: 0 },
    ]);
    expect(applyMove(s, 0, 'id0', { x: 4, y: 3 })).toMatch(/own piece/);
  });

  it('challenge removes the loser and moves the winner in', () => {
    const s = stateWith([
      { owner: 0, rank: Rank.Colonel, x: 4, y: 3 },
      { owner: 1, rank: Rank.Captain, x: 4, y: 4 },
      { owner: 0, rank: Rank.Flag, x: 0, y: 0 },
      { owner: 1, rank: Rank.Flag, x: 8, y: 7 },
      { owner: 1, rank: Rank.Private, x: 7, y: 7 },
    ]);
    const r = applyMove(s, 0, 'id0', { x: 4, y: 4 });
    if (typeof r === 'string') throw new Error(r);
    expect(r.record.challenge).toEqual({ defenderId: 'id1', outcome: 'attacker', defenderRank: Rank.Captain });
    expect(r.record.rank).toBe(Rank.Colonel);
    expect(r.state.pieces.map((p) => p.id)).not.toContain('id1');
    expect(r.state.pieces.find((p) => p.id === 'id0')).toMatchObject({ x: 4, y: 4 });
  });

  it('split removes both', () => {
    const s = stateWith([
      { owner: 0, rank: Rank.Spy, x: 4, y: 3 },
      { owner: 1, rank: Rank.Spy, x: 4, y: 4 },
      { owner: 0, rank: Rank.Flag, x: 0, y: 0 },
      { owner: 1, rank: Rank.Flag, x: 8, y: 7 },
      { owner: 1, rank: Rank.Private, x: 7, y: 7 },
    ]);
    const r = applyMove(s, 0, 'id0', { x: 4, y: 4 });
    if (typeof r === 'string') throw new Error(r);
    expect(r.state.pieces).toHaveLength(3);
  });

  it('capturing the flag wins', () => {
    const s = stateWith([
      { owner: 0, rank: Rank.Private, x: 4, y: 3 },
      { owner: 1, rank: Rank.Flag, x: 4, y: 4 },
      { owner: 0, rank: Rank.Flag, x: 0, y: 0 },
    ]);
    const r = applyMove(s, 0, 'id0', { x: 4, y: 4 });
    if (typeof r === 'string') throw new Error(r);
    expect(r.state).toMatchObject({ phase: 'finished', winner: 0, endReason: 'flag-captured' });
  });

  it('flag attacking flag wins for the attacker', () => {
    const s = stateWith([
      { owner: 0, rank: Rank.Flag, x: 4, y: 3 },
      { owner: 1, rank: Rank.Flag, x: 4, y: 4 },
    ]);
    const r = applyMove(s, 0, 'id0', { x: 4, y: 4 });
    if (typeof r === 'string') throw new Error(r);
    expect(r.state.winner).toBe(0);
  });

  it('a flag that attacks any other piece is lost and ends the game', () => {
    for (const player of [0, 1] as Player[]) {
      const enemy: Player = player === 0 ? 1 : 0;
      for (const { rank } of RANKS.filter((r) => r.rank !== Rank.Flag)) {
        const s = stateWith(
          [
            { owner: player, rank: Rank.Flag, x: 4, y: 3 },
            { owner: player, rank: Rank.Major, x: 0, y: 3 },
            { owner: enemy, rank, x: 4, y: 4 },
            { owner: enemy, rank: Rank.Flag, x: 8, y: 4 },
          ],
          player,
        );
        const r = applyMove(s, player, 'id0', { x: 4, y: 4 });
        if (typeof r === 'string') throw new Error(r);
        expect(r.state).toMatchObject({ phase: 'finished', winner: enemy, endReason: 'flag-captured' });
        expect(r.state.pieces.map((p) => p.id)).toEqual(['id1', 'id2', 'id3']);
      }
    }
  });

  it('flag on far row with no adjacent enemy wins at once', () => {
    const s = stateWith([
      { owner: 0, rank: Rank.Flag, x: 4, y: 6 },
      { owner: 1, rank: Rank.Flag, x: 0, y: 0 },
      { owner: 1, rank: Rank.Major, x: 8, y: 7 },
    ]);
    const r = applyMove(s, 0, 'id0', { x: 4, y: 7 });
    if (typeof r === 'string') throw new Error(r);
    expect(r.state).toMatchObject({ phase: 'finished', winner: 0, endReason: 'flag-reached-far-row' });
  });

  it('flag next to an enemy on far row must survive one enemy turn', () => {
    const s = stateWith([
      { owner: 0, rank: Rank.Flag, x: 4, y: 6 },
      { owner: 1, rank: Rank.Major, x: 5, y: 7 },
      { owner: 1, rank: Rank.Flag, x: 0, y: 0 },
      { owner: 0, rank: Rank.Private, x: 8, y: 2 },
    ]);
    const r1 = applyMove(s, 0, 'id0', { x: 4, y: 7 });
    if (typeof r1 === 'string') throw new Error(r1);
    expect(r1.state.phase).toBe('playing');
    expect(r1.state.pendingFlag).toEqual({ player: 0, pieceId: 'id0' });

    // Enemy does not challenge: flag wins.
    const ignore = applyMove(r1.state, 1, 'id2', { x: 1, y: 0 });
    if (typeof ignore === 'string') throw new Error(ignore);
    expect(ignore.state).toMatchObject({ phase: 'finished', winner: 0, endReason: 'flag-reached-far-row' });

    // Enemy challenges: flag captured.
    const take = applyMove(r1.state, 1, 'id1', { x: 4, y: 7 });
    if (typeof take === 'string') throw new Error(take);
    expect(take.state).toMatchObject({ phase: 'finished', winner: 1, endReason: 'flag-captured' });
  });

  it('play continues while the opponent can still move', () => {
    const s = stateWith([
      { owner: 0, rank: Rank.Major, x: 4, y: 3 },
      { owner: 1, rank: Rank.Flag, x: 0, y: 7 },
      { owner: 1, rank: Rank.Private, x: 1, y: 7 },
      { owner: 1, rank: Rank.Private, x: 0, y: 6 },
      { owner: 1, rank: Rank.Sergeant, x: 1, y: 6 },
      { owner: 1, rank: Rank.Captain, x: 2, y: 7 },
      { owner: 0, rank: Rank.Private, x: 2, y: 6 },
      { owner: 0, rank: Rank.Private, x: 3, y: 7 },
      { owner: 0, rank: Rank.Flag, x: 8, y: 0 },
    ]);
    // Player 1's pieces can all still challenge, so this is just a sanity check that play continues.
    const r = applyMove(s, 0, 'id0', { x: 4, y: 4 });
    if (typeof r === 'string') throw new Error(r);
    expect(r.state.phase).toBe('playing');
  });
});

describe('hidden information', () => {
  it('hides enemy ranks until the game ends', () => {
    const g = createGame([randomPlacement(0, seeded(5)), randomPlacement(1, seeded(6))]);
    const v0 = viewFor(g, 0);
    expect(v0.filter((p) => p.owner === 1).every((p) => p.rank === null)).toBe(true);
    expect(v0.filter((p) => p.owner === 0).every((p) => p.rank !== null)).toBe(true);
    const done = { ...g, phase: 'finished' as const };
    expect(viewFor(done, 0).every((p) => p.rank !== null)).toBe(true);
  });

  it('random full games always end legally', () => {
    for (let game = 0; game < 30; game++) {
      const rand = seeded(game * 7 + 1);
      let s = createGame([randomPlacement(0, rand), randomPlacement(1, rand)]);
      for (let i = 0; i < 3000 && s.phase === 'playing'; i++) {
        const mine = s.pieces.filter((p) => p.owner === s.turn);
        const options = mine.flatMap((p) =>
          [
            { x: p.x + 1, y: p.y },
            { x: p.x - 1, y: p.y },
            { x: p.x, y: p.y + 1 },
            { x: p.x, y: p.y - 1 },
          ].map((to) => ({ p, to })),
        );
        const legal = options.filter(({ p, to }) => typeof applyMove(s, s.turn, p.id, to) !== 'string');
        expect(legal.length).toBeGreaterThan(0);
        const pick = legal[Math.floor(rand() * legal.length)];
        const r = applyMove(s, s.turn, pick.p.id, pick.to);
        if (typeof r === 'string') throw new Error(r);
        s = r.state;
      }
      expect(['playing', 'finished']).toContain(s.phase);
    }
  });
});

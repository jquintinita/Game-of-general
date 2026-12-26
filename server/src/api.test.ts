import { describe, expect, it } from 'vitest';
import {
  CHAT_BURST,
  CHAT_KEEP,
  CHAT_MAX,
  CHAT_WINDOW_MS,
  MOVE_SECONDS,
  RECONNECT_SECONDS,
  SETUP_SECONDS,
  randomPlacement,
  type ApiResponse,
  type RoomView,
} from '@gog/shared';
import { GameApi } from './api.ts';
import { MemoryStore } from './store.ts';

function setup() {
  let clock = 1_000_000;
  const api = new GameApi(new MemoryStore(), () => clock);
  const call = async (body: object) => api.handle(body);
  const ok = async (body: object) => {
    const r = await call(body);
    if (!r.ok) throw new Error(r.error);
    return r;
  };
  return { api, call, ok, advance: (ms: number) => (clock += ms) };
}

type Session = { code: string; token: string };

async function startGame(t: ReturnType<typeof setup>) {
  const a = (await t.ok({ action: 'createRoom', name: 'Alice' })).session as Session;
  const b = (await t.ok({ action: 'joinRoom', code: a.code.toLowerCase(), name: 'Bob' })).session as Session;
  const va = (await t.ok({ action: 'poll', ...a })).view!;
  const vb = (await t.ok({ action: 'poll', ...b })).view!;
  expect(va.phase).toBe('setup');
  return { a, b, pa: va.you, pb: vb.you };
}

describe('game API', () => {
  it("gives the joiner the creator's map, and ignores unknown maps", async () => {
    const t = setup();
    const a = (await t.ok({ action: 'createRoom', name: 'Alice', map: 'intramuros' })).session as Session;
    const joined = await t.ok({ action: 'joinRoom', code: a.code, name: 'Bob', map: 'boracay' });
    expect(joined.view!.map).toBe('intramuros');
    expect((await t.ok({ action: 'poll', ...a })).view!.map).toBe('intramuros');
    const odd = await t.ok({ action: 'createRoom', name: 'Cara', map: '../etc' });
    expect(odd.view!.map).toBe('classic');
  });

  it('shows each quick-match player the map they chose', async () => {
    const t = setup();
    const a = (await t.ok({ action: 'quickMatch', name: 'Alice', map: 'mayon' })).session as Session;
    const joined = await t.ok({ action: 'quickMatch', name: 'Bob', map: 'boracay' });
    expect(joined.view).toMatchObject({ phase: 'setup', map: 'boracay' });
    expect((await t.ok({ action: 'poll', ...a })).view!.map).toBe('mayon');
    expect((await t.ok({ action: 'poll', ...(joined.session as Session) })).view!.map).toBe('boracay');
  });

  it('plays a whole game; enemy ranks never leak before the end', async () => {
    const t = setup();
    const { a, b, pa, pb } = await startGame(t);
    expect(pa).not.toBe(pb);

    const bad = await t.call({ action: 'submitSetup', ...a, placement: randomPlacement(pb) });
    expect(bad.ok).toBe(false);
    await t.ok({ action: 'submitSetup', ...a, placement: randomPlacement(pa) });
    const started = await t.ok({ action: 'submitSetup', ...b, placement: randomPlacement(pb) });
    expect(started.view!.phase).toBe('playing');

    const sessions = { [pa]: a, [pb]: b } as Record<number, Session>;
    const seenViews: RoomView[] = [];
    let view = started.view!;
    let rand = 7;
    const next = () => (rand = (rand * 1664525 + 1013904223) % 4294967296) / 4294967296;
    for (let i = 0; i < 2000 && view.phase === 'playing'; i++) {
      const me = sessions[view.turn];
      const mine = (await t.ok({ action: 'poll', ...me })).view!;
      seenViews.push(mine);
      const own = mine.pieces.filter((p) => p.owner === mine.you);
      const options = own.flatMap((p) =>
        [
          [1, 0],
          [-1, 0],
          [0, 1],
          [0, -1],
        ]
          .map(([dx, dy]) => ({ pieceId: p.id, to: { x: p.x + dx, y: p.y + dy } }))
          .filter(({ to }) => to.x >= 0 && to.x < 9 && to.y >= 0 && to.y < 8)
          .filter(({ to }) => !own.some((q) => q.x === to.x && q.y === to.y)),
      );
      const pick = options[Math.floor(next() * options.length)];
      view = (await t.ok({ action: 'move', ...me, ...pick })).view!;
      t.advance(500);
    }
    for (const v of seenViews) {
      expect(v.pieces.filter((p) => p.owner !== v.you).every((p) => p.rank === null)).toBe(true);
      // The move list names only your own pieces' ranks.
      for (const m of v.log) {
        if (m.player !== v.you) expect(m.rank).toBeNull();
        if (m.player === v.you && m.challenge) expect(m.challenge.defenderRank).toBeNull();
      }
      expect(JSON.stringify(v.lastMove ?? {})).not.toMatch(/rank/i);
    }
    expect(seenViews.at(-1)!.log.length).toBeGreaterThan(0);
    if (view.phase === 'playing') view = (await t.ok({ action: 'resign', ...a })).view!;
    expect(view.phase).toBe('finished');
    expect(view.pieces.every((p) => p.rank !== null)).toBe(true);
  });

  it('rejects wrong-turn moves, bad tokens and unknown rooms', async () => {
    const t = setup();
    const { a, b, pa, pb } = await startGame(t);
    await t.ok({ action: 'submitSetup', ...a, placement: randomPlacement(pa) });
    const v = (await t.ok({ action: 'submitSetup', ...b, placement: randomPlacement(pb) })).view!;
    const waiter = v.turn === pa ? b : a;
    const wv = (await t.ok({ action: 'poll', ...waiter })).view!;
    const p = wv.pieces.find((q) => q.owner === wv.you)!;
    const r = await t.call({
      action: 'move',
      ...waiter,
      pieceId: p.id,
      to: { x: p.x, y: p.y + (wv.you === 0 ? 1 : -1) },
    });
    expect(r).toMatchObject({ ok: false, error: 'Not your turn' });
    expect(await t.call({ action: 'poll', code: a.code, token: 'nope' })).toMatchObject({ ok: false, gone: true });
    expect(await t.call({ action: 'poll', code: 'ZZZZZZ', token: a.token })).toMatchObject({ ok: false, gone: true });
    expect(await t.call({ action: 'hack' })).toMatchObject({ ok: false });
  });

  it('poll returns nothing when unchanged', async () => {
    const t = setup();
    const { a } = await startGame(t);
    const v = (await t.ok({ action: 'poll', ...a })).view!;
    const again = (await t.ok({ action: 'poll', ...a, since: v.version })) as ApiResponse;
    expect(again).toEqual({ ok: true });
  });

  it('setup timer gives random layouts; move timer forfeits', async () => {
    const t = setup();
    const { a, b } = await startGame(t);
    // Both keep polling while the clock runs out, as real clients do.
    const wait = async (ms: number) => {
      for (let left = ms; left > 0; left -= 5000) {
        t.advance(Math.min(5000, left));
        await t.ok({ action: 'poll', ...b });
        await t.ok({ action: 'poll', ...a });
      }
    };
    await wait(SETUP_SECONDS * 1000 + 1);
    const v = (await t.ok({ action: 'poll', ...a })).view!;
    expect(v.phase).toBe('playing');
    expect(v.pieces).toHaveLength(42);
    await wait(MOVE_SECONDS * 1000 + 1);
    const end = (await t.ok({ action: 'poll', ...a })).view!;
    expect(end).toMatchObject({ phase: 'finished', endReason: 'timeout' });
    expect(end.winner).not.toBe(v.turn);
  });

  it('a player who stops polling forfeits', async () => {
    const t = setup();
    const { a } = await startGame(t);
    for (let s = 0; s <= RECONNECT_SECONDS + 5; s += 5) {
      t.advance(5000);
      await t.ok({ action: 'poll', ...a });
    }
    const v = (await t.ok({ action: 'poll', ...a })).view!;
    expect(v).toMatchObject({ phase: 'finished', endReason: 'abandoned', winner: v.you });
  });

  it('quick match pairs an online host and skips a stale one', async () => {
    const t = setup();
    const first = await t.ok({ action: 'quickMatch', name: 'A' });
    expect(first.view).toMatchObject({ phase: 'waiting', isPublic: true });
    const second = await t.ok({ action: 'quickMatch', name: 'B' });
    expect(second.session!.code).toBe(first.session!.code);
    expect(second.view!.phase).toBe('setup');

    const lonely = await t.ok({ action: 'quickMatch', name: 'C' });
    t.advance(30_000); // C closed the tab
    const late = await t.ok({ action: 'quickMatch', name: 'D' });
    expect(late.session!.code).not.toBe(lonely.session!.code);
    expect(late.view!.phase).toBe('waiting');
  });

  it('draw, rematch and leave', async () => {
    const t = setup();
    const { a, b, pa, pb } = await startGame(t);
    await t.ok({ action: 'submitSetup', ...a, placement: randomPlacement(pa) });
    await t.ok({ action: 'submitSetup', ...b, placement: randomPlacement(pb) });
    await t.ok({ action: 'offerDraw', ...a });
    const d = (await t.ok({ action: 'respondDraw', ...b, accept: true })).view!;
    expect(d).toMatchObject({ phase: 'finished', endReason: 'draw-agreed', winner: null });
    await t.ok({ action: 'rematch', ...a });
    const r = (await t.ok({ action: 'rematch', ...b })).view!;
    expect(r.phase).toBe('setup');
    const left = (await t.ok({ action: 'leave', ...b })).view!;
    expect(left).toMatchObject({ phase: 'finished', endReason: 'abandoned', winner: pa });
  });

  it('chat reaches both players as clean text, and only while two are in the room', async () => {
    const t = setup();
    const host = (await t.ok({ action: 'createRoom', name: 'Alice' })).session as Session;
    expect(await t.call({ action: 'chat', ...host, text: 'hello?' })).toMatchObject({ ok: false });

    const { a, b, pa, pb } = await startGame(t);
    const before = (await t.ok({ action: 'poll', ...b })).view!.version;
    await t.ok({ action: 'chat', ...a, text: '  Good\n luck\u202E <b>!</b> ' });
    const seen = (await t.ok({ action: 'poll', ...b, since: before })).view!;
    expect(seen.chat).toMatchObject([{ id: 1, player: pa, text: 'Good luck <b>!</b>' }]);
    await t.ok({ action: 'chat', ...b, text: '👍'.repeat(500) });
    const both = (await t.ok({ action: 'poll', ...a })).view!.chat;
    expect(both.map((m) => [m.id, m.player])).toEqual([
      [1, pa],
      [2, pb],
    ]);
    expect(Array.from(both[1].text)).toHaveLength(CHAT_MAX);
    for (const text of ['', '   ', '\u200B\u200D', 42]) {
      expect(await t.call({ action: 'chat', ...a, text })).toMatchObject({ ok: false });
    }
    expect(await t.call({ action: 'chat', code: a.code, token: 'nope', text: 'hi' })).toMatchObject({ gone: true });
  });

  it('limits how fast one player can chat, and keeps only the latest messages', async () => {
    const t = setup();
    const { a, b } = await startGame(t);
    for (let i = 0; i < CHAT_BURST; i++) await t.ok({ action: 'chat', ...a, text: `m${i}` });
    expect(await t.call({ action: 'chat', ...a, text: 'more' })).toMatchObject({ ok: false });
    await t.ok({ action: 'chat', ...b, text: 'my turn to talk' });
    t.advance(CHAT_WINDOW_MS);
    for (let i = 0; i < CHAT_KEEP; i++) {
      t.advance(CHAT_WINDOW_MS / CHAT_BURST + 1);
      await t.ok({ action: 'chat', ...a, text: `n${i}` });
      await t.ok({ action: 'poll', ...b });
    }
    const chat = (await t.ok({ action: 'poll', ...b })).view!.chat;
    expect(chat).toHaveLength(CHAT_KEEP);
    expect(chat.at(-1)).toMatchObject({ id: CHAT_BURST + 1 + CHAT_KEEP, text: `n${CHAT_KEEP - 1}` });
  });
});

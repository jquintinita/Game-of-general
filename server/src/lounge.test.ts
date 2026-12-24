import { describe, expect, it } from 'vitest';
import { CHAT_WINDOW_MS, INVITE_MS, LOBBY_BURST, LOBBY_KEEP, REPORTS_TO_BLOCK, type LobbyView } from '@gog/shared';
import { GameApi } from './api.ts';
import { MemoryStore } from './store.ts';

function setup() {
  let clock = 1_000_000;
  const store = new MemoryStore();
  let commands = 0;
  for (const name of ['hgetall', 'hset', 'hdel', 'mget', 'set', 'setNX', 'del'] as const) {
    const real = (store[name] as (...a: unknown[]) => unknown).bind(store);
    (store as any)[name] = (...a: unknown[]) => (commands++, real(...a));
  }
  const api = new GameApi(store, () => clock);
  const player = (name: string, connection = name) => {
    const me = { key: `secret-key-of-${name}-0123456789`, name };
    const call = (action: string, extra: object = {}) => api.handle({ action, ...me, ...extra }, connection);
    const ok = async (action: string, extra: object = {}) => {
      const r = await call(action, extra);
      if (!r.ok) throw new Error(r.error);
      return r;
    };
    const poll = async (room?: string): Promise<LobbyView> => (await ok('lobbyPoll', { room })).lobby!;
    return { ...me, call, ok, poll };
  };
  return { api, player, advance: (ms: number) => (clock += ms), commands: () => commands };
}

describe('public lobby', () => {
  it('shows who is here, without secrets, and drops them when they leave or vanish', async () => {
    const t = setup();
    const [a, b, c] = [t.player('Alice'), t.player('Bob'), t.player('gago')];
    await a.poll();
    await b.poll();
    const view = await c.poll();
    expect(view.players.map((p) => p.name)).toEqual(['Soldier', 'Alice', 'Bob']);
    expect(view.players[0].id).toBe(view.you);
    expect(JSON.stringify(view)).not.toContain('secret-key');
    await b.ok('lobbyLeave');
    t.advance(60_000);
    await c.poll();
    t.advance(15_000);
    expect((await c.poll()).players).toHaveLength(1);
  });

  it('passes on clean messages, limits them, and keeps only the latest', async () => {
    const t = setup();
    const [a, b] = [t.player('Alice'), t.player('Bob')];
    await a.ok('lobbyChat', { text: ' laro\n tayo, putangina www.evil.example ' });
    const seen = (await b.poll()).messages;
    expect(seen).toMatchObject([{ name: 'Alice', text: 'laro tayo, ********* [link]' }]);
    expect(Object.keys(seen[0]).sort()).toEqual(['at', 'from', 'id', 'name', 'text']);
    expect(await a.call('lobbyChat', { text: '  ' })).toMatchObject({ ok: false });
    for (let i = 1; i < LOBBY_BURST; i++) await a.ok('lobbyChat', { text: `m${i}` });
    expect(await a.call('lobbyChat', { text: 'more' })).toMatchObject({ ok: false });
    for (let i = 0; i < LOBBY_KEEP + 5; i++) {
      t.advance(CHAT_WINDOW_MS);
      await b.ok('lobbyChat', { text: `n${i}` });
    }
    const last = (await b.poll()).messages;
    expect(last).toHaveLength(LOBBY_KEEP);
    expect(last.at(-1)!.text).toBe(`n${LOBBY_KEEP + 4}`);
  });

  it('an accepted invite starts a game on the sender’s map; room codes stay private', async () => {
    const t = setup();
    const [a, b, c] = [t.player('Alice'), t.player('Bob'), t.player('Cara')];
    await a.poll();
    const bob = (await b.poll()).you;
    const sent = await a.ok('lobbyInvite', { to: bob, map: 'mayon' });
    const room = sent.session!;
    expect(sent.view).toMatchObject({ phase: 'waiting', map: 'mayon', isPublic: false });
    expect(sent.lobby!.sent).toEqual([{ to: bob, name: 'Bob', declined: false }]);

    const got = await b.poll();
    expect(got.invites).toMatchObject([{ from: { name: 'Alice' }, map: 'mayon', msLeft: INVITE_MS }]);
    expect((await c.poll()).invites).toEqual([]);
    for (const v of [got, await c.poll(), await a.poll(room.code)]) expect(JSON.stringify(v)).not.toContain(room.code);
    expect(await a.call('lobbyInvite', { to: bob, ...room })).toMatchObject({ ok: false });
    // Nobody else can use it.
    expect(await c.call('lobbyAnswer', { from: got.invites[0].from.id, accept: true })).toMatchObject({ ok: false });

    const joined = await b.ok('lobbyAnswer', { from: got.invites[0].from.id, accept: true });
    expect(joined.session!.code).toBe(room.code);
    expect(joined.view).toMatchObject({ phase: 'setup', map: 'mayon' });
    expect((await t.api.handle({ action: 'poll', ...room })) as object).toMatchObject({ view: { phase: 'setup' } });
    expect((await c.poll()).players.map((p) => p.name)).not.toContain('Bob');
  });

  it('uses the private room you already wait in, for several people', async () => {
    const t = setup();
    const [a, b, c] = [t.player('Alice'), t.player('Bob'), t.player('Cara')];
    const room = (await t.api.handle({ action: 'createRoom', name: 'Alice', map: 'boracay' })) as any;
    const [bob, cara] = [(await b.poll()).you, (await c.poll()).you];
    const first = await a.ok('lobbyInvite', { to: bob, ...room.session });
    expect(first.session).toBeUndefined();
    await a.ok('lobbyInvite', { to: cara, ...room.session });
    const from = first.lobby!.you;
    await b.ok('lobbyAnswer', { from, accept: false });
    expect((await b.poll()).invites).toEqual([]);
    expect((await a.poll(room.session.code)).sent.find((s) => s.to === bob)!.declined).toBe(true);
    expect(await a.call('lobbyInvite', { to: bob, ...room.session })).toMatchObject({ ok: false });
    expect((await c.ok('lobbyAnswer', { from, accept: true })).view).toMatchObject({ phase: 'setup', map: 'boracay' });
  });

  it('an invite ends when its sender leaves the room, or after a minute', async () => {
    const t = setup();
    const [a, b] = [t.player('Alice'), t.player('Bob')];
    const bob = (await b.poll()).you;
    const { session, lobby } = await a.ok('lobbyInvite', { to: bob });
    await a.poll(); // sent before the invite, arriving after it
    expect((await b.poll()).invites).toHaveLength(1);
    t.advance(6000);
    await a.poll(); // no longer waiting
    expect((await b.poll()).invites).toEqual([]);
    expect(await b.call('lobbyAnswer', { from: lobby!.you, accept: true })).toMatchObject({ ok: false });
    expect(await a.call('lobbyInvite', { to: bob })).toMatchObject({ ok: false }); // too soon
    await a.poll(session!.code);
    expect((await b.poll()).invites).toHaveLength(1);
    t.advance(INVITE_MS + 1);
    await a.poll(session!.code);
    expect((await b.poll()).invites).toEqual([]);
  });

  it('reports from several connections hide and block a player; one person alone cannot', async () => {
    const t = setup();
    const bad = t.player('Troll');
    await bad.ok('lobbyChat', { text: 'nasty' });
    const player = (await bad.poll()).you;
    for (let i = 0; i < REPORTS_TO_BLOCK + 1; i++) await t.player(`Tab${i}`, 'one home').ok('lobbyReport', { player });
    expect((await t.player('Eve').poll()).messages).toHaveLength(1);
    for (let i = 1; i < REPORTS_TO_BLOCK; i++) await t.player(`R${i}`).ok('lobbyReport', { player });
    const eve = await t.player('Eve').poll();
    expect(eve.messages).toEqual([]);
    expect(eve.players.map((p) => p.name)).not.toContain('Troll');
    expect((await bad.poll()).blocked).toBe(true);
    // A new name from the same connection is still blocked.
    expect(await t.player('Troll2', 'Troll').call('lobbyChat', { text: 'back' })).toMatchObject({ ok: false });
    t.advance(CHAT_WINDOW_MS);
    await t.player('Eve').ok('lobbyChat', { text: 'peace' });
  });

  it('costs few storage commands', async () => {
    const t = setup();
    const all = Array.from({ length: 5 }, (_, i) => t.player(`P${i}`));
    for (const p of all) await p.poll();
    const before = t.commands();
    for (let s = 0; s < 60; s += 4) {
      t.advance(4000);
      for (const p of all) await p.poll();
    }
    // 75 polls: one shared read every 4 s, and each player written about twice a minute.
    expect(t.commands() - before).toBeLessThanOrEqual(15 + 5 * 3);
  });
});

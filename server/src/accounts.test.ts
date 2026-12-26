import { createSign, generateKeyPairSync } from 'node:crypto';
import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import {
  EARLY_MOVES,
  PAIR_LIMIT,
  RECONNECT_SECONDS,
  START_RATING,
  randomPlacement,
  type AccountView,
  type AvatarId,
  type MapId,
} from '@gog/shared';
import { Accounts } from './accounts.ts';
import { GameApi } from './api.ts';
import { memoryDb, postgresDb, type Db } from './db.ts';
import { googleVerifier } from './google.ts';
import { apiHandler } from './http.ts';
import { MemoryStore } from './store.ts';

let db: Db;
beforeAll(async () => {
  // Set TEST_DATABASE_URL to an empty Postgres to run the same tests through the real driver.
  db = process.env.TEST_DATABASE_URL ? postgresDb(process.env.TEST_DATABASE_URL) : await memoryDb();
  await db.query('select 1');
}, 30_000);

async function setup() {
  await db.query('delete from matches');
  await db.query('delete from players');
  let clock = Date.parse('2027-01-01T00:00:00Z');
  const store = new MemoryStore();
  const broken = { on: false };
  const flaky: Db = {
    query: (...a) => db.query(...a),
    tx: (fn) => (broken.on ? Promise.reject(new Error('database down')) : db.tx(fn)),
  };
  const accounts = new Accounts(
    flaky,
    async (c) => (c.startsWith('bad') ? null : c.split('#')[0]),
    'dev',
    store,
    () => clock,
  );
  const api = new GameApi(store, () => clock, accounts);
  let n = 0;
  const signIn = async (who: string, name = who) => {
    const r = await accounts.handle({ action: 'signIn', credential: `${who}#${n++}`, name }, null);
    if (!r.response.ok) throw new Error(r.response.error);
    return r.session!;
  };
  const me = async (session: string) => {
    const r = await accounts.handle({ action: 'account' }, session);
    return (r.response as { account: AccountView | null }).account;
  };
  const ok = async (body: object, session: string | null = null) => {
    const r = await api.handle(body, '', session);
    if (!r.ok) throw new Error(r.error);
    return r;
  };
  /** Pairs two players in a ranked game and starts it. */
  const start = async (a: string, b: string) => {
    const sa = (await ok({ action: 'rankedMatch' }, a)).session!;
    const sb = (await ok({ action: 'rankedMatch' }, b)).session!;
    expect(sb.code).toBe(sa.code);
    await ok({ action: 'submitSetup', ...sa, placement: randomPlacement(0) });
    await ok({ action: 'submitSetup', ...sb, placement: randomPlacement(1) });
    return { sa, sb };
  };
  return { accounts, api, signIn, me, ok, start, broken, store, advance: (ms: number) => (clock += ms) };
}

describe('accounts', () => {
  it('signs in, keeps names unique, renames and signs out', async () => {
    const t = await setup();
    const a = await t.signIn('g1', 'Maria');
    const b = await t.signIn('g2', 'maria');
    expect(await t.me(a)).toMatchObject({ name: 'Maria', rating: START_RATING, place: null, recent: [] });
    const nameB = (await t.me(b))!.name;
    expect(nameB).toMatch(/^maria\d+$/);
    // The same Google account comes back to the same player, whatever name it asks for.
    expect((await t.me(await t.signIn('g1', 'Other')))!.name).toBe('Maria');

    const rename = async (s: string | null, name: string) =>
      (await t.accounts.handle({ action: 'rename', name }, s)).response;
    expect((await rename(b, 'MARIA')).ok).toBe(false);
    expect((await rename(b, 'ab')).ok).toBe(false);
    expect((await rename(null, 'Pedro')).ok).toBe(false);
    expect(await rename(b, 'Pedro')).toMatchObject({ ok: true, account: { name: 'Pedro' } });

    await t.accounts.handle({ action: 'signOut' }, a);
    expect(await t.me(a)).toBeNull();
    expect(await t.me(b)).not.toBeNull();
    t.advance(61 * 24 * 60 * 60 * 1000);
    expect(await t.me(b)).toBeNull();
  });

  it('keeps the commander a player chooses', async () => {
    const t = await setup();
    const a = await t.signIn('g1', 'Maria');
    expect(await t.me(a)).toMatchObject({ avatar: 'army' });
    const pick = async (s: string | null, avatar: string) =>
      (await t.accounts.handle({ action: 'setAvatar', avatar: avatar as AvatarId }, s)).response;
    expect(await pick(a, 'navy')).toMatchObject({ ok: true, account: { avatar: 'navy' } });
    expect((await pick(a, '../secret')).ok).toBe(false);
    expect((await pick(null, 'marines')).ok).toBe(false);
    expect(await t.me(a)).toMatchObject({ avatar: 'navy' });
  });

  it('keeps the lobby map a player chooses', async () => {
    const t = await setup();
    const a = await t.signIn('g1', 'Maria');
    expect(await t.me(a)).toMatchObject({ lobbyMap: 'classic' });
    const pick = async (s: string | null, map: string) =>
      (await t.accounts.handle({ action: 'setLobbyMap', map: map as MapId }, s)).response;
    expect(await pick(a, 'boracay')).toMatchObject({ ok: true, account: { lobbyMap: 'boracay' } });
    expect((await pick(a, '../secret')).ok).toBe(false);
    expect((await pick(null, 'mayon')).ok).toBe(false);
    expect(await t.me(a)).toMatchObject({ lobbyMap: 'boracay' });
  });

  it('refuses bad and reused sign-in tokens', async () => {
    const t = await setup();
    const go = (credential: string) => t.accounts.handle({ action: 'signIn', credential, name: 'Ana' }, null);
    expect((await go('bad')).response.ok).toBe(false);
    expect((await go('g1#x')).response.ok).toBe(true);
    expect((await go('g1#x')).response.ok).toBe(false);
  });

  it('deleting an account removes the player but keeps the opponent’s record', async () => {
    const t = await setup();
    const [a, b] = [await t.signIn('g1', 'Ana'), await t.signIn('g2', 'Ben')];
    const { sa } = await t.start(a, b);
    await t.ok({ action: 'resign', ...sa });
    const gone = await t.accounts.handle({ action: 'deleteAccount' }, a);
    expect(gone).toMatchObject({ response: { ok: true }, session: null });
    expect(await t.me(a)).toBeNull();
    expect((await t.me(b))!.recent[0]).toMatchObject({ opponent: 'Deleted player', result: 'win', change: 16 });
  });
});

describe('ranked games', () => {
  it('needs an account', async () => {
    const t = await setup();
    expect(await t.api.handle({ action: 'rankedMatch' })).toMatchObject({ ok: false });
    expect(await new GameApi(new MemoryStore()).handle({ action: 'rankedMatch' })).toMatchObject({ ok: false });
  });

  it('moves points once, saves the moves, and shows them on the leaderboard', async () => {
    const t = await setup();
    const [a, b] = [await t.signIn('g1', 'Ana'), await t.signIn('g2', 'Ben')];
    const { sa, sb } = await t.start(a, b);
    const mover = (await t.ok({ action: 'poll', ...sa })).view!;
    expect(mover).toMatchObject({ ranked: true, ratingChange: null, seats: [{ rating: 1200 }, { rating: 1200 }] });
    expect(JSON.stringify(mover)).not.toContain('account');

    const lost = (await t.ok({ action: 'resign', ...sa })).view!;
    expect(lost.ratingChange).toEqual({ before: 1200, after: 1184, counted: true, blockedUntil: expect.any(Number) });
    const won = (await t.ok({ action: 'poll', ...sb })).view!;
    expect(won.ratingChange).toEqual({ before: 1200, after: 1216, counted: true, blockedUntil: null });
    await t.ok({ action: 'poll', ...sa });
    expect((await t.api.handle({ action: 'rematch', ...sa })).ok).toBe(false);

    expect(await t.me(b)).toMatchObject({ rating: 1216, wins: 1, losses: 0, place: 1 });
    expect(await t.me(a)).toMatchObject({
      rating: 1184,
      losses: 1,
      place: 2,
      recent: [{ opponent: 'Ben', result: 'loss', endReason: 'resigned', change: -16, counted: true }],
    });
    const board = (await t.accounts.handle({ action: 'leaderboard' }, a)).response;
    expect(board).toMatchObject({
      leaderboard: [
        { name: 'Ben', place: 1, you: false },
        { name: 'Ana', you: true },
      ],
    });
    const [row] = await db.query('select setups, moves from matches');
    expect(row.setups[0]).toHaveLength(21);
  });

  it('counts leaving as a loss', async () => {
    const t = await setup();
    const [a, b] = [await t.signIn('g1', 'Ana'), await t.signIn('g2', 'Ben')];
    const { sb } = await t.start(a, b);
    // Who starts is random. Ben moves if it is his turn, so that only Ana can run out of time.
    const view = (await t.ok({ action: 'poll', ...sb })).view!;
    if (view.turn === view.you) {
      const taken = new Set(view.pieces.map((p) => `${p.x},${p.y}`));
      const piece = view.pieces.find((p) => p.owner === view.you && !taken.has(`${p.x},${p.y - 1}`) && p.y > 0)!;
      await t.ok({ action: 'move', ...sb, pieceId: piece.id, to: { x: piece.x, y: piece.y - 1 } });
    }
    for (let i = 0; i <= RECONNECT_SECONDS; i += 5) {
      t.advance(5000);
      await t.ok({ action: 'poll', ...sb });
    }
    expect(await t.me(a)).toMatchObject({ rating: 1184, losses: 1 });
    expect(await t.me(b)).toMatchObject({ rating: 1216, wins: 1 });
  });

  it('saves the result later if the database was down', async () => {
    const t = await setup();
    const [a, b] = [await t.signIn('g1', 'Ana'), await t.signIn('g2', 'Ben')];
    const { sa, sb } = await t.start(a, b);
    t.broken.on = true;
    expect((await t.ok({ action: 'resign', ...sa })).view!).toMatchObject({ phase: 'finished', ratingChange: null });
    t.broken.on = false;
    expect((await t.ok({ action: 'poll', ...sb })).view!.ratingChange?.after).toBe(1216);
    expect(await t.me(b)).toMatchObject({ rating: 1216, wins: 1 });
  });

  it('keeps early quitters out of ranked games, longer each time', async () => {
    const t = await setup();
    const [a, b, c] = [await t.signIn('g1', 'Ana'), await t.signIn('g2', 'Ben'), await t.signIn('g3', 'Cara')];
    const MINUTE = 60_000;
    for (const [i, minutes] of [5, 30, 24 * 60, 24 * 60].entries()) {
      const { sa, sb } = await t.start(a, i % 2 ? b : c);
      const end = (await t.ok({ action: 'resign', ...sa })).view!;
      const until = end.ratingChange!.blockedUntil!;
      expect((await t.me(a))!.blockedUntil).toBe(until);
      expect((await t.ok({ action: 'poll', ...sb })).view!.ratingChange!.blockedUntil).toBeNull();
      const refused = await t.api.handle({ action: 'rankedMatch' }, '', a);
      expect(refused).toMatchObject({ ok: false, gone: true });
      t.advance(minutes * MINUTE - 1000);
      expect((await t.api.handle({ action: 'rankedMatch' }, '', a)).ok).toBe(false);
      t.advance(1000);
      expect((await t.me(a))!.blockedUntil).toBeNull();
    }
    // A week without early quits, and it starts again at 5 minutes.
    t.advance(8 * 24 * 60 * MINUTE);
    const { sa } = await t.start(a, b);
    const early = (await t.ok({ action: 'resign', ...sa })).view!;
    expect(await t.api.handle({ action: 'rankedMatch' }, '', a)).toMatchObject({
      error: 'You quit a ranked game early. Play ranked again in 5 minutes.',
    });
    expect(early.ratingChange!.after).toBeLessThan(early.ratingChange!.before);
  });

  it('does not block resigning after both players made 10 moves', async () => {
    const t = await setup();
    const [a, b] = [await t.signIn('g1', 'Ana'), await t.signIn('g2', 'Ben')];
    const { sa } = await t.start(a, b);
    const key = `gog:room:${sa.code}`;
    const room = JSON.parse((await t.store.mget([key]))[0]!);
    const move = { player: 0, pieceId: 'x', from: { x: 0, y: 0 }, to: { x: 0, y: 1 } };
    room.game.history = Array(EARLY_MOVES).fill(move);
    await t.store.set(key, JSON.stringify(room), 1000);
    const end = (await t.ok({ action: 'resign', ...sa })).view!;
    expect(end.ratingChange).toMatchObject({ after: 1184, blockedUntil: null });
  });

  it('stops counting after the daily limit for the same two players', async () => {
    const t = await setup();
    const [a, b] = [await t.signIn('g1', 'Ana'), await t.signIn('g2', 'Ben')];
    for (let i = 0; i <= PAIR_LIMIT; i++) {
      const { sa } = await t.start(a, b);
      const end = (await t.ok({ action: 'resign', ...sa })).view!;
      expect(end.ratingChange!.counted).toBe(i < PAIR_LIMIT);
      await db.query('update players set blocked_until = null');
    }
    expect(await t.me(b)).toMatchObject({ wins: PAIR_LIMIT });
    t.advance(25 * 60 * 60 * 1000);
    const { sa } = await t.start(a, b);
    expect((await t.ok({ action: 'resign', ...sa })).view!.ratingChange!.counted).toBe(true);
  });

  it('prefers close points, widens with time, and never pairs a player with themselves', async () => {
    const t = await setup();
    const [a, b, c] = [await t.signIn('g1', 'Ana'), await t.signIn('g2', 'Ben'), await t.signIn('g3', 'Cara')];
    await db.query(`update players set rating = 1600 where name = 'Ana'`);
    await db.query(`update players set rating = 1250 where name = 'Cara'`);
    const sa = (await t.ok({ action: 'rankedMatch', map: 'mayon' }, a)).session!;
    // A second tab of the same player waits too, and does not join its own room.
    expect((await t.ok({ action: 'rankedMatch' }, a)).view!.phase).toBe('waiting');
    const again = (await t.ok({ action: 'rankedMatch', ...sa }, a)).view!;
    expect(again).toMatchObject({ phase: 'waiting', code: sa.code });
    const sb = (await t.ok({ action: 'rankedMatch' }, b)).session!;
    expect(sb.code).not.toBe(sa.code);
    // Nobody can take a ranked seat with the code.
    expect((await t.api.handle({ action: 'joinRoom', code: sb.code, name: 'X' })).ok).toBe(false);

    const vc = (await t.ok({ action: 'rankedMatch' }, c)).view!;
    expect(vc.code).toBe(sb.code);
    // Ben's own request finds the game that started without him.
    expect((await t.ok({ action: 'rankedMatch', ...sb }, b)).view!).toMatchObject({ phase: 'setup', code: sb.code });

    const d = await t.signIn('g4', 'Dan');
    let sd = (await t.ok({ action: 'rankedMatch', map: 'banaue' }, d)).session!;
    for (let i = 0; i < 6; i++) {
      t.advance(4000);
      await t.ok({ action: 'poll', ...sa });
      const r = await t.ok({ action: 'rankedMatch', ...sd }, d);
      if (r.session) sd = r.session;
    }
    expect(sd.code).toBe(sa.code);
    // Each sees the map they chose, also Dan, who left his own waiting room for this one.
    expect((await t.ok({ action: 'poll', ...sa })).view!).toMatchObject({ phase: 'setup', map: 'mayon' });
    expect((await t.ok({ action: 'poll', ...sd })).view!.map).toBe('banaue');
    expect(await t.store.hgetall('gog:ranked')).toEqual({});
  });
});

describe('account cookie', () => {
  let close = () => {};
  afterAll(() => close());

  it('is hidden from scripts and refused from other sites', async () => {
    const t = await setup();
    const server = createServer(apiHandler(t.api, t.accounts)).listen(0);
    close = () => server.close();
    const url = `http://localhost:${(server.address() as AddressInfo).port}/`;
    const post = (body: object, headers = {}) => fetch(url, { method: 'POST', body: JSON.stringify(body), headers });
    const signIn = { action: 'signIn', credential: 'g1#http', name: 'Ana' };
    expect((await post(signIn, { 'sec-fetch-site': 'cross-site' })).status).toBe(403);
    const res = await post(signIn);
    const cookie = res.headers.get('set-cookie')!;
    expect(cookie).toMatch(/HttpOnly; SameSite=Lax/);
    expect(await res.text()).not.toContain(cookie.split(/[=;]/)[1]);
    const mine = await (await post({ action: 'account' }, { cookie: cookie.split(';')[0] })).json();
    expect(mine).toMatchObject({ ok: true, clientId: 'dev', account: { name: 'Ana' } });
    const out = await post({ action: 'signOut' }, { cookie: cookie.split(';')[0] });
    expect(out.headers.get('set-cookie')).toContain('Max-Age=0');
  });
});

describe('Google token check', () => {
  const { publicKey, privateKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
  const jwk = { ...publicKey.export({ format: 'jwk' }), kid: 'k1' };
  const now = 1_800_000_000_000;
  const good = {
    iss: 'https://accounts.google.com',
    aud: 'client',
    sub: '42',
    iat: now / 1000,
    exp: now / 1000 + 3600,
  };
  const token = (claims: object, header: object = { alg: 'RS256', kid: 'k1' }) => {
    const part = (o: object) => Buffer.from(JSON.stringify(o)).toString('base64url');
    const text = `${part(header)}.${part(claims)}`;
    return `${text}.${createSign('RSA-SHA256').update(text).sign(privateKey, 'base64url')}`;
  };

  it('accepts only a fresh, signed token made for this site', async () => {
    const check = googleVerifier(
      'client',
      async () => [jwk],
      () => now,
    );
    expect(await check(token(good))).toBe('42');
    expect(await check(token({ ...good, aud: 'someone-else' }))).toBeNull();
    expect(await check(token({ ...good, iss: 'https://evil.example' }))).toBeNull();
    expect(await check(token({ ...good, exp: now / 1000 - 1 }))).toBeNull();
    expect(await check(token(good, { alg: 'none', kid: 'k1' }))).toBeNull();
    expect(await check(token(good, { alg: 'RS256', kid: 'other' }))).toBeNull();
    const [head, , signature] = token(good).split('.');
    const forged = Buffer.from(JSON.stringify({ ...good, sub: '1' })).toString('base64url');
    expect(await check(`${head}.${forged}.${signature}`)).toBeNull();
    expect(await check('nonsense')).toBeNull();
  });
});

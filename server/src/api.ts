import { randomUUID } from 'node:crypto';
import {
  Room as R,
  cleanAvatar,
  cleanMap,
  matchWindow,
  waitText,
  type ApiRequest,
  type ApiResponse,
  type AvatarId,
  type MapId,
  type Player,
} from '@gog/shared';
import type { Accounts, Player as Account } from './accounts.ts';
import { ApiError } from './error.ts';
import { Lounge, type Visitor } from './lounge.ts';
import type { Store } from './store.ts';

/** Rooms expire two hours after their last change. */
const ROOM_TTL = 2 * 60 * 60;
/** Write a player's "last seen" at most this often, to keep Redis commands low. */
const SEEN_WRITE_MS = 4000;
const QUEUE_KEY = 'gog:queue';
/** Players waiting for a ranked game: account id to their waiting room. */
const RANKED_KEY = 'gog:ranked';
/** A waiting player must have been seen this recently to be given an opponent. */
const WAITING_MS = 8000;

interface Waiting {
  code: string;
  rating: number;
  since: number;
}

const roomKey = (code: string) => `gog:room:${code}`;
const seenKey = (code: string, p: Player) => `gog:seen:${code}:${p}`;
const lockKey = (key: string) => `${key}:lock`;

/**
 * The arbiter. Stateless between requests: each one loads the room from the store, applies
 * the action with the room locked, saves it, and answers with that player's filtered view.
 */
export class GameApi {
  private readonly lounge: Lounge;

  constructor(
    private readonly store: Store,
    private readonly now: () => number = Date.now,
    /** Missing when the server has no accounts: ranked games are then off. */
    private readonly accounts: Accounts | null = null,
  ) {
    this.lounge = new Lounge(store, now);
  }

  /**
   * `connection` tells callers apart for the public chat's limits; it is not an identity.
   * `session` is the secret from the account cookie, if any.
   */
  async handle(input: unknown, connection = '', session: string | null = null): Promise<ApiResponse> {
    try {
      return await this.dispatch(parseRequest(input), connection, session);
    } catch (e) {
      if (e instanceof ApiError) return { ok: false, error: e.message, ...(e.gone ? { gone: true } : {}) };
      console.error(e);
      return { ok: false, error: 'Server error, please try again' };
    }
  }

  private async dispatch(req: ApiRequest, connection: string, session: string | null): Promise<ApiResponse> {
    switch (req.action) {
      case 'createRoom':
        return this.create(req.name, false, req.map, req.avatar);
      case 'quickMatch':
        return this.quickMatch(req.name, req.map, req.avatar);
      case 'rankedMatch':
        return this.rankedMatch(await this.accounts?.player(session), req.map, req.avatar, req.code, req.token);
      case 'joinRoom':
        return this.join(req.code, req.name, req.avatar);
      case 'poll':
        return this.poll(req.code, req.token, req.since);
      case 'submitSetup':
        return this.act(req.code, req.token, (room, p, now) => R.submitSetup(room, p, req.placement, now));
      case 'move':
        return this.act(req.code, req.token, (room, p, now) => R.move(room, p, req.pieceId, req.to, now));
      case 'resign':
        return this.act(req.code, req.token, (room, p) => R.resignGame(room, p));
      case 'offerDraw':
        return this.act(req.code, req.token, (room, p) => R.offerDraw(room, p));
      case 'respondDraw':
        return this.act(req.code, req.token, (room, p) => R.respondDraw(room, p, req.accept));
      case 'chat':
        return this.act(req.code, req.token, (room, p, now) => R.sendChat(room, p, req.text, now));
      case 'rematch':
        return this.act(req.code, req.token, (room, p, now) => R.requestRematch(room, p, now));
      case 'leave':
        return this.act(req.code, req.token, (room, p, now) => (R.leave(room, p, now), null));
      case 'lobbyPoll':
        return { ok: true, lobby: await this.lounge.poll({ ...req, connection }, req.room) };
      case 'lobbyChat':
        return { ok: true, lobby: await this.lounge.say({ ...req, connection }, req.text) };
      case 'lobbyInvite':
        return this.invite({ ...req, connection }, req.to, req.map, req.code, req.token);
      case 'lobbyAnswer':
        return this.answerInvite({ ...req, connection }, req.from, req.accept);
      case 'lobbyReport':
        return { ok: true, lobby: await this.lounge.report({ ...req, connection }, req.player) };
      case 'lobbyLeave':
        await this.lounge.leave(req.key);
        return { ok: true };
    }
  }

  /** Asks someone in the lobby to join the sender's waiting room, making that room if there is none. */
  private async invite(who: Visitor, to: string, map?: MapId, code?: string, token?: string): Promise<ApiResponse> {
    await this.lounge.checkInvite(who, to);
    let room = code ? await this.load(code) : null;
    if (room && (room.phase !== 'waiting' || room.isPublic || R.seatOfToken(room, String(token)) === null)) room = null;
    if (room) return { ok: true, lobby: await this.lounge.invite(who, to, room.code, cleanMap(room.map)) };
    const made = await this.create(who.name, false, map, who.avatar);
    if (!made.ok) return made;
    return { ...made, lobby: await this.lounge.invite(who, to, made.session!.code, made.view!.map) };
  }

  private async answerInvite(who: Visitor, from: string, accept: boolean): Promise<ApiResponse> {
    if (!accept) return { ok: true, lobby: await this.lounge.decline(who, from) };
    const code = await this.lounge.takeInvite(who, from);
    const [room, seen] = await Promise.all([this.load(code), this.seen(code)]);
    const host = room?.seats.findIndex((s) => s !== null) ?? -1;
    // A background tab may poll only every few seconds, so this is more patient than quick match.
    const online = host >= 0 && this.now() - seen[host] < 15_000;
    if (!room || room.phase !== 'waiting' || !online) throw new ApiError('That player is no longer waiting');
    const joined = await this.join(code, who.name, who.avatar);
    await this.lounge.leave(who.key);
    return joined;
  }

  private async create(
    name: string,
    isPublic: boolean,
    map?: MapId,
    avatar?: AvatarId,
    account?: Account,
  ): Promise<ApiResponse> {
    const now = this.now();
    for (let attempt = 0; attempt < 5; attempt++) {
      const code = R.newCode();
      // Reserve the code; a lock that is never released simply expires.
      if (!(await this.store.setNX(lockKey(roomKey(code)), '1', 2000))) continue;
      const [existing] = await this.store.mget([roomKey(code)]);
      if (existing) continue;
      const room = R.newRoom(code, isPublic, cleanMap(map));
      if (account) room.ranked = { matchId: randomUUID(), startedAt: now };
      const seat = R.join(room, name, now, avatar, account && { id: account.id, rating: account.rating })!;
      await this.save(room);
      await this.markSeen(code, seat.player, now);
      await this.store.del(lockKey(roomKey(code)));
      return { ok: true, session: { code, token: seat.token }, view: R.roomView(room, seat.player, now, [now, 0]) };
    }
    throw new ApiError('Could not create a room, please try again');
  }

  /** `map` is only for matched strangers, who each see their own. */
  private async join(
    rawCode: string,
    name: string,
    avatar?: AvatarId,
    account?: Account,
    map?: MapId,
  ): Promise<ApiResponse> {
    const code = normalizeCode(rawCode);
    return this.withLock(roomKey(code), async () => {
      const now = this.now();
      const room = await this.load(code);
      // A ranked room only takes the player the ranked queue sends.
      if (!room || !!room.ranked !== !!account) throw new ApiError('Room not found');
      if (room.phase !== 'waiting') throw new ApiError('That game has already started');
      const seat = R.join(room, name, now, avatar, account && { id: account.id, rating: account.rating }, map);
      if (!seat) throw new ApiError('Room is full');
      await this.save(room);
      await this.markSeen(code, seat.player, now);
      const seen = await this.seen(code);
      return { ok: true, session: { code, token: seat.token }, view: R.roomView(room, seat.player, now, seen) };
    });
  }

  /** Pairs with the waiting quick-match room if its host is still online; otherwise becomes the waiting room. */
  private async quickMatch(name: string, map?: MapId, avatar?: AvatarId): Promise<ApiResponse> {
    return this.withLock(QUEUE_KEY, async () => {
      const [waitingCode] = await this.store.mget([QUEUE_KEY]);
      if (waitingCode) {
        const now = this.now();
        const [room, seen] = await Promise.all([this.load(waitingCode), this.seen(waitingCode)]);
        const hostOnline = seen[0] > 0 && now - seen[0] < 8000;
        if (room && room.phase === 'waiting' && room.isPublic && room.seats[0] && hostOnline) {
          await this.store.del(QUEUE_KEY);
          return this.join(waitingCode, name, avatar, undefined, map);
        }
      }
      const res = await this.create(name, true, map, avatar);
      if (res.ok && res.session) await this.store.set(QUEUE_KEY, res.session.code, 120);
      return res;
    });
  }

  /**
   * Seats a signed-in player against the waiting player closest in points, or keeps them waiting.
   * Waiting browsers ask again every few seconds, and the allowed gap in points grows with the wait.
   */
  private async rankedMatch(
    me: Account | null | undefined,
    map?: MapId,
    avatar?: AvatarId,
    code?: string,
    token?: string,
  ): Promise<ApiResponse> {
    if (!this.accounts) throw new ApiError('Ranked games are not available yet');
    // `gone` also takes a waiting browser out of the queue.
    if (!me) throw new ApiError('Please sign in first', true);
    if (me.blockedUntil) {
      throw new ApiError(
        `You quit a ranked game early. Play ranked again in ${waitText(me.blockedUntil - this.now())}.`,
        true,
      );
    }
    return this.withLock(RANKED_KEY, async () => {
      const now = this.now();
      let own = code ? await this.load(code) : null;
      const seat = own ? R.seatOfToken(own, String(token)) : null;
      if (seat === null || !own?.ranked || own.seats[seat]?.account?.id !== me.id) own = null;
      // An opponent was found since the browser last heard.
      if (own && own.phase !== 'waiting')
        return { ok: true, view: R.roomView(own, seat!, now, await this.seen(own.code)) };

      const queue = await this.store.hgetall(RANKED_KEY);
      const waiting = new Map(Object.entries(queue).map(([id, v]) => [id, JSON.parse(v) as Waiting]));
      const mine = waiting.get(me.id);
      const since = own && mine?.code === own.code ? mine.since : now;
      waiting.delete(me.id);

      const gone: string[] = [];
      let best: { id: string; code: string; gap: number } | null = null;
      await Promise.all(
        [...waiting].map(async ([id, w]) => {
          const [room, seen] = await Promise.all([this.load(w.code), this.seen(w.code)]);
          const host = room?.seats.findIndex((s) => s?.account?.id === id) ?? -1;
          if (!room || room.phase !== 'waiting' || host < 0 || now - seen[host] >= WAITING_MS) {
            gone.push(id);
            return;
          }
          const gap = Math.abs(w.rating - me.rating);
          if (gap <= matchWindow(now - Math.min(since, w.since)) && (!best || gap < best.gap)) {
            best = { id, code: w.code, gap };
          }
        }),
      );
      const match = best as { id: string; code: string } | null;
      if (match) {
        const joined = await this.join(match.code, me.name, avatar, me, own?.map ?? map);
        await this.store.hdel(RANKED_KEY, [...gone, match.id, me.id]);
        if (own) await this.store.del(roomKey(own.code));
        return joined;
      }
      if (gone.length) await this.store.hdel(RANKED_KEY, gone);
      let res: ApiResponse;
      if (own) {
        await this.markSeen(own.code, seat!, now);
        res = { ok: true, view: R.roomView(own, seat!, now, await this.seen(own.code)) };
      } else {
        res = await this.create(me.name, true, map, avatar, me);
      }
      const roomCode = own?.code ?? (res.ok ? res.session?.code : undefined);
      if (roomCode) {
        const entry: Waiting = { code: roomCode, rating: me.rating, since };
        await this.store.hset(RANKED_KEY, { [me.id]: JSON.stringify(entry) });
      }
      return res;
    });
  }

  private unsettled(room: R.RoomData): boolean {
    return this.accounts !== null && R.needsResult(room);
  }

  /** Puts a finished ranked game in the database. If that fails, the next poll tries again. */
  private async settle(room: R.RoomData): Promise<void> {
    if (!this.unsettled(room)) return;
    try {
      room.ranked!.result = await this.accounts!.record(room);
    } catch (e) {
      console.error('Ranked result not saved yet:', e);
    }
  }

  private async poll(code: string, token: string, since?: number): Promise<ApiResponse> {
    const now = this.now();
    let room = await this.load(code);
    if (!room) throw new ApiError('Room not found', true);
    const player = R.seatOfToken(room, String(token));
    if (player === null) throw new ApiError('Seat not found', true);
    let seen = await this.seen(code);
    if (now - seen[player] > SEEN_WRITE_MS) {
      await this.markSeen(code, player, now);
      seen[player] = now;
    }
    // A deadline passed or someone vanished: apply it under the lock.
    const probe = structuredClone(room);
    if (R.tick(probe, now, seen) || this.unsettled(room)) {
      room = await this.withLock(roomKey(code), async () => {
        const fresh = (await this.load(code))!;
        seen = await this.seen(code);
        if (R.tick(fresh, this.now(), seen) || this.unsettled(fresh)) await this.save(fresh);
        return fresh;
      });
    }
    const view = R.roomView(room, player, now, seen);
    // Connection dots change without a version bump, so always answer while someone is offline.
    const allOnline = view.seats.every((s) => !s || s.connected);
    if (since !== undefined && since === room.version && allOnline) return { ok: true };
    return { ok: true, view };
  }

  private async act(
    code: string,
    token: string,
    fn: (room: R.RoomData, player: Player, now: number) => string | null,
  ): Promise<ApiResponse> {
    return this.withLock(roomKey(code), async () => {
      const now = this.now();
      const room = await this.load(code);
      if (!room) throw new ApiError('Room not found', true);
      const player = R.seatOfToken(room, String(token));
      if (player === null) throw new ApiError('Seat not found', true);
      const seen = await this.seen(code);
      seen[player] = now;
      R.tick(room, now, seen);
      const error = fn(room, player, now);
      if (error) throw new ApiError(error);
      await this.save(room);
      await this.markSeen(code, player, now);
      return { ok: true, view: R.roomView(room, player, now, seen) };
    });
  }

  private async load(code: string): Promise<R.RoomData | null> {
    const [raw] = await this.store.mget([roomKey(code)]);
    return raw ? (JSON.parse(raw) as R.RoomData) : null;
  }

  private async save(room: R.RoomData): Promise<void> {
    await this.settle(room);
    room.version += 1;
    await this.store.set(roomKey(room.code), JSON.stringify(room), ROOM_TTL);
  }

  private async seen(code: string): Promise<R.Seen> {
    const [a, b] = await this.store.mget([seenKey(code, 0), seenKey(code, 1)]);
    return [Number(a ?? 0), Number(b ?? 0)];
  }

  private async markSeen(code: string, player: Player, now: number): Promise<void> {
    await this.store.set(seenKey(code, player), String(now), ROOM_TTL);
  }

  /** Short spin lock so two requests never change one room at the same time. */
  private async withLock<T>(key: string, fn: () => Promise<T>): Promise<T> {
    const lock = lockKey(key);
    for (let i = 0; i < 40; i++) {
      if (await this.store.setNX(lock, '1', 5000)) {
        try {
          return await fn();
        } finally {
          await this.store.del(lock);
        }
      }
      await new Promise((r) => setTimeout(r, 50 + Math.random() * 50));
    }
    throw new ApiError('Server busy, please try again');
  }
}

function normalizeCode(code: unknown): string {
  return String(code ?? '')
    .toUpperCase()
    .replace(/[^A-Z0-9]/g, '')
    .slice(0, 6);
}

/** Validates the untrusted request body into a typed request. */
function parseRequest(input: unknown): ApiRequest {
  const b = (input && typeof input === 'object' ? input : {}) as Record<string, unknown>;
  const str = (k: string) => (typeof b[k] === 'string' ? (b[k] as string).slice(0, 64) : '');
  const code = normalizeCode(b.code);
  const token = str('token');
  switch (b.action) {
    case 'createRoom':
    case 'quickMatch':
      return { action: b.action, name: str('name'), map: cleanMap(b.map), avatar: cleanAvatar(b.avatar) };
    case 'rankedMatch':
      return { action: 'rankedMatch', map: cleanMap(b.map), avatar: cleanAvatar(b.avatar), code, token };
    case 'joinRoom':
      return { action: 'joinRoom', code, name: str('name'), avatar: cleanAvatar(b.avatar) };
    case 'poll':
      return { action: 'poll', code, token, since: typeof b.since === 'number' ? b.since : undefined };
    case 'submitSetup': {
      const list = Array.isArray(b.placement) ? b.placement.slice(0, 30) : [];
      const placement = list.map((p: any) => ({ rank: Number(p?.rank), x: Number(p?.x), y: Number(p?.y) }));
      return { action: 'submitSetup', code, token, placement };
    }
    case 'move': {
      const to = (b.to ?? {}) as Record<string, unknown>;
      return { action: 'move', code, token, pieceId: str('pieceId'), to: { x: Number(to.x), y: Number(to.y) } };
    }
    case 'respondDraw':
      return { action: 'respondDraw', code, token, accept: b.accept === true };
    case 'chat':
      return { action: 'chat', code, token, text: typeof b.text === 'string' ? b.text.slice(0, 1000) : '' };
    case 'resign':
    case 'offerDraw':
    case 'rematch':
    case 'leave':
      return { action: b.action, code, token };
    case 'lobbyPoll':
    case 'lobbyChat':
    case 'lobbyInvite':
    case 'lobbyAnswer':
    case 'lobbyReport':
    case 'lobbyLeave': {
      const who = { key: str('key'), name: str('name'), avatar: cleanAvatar(b.avatar) };
      if (who.key.length < 16) throw new ApiError('Unknown player');
      if (b.action === 'lobbyPoll') return { action: b.action, ...who, room: normalizeCode(b.room) };
      if (b.action === 'lobbyChat') {
        return { action: b.action, ...who, text: typeof b.text === 'string' ? b.text.slice(0, 1000) : '' };
      }
      if (b.action === 'lobbyInvite')
        return { action: b.action, ...who, to: str('to'), map: cleanMap(b.map), code, token };
      if (b.action === 'lobbyAnswer') return { action: b.action, ...who, from: str('from'), accept: b.accept === true };
      if (b.action === 'lobbyReport') return { action: b.action, ...who, player: str('player') };
      return { action: b.action, ...who };
    }
    default:
      throw new ApiError('Unknown action');
  }
}

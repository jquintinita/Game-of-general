import {
  Room as R,
  cleanAvatar,
  cleanMap,
  type ApiRequest,
  type ApiResponse,
  type AvatarId,
  type MapId,
  type Player,
} from '@gog/shared';
import type { Store } from './store.ts';

/** Rooms expire two hours after their last change. */
const ROOM_TTL = 2 * 60 * 60;
/** Write a player's "last seen" at most this often, to keep Redis commands low. */
const SEEN_WRITE_MS = 4000;
const QUEUE_KEY = 'gog:queue';

const roomKey = (code: string) => `gog:room:${code}`;
const seenKey = (code: string, p: Player) => `gog:seen:${code}:${p}`;
const lockKey = (key: string) => `${key}:lock`;

class ApiError extends Error {
  constructor(
    message: string,
    readonly gone = false,
  ) {
    super(message);
  }
}

/**
 * The arbiter. Stateless between requests: each one loads the room from the store, applies
 * the action with the room locked, saves it, and answers with that player's filtered view.
 */
export class GameApi {
  constructor(
    private readonly store: Store,
    private readonly now: () => number = Date.now,
  ) {}

  async handle(input: unknown): Promise<ApiResponse> {
    try {
      return await this.dispatch(parseRequest(input));
    } catch (e) {
      if (e instanceof ApiError) return { ok: false, error: e.message, ...(e.gone ? { gone: true } : {}) };
      console.error(e);
      return { ok: false, error: 'Server error, please try again' };
    }
  }

  private async dispatch(req: ApiRequest): Promise<ApiResponse> {
    switch (req.action) {
      case 'createRoom':
        return this.create(req.name, false, req.map, req.avatar);
      case 'quickMatch':
        return this.quickMatch(req.name, req.map, req.avatar);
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
    }
  }

  private async create(name: string, isPublic: boolean, map?: MapId, avatar?: AvatarId): Promise<ApiResponse> {
    const now = this.now();
    for (let attempt = 0; attempt < 5; attempt++) {
      const code = R.newCode();
      // Reserve the code; a lock that is never released simply expires.
      if (!(await this.store.setNX(lockKey(roomKey(code)), '1', 2000))) continue;
      const [existing] = await this.store.mget([roomKey(code)]);
      if (existing) continue;
      const room = R.newRoom(code, isPublic, cleanMap(map));
      const seat = R.join(room, name, now, avatar)!;
      await this.save(room);
      await this.markSeen(code, seat.player, now);
      await this.store.del(lockKey(roomKey(code)));
      return { ok: true, session: { code, token: seat.token }, view: R.roomView(room, seat.player, now, [now, 0]) };
    }
    throw new ApiError('Could not create a room, please try again');
  }

  private async join(rawCode: string, name: string, avatar?: AvatarId): Promise<ApiResponse> {
    const code = normalizeCode(rawCode);
    return this.withLock(roomKey(code), async () => {
      const now = this.now();
      const room = await this.load(code);
      if (!room) throw new ApiError('Room not found');
      if (room.phase !== 'waiting') throw new ApiError('That game has already started');
      const seat = R.join(room, name, now, avatar);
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
          return this.join(waitingCode, name, avatar);
        }
      }
      const res = await this.create(name, true, map, avatar);
      if (res.ok && res.session) await this.store.set(QUEUE_KEY, res.session.code, 120);
      return res;
    });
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
    if (R.tick(probe, now, seen)) {
      room = await this.withLock(roomKey(code), async () => {
        const fresh = (await this.load(code))!;
        seen = await this.seen(code);
        if (R.tick(fresh, this.now(), seen)) await this.save(fresh);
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
    default:
      throw new ApiError('Unknown action');
  }
}

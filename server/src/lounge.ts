import { createHash, randomBytes } from 'node:crypto';
import {
  CHAT_WINDOW_MS,
  INVITE_MS,
  LOBBY_BURST,
  LOBBY_KEEP,
  LOBBY_KEEP_MS,
  REPORTS_TO_BLOCK,
  Room as R,
  cleanAvatar,
  cleanPublicText,
  type AvatarId,
  type LobbyIdentity,
  type LobbyView,
  type MapId,
} from '@gog/shared';
import { ApiError } from './error.ts';
import type { Store } from './store.ts';

/**
 * The public lobby is one Redis hash, so a poll reads all of it with one command and players
 * never wait for a lock. Fields:
 *   p:<player>                  someone who is here
 *   m:<message>                 a chat message
 *   i:<to>:<from>               a game invite
 *   r:<connection>:<reporter>   one connection reporting another
 */
const KEY = 'gog:lobby';

/** A player is here if seen this recently. Background tabs can be slowed to one request a minute. */
const HERE_MS = 70_000;
/** Write "still here" at most this often, to keep Redis commands low. */
const SEEN_WRITE_MS = 25_000;
/** Polls that reach the same server within this time share one read. */
const CACHE_MS = 1000;
const BLOCK_MS = 60 * 60 * 1000;
/** One connection may be many people (mobile networks share addresses), so its limits are looser. */
const CONNECTION_BURST = 12;
const CONNECTION_PLAYERS = 12;
/** Invites one player may have open at once. */
const MAX_INVITES = 4;
const SETTLE_MS = 5000;
const REINVITE_MS = 20_000;
const MAX_PLAYERS_SHOWN = 60;

export type Visitor = LobbyIdentity & { connection: string };

interface Here {
  name: string;
  avatar: AvatarId;
  connection: string;
  seen: number;
  /** Private room they are waiting in. Never sent to anyone. */
  room?: string;
}
interface Message {
  from: string;
  name: string;
  text: string;
  at: number;
  connection: string;
}
interface Invite {
  code: string;
  map: MapId;
  /** Invited player's name, for the sender. */
  name: string;
  at: number;
  declined?: boolean;
}
interface Report {
  /** The reported player: their messages are the ones to hide. */
  player: string;
  at: number;
}

interface State {
  here: Map<string, Here>;
  messages: (Message & { id: string })[];
  invites: (Invite & { to: string; from: string })[];
  reports: (Report & { connection: string })[];
  /** Fields nobody needs any more. */
  stale: string[];
}

/** The public id of a player. The key cannot be worked out from it. */
export const playerId = (key: string) => createHash('sha256').update(`gog-lobby|${key}`).digest('hex').slice(0, 12);

export class Lounge {
  private cache: { at: number; hash: Record<string, string> } | null = null;

  constructor(
    private readonly store: Store,
    private readonly now: () => number,
  ) {}

  async poll(who: Visitor, room?: string): Promise<LobbyView> {
    const state = await this.enter(who, false, room || undefined);
    return this.view(who, state);
  }

  async say(who: Visitor, raw: string): Promise<LobbyView> {
    const state = await this.enter(who, true);
    this.refuseBlocked(who, state);
    const text = cleanPublicText(R.cleanChat(raw));
    if (!text) throw new ApiError('Write a message first');
    const now = this.now();
    const from = playerId(who.key);
    const recent = state.messages.filter((m) => now - m.at < CHAT_WINDOW_MS);
    if (
      recent.filter((m) => m.from === from).length >= LOBBY_BURST ||
      recent.filter((m) => m.connection === who.connection).length >= CONNECTION_BURST
    ) {
      throw new ApiError('Too many messages, wait a few seconds');
    }
    const last = state.messages.filter((m) => m.from === from).at(-1);
    if (last && last.text === text && now - last.at < 30_000) throw new ApiError('You just said that');
    const message: Message = { from, name: publicName(who.name), text, at: now, connection: who.connection };
    await this.write({ [`m:${now}-${randomBytes(3).toString('hex')}`]: message });
    // Writes are rare, so this is where old fields are swept out.
    const extra = state.messages.slice(0, Math.max(0, state.messages.length + 1 - LOBBY_KEEP)).map((m) => `m:${m.id}`);
    await this.remove([...state.stale, ...extra]);
    return this.view(who, this.parse(this.cache!.hash));
  }

  /** Throws if this invite may not be sent. */
  async checkInvite(who: Visitor, to: string): Promise<void> {
    const state = await this.enter(who, true);
    this.refuseBlocked(who, state);
    const from = playerId(who.key);
    if (to === from) throw new ApiError('You cannot invite yourself');
    if (!state.here.has(to)) throw new ApiError('That player has left the lobby');
    const mine = state.invites.filter((i) => i.from === from);
    const before = mine.find((i) => i.to === to);
    if (before?.declined) throw new ApiError('They said no just now. Try again in a minute');
    // Leaving the room and asking again must not make a stream of pop-ups.
    const again = before && this.now() - before.at < REINVITE_MS;
    if (before && (again || state.here.get(from)?.room === before.code))
      throw new ApiError('You already invited this player');
    if (mine.length >= MAX_INVITES) throw new ApiError('Too many invites, wait a minute');
  }

  async invite(who: Visitor, to: string, code: string, map: MapId): Promise<LobbyView> {
    const state = await this.enter(who, true, code);
    const name = state.here.get(to)?.name ?? 'Soldier';
    const invite: Invite = { code, map, name, at: this.now() };
    await this.write({ [`i:${to}:${playerId(who.key)}`]: invite });
    return this.view(who, this.parse(this.cache!.hash));
  }

  async decline(who: Visitor, from: string): Promise<LobbyView> {
    const state = await this.enter(who, true);
    const me = playerId(who.key);
    const found = state.invites.find((i) => i.to === me && i.from === from);
    if (found) {
      const { to, from: sender, ...invite } = found;
      await this.write({ [`i:${to}:${sender}`]: { ...invite, declined: true } });
    }
    return this.view(who, this.parse(this.cache!.hash));
  }

  /** Uses up an invite and returns the code of the room it is for. */
  async takeInvite(who: Visitor, from: string): Promise<string> {
    const state = await this.enter(who, true);
    const me = playerId(who.key);
    const invite = openInvites(state).find((i) => i.to === me && i.from === from);
    if (!invite) throw new ApiError('That invite is no longer open');
    await this.remove([`i:${me}:${from}`]);
    return invite.code;
  }

  async report(who: Visitor, player: string): Promise<LobbyView> {
    const state = await this.enter(who, true);
    const connection =
      state.messages.filter((m) => m.from === player).at(-1)?.connection ?? state.here.get(player)?.connection;
    if (!connection) throw new ApiError('That player has left the lobby');
    if (player === playerId(who.key)) throw new ApiError('You cannot report yourself');
    const report: Report = { player, at: this.now() };
    await this.write({ [`r:${connection}:${who.connection}`]: report });
    return this.view(who, this.parse(this.cache!.hash));
  }

  async leave(key: string): Promise<void> {
    await this.remove([`p:${playerId(key)}`]);
  }

  /** Reads the lobby and marks this player as here. `room` undefined on a poll means they wait in none. */
  private async enter(who: Visitor, fresh: boolean, room?: string): Promise<State> {
    const now = this.now();
    if (fresh || !this.cache || now - this.cache.at >= CACHE_MS || now < this.cache.at) {
      this.cache = { at: now, hash: await this.store.hgetall(KEY) };
    }
    const state = this.parse(this.cache.hash);
    const id = playerId(who.key);
    const old = state.here.get(id);
    // A poll sent just before an invite can arrive just after it, not knowing the new room yet.
    const justInvited = state.invites.some((i) => i.from === id && i.code === old?.room && now - i.at < SETTLE_MS);
    const me: Here = {
      name: publicName(who.name),
      avatar: cleanAvatar(who.avatar),
      connection: who.connection,
      seen: now,
      // Only polls and new invites say where they wait; other requests leave it as it was.
      room: fresh || justInvited ? (room ?? old?.room) : room,
    };
    const same = old && old.name === me.name && old.avatar === me.avatar && old.room === me.room;
    if (!same || now - old.seen > SEEN_WRITE_MS) {
      const sharing = [...state.here.values()].filter((p) => p.connection === who.connection).length;
      if (!old && sharing >= CONNECTION_PLAYERS) throw new ApiError('Too many players on this connection');
      await this.write({ [`p:${id}`]: me });
      state.here.set(id, me);
    }
    return state;
  }

  private parse(hash: Record<string, string>): State {
    const now = this.now();
    const state: State = { here: new Map(), messages: [], invites: [], reports: [], stale: [] };
    for (const [field, raw] of Object.entries(hash)) {
      const [kind, a, b] = field.split(':');
      const value = JSON.parse(raw);
      if (kind === 'p' && now - value.seen < HERE_MS) state.here.set(a, value);
      else if (kind === 'm' && now - value.at < LOBBY_KEEP_MS) state.messages.push({ ...value, id: a });
      else if (kind === 'i' && now - value.at < INVITE_MS) state.invites.push({ ...value, to: a, from: b });
      // Kept as long as messages are, so a hidden message never comes back.
      else if (kind === 'r' && now - value.at < LOBBY_KEEP_MS) state.reports.push({ ...value, connection: a });
      else state.stale.push(field);
    }
    state.messages.sort((x, y) => x.at - y.at || (x.id < y.id ? -1 : 1));
    return state;
  }

  private view(who: Visitor, state: State): LobbyView {
    const now = this.now();
    const you = playerId(who.key);
    const reported = new Map<string, number>();
    for (const r of state.reports) reported.set(r.player, (reported.get(r.player) ?? 0) + 1);
    const hidden = (player: string) => (reported.get(player) ?? 0) >= REPORTS_TO_BLOCK;
    const player = (id: string) => {
      const { name, avatar } = state.here.get(id)!;
      return { id, name, avatar };
    };
    const others = [...state.here.keys()].filter((id) => id !== you && !hidden(id));
    return {
      you,
      players: [
        ...(state.here.has(you) ? [player(you)] : []),
        ...others
          .map(player)
          .sort((a, b) => a.name.localeCompare(b.name) || (a.id < b.id ? -1 : 1))
          .slice(0, MAX_PLAYERS_SHOWN),
      ],
      messages: state.messages
        .filter((m) => !hidden(m.from))
        .slice(-LOBBY_KEEP)
        .map(({ id, from, name, text, at }) => ({ id, from, name, text, at })),
      invites: openInvites(state)
        .filter((i) => i.to === you && !hidden(i.from))
        .map((i) => ({ from: player(i.from), map: i.map, msLeft: i.at + INVITE_MS - now })),
      sent: state.invites
        .filter((i) => i.from === you && i.code === state.here.get(you)?.room)
        .map((i) => ({ to: i.to, name: i.name, declined: !!i.declined })),
      blocked: this.isBlocked(who, state),
    };
  }

  private isBlocked(who: Visitor, state: State): boolean {
    const now = this.now();
    const against = state.reports.filter((r) => r.connection === who.connection && now - r.at < BLOCK_MS);
    return against.length >= REPORTS_TO_BLOCK;
  }

  private refuseBlocked(who: Visitor, state: State): void {
    if (this.isBlocked(who, state)) throw new ApiError('Other players reported you. You can chat again later');
  }

  private async write(fields: Record<string, object>): Promise<void> {
    const raw = Object.fromEntries(Object.entries(fields).map(([k, v]) => [k, JSON.stringify(v)]));
    await this.store.hset(KEY, raw);
    if (this.cache) Object.assign(this.cache.hash, raw);
  }

  private async remove(fields: string[]): Promise<void> {
    if (fields.length === 0) return;
    await this.store.hdel(KEY, fields);
    for (const f of fields) delete this.cache?.hash[f];
  }
}

/** Invites that can still be accepted: not declined, and the sender still waits in that room. */
function openInvites(state: State) {
  return state.invites.filter((i) => !i.declined && state.here.get(i.from)?.room === i.code);
}

/** A name fit for strangers. */
function publicName(raw: string): string {
  const name = R.cleanName(raw);
  return cleanPublicText(name) === name ? name : 'Soldier';
}

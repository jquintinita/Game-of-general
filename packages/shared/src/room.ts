import {
  CHAT_BURST,
  CHAT_KEEP,
  CHAT_MAX,
  CHAT_WINDOW_MS,
  MOVE_SECONDS,
  ONLINE_SECONDS,
  RECONNECT_SECONDS,
  SETUP_SECONDS,
  agreeDraw,
  cleanAvatar,
  cleanMap,
  applyMove,
  createGame,
  other,
  randomPlacement,
  resign,
  validatePlacement,
  viewFor,
  type ChatMessage,
  type EndReason,
  type GameState,
  type LastMove,
  type LogEntry,
  type AvatarId,
  type MapId,
  type Placement,
  type Player,
  type RoomPhase,
  type RoomView,
  type Square,
} from './index.ts';

/**
 * A room is plain JSON so it can live in Redis between requests. Every function here
 * mutates the room in place and returns an error string or null; the caller saves it.
 * There are no timers: `tick` applies any deadline that passed, on every request.
 */
export interface Seat {
  name: string;
  /** Picked commander (missing on rooms saved before avatars existed). */
  avatar?: AvatarId;
  token: string;
  setup: Placement[] | null;
  left: boolean;
  /** Ranked rooms: the signed-in player, and their points when they sat down. Never sent out as is. */
  account?: { id: string; rating: number };
  /** The map this player sees, when matched with a stranger; otherwise both see the room's map. */
  map?: MapId;
}

/** What a ranked game did to each player's points. */
export interface RankedResult {
  counted: boolean;
  before: [number, number];
  after: [number, number];
  /** Set for a player who quit early: no ranked games before this time, epoch ms. */
  blockedUntil: [number | null, number | null];
}

export interface RoomData {
  code: string;
  version: number;
  isPublic: boolean;
  /** Battlefield picked by the creator (missing on rooms saved before maps existed). */
  map?: MapId;
  phase: RoomPhase;
  seats: [Seat | null, Seat | null];
  game: GameState | null;
  deadline: number | null;
  lastMove: LastMove | null;
  drawOfferFrom: Player | null;
  rematchFrom: Player | null;
  firstPlayer: Player;
  seq: number;
  /** Missing on rooms saved before chat existed. */
  chat?: ChatMessage[];
  /** Present on ranked rooms. `result` is filled once the finished game is in the database. */
  ranked?: { matchId: string; startedAt: number; result?: RankedResult };
}

/** Last time each seat polled, epoch ms (0 = never). Stored separately so polls stay cheap. */
export type Seen = [number, number];

const CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';

/** Cryptographic random bytes in Node and browsers. */
function randomBytes(n: number): Uint8Array {
  return globalThis.crypto.getRandomValues(new Uint8Array(n));
}

export function newCode(): string {
  return Array.from(randomBytes(6), (b) => CODE_ALPHABET[b % CODE_ALPHABET.length]).join('');
}

export function newToken(): string {
  return Array.from(randomBytes(16), (b) => b.toString(16).padStart(2, '0')).join('');
}

export function cleanName(name: unknown): string {
  const s =
    typeof name === 'string'
      ? name
          .replace(/[^\p{L}\p{N} _.-]/gu, '')
          .trim()
          .slice(0, 20)
      : '';
  return s || 'Soldier';
}

/** One line of plain text: no control, invisible or text-direction characters, and no stacks of accents. */
export function cleanChat(text: unknown): string {
  if (typeof text !== 'string') return '';
  const s = text
    .normalize('NFC')
    .replace(/[\s\p{Cc}]+/gu, ' ')
    // The zero-width joiners (200C, 200D) stay: emoji and some scripts need them.
    .replace(/[\u200B\u200E\u200F\u202A-\u202E\u2060-\u206F\uFEFF]/g, '')
    .replace(/(\p{Mn}{3})\p{Mn}+/gu, '$1')
    .trim();
  const cut = Array.from(s).slice(0, CHAT_MAX).join('').trim();
  // Nothing visible left (joiners or accents alone).
  return /[^\s\p{Cf}\p{M}]/u.test(cut) ? cut : '';
}

export function newRoom(code: string, isPublic: boolean, map: MapId = 'classic'): RoomData {
  return {
    code,
    version: 0,
    isPublic,
    map,
    phase: 'waiting',
    seats: [null, null],
    game: null,
    deadline: null,
    lastMove: null,
    drawOfferFrom: null,
    rematchFrom: null,
    firstPlayer: randomBytes(1)[0] < 128 ? 0 : 1,
    seq: 0,
  };
}

export function seatOfToken(room: RoomData, token: string): Player | null {
  if (room.seats[0]?.token === token) return 0;
  if (room.seats[1]?.token === token) return 1;
  return null;
}

/** Adds a player to the first free seat. */
export function join(
  room: RoomData,
  name: string,
  now: number,
  avatar?: AvatarId,
  account?: Seat['account'],
  map?: MapId,
): { player: Player; token: string } | null {
  if (room.phase !== 'waiting') return null;
  const player: Player | null = room.seats[0] === null ? 0 : room.seats[1] === null ? 1 : null;
  if (player === null) return null;
  const token = newToken();
  room.seats[player] = {
    name: cleanName(name),
    avatar: cleanAvatar(avatar),
    token,
    setup: null,
    left: false,
    ...(map ? { map } : {}),
    ...(account ? { account } : {}),
  };
  if (room.seats[0] && room.seats[1]) startSetup(room, now);
  return { player, token };
}

export function leave(room: RoomData, player: Player, now: number): void {
  if (room.phase === 'setup' || room.phase === 'playing') forfeit(room, player, 'abandoned', now);
  if (room.phase === 'waiting') room.seats[player] = null;
  else if (room.seats[player]) room.seats[player]!.left = true;
}

export function submitSetup(room: RoomData, player: Player, placement: Placement[], now: number): string | null {
  if (room.phase !== 'setup') return 'Setup is over';
  const err = validatePlacement(player, placement);
  if (err) return err;
  room.seats[player]!.setup = placement.map((p) => ({ rank: p.rank, x: p.x, y: p.y }));
  if (room.seats[0]?.setup && room.seats[1]?.setup) startPlaying(room, now);
  return null;
}

export function move(room: RoomData, player: Player, pieceId: string, to: Square, now: number): string | null {
  if (room.phase !== 'playing' || !room.game) return 'Game is not in progress';
  const result = applyMove(room.game, player, pieceId, to);
  if (typeof result === 'string') return result;
  result.record.at = now;
  room.game = result.state;
  room.seq += 1;
  // Only what both players may see: no ranks.
  const { player: by, pieceId: moved, from, to: dest, challenge } = result.record;
  room.lastMove = {
    seq: room.seq,
    player: by,
    pieceId: moved,
    from,
    to: dest,
    ...(challenge ? { challenge: { defenderId: challenge.defenderId, outcome: challenge.outcome } } : {}),
  };
  room.drawOfferFrom = null;
  if (room.game.phase === 'finished') finish(room);
  else room.deadline = now + MOVE_SECONDS * 1000;
  return null;
}

export function resignGame(room: RoomData, player: Player): string | null {
  if (room.phase !== 'playing' || !room.game) return 'Game is not in progress';
  room.game = resign(room.game, player);
  finish(room);
  return null;
}

export function offerDraw(room: RoomData, player: Player): string | null {
  if (room.phase !== 'playing') return 'Game is not in progress';
  room.drawOfferFrom = player;
  return null;
}

export function respondDraw(room: RoomData, player: Player, accept: boolean): string | null {
  if (room.phase !== 'playing' || !room.game || room.drawOfferFrom !== other(player)) return 'No draw offer';
  room.drawOfferFrom = null;
  if (accept) {
    room.game = agreeDraw(room.game);
    finish(room);
  }
  return null;
}

export function requestRematch(room: RoomData, player: Player, now: number): string | null {
  if (room.phase !== 'finished' || !room.seats[0] || !room.seats[1] || room.ranked) return 'Rematch is not available';
  if (room.seats[other(player)]!.left) return 'Your opponent has left';
  if (room.rematchFrom === other(player)) {
    room.firstPlayer = other(room.firstPlayer);
    startSetup(room, now);
  } else {
    room.rematchFrom = player;
  }
  return null;
}

/** A ranked game that is over but not yet in the database. */
export function needsResult(room: RoomData): boolean {
  return room.phase === 'finished' && !!room.ranked && !room.ranked.result;
}

export function sendChat(room: RoomData, player: Player, text: string, now: number): string | null {
  if (room.phase === 'waiting') return 'Nobody to talk to yet';
  const clean = cleanChat(text);
  if (!clean) return 'Write a message first';
  const chat = room.chat ?? [];
  const recent = chat.filter((m) => m.player === player && now - m.at < CHAT_WINDOW_MS);
  if (recent.length >= CHAT_BURST) return 'Too many messages, wait a few seconds';
  room.chat = [...chat, { id: (chat.at(-1)?.id ?? 0) + 1, player, text: clean, at: now }].slice(-CHAT_KEEP);
  return null;
}

/**
 * Applies anything time has decided since the last request: setup or move deadlines, and
 * players who stopped polling. Returns true if the room changed.
 */
export function tick(room: RoomData, now: number, seen: Seen): boolean {
  if (room.phase === 'setup' || room.phase === 'playing') {
    for (const p of [0, 1] as Player[]) {
      if (seen[p] && now - seen[p] > RECONNECT_SECONDS * 1000) {
        forfeit(room, p, 'abandoned', now);
        return true;
      }
    }
  }
  if (room.deadline === null || now < room.deadline) return false;
  if (room.phase === 'setup') {
    for (const p of [0, 1] as Player[]) {
      const seat = room.seats[p];
      if (seat && !seat.setup) seat.setup = randomPlacement(p);
    }
    startPlaying(room, now);
    return true;
  }
  if (room.phase === 'playing' && room.game) {
    forfeit(room, room.game.turn, 'timeout', now);
    return true;
  }
  return false;
}

export function roomView(room: RoomData, player: Player, now: number, seen: Seen): RoomView {
  const g = room.game;
  const seat = (p: Player) => {
    const s = room.seats[p];
    if (!s) return null;
    return {
      name: s.name,
      avatar: cleanAvatar(s.avatar),
      connected: !s.left && now - seen[p] < ONLINE_SECONDS * 1000,
      ready: s.setup !== null,
      ...(s.account ? { rating: s.account.rating } : {}),
    };
  };
  const result = room.ranked?.result;
  return {
    code: room.code,
    version: room.version,
    isPublic: room.isPublic,
    map: cleanMap(room.seats[player]?.map ?? room.map),
    you: player,
    seats: [seat(0), seat(1)],
    phase: room.phase,
    pieces: g ? viewFor(g, player) : [],
    turn: g?.turn ?? room.firstPlayer,
    deadline: room.deadline,
    winner: g?.winner ?? null,
    endReason: g?.endReason ?? null,
    lastMove: room.lastMove,
    drawOfferFrom: room.drawOfferFrom,
    rematchFrom: room.rematchFrom,
    yourFlagPending: g?.pendingFlag?.player === player,
    moveCount: g?.history.length ?? 0,
    log: g ? moveLog(g, player) : [],
    chat: room.chat ?? [],
    ranked: !!room.ranked,
    ratingChange: result
      ? {
          before: result.before[player],
          after: result.after[player],
          counted: result.counted,
          blockedUntil: result.blockedUntil[player],
        }
      : null,
  };
}

/** The move list for one player: ranks of your own pieces, everyone's once the game is over. */
function moveLog(g: GameState, viewer: Player): LogEntry[] {
  const open = g.phase === 'finished';
  return g.history.map((m) => {
    const mine = m.player === viewer;
    const entry: LogEntry = {
      player: m.player,
      from: m.from,
      to: m.to,
      rank: open || mine ? (m.rank ?? null) : null,
    };
    if (m.challenge) {
      entry.challenge = {
        outcome: m.challenge.outcome,
        defenderRank: open || !mine ? (m.challenge.defenderRank ?? null) : null,
      };
    }
    return entry;
  });
}

function startSetup(room: RoomData, now: number): void {
  room.phase = 'setup';
  if (room.ranked) room.ranked.startedAt = now;
  room.isPublic = false;
  room.game = null;
  room.lastMove = null;
  room.drawOfferFrom = null;
  room.rematchFrom = null;
  room.seq = 0;
  for (const seat of room.seats) if (seat) seat.setup = null;
  room.deadline = now + SETUP_SECONDS * 1000;
}

function startPlaying(room: RoomData, now: number): void {
  room.game = createGame([room.seats[0]!.setup!, room.seats[1]!.setup!], room.firstPlayer);
  room.phase = 'playing';
  room.seq = 0;
  room.deadline = now + MOVE_SECONDS * 1000;
}

function forfeit(room: RoomData, player: Player, reason: EndReason, _now: number): void {
  if (room.phase === 'setup') {
    room.game = {
      phase: 'finished',
      pieces: [],
      turn: player,
      pendingFlag: null,
      winner: other(player),
      endReason: reason,
      history: [],
    };
  } else if (room.phase === 'playing' && room.game) {
    room.game = { ...room.game, phase: 'finished', winner: other(player), endReason: reason, pendingFlag: null };
  } else return;
  finish(room);
}

function finish(room: RoomData): void {
  room.phase = 'finished';
  room.deadline = null;
  room.drawOfferFrom = null;
}

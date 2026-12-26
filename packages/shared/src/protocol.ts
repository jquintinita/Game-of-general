import type { ChallengeOutcome, EndReason, Placement, Player, Rank, Square, VisiblePiece } from './types.ts';

/** Seconds a player has for each move before losing on time. */
export const MOVE_SECONDS = 60;
/** Seconds for setup before a random layout is used. */
export const SETUP_SECONDS = 180;
/** Seconds a player can be unseen (no polls) before forfeiting. */
export const RECONNECT_SECONDS = 60;
/** A player counts as connected if seen within this many seconds. */
export const ONLINE_SECONDS = 8;

/** Battlefield maps. Scenery only, with no effect on the rules. In a private room both
 * players see its creator's pick; in quick and ranked matches each player sees their own. */
export const MAP_IDS = [
  'classic',
  'mayon',
  'chocolate_hills',
  'banaue',
  'intramuros',
  'rizal_park',
  'boracay',
  'el_nido',
] as const;
export type MapId = (typeof MAP_IDS)[number];
export const isMapId = (v: unknown): v is MapId => typeof v === 'string' && (MAP_IDS as readonly string[]).includes(v);
/** Any unknown or missing map falls back to the classic table. */
export const cleanMap = (v: unknown): MapId => (isMapId(v) ? v : 'classic');

/** Commander-in-chief avatars a player can pick (3D models in client/public/avatars). */
export const AVATAR_IDS = ['army', 'navy', 'marines', 'airforce'] as const;
export type AvatarId = (typeof AVATAR_IDS)[number];
export const isAvatarId = (v: unknown): v is AvatarId =>
  typeof v === 'string' && (AVATAR_IDS as readonly string[]).includes(v);
/** Any unknown or missing avatar falls back to the Army commander. */
export const cleanAvatar = (v: unknown): AvatarId => (isAvatarId(v) ? v : 'army');

/** Longest chat message, in characters. */
export const CHAT_MAX = 100;
/** Messages a room remembers. */
export const CHAT_KEEP = 40;
/** A player may send this many messages in any CHAT_WINDOW_MS. */
export const CHAT_BURST = 5;
export const CHAT_WINDOW_MS = 10_000;

/** One chat message. Players in the room see all of them; the text is plain, never markup. */
export interface ChatMessage {
  /** Counts up from 1 within a room. */
  id: number;
  player: Player;
  text: string;
  /** Server time, epoch ms. */
  at: number;
}

/** Messages the public chat remembers, and for how long. */
export const LOBBY_KEEP = 40;
export const LOBBY_KEEP_MS = 6 * 60 * 60 * 1000;
/** Messages one player may send to the public chat in any CHAT_WINDOW_MS. */
export const LOBBY_BURST = 4;
/** A game invite can be answered for this long. */
export const INVITE_MS = 60_000;
/** Reports from this many different connections hide a player's messages and block them for a while. */
export const REPORTS_TO_BLOCK = 3;

/** Someone in the lobby. The id is public; it cannot be used to act as them. */
export interface LobbyPlayer {
  id: string;
  name: string;
  avatar: AvatarId;
}

export interface LobbyMessage {
  id: string;
  /** Sender's player id. */
  from: string;
  name: string;
  text: string;
  /** Server time, epoch ms. */
  at: number;
}

/** The public lobby as one player sees it. It never contains a room code. */
export interface LobbyView {
  /** Your own player id. */
  you: string;
  players: LobbyPlayer[];
  /** Oldest first. */
  messages: LobbyMessage[];
  /** Players asking you for a game. */
  invites: { from: LobbyPlayer; map: MapId; msLeft: number }[];
  /** Invites you sent. */
  sent: { to: string; name: string; declined: boolean }[];
  /** Too many players reported you: no messages or invites for now. */
  blocked: boolean;
}

/** Sent with every lobby request. `key` is a secret the browser makes up; the server derives the public id from it. */
export interface LobbyIdentity {
  key: string;
  name: string;
  avatar?: AvatarId;
}

export type RoomPhase = 'waiting' | 'setup' | 'playing' | 'finished';

export interface SeatView {
  name: string;
  /** The commander this player picked. */
  avatar: AvatarId;
  connected: boolean;
  ready: boolean;
  /** Ranked games only: this player's points before the game. */
  rating?: number;
}

/** One line of the move list, as one player may see it. */
export interface LogEntry {
  player: Player;
  from: Square;
  to: Square;
  /** Moving piece's rank: known for your own pieces, and for everyone's once the game ends. */
  rank: Rank | null;
  challenge?: {
    outcome: ChallengeOutcome;
    /** Defender's rank, under the same rule as `rank`. */
    defenderRank: Rank | null;
  };
}

export interface LastMove {
  seq: number;
  player: Player;
  pieceId: string;
  from: Square;
  to: Square;
  challenge?: { defenderId: string; outcome: ChallengeOutcome };
}

/** Everything one player is allowed to know about a room. Built on the server per player. */
export interface RoomView {
  code: string;
  /** Increases on every change, so clients can skip unchanged polls. */
  version: number;
  /** Quick-match room still waiting for an opponent. */
  isPublic: boolean;
  /** The battlefield you see: your own pick in quick and ranked matches, else the room creator's. */
  map: MapId;
  you: Player;
  seats: [SeatView | null, SeatView | null];
  phase: RoomPhase;
  pieces: VisiblePiece[];
  turn: Player;
  /** Epoch ms when the current timer (setup or move) runs out. */
  deadline: number | null;
  winner: Player | null;
  endReason: EndReason | null;
  lastMove: LastMove | null;
  drawOfferFrom: Player | null;
  rematchFrom: Player | null;
  /** Your own Flag waiting on the far row (never sent to the opponent). */
  yourFlagPending: boolean;
  moveCount: number;
  /** Every move of this game, oldest first, with ranks only where you may know them. */
  log: LogEntry[];
  /** The latest chat messages, oldest first. Kept through a rematch. */
  chat: ChatMessage[];
  /** A ranked game between two signed-in players. */
  ranked: boolean;
  /** What this ranked game did to your points; null until it is recorded. */
  ratingChange: RatingChange | null;
}

export interface RatingChange {
  before: number;
  after: number;
  /** False when these two players had already played the daily limit of counted games. */
  counted: boolean;
  /** You quit early: no ranked games before this time, epoch ms. */
  blockedUntil: number | null;
}

/** A signed-in player as they see themselves. */
export interface AccountView {
  name: string;
  /** The commander they play with. */
  avatar: AvatarId;
  /** The scenery behind their lobby. Each game's own map is picked when it starts. */
  lobbyMap: MapId;
  rating: number;
  wins: number;
  losses: number;
  draws: number;
  /** Place on the leaderboard, or null before the first counted game. */
  place: number | null;
  /** No ranked games before this time (epoch ms), after quitting one early. */
  blockedUntil: number | null;
  /** Latest ranked games, newest first. */
  recent: RecentMatch[];
}

export interface RecentMatch {
  id: string;
  opponent: string;
  result: 'win' | 'loss' | 'draw';
  endReason: EndReason;
  change: number;
  counted: boolean;
  /** Epoch ms. */
  at: number;
}

export interface LeaderboardRow {
  place: number;
  name: string;
  avatar: AvatarId;
  rating: number;
  wins: number;
  losses: number;
  draws: number;
  you: boolean;
}

/** Account requests. Who is asking comes from a cookie the page cannot read. */
export type AccountRequest =
  | { action: 'account' }
  /** `credential` is the ID token from Google; `name` and `avatar` are first choices for a new player. */
  | { action: 'signIn'; credential: string; name: string; avatar?: AvatarId }
  | { action: 'signOut' }
  | { action: 'rename'; name: string }
  | { action: 'setAvatar'; avatar: AvatarId }
  | { action: 'setLobbyMap'; map: MapId }
  | { action: 'leaderboard' }
  | { action: 'deleteAccount' };

export type AccountResponse =
  | {
      ok: true;
      /** Google client id; null when accounts are not set up on this server. */
      clientId?: string | null;
      account?: AccountView | null;
      leaderboard?: LeaderboardRow[];
    }
  | { ok: false; error: string };

/**
 * Requests to POST /api/game. Every request except create/join/quickMatch carries the room
 * code and the seat token the server issued, which is how the server knows who is asking.
 */
export type ApiRequest =
  | { action: 'createRoom'; name: string; map?: MapId; avatar?: AvatarId }
  | { action: 'joinRoom'; code: string; name: string; avatar?: AvatarId }
  | { action: 'quickMatch'; name: string; map?: MapId; avatar?: AvatarId }
  /** Needs an account. Sent again while waiting, with the waiting seat, to widen the search. */
  | { action: 'rankedMatch'; map?: MapId; avatar?: AvatarId; code?: string; token?: string }
  | { action: 'poll'; code: string; token: string; since?: number }
  | { action: 'submitSetup'; code: string; token: string; placement: Placement[] }
  | { action: 'move'; code: string; token: string; pieceId: string; to: Square }
  | { action: 'resign'; code: string; token: string }
  | { action: 'offerDraw'; code: string; token: string }
  | { action: 'respondDraw'; code: string; token: string; accept: boolean }
  | { action: 'chat'; code: string; token: string; text: string }
  | { action: 'rematch'; code: string; token: string }
  | { action: 'leave'; code: string; token: string }
  | LobbyRequest;

export type LobbyRequest =
  /** `room` is the private room this player is waiting in, if any: their invites stand only while it does. */
  | ({ action: 'lobbyPoll'; room?: string } & LobbyIdentity)
  | ({ action: 'lobbyChat'; text: string } & LobbyIdentity)
  /** Uses the waiting room in `code`/`token`, or makes a new one and answers with its session. */
  | ({ action: 'lobbyInvite'; to: string; map?: MapId; code?: string; token?: string } & LobbyIdentity)
  /** Accepting seats this player in the inviter's room. */
  | ({ action: 'lobbyAnswer'; from: string; accept: boolean } & LobbyIdentity)
  | ({ action: 'lobbyReport'; player: string } & LobbyIdentity)
  | ({ action: 'lobbyLeave' } & LobbyIdentity);

export type ApiResponse =
  | {
      ok: true;
      /** Present after create/join/quickMatch. */
      session?: { code: string; token: string };
      /** Omitted on a poll when nothing changed since `since`. */
      view?: RoomView;
      /** Present after lobby requests. */
      lobby?: LobbyView;
    }
  | { ok: false; error: string; /** The room or seat no longer exists. */ gone?: boolean };

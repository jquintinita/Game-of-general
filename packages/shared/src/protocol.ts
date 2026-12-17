import type { ChallengeOutcome, EndReason, Placement, Player, Square, VisiblePiece } from './types.ts';

/** Seconds a player has for each move before losing on time. */
export const MOVE_SECONDS = 60;
/** Seconds for setup before a random layout is used. */
export const SETUP_SECONDS = 180;
/** Seconds a disconnected player has to come back before forfeiting. */
export const RECONNECT_SECONDS = 60;

export type RoomPhase = 'waiting' | 'setup' | 'playing' | 'finished';

export interface SeatView {
  name: string;
  connected: boolean;
  ready: boolean;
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
}

export type Ack = (res: { ok: true; code?: string; token?: string } | { ok: false; error: string }) => void;

export interface ClientToServer {
  quickMatch: (name: string, ack: Ack) => void;
  createRoom: (name: string, ack: Ack) => void;
  joinRoom: (code: string, name: string, ack: Ack) => void;
  rejoin: (code: string, token: string, ack: Ack) => void;
  cancelQueue: () => void;
  submitSetup: (placement: Placement[], ack: Ack) => void;
  move: (pieceId: string, to: Square, ack: Ack) => void;
  resign: () => void;
  offerDraw: () => void;
  respondDraw: (accept: boolean) => void;
  rematch: () => void;
  leave: () => void;
}

export interface ServerToClient {
  room: (view: RoomView) => void;
  queued: () => void;
  /** Quick match found: the queued player's room code and rejoin token. */
  matched: (code: string, token: string) => void;
  notice: (text: string) => void;
}

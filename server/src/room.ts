import { randomBytes } from 'node:crypto';
import {
  MOVE_SECONDS,
  RECONNECT_SECONDS,
  SETUP_SECONDS,
  agreeDraw,
  applyMove,
  createGame,
  other,
  randomPlacement,
  resign,
  validatePlacement,
  viewFor,
  type GameState,
  type LastMove,
  type Placement,
  type Player,
  type RoomPhase,
  type RoomView,
  type Square,
} from '@gog/shared';

export interface Seat {
  name: string;
  token: string;
  socketId: string | null;
  setup: Placement[] | null;
  disconnectTimer: NodeJS.Timeout | null;
}

/** Called whenever a room changes so every connected seat gets its own filtered view. */
export type Broadcast = (room: Room) => void;

const CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';

export function newCode(taken: (code: string) => boolean): string {
  for (;;) {
    const bytes = randomBytes(6);
    const code = Array.from(bytes, (b) => CODE_ALPHABET[b % CODE_ALPHABET.length]).join('');
    if (!taken(code)) return code;
  }
}

export function newToken(): string {
  return randomBytes(16).toString('hex');
}

/**
 * One match between two players. The room holds the only full copy of the game
 * and acts as the arbiter: clients only ever receive `viewFor` their own seat.
 */
export class Room {
  seats: [Seat | null, Seat | null] = [null, null];
  phase: RoomPhase = 'waiting';
  game: GameState | null = null;
  deadline: number | null = null;
  lastMove: LastMove | null = null;
  drawOfferFrom: Player | null = null;
  rematchFrom: Player | null = null;
  private timer: NodeJS.Timeout | null = null;
  private seq = 0;
  private firstPlayer: Player = Math.random() < 0.5 ? 0 : 1;

  constructor(
    readonly code: string,
    readonly isPublic: boolean,
    private readonly broadcast: Broadcast,
    private readonly onEmpty: (room: Room) => void,
  ) {}

  /** Adds a player to the first free seat. Returns the seat index or null if full. */
  join(name: string, socketId: string): { player: Player; token: string } | null {
    const player = this.seats[0] === null ? 0 : this.seats[1] === null ? 1 : null;
    if (player === null) return null;
    const token = newToken();
    this.seats[player] = { name: cleanName(name), token, socketId, setup: null, disconnectTimer: null };
    if (this.seats[0] && this.seats[1]) this.startSetup();
    this.broadcast(this);
    return { player, token };
  }

  seatOfSocket(socketId: string): Player | null {
    if (this.seats[0]?.socketId === socketId) return 0;
    if (this.seats[1]?.socketId === socketId) return 1;
    return null;
  }

  rejoin(token: string, socketId: string): Player | null {
    const player = this.seats[0]?.token === token ? 0 : this.seats[1]?.token === token ? 1 : null;
    if (player === null) return null;
    const seat = this.seats[player]!;
    seat.socketId = socketId;
    if (seat.disconnectTimer) clearTimeout(seat.disconnectTimer);
    seat.disconnectTimer = null;
    this.broadcast(this);
    return player;
  }

  disconnect(socketId: string): void {
    const player = this.seatOfSocket(socketId);
    if (player === null) return;
    const seat = this.seats[player]!;
    seat.socketId = null;
    if (this.phase === 'waiting') {
      this.seats[player] = null;
      this.checkEmpty();
      return;
    }
    if (this.phase === 'finished') {
      this.checkEmpty();
      this.broadcast(this);
      return;
    }
    seat.disconnectTimer = setTimeout(() => {
      seat.disconnectTimer = null;
      if (seat.socketId === null) this.forfeit(player, 'abandoned');
    }, RECONNECT_SECONDS * 1000);
    this.broadcast(this);
  }

  leave(socketId: string): void {
    const player = this.seatOfSocket(socketId);
    if (player === null) return;
    if (this.phase === 'setup' || this.phase === 'playing') this.forfeit(player, 'abandoned');
    const seat = this.seats[player];
    if (seat) seat.socketId = null;
    if (this.phase === 'waiting') this.seats[player] = null;
    this.checkEmpty();
    this.broadcast(this);
  }

  submitSetup(player: Player, placement: Placement[]): string | null {
    if (this.phase !== 'setup') return 'Setup is over';
    const err = validatePlacement(player, placement);
    if (err) return err;
    this.seats[player]!.setup = placement.map((p) => ({ rank: p.rank, x: p.x, y: p.y }));
    if (this.seats[0]?.setup && this.seats[1]?.setup) this.startPlaying();
    else this.broadcast(this);
    return null;
  }

  move(player: Player, pieceId: string, to: Square): string | null {
    if (this.phase !== 'playing' || !this.game) return 'Game is not in progress';
    const result = applyMove(this.game, player, pieceId, to);
    if (typeof result === 'string') return result;
    this.game = result.state;
    this.seq += 1;
    this.lastMove = { seq: this.seq, ...result.record };
    this.drawOfferFrom = null;
    if (this.game.phase === 'finished') this.finish();
    else this.startMoveTimer();
    this.broadcast(this);
    return null;
  }

  resign(player: Player): void {
    if (this.phase !== 'playing' || !this.game) return;
    this.game = resign(this.game, player);
    this.finish();
    this.broadcast(this);
  }

  offerDraw(player: Player): void {
    if (this.phase !== 'playing') return;
    this.drawOfferFrom = player;
    this.broadcast(this);
  }

  respondDraw(player: Player, accept: boolean): void {
    if (this.phase !== 'playing' || !this.game || this.drawOfferFrom !== other(player)) return;
    this.drawOfferFrom = null;
    if (accept) {
      this.game = agreeDraw(this.game);
      this.finish();
    }
    this.broadcast(this);
  }

  requestRematch(player: Player): void {
    if (this.phase !== 'finished' || !this.seats[0] || !this.seats[1]) return;
    if (this.rematchFrom === other(player)) {
      this.firstPlayer = other(this.firstPlayer);
      this.startSetup();
    } else {
      this.rematchFrom = player;
    }
    this.broadcast(this);
  }

  viewFor(player: Player): RoomView {
    const g = this.game;
    return {
      code: this.code,
      you: player,
      seats: [seatView(this.seats[0]), seatView(this.seats[1])],
      phase: this.phase,
      pieces: g ? viewFor(g, player) : [],
      turn: g?.turn ?? this.firstPlayer,
      deadline: this.deadline,
      winner: g?.winner ?? null,
      endReason: g?.endReason ?? null,
      lastMove: this.lastMove,
      drawOfferFrom: this.drawOfferFrom,
      rematchFrom: this.rematchFrom,
      yourFlagPending: g?.pendingFlag?.player === player,
      moveCount: g?.history.length ?? 0,
    };
  }

  dispose(): void {
    this.clearTimer();
    for (const seat of this.seats) if (seat?.disconnectTimer) clearTimeout(seat.disconnectTimer);
  }

  private startSetup(): void {
    this.phase = 'setup';
    this.game = null;
    this.lastMove = null;
    this.drawOfferFrom = null;
    this.rematchFrom = null;
    for (const seat of this.seats) if (seat) seat.setup = null;
    this.setTimer(SETUP_SECONDS, () => {
      // Anyone not ready gets a random legal layout.
      for (const p of [0, 1] as Player[]) {
        const seat = this.seats[p];
        if (seat && !seat.setup) seat.setup = randomPlacement(p);
      }
      this.startPlaying();
    });
  }

  private startPlaying(): void {
    this.game = createGame([this.seats[0]!.setup!, this.seats[1]!.setup!], this.firstPlayer);
    this.phase = 'playing';
    this.seq = 0;
    this.startMoveTimer();
    this.broadcast(this);
  }

  private startMoveTimer(): void {
    const mover = this.game!.turn;
    this.setTimer(MOVE_SECONDS, () => this.forfeit(mover, 'timeout'));
  }

  private forfeit(player: Player, reason: 'timeout' | 'abandoned'): void {
    if (this.phase === 'setup') {
      // Opponent wins without a game; build a finished stub so clients see the result.
      this.game = {
        phase: 'finished',
        pieces: [],
        turn: player,
        pendingFlag: null,
        winner: other(player),
        endReason: reason,
        history: [],
      };
      this.finish();
      this.broadcast(this);
      return;
    }
    if (this.phase !== 'playing' || !this.game) return;
    this.game = { ...this.game, phase: 'finished', winner: other(player), endReason: reason, pendingFlag: null };
    this.finish();
    this.broadcast(this);
  }

  private finish(): void {
    this.phase = 'finished';
    this.deadline = null;
    this.drawOfferFrom = null;
    this.clearTimer();
  }

  private setTimer(seconds: number, fn: () => void): void {
    this.clearTimer();
    this.deadline = Date.now() + seconds * 1000;
    this.timer = setTimeout(() => {
      this.timer = null;
      fn();
    }, seconds * 1000);
  }

  private clearTimer(): void {
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
    this.deadline = null;
  }

  private checkEmpty(): void {
    const anyone = this.seats.some((s) => s?.socketId);
    if (!anyone) this.onEmpty(this);
  }
}

function seatView(seat: Seat | null) {
  return seat ? { name: seat.name, connected: seat.socketId !== null, ready: seat.setup !== null } : null;
}

function cleanName(name: unknown): string {
  const s =
    typeof name === 'string'
      ? name
          .replace(/[^\p{L}\p{N} _.-]/gu, '')
          .trim()
          .slice(0, 20)
      : '';
  return s || 'Soldier';
}

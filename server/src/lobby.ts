import type { Socket } from 'socket.io';
import type { Ack, ClientToServer, Placement, Player, ServerToClient, Square } from '@gog/shared';
import { Room, newCode, type Broadcast } from './room.ts';

type GameSocket = Socket<ClientToServer, ServerToClient>;

/** Tracks rooms, the quick-match queue and which room each socket is in. */
export class Lobby {
  readonly rooms = new Map<string, Room>();
  private queue: { socket: GameSocket; name: string } | null = null;
  private socketRoom = new Map<string, Room>();

  constructor(
    private readonly broadcast: Broadcast,
    private readonly eventsPerSecond = 30,
  ) {}

  attach(socket: GameSocket): void {
    // Simple per-socket rate limit. Over the limit, the event is dropped and the client gets a notice.
    let events = 0;
    const reset = setInterval(() => (events = 0), 1000);
    socket.use((packet, next) => {
      if (++events <= this.eventsPerSecond) return next();
      const ack = packet[packet.length - 1];
      if (typeof ack === 'function') ack({ ok: false, error: 'Too many requests, slow down' });
      socket.emit('notice', 'Too many requests, slow down');
    });

    socket.on('createRoom', (name, ack) => safeAck(ack, () => this.create(socket, name, false)));

    socket.on('joinRoom', (code, name, ack) =>
      safeAck(ack, () => {
        const room = this.rooms.get(String(code).toUpperCase().trim());
        if (!room) return { ok: false, error: 'Room not found' };
        this.leaveCurrent(socket);
        const seat = room.join(name, socket.id);
        if (!seat) return { ok: false, error: 'Room is full' };
        this.socketRoom.set(socket.id, room);
        return { ok: true, code: room.code, token: seat.token };
      }),
    );

    socket.on('quickMatch', (name, ack) =>
      safeAck(ack, () => {
        this.leaveCurrent(socket);
        const waiting = this.queue;
        if (waiting && waiting.socket.id !== socket.id && waiting.socket.connected) {
          this.queue = null;
          const res = this.create(waiting.socket, waiting.name, true);
          waiting.socket.emit('matched', res.code, res.token);
          const room = this.rooms.get(res.code)!;
          const seat = room.join(name, socket.id)!;
          this.socketRoom.set(socket.id, room);
          return { ok: true, code: room.code, token: seat.token };
        }
        this.queue = { socket, name };
        socket.emit('queued');
        return { ok: true };
      }),
    );

    socket.on('cancelQueue', () => {
      if (this.queue?.socket.id === socket.id) this.queue = null;
    });

    socket.on('rejoin', (code, token, ack) =>
      safeAck(ack, () => {
        const room = this.rooms.get(String(code));
        if (!room) return { ok: false, error: 'Room not found' };
        const player = room.rejoin(String(token), socket.id);
        if (player === null) return { ok: false, error: 'Seat not found' };
        this.socketRoom.set(socket.id, room);
        return { ok: true, code: room.code };
      }),
    );

    socket.on('submitSetup', (placement: Placement[], ack) =>
      safeAck(ack, () => this.withSeat(socket, (room, p) => room.submitSetup(p, sanitizePlacement(placement)))),
    );

    socket.on('move', (pieceId: string, to: Square, ack) =>
      safeAck(ack, () =>
        this.withSeat(socket, (room, p) => room.move(p, String(pieceId), { x: Number(to?.x), y: Number(to?.y) })),
      ),
    );

    socket.on('resign', () => this.withSeat(socket, (room, p) => (room.resign(p), null)));
    socket.on('offerDraw', () => this.withSeat(socket, (room, p) => (room.offerDraw(p), null)));
    socket.on('respondDraw', (accept) => this.withSeat(socket, (room, p) => (room.respondDraw(p, !!accept), null)));
    socket.on('rematch', () => this.withSeat(socket, (room, p) => (room.requestRematch(p), null)));
    socket.on('leave', () => this.leaveCurrent(socket));

    socket.on('disconnect', () => {
      clearInterval(reset);
      if (this.queue?.socket.id === socket.id) this.queue = null;
      const room = this.socketRoom.get(socket.id);
      this.socketRoom.delete(socket.id);
      room?.disconnect(socket.id);
    });
  }

  private create(socket: GameSocket, name: string, isPublic: boolean) {
    this.leaveCurrent(socket);
    const code = newCode((c) => this.rooms.has(c));
    const room = new Room(code, isPublic, this.broadcast, (r) => this.remove(r));
    this.rooms.set(code, room);
    const seat = room.join(name, socket.id)!;
    this.socketRoom.set(socket.id, room);
    return { ok: true as const, code, token: seat.token };
  }

  private withSeat(socket: GameSocket, fn: (room: Room, player: Player) => string | null) {
    const room = this.socketRoom.get(socket.id);
    const player = room?.seatOfSocket(socket.id) ?? null;
    if (!room || player === null) return { ok: false as const, error: 'You are not in a game' };
    const error = fn(room, player);
    return error ? { ok: false as const, error } : { ok: true as const };
  }

  private leaveCurrent(socket: GameSocket): void {
    if (this.queue?.socket.id === socket.id) this.queue = null;
    const room = this.socketRoom.get(socket.id);
    if (!room) return;
    this.socketRoom.delete(socket.id);
    room.leave(socket.id);
  }

  private remove(room: Room): void {
    // Keep finished/in-progress rooms briefly so a refresh can rejoin; drop empty waiting rooms now.
    const drop = () => {
      if (!room.seats.some((s) => s?.socketId)) {
        room.dispose();
        this.rooms.delete(room.code);
      }
    };
    if (room.phase === 'waiting') drop();
    else setTimeout(drop, 5 * 60 * 1000);
  }
}

function sanitizePlacement(input: unknown): Placement[] {
  if (!Array.isArray(input)) return [];
  return input.slice(0, 30).map((p) => ({ rank: Number(p?.rank), x: Number(p?.x), y: Number(p?.y) }));
}

type AckResult = Parameters<Ack>[0];

function safeAck(ack: Ack | undefined, fn: () => AckResult) {
  let res: AckResult;
  try {
    res = fn();
  } catch (e) {
    res = { ok: false, error: e instanceof Error ? e.message : 'Server error' };
  }
  if (typeof ack === 'function') ack(res);
}

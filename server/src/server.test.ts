import type { AddressInfo } from 'node:net';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { io as connect, type Socket } from 'socket.io-client';
import { randomPlacement, type ClientToServer, type Player, type RoomView, type ServerToClient } from '@gog/shared';
import { createGameServer } from './app.ts';

type Client = Socket<ServerToClient, ClientToServer>;

let url = '';
let server: ReturnType<typeof createGameServer>;

beforeAll(async () => {
  server = createGameServer({ eventsPerSecond: 1000 });
  await new Promise<void>((r) => server.http.listen(0, r));
  url = `http://localhost:${(server.http.address() as AddressInfo).port}`;
});

afterAll(async () => {
  for (const room of server.lobby.rooms.values()) room.dispose();
  await server.io.close();
});

function client(): Promise<{ socket: Client; views: RoomView[]; latest: () => RoomView }> {
  return new Promise((resolve) => {
    const socket: Client = connect(url, { transports: ['websocket'], forceNew: true });
    const views: RoomView[] = [];
    socket.on('room', (v) => views.push(v));
    socket.on('connect', () => resolve({ socket, views, latest: () => views[views.length - 1] }));
  });
}

const call = <T extends unknown[]>(fn: (...args: [...T, (r: any) => void]) => void, ...args: T) =>
  new Promise<any>((resolve) => fn(...args, resolve));

const waitFor = async (check: () => boolean, ms = 3000) => {
  const start = Date.now();
  while (!check()) {
    if (Date.now() - start > ms) throw new Error('timeout');
    await new Promise((r) => setTimeout(r, 10));
  }
};

describe('online play', () => {
  it('private room: full game where neither side ever sees enemy ranks', async () => {
    const a = await client();
    const b = await client();
    const created = await call(a.socket.emit.bind(a.socket, 'createRoom'), 'Alice');
    expect(created.ok).toBe(true);
    const joined = await call(b.socket.emit.bind(b.socket, 'joinRoom'), created.code.toLowerCase(), 'Bob');
    expect(joined.ok).toBe(true);
    await waitFor(() => a.latest()?.phase === 'setup' && b.latest()?.phase === 'setup');

    const pa = a.latest().you;
    const pb = b.latest().you;
    expect(pa).not.toBe(pb);

    // Bad setup rejected.
    const bad = await call(a.socket.emit.bind(a.socket, 'submitSetup'), randomPlacement(pb));
    expect(bad.ok).toBe(false);

    expect((await call(a.socket.emit.bind(a.socket, 'submitSetup'), randomPlacement(pa))).ok).toBe(true);
    expect((await call(b.socket.emit.bind(b.socket, 'submitSetup'), randomPlacement(pb))).ok).toBe(true);
    await waitFor(() => a.latest()?.phase === 'playing' && b.latest()?.phase === 'playing');

    const players: Record<Player, typeof a> = { [pa]: a, [pb]: b } as Record<Player, typeof a>;
    let rand = 42;
    const next = () => (rand = (rand * 1664525 + 1013904223) % 4294967296) / 4294967296;

    for (let turn = 0; turn < 600; turn++) {
      const view = a.latest();
      if (view.phase !== 'playing') break;
      const mover = players[view.turn];
      const mv = mover.latest();
      const mine = mv.pieces.filter((p) => p.owner === mv.you);
      const options = mine.flatMap((p) =>
        [
          [1, 0],
          [-1, 0],
          [0, 1],
          [0, -1],
        ]
          .map(([dx, dy]) => ({ id: p.id, to: { x: p.x + dx, y: p.y + dy } }))
          .filter(({ to }) => to.x >= 0 && to.x < 9 && to.y >= 0 && to.y < 8)
          .filter(({ to }) => !mine.some((q) => q.x === to.x && q.y === to.y)),
      );
      const pick = options[Math.floor(next() * options.length)];
      const before = mv.moveCount;
      const res = await call(mover.socket.emit.bind(mover.socket, 'move'), pick.id, pick.to);
      expect(res).toEqual({ ok: true });
      await waitFor(() => a.latest().moveCount > before || a.latest().phase === 'finished');
      await waitFor(() => b.latest().moveCount === a.latest().moveCount && b.latest().phase === a.latest().phase);
    }

    // Hidden information held on every update received while playing.
    for (const c of [a, b]) {
      for (const v of c.views.filter((v) => v.phase !== 'finished')) {
        expect(v.pieces.filter((p) => p.owner !== v.you).every((p) => p.rank === null)).toBe(true);
      }
    }

    // Wrong-turn move is rejected.
    if (a.latest().phase === 'playing') {
      const notMover = players[a.latest().turn === 0 ? 1 : 0];
      const p = notMover.latest().pieces.find((q) => q.owner === notMover.latest().you)!;
      const r = await call(notMover.socket.emit.bind(notMover.socket, 'move'), p.id, { x: p.x, y: p.y + 1 });
      expect(r.ok).toBe(false);
      notMover.socket.emit('resign');
      await waitFor(() => a.latest().phase === 'finished');
    }

    const end = a.latest();
    expect(end.phase).toBe('finished');
    expect(end.endReason).toBeTruthy();
    expect(end.pieces.every((p) => p.rank !== null)).toBe(true);

    a.socket.close();
    b.socket.close();
  }, 60000);

  it('quick match pairs two queued players and supports rejoin', async () => {
    const a = await client();
    const b = await client();
    let matched: { code: string; token: string } | null = null;
    a.socket.on('matched', (code, token) => (matched = { code, token }));
    expect((await call(a.socket.emit.bind(a.socket, 'quickMatch'), 'A')).ok).toBe(true);
    const rb = await call(b.socket.emit.bind(b.socket, 'quickMatch'), 'B');
    expect(rb.code).toBeTruthy();
    await waitFor(() => matched !== null);
    expect(matched!.code).toBe(rb.code);
    await waitFor(() => a.latest()?.phase === 'setup');

    // Player A drops and comes back on a new socket.
    a.socket.close();
    await waitFor(() => b.latest().seats.some((s) => s && !s.connected));
    const a2 = await client();
    const rj = await call(a2.socket.emit.bind(a2.socket, 'rejoin'), matched!.code, matched!.token);
    expect(rj.ok).toBe(true);
    await waitFor(() => a2.latest()?.phase === 'setup');
    await waitFor(() => b.latest().seats.every((s) => s?.connected));

    a2.socket.close();
    b.socket.close();
  });
});

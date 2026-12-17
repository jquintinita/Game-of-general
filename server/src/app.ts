import { createReadStream, existsSync, statSync } from 'node:fs';
import { createServer } from 'node:http';
import { extname, join, normalize, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Server, type Socket } from 'socket.io';
import type { ClientToServer, ServerToClient } from '@gog/shared';
import { Lobby } from './lobby.ts';

const STATIC_DIR = resolve(fileURLToPath(new URL('.', import.meta.url)), '../../client/dist');

const MIME: Record<string, string> = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript',
  '.css': 'text/css',
  '.webp': 'image/webp',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.json': 'application/json',
  '.mp3': 'audio/mpeg',
  '.ico': 'image/x-icon',
};

/** Builds the HTTP + Socket.IO server. Serves the built client when it exists, so one process hosts the whole game. */
export function createGameServer(options: { eventsPerSecond?: number } = {}) {
  const http = createServer((req, res) => {
    if (req.url === '/health') {
      res.writeHead(200, { 'content-type': 'text/plain' }).end('ok');
      return;
    }
    if (!existsSync(STATIC_DIR)) {
      res.writeHead(404).end('Client not built. Run `npm run build`, or use the Vite dev server.');
      return;
    }
    const urlPath = decodeURIComponent((req.url ?? '/').split('?')[0]);
    let file = normalize(join(STATIC_DIR, urlPath));
    if (!file.startsWith(STATIC_DIR)) {
      res.writeHead(403).end();
      return;
    }
    if (!existsSync(file) || statSync(file).isDirectory()) file = join(STATIC_DIR, 'index.html');
    const ext = extname(file);
    res.writeHead(200, {
      'content-type': MIME[ext] ?? 'application/octet-stream',
      'cache-control': ext === '.html' ? 'no-cache' : 'public, max-age=31536000, immutable',
    });
    createReadStream(file).pipe(res);
  });

  const io = new Server<ClientToServer, ServerToClient>(http, {
    cors: { origin: process.env.CORS_ORIGIN?.split(',') ?? true },
  });

  const lobby = new Lobby((room) => {
    for (const player of [0, 1] as const) {
      const socketId = room.seats[player]?.socketId;
      if (socketId) io.to(socketId).emit('room', room.viewFor(player));
    }
  }, options.eventsPerSecond);

  io.on('connection', (socket: Socket<ClientToServer, ServerToClient>) => lobby.attach(socket));

  return { http, io, lobby };
}

import { createHash } from 'node:crypto';
import type { IncomingMessage, ServerResponse } from 'node:http';
import { GameApi } from './api.ts';

const MAX_BODY = 16 * 1024;

/**
 * Tells connections apart, so one person cannot flood the public chat from many tabs. Only a
 * keyed hash is ever kept, never the address. Vercel sets x-real-ip itself.
 */
function connectionId(req: IncomingMessage): string {
  const real = process.env.VERCEL ? req.headers['x-real-ip'] : undefined;
  const address = String(real ?? req.socket.remoteAddress ?? '');
  const salt = process.env.KV_REST_API_TOKEN ?? process.env.UPSTASH_REDIS_REST_TOKEN ?? '';
  return createHash('sha256').update(`${salt}|${address}`).digest('hex').slice(0, 12);
}

/** Node HTTP adapter for the game API, shared by the Vercel function and the local server. */
export function apiHandler(api: GameApi) {
  return async (req: IncomingMessage, res: ServerResponse) => {
    res.setHeader('cache-control', 'no-store');
    if (req.method !== 'POST') {
      res.writeHead(405, { 'content-type': 'application/json' }).end('{"ok":false,"error":"POST only"}');
      return;
    }
    let raw = '';
    for await (const chunk of req) {
      raw += chunk;
      if (raw.length > MAX_BODY) {
        res.writeHead(413).end();
        return;
      }
    }
    let body: unknown = null;
    try {
      body = JSON.parse(raw || 'null');
    } catch {
      /* handled as an invalid request below */
    }
    const result = await api.handle(body, connectionId(req));
    res.writeHead(200, { 'content-type': 'application/json' }).end(JSON.stringify(result));
  };
}

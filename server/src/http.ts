import type { IncomingMessage, ServerResponse } from 'node:http';
import { GameApi } from './api.ts';

const MAX_BODY = 16 * 1024;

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
    const result = await api.handle(body);
    res.writeHead(200, { 'content-type': 'application/json' }).end(JSON.stringify(result));
  };
}

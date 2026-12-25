import { createHash } from 'node:crypto';
import type { IncomingMessage, ServerResponse } from 'node:http';
import { Accounts } from './accounts.ts';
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

const COOKIE = 'gog_account';
const COOKIE_SECONDS = 60 * 24 * 60 * 60;

function readSession(req: IncomingMessage): string | null {
  const found = (req.headers.cookie ?? '').split(/;\s*/).find((c) => c.startsWith(`${COOKIE}=`));
  return found ? found.slice(COOKIE.length + 1, COOKIE.length + 101) : null;
}

/** The page's own scripts cannot read this cookie, and other sites cannot send it with a request. */
function sessionCookie(secret: string | null): string {
  const secure = process.env.VERCEL ? '; Secure' : '';
  return `${COOKIE}=${secret ?? ''}; Path=/api; HttpOnly; SameSite=Lax; Max-Age=${secret ? COOKIE_SECONDS : 0}${secure}`;
}

/** False for a request that a different website's page sent. */
function sameSite(req: IncomingMessage): boolean {
  const from = req.headers['sec-fetch-site'];
  return from === undefined || from === 'same-origin' || from === 'none';
}

/** Node HTTP adapter for the game API, shared by the Vercel function and the local server. */
export function apiHandler(api: GameApi, accounts: Accounts | null = null) {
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
    const session = readSession(req);
    let result: unknown;
    if (Accounts.handles(body)) {
      if (!sameSite(req)) return void res.writeHead(403).end();
      if (accounts) {
        const reply = await accounts.handle(body, session);
        if (reply.session !== undefined) res.setHeader('set-cookie', sessionCookie(reply.session));
        result = reply.response;
      } else {
        result = { ok: true, clientId: null, account: null };
      }
    } else {
      result = await api.handle(body, connectionId(req), session);
    }
    res.writeHead(200, { 'content-type': 'application/json' }).end(JSON.stringify(result));
  };
}

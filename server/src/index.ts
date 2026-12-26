import { createReadStream, existsSync, statSync } from 'node:fs';
import { createServer } from 'node:http';
import { extname, join, normalize, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { accountsFromEnv } from './accounts.ts';
import { GameApi } from './api.ts';
import { apiHandler } from './http.ts';
import { storeFromEnv } from './store.ts';

/** Local server: the same API as on Vercel, plus the built client. Memory storage unless Redis env vars are set. */
const PORT = Number(process.env.PORT ?? 3001);
const STATIC_DIR = resolve(fileURLToPath(new URL('.', import.meta.url)), '../../client/dist');
const MIME: Record<string, string> = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript',
  '.css': 'text/css',
  '.webp': 'image/webp',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
};

const store = storeFromEnv();
const accounts = await accountsFromEnv(store);
const api = apiHandler(new GameApi(store, Date.now, accounts), accounts);

createServer((req, res) => {
  const path = decodeURIComponent((req.url ?? '/').split('?')[0]);
  if (path === '/api/game') return void api(req, res);
  if (!existsSync(STATIC_DIR)) return void res.writeHead(404).end('Client not built: run `npm run build`.');
  let file = normalize(join(STATIC_DIR, path));
  if (!file.startsWith(STATIC_DIR)) return void res.writeHead(403).end();
  if (!existsSync(file) || statSync(file).isDirectory()) file = join(STATIC_DIR, 'index.html');
  res.writeHead(200, { 'content-type': MIME[extname(file)] ?? 'application/octet-stream' });
  createReadStream(file).pipe(res);
}).listen(PORT, () => console.log(`Game of the Generals on http://localhost:${PORT}`));

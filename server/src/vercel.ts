import { accountsFromEnv } from './accounts.ts';
import { GameApi } from './api.ts';
import { apiHandler } from './http.ts';
import { storeFromEnv } from './store.ts';

const store = storeFromEnv();
const accounts = await accountsFromEnv(store);

/** Vercel function entry (bundled to .vercel/output/functions/api/game.func). */
export default apiHandler(new GameApi(store, Date.now, accounts), accounts);

import { GameApi } from './api.ts';
import { apiHandler } from './http.ts';
import { storeFromEnv } from './store.ts';

/** Vercel function entry (bundled to .vercel/output/functions/api/game.func). */
export default apiHandler(new GameApi(storeFromEnv()));

# Game of the Generals (Salpakan) — 3D online

A 3D, browser-based Game of the Generals for two players online. The game server is the arbiter, so neither player can see the other's ranks.

- Plan and full rules: [docs/plan.md](docs/plan.md) (live version: https://claude.ai/artifact/3y7DRoF1t4NeB2E2HYpD9r)
- Character art: [assets/characters/](assets/characters/) — all 15 piece types, transparent 1728 × 2304 PNGs (flag is 864 × 1152)

## Status

Playable: online 1v1 with private rooms and quick match, full rules, 3D board with animations.
The lobby has a public chat with a list of players online, who can be invited to a game. Messages pass a word filter
(`packages/shared/src/moderation.ts`), and players can mute or report each other.
Against the computer there are three levels (`packages/shared/src/ai.ts`, and `aiHard.ts` for Hard). None of them sees
hidden ranks.
Players can sign in with Google for ranked matches: Elo points, military ranks, a profile and a leaderboard. Guests can
play everything else. Every ranked game is saved with its setups and timed moves.
Not yet built: replays, spectators, tournaments.

## Stack

- `packages/shared`: rules engine (TypeScript, no dependencies) used by both server and client
- `server`: stateless game API (`POST /api/game`). The server is the arbiter: each player only ever receives
  their own ranks. Games live in Redis (Upstash) between requests; timers are applied on each request
- `client`: React + React Three Fiber (Three.js) 3D board, plain CSS overlay, WebAudio sound. Polls the API
  about once a second

## Run locally

```sh
npm install
npm run dev          # API on :3001 (in-memory storage), client on http://localhost:5173
```

Open two browser windows to play yourself.

## Test

```sh
npm test             # rules + API tests
npm run typecheck
```

## Accounts and ranked games

- `packages/shared/src/rating.ts`: points and military ranks. `server/src/accounts.ts`: sign-in, profiles, results.
  `server/src/db.ts`: Postgres tables, created on first use
- Set `DATABASE_URL` (Postgres, such as Neon) and `GOOGLE_CLIENT_ID` (a Google web client with the site's address under
  Authorized JavaScript origins). Without both, the game runs with guest play only and hides the ranked button
- A local server uses an in-memory Postgres and a test sign-in, so no setup is needed
- To run the account tests against a real, empty Postgres: `TEST_DATABASE_URL=postgres://... npx vitest run server`

## Deploy (Vercel)

1. Import the repo in Vercel. `vercel.json` sets the build (`node scripts/build-vercel.mjs`), which outputs the
   static client and one function at `/api/game` using the Build Output API.
2. Add **Upstash for Redis** from the Vercel Marketplace (Storage tab) and connect it to the project. It sets
   `KV_REST_API_URL` and `KV_REST_API_TOKEN`, which the server reads.
3. Redeploy.
4. Page views and visitors show in the project's **Analytics** tab (Vercel Web Analytics, switched on there). Room codes
   are removed from the page address before it is sent.

Usage on free tiers: each player polls about once a second during a game, and every 4 seconds in
the lobby (slower when idle, stopping after 10 minutes).

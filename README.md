# Game of the Generals (Salpakan) — 3D online

A 3D, browser-based Game of the Generals for two players online. The game server is the arbiter, so neither player can see the other's ranks.

- Plan and full rules: [docs/plan.md](docs/plan.md) (live version: https://claude.ai/artifact/3y7DRoF1t4NeB2E2HYpD9r)
- Character art: [assets/characters/](assets/characters/) — all 15 piece types, transparent 1728 × 2304 PNGs (flag is 864 × 1152)

## Status

Playable: online 1v1 with private rooms and quick match, full rules, 3D board with animations.
Not yet built: accounts, ratings, match history, computer opponent.

## Stack

- `packages/shared`: rules engine (TypeScript, no dependencies) used by both server and client
- `server`: Node.js + Socket.IO. The server is the arbiter: each player only ever receives their own ranks
- `client`: React + React Three Fiber (Three.js) 3D board, plain CSS overlay, WebAudio sound

## Run locally

```sh
npm install
npm run dev          # server on :3001, client on http://localhost:5173
```

Open two browser windows to play yourself.

## Test

```sh
npm test             # rules + online integration tests
npm run typecheck
```

## Production

```sh
npm run build        # builds the client into client/dist
npm start            # one process serves the client and the game on $PORT (default 3001)
```

A `Dockerfile` and a Render blueprint (`render.yaml`) are included. Any host that keeps a Node
process running with WebSockets works (Render, Fly.io, Railway). Serverless hosts like Vercel do not.

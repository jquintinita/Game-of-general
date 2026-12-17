# Game of the Generals (Salpakan) — 3D online

A 3D, browser-based Game of the Generals for two players online. The game server is the arbiter, so neither player can see the other's ranks.

- Plan and full rules: [docs/plan.md](docs/plan.md) (live version: https://claude.ai/artifact/3y7DRoF1t4NeB2E2HYpD9r)
- Character art: [assets/characters/](assets/characters/) — all 15 piece types, transparent 1728 × 2304 PNGs (flag is 864 × 1152)

## Status

Planning. No game code yet. Phase 1 (shared rules engine) starts on go-ahead.

## Proposed stack

React + React Three Fiber (Three.js), Colyseus game server (Node.js, WebSockets), Postgres, TypeScript throughout.

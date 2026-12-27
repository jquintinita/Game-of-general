# Game of the Generals online: rules and build plan

Dec 17, 2026 · @Joseph

## Summary

Build a 3D, browser-based Game of the Generals where two people play online, with the server acting as the arbiter so neither player can see hidden ranks. Recommended stack: React + React Three Fiber (Three.js) for the 3D board, a Node.js game server on Colyseus (WebSockets) for rooms and matchmaking, and Postgres for accounts and match history.

- **3D view:** a tilted 3D battlefield board; your 12 uploaded figurines stand on it as camera-facing cutouts (they already have transparent backgrounds), enemy pieces show as identical face-down tiles.
- **Hidden information:** each player’s browser only ever receives its own ranks. Challenge results come from the server as win, lose or split, never the enemy’s rank.
- **Delivery:** five phases, from a playable hot-seat prototype to ranked online matches with full animation. Rough guess: 10 to 14 weeks for one developer.
- **Art:** all 15 piece figurines are in hand, so no art blocks the start.

## Rules of the game

Game of the Generals (Salpakan) is a two-player hidden-information war game, invented by Sofronio H. Pasola Jr. in the Philippines in 1970 and released in 1973 ([Wikipedia](https://en.wikipedia.org/wiki/Game_of_the_Generals)).

### Board and pieces

The board is 9 columns by 8 rows (72 squares). Each player has 21 pieces, ranked highest to lowest:

| Rank | Piece | Count |
| --- | --- | --- |
| 1 | 5-Star General | 1 |
| 2 | 4-Star General | 1 |
| 3 | 3-Star General | 1 |
| 4 | 2-Star General | 1 |
| 5 | 1-Star General | 1 |
| 6 | Colonel | 1 |
| 7 | Lieutenant Colonel | 1 |
| 8 | Major | 1 |
| 9 | Captain | 1 |
| 10 | 1st Lieutenant | 1 |
| 11 | 2nd Lieutenant | 1 |
| 12 | Sergeant | 1 |
| 13 | Private | 6 |
| special | Spy | 2 |
| special | Flag | 1 |

### Setup

- Each player places all 21 pieces face-down on the 3 rows nearest them (27 squares), so 6 squares stay empty. Any arrangement is allowed.
- The 2 middle rows start empty.
- Players agree who moves first (the app will pick at random).

### Movement

- Players alternate turns, moving one piece one square forward, backward or sideways. No diagonal moves, no jumps.
- A piece cannot move onto a square held by its own side.

### Challenges

Moving onto an enemy piece is a challenge. The arbiter compares ranks secretly and removes the loser without showing its rank to the opponent.

- Higher rank beats lower rank.
- Equal ranks: both are removed (a “split”).
- Spy beats every rank from Sergeant up to 5-Star General.
- Private beats the Spy. Every other piece beats the Private.
- Spy vs Spy and Private vs Private split.
- Any piece, including the Flag, captures the enemy Flag. If the two Flags meet, the one that moved (the challenger) wins.
- The Flag loses to every piece that challenges it.
- A Flag that challenges any piece other than the enemy Flag is lost, and its owner loses the game.

### The arbiter

The arbiter is a neutral third party who sees both pieces in a challenge, announces only which piece survives, and never reveals ranks. In this app the server is the arbiter.

### Winning

1. Capture the enemy Flag.
2. Move your Flag to the far row. If no enemy piece is next to that square, you win at once. If an enemy piece is adjacent, the Flag must survive the opponent’s next turn; if it isn’t challenged, you win.
3. The opponent resigns.

### Draws

Either player may offer a draw at any time. If the other accepts, the game ends tied; otherwise play continues.

### Rules the app must decide (guesses)

The sources do not settle these, so the plan proposes defaults:

- **Turn timer:** guess 60 seconds per move, with a chess-style total clock as an option.
- **Setup timer:** guess 3 minutes, with a “random layout” button.
- **Repetition:** no official rule found; guess a draw offer is prompted after the same position repeats 3 times.
- **No legal move:** not covered; guess the stuck player loses.
- **End of game:** pieces are revealed to both players (the courtesy in physical play).

## Character art

All 15 piece types now have art (Spy, Private and Sergeant added 2026-12-18). All are 1728 × 2304 PNGs (one is 864 × 1152) with transparent backgrounds, rendered as stylized 3D soldiers on bronze bases with the rank engraved.

| Piece | Art |
| --- | --- |
| 5-Star to 1-Star General (5) | Uploaded |
| Colonel, Lt. Colonel, Major, Captain | Uploaded |
| 1st Lieutenant, 2nd Lieutenant | Uploaded |
| Sergeant | Uploaded |
| Private (used 6 times) | Uploaded |
| Spy (trench coat, binoculars; used 2 times) | Uploaded |
| Flag | Uploaded |

**How the art becomes 3D.** The images are flat pictures, not 3D models. Two options:

1. **Phase 1 default: billboards.** Each figurine stands on the board as a cutout that turns to face the camera, with a real 3D base and shadow under it. Fast, and keeps your art exactly as drawn.
2. **Later: true 3D models.** Convert each figurine to a rigged .glb model (an image-to-3D tool or a 3D artist), so pieces can walk, salute and fight with skeletal animation. Guess: the biggest cost and time item in the project.

To do with the art: export one 512 px and one 1024 px WebP per piece, and make the bronze-base inscriptions match the in-game rank names.

## Tech stack

One TypeScript codebase across browser and server, so the rules engine is written once and shared.

| Layer | Choice | Why |
| --- | --- | --- |
| 3D rendering | [React Three Fiber](https://r3f.docs.pmnd.rs/) on Three.js, with drei helpers | Declarative 3D in React; large ecosystem for cameras, shadows, effects |
| Effects | @react-three/postprocessing | Bloom, depth of field, vignette for the cinematic look |
| UI and menus | React, Tailwind CSS | Lobby, profile, settings overlaid on the 3D scene |
| Animation | GSAP for tweened moves and camera, Three.js AnimationMixer for rigged models later | Precise timelines for the challenge cinematic |
| Client state | Zustand | Small, works well with R3F |
| Game server | Node.js with [Colyseus](https://colyseus.io/) | Rooms, matchmaking and reconnection built in; per-client state filtering for hidden ranks |
| Shared rules | A pure TypeScript package (moves, challenges, win checks) | Same code in server and client; unit tested |
| Database | Postgres (Supabase or Neon) via Prisma | Accounts, match history, ratings |
| Auth | Guest play plus Google sign-in (Supabase Auth or Auth.js) | Low friction to start a game |
| Hosting | Web client on Vercel; game server on Fly.io or Railway | WebSocket servers need a long-running host, which Vercel functions are not |
| Sound | Howler.js | Footsteps, clash, fanfare |

Alternatives considered: Babylon.js (heavier, less React-friendly) and Socket.IO by hand (more work for rooms and reconnection).

## Server arbiter and hidden ranks

The server holds the only full copy of the board; each browser gets a filtered view, so cheating by inspecting network traffic or code reveals nothing.

**What each player receives**

- Own pieces: id, square, rank.
- Enemy pieces: id and square only. Rank is never sent until the game ends.
- Piece ids are random per game, so an id cannot hint at a rank.

**A challenge, step by step**

1. Player A sends `move(pieceId, toSquare)`.
2. Server checks: A’s turn, piece belongs to A, one orthogonal step, not onto own piece.
3. If the square holds an enemy piece, the server resolves the challenge with the shared rules.
4. Server sends A: “attacker won / lost / split”. Sends B the same, from B’s side. Neither gets the other’s rank.
5. Server checks win conditions (Flag captured, Flag on far row with the adjacency rule) and starts the next turn timer.
6. At game end, server reveals all ranks to both players for the replay.

**Other server duties**

- Setup is validated: exactly 21 pieces, correct counts, all in the player’s 3 home rows.
- Every move is logged, so games can be replayed and disputes checked.
- Rate limits and a move timeout stop stalling and spam.

## Online play, matchmaking and rooms

Players connect over WebSockets to a Colyseus game room; each match is one room with 2 players and optional spectators.

- **Quick match:** joins a queue and pairs the next available player. With ratings (phase 4), pairs within a widening rating band.
- **Private room:** creates a 6-character code or invite link to play a friend.
- **Room states:** waiting, setup (both arrange pieces in secret), playing, finished.
- **Reconnection:** a dropped player has 60 seconds (guess) to rejoin before forfeiting; the room keeps their seat.
- **Spectators (later):** see only face-down pieces and outcomes, never ranks, until the end.
- **Rematch:** one click after the game, same room.
- **Chat:** preset quick messages first (safer); free text with a filter later.
- **Ratings:** Elo or Glicko-2 per player, stored in Postgres after each finished game.
- **Scale:** one small server handles hundreds of concurrent rooms (guess; each room is tiny). Add Colyseus’ Redis driver to run several servers when needed.

## 3D scene and animation

The game is fully 3D: a tabletop battlefield in a war-room setting, with an orbiting camera the player can rotate and zoom.

**Scene**

- 9 × 8 board as a terrain diorama (grass, sandbags, a river line between the halves), soft shadows, warm lamp lighting.
- Your pieces: the figurines on bronze bases. Enemy pieces: identical sealed crates or hooded silhouettes, so ranks stay hidden.
- Camera presets: player view, top-down, and a close-up used for challenges.

**Key animations**

| Moment | Animation |
| --- | --- |
| Setup | Pieces drop from above and settle with a bounce; drag-and-drop with snapping squares; “randomize” shuffles them across the home rows |
| Move | Piece hops or marches one square with dust puffs and a footstep sound |
| Challenge | Camera swoops in, both pieces face off, screen flash and clash sound; the loser shatters into bronze fragments or falls; a split destroys both |
| Spy win | Shadowy smoke effect before the officer falls |
| Flag reaches far row | Glowing beacon on the square; a countdown ring if an enemy is adjacent |
| Victory / defeat | Flag raised with fireworks and confetti, or flag lowered; all pieces flip to reveal ranks |
| Idle | Billboards sway slightly; selected piece glows and shows legal squares |

**Performance targets (guesses)**

- 60 fps on a mid-range laptop, 30 fps on phones; low-quality mode turns off shadows and post-effects.
- Load under 10 MB before the first game: compressed WebP textures, KTX2 later, lazy-loaded effects.
- Animations never block the game: the server result arrives first; the animation only presents it, and can be skipped.

## Milestones

Five phases, each ending in something playable. Durations are guesses for one full-time developer: about 10 to 14 weeks in total.

1. **Rules engine and 2D test board (1 to 2 weeks).** Shared TypeScript rules with unit tests for every challenge pairing and both Flag win paths. A plain board for two players on one screen.
   - Done when: a full game can be played hot-seat with correct results.
2. **3D board, local play (2 to 3 weeks).** R3F scene, camera, billboard figurines, setup drag-and-drop, move and basic challenge animations.
   - Done when: the hot-seat game runs fully in 3D at 60 fps on a laptop.
3. **Online multiplayer (2 to 3 weeks).** Colyseus server as arbiter, private rooms with invite codes, quick match, timers, reconnection, guest accounts. Deploy client and server.
   - Done when: two people on different networks finish a game, and neither browser can see the other’s ranks.
4. **Accounts and progression (2 weeks).** Google sign-in, profiles, match history and replays, ratings, rematch, quick chat.
   - Done when: a signed-in player’s rating changes after a ranked game.
5. **Polish and launch (2 to 4 weeks).** Full challenge cinematics, particles, sound and music, mobile controls, tutorial, low-quality mode. Optional: rigged 3D models and a computer opponent.
   - Done when: a public beta is shared with first players.

## Open questions

- [ ] Decided: repeated pieces (6 Privates, 2 Spies) get small visual variations (tint, pose sway, base wear) so they don’t look cloned.
- [ ] Billboards first, or go straight to rigged 3D models (more time and cost)?
- [ ] Desktop first, or phones equally from day one?
- [ ] Accept the proposed timers (60 s per move, 3 min setup) and repetition rule?
- [ ] Should there be a computer opponent for solo play, and in which phase?
- [ ] Name, domain and where the code should live (a new GitHub repo)?

Guesses in this plan: timers, repetition and no-legal-move rules, reconnection window, server capacity, performance targets and all durations.

import { useMemo, useReducer, useRef } from 'react';
import { useThree } from '@react-three/fiber';
import { Rank, type LastMove, type RoomView } from '@gog/shared';
import { squareToWorld, useGame } from '../store.ts';
import {
  anim,
  now,
  hash01,
  meleeBlows,
  pickGait,
  T_DEATH,
  T_END,
  T_IMPACT,
  GAITS,
  SALUTE_DUR,
  CLASH_FRAC,
  MELEE_FRAC,
  RANDOM_STYLES,
  SHOTS,
  type FightStyle,
} from './anim.ts';
import { sfx } from '../ui/sound.ts';
import { capturedBy } from '../ui/battleLog.ts';
import { TEAM_COLOR } from './assets.ts';
import { clearScheduled, fx, schedule } from './Particles.tsx';
import { Piece, type PieceItem } from './Piece.tsx';

/** Delay after T_DEATH until the toppling loser hits the board and shatters. */
const SHATTER_DELAY = 0.36;

/** A small static muster for the lobby backdrop, behind and beside the player's commander. */
const LOBBY: PieceItem[] = [
  { key: 'l1', owner: 0, rank: Rank.FiveStarGeneral, x: 4, y: 1, interactive: false },
  { key: 'l2', owner: 0, rank: Rank.Captain, x: 5, y: 2, interactive: false },
  { key: 'l3', owner: 0, rank: Rank.Spy, x: 6, y: 2, interactive: false },
  { key: 'l4', owner: 0, rank: Rank.Private, x: 4, y: 3, interactive: false },
  { key: 'l5', owner: 0, rank: Rank.Flag, x: 3, y: 4, interactive: false },
  { key: 'l6', owner: 1, rank: Rank.Colonel, x: 4, y: 6, interactive: false },
  { key: 'l7', owner: 1, rank: Rank.Major, x: 6, y: 5, interactive: false },
  { key: 'l8', owner: 1, rank: null, x: 2, y: 5, interactive: false },
  { key: 'l9', owner: 1, rank: null, x: 3, y: 6, interactive: false },
];

/**
 * Turn a new lastMove into animation events. Returns pieces that died and must stay
 * rendered (ghosts) until their death animation ends.
 */
function startMoveEvents(lm: LastMove, prev: RoomView): PieceItem[] {
  const t0 = now();
  // A quick answer must not cut short the move before it.
  for (const [id, ev] of anim.events) {
    if (ev.kind !== 'move' || t0 > ev.start + GAITS[ev.gait ?? 'walk'].dur + SALUTE_DUR) anim.events.delete(id);
  }
  anim.epoch++;
  clearScheduled();
  const [fx0, , fz0] = squareToWorld(lm.from.x, lm.from.y);
  const [tx, , tz] = squareToWorld(lm.to.x, lm.to.y);
  const base = { fx: fx0, fz: fz0, tx, tz, start: t0 };

  anim.fight = lm.challenge ? { x: (fx0 + tx) / 2, z: (fz0 + tz) / 2, dx: tx - fx0, dz: tz - fz0, start: t0 } : null;
  if (!lm.challenge) {
    const gait = anim.forceGait ?? pickGait(`${lm.pieceId}:${lm.to.x},${lm.to.y}:${prev.log.length}:gait`);
    anim.events.set(lm.pieceId, { ...base, kind: 'move', survives: true, gait });
    if (gait === 'jump') schedule(GAITS.jump.dur * 0.92, () => fx.dust(tx, tz));
    return [];
  }

  const { defenderId, outcome } = lm.challenge;
  const atkLives = outcome === 'attacker';
  const defLives = outcome === 'defender';
  const attacker = prev.pieces.find((p) => p.id === lm.pieceId);
  const defender = prev.pieces.find((p) => p.id === defenderId);
  // A Spy always fights with its knife; otherwise a random style, the same for this move on replays.
  const spy = attacker?.rank === Rank.Spy || defender?.rank === Rank.Spy;
  const style: FightStyle = anim.forceStyle
    ? anim.forceStyle
    : spy
      ? 'knife'
      : RANDOM_STYLES[
          Math.floor(hash01(`${lm.pieceId}:${lm.to.x},${lm.to.y}:${prev.log.length}`) * RANDOM_STYLES.length)
        ];
  anim.events.set(lm.pieceId, { ...base, kind: 'attack', survives: atkLives, style });
  anim.events.set(defenderId, { ...base, kind: 'defend', survives: defLives, style });

  const dx = tx - fx0;
  const dz = tz - fz0;
  const mineAttacks = lm.player === useGame.getState().view?.you;
  if (style === 'shoot') {
    // Firefight: each shot flies from the shooter's rifle to the other piece.
    const len = Math.hypot(dx, dz) || 1;
    const ux = dx / len;
    const uz = dz / len;
    const ax = fx0 + dx * 0.12;
    const az = fz0 + dz * 0.12;
    for (const [at, byAttacker] of SHOTS) {
      schedule(at, () => {
        if (byAttacker) fx.shot(ax + ux * 0.34, 0.62, az + uz * 0.34, tx - ux * 0.15, tz - uz * 0.15);
        else fx.shot(tx - ux * 0.34, 0.62, tz - uz * 0.34, ax + ux * 0.15, az + uz * 0.15);
        sfx.shot(byAttacker !== mineAttacks);
      });
    }
  } else {
    // Close combat: a thud (or a blade swish) and a puff of dust where each blow lands.
    const mx = fx0 + dx * (MELEE_FRAC + 1) * 0.5;
    const mz = fz0 + dz * (MELEE_FRAC + 1) * 0.5;
    for (const [at, byAttacker] of meleeBlows(style)) {
      schedule(at, () => {
        const far = byAttacker !== mineAttacks;
        if (style === 'knife') sfx.slash(far);
        else if (style === 'kick') sfx.kick(far);
        else sfx.punch(far);
        fx.dust(mx + (byAttacker ? 1 : -1) * dx * 0.12, mz + (byAttacker ? 1 : -1) * dz * 0.12);
      });
    }
  }
  schedule(T_IMPACT, () => sfx.clash());

  // Clash point, a bit short of the defender.
  const ix = fx0 + (tx - fx0) * (CLASH_FRAC + 0.2);
  const iz = fz0 + (tz - fz0) * (CLASH_FRAC + 0.2);
  schedule(T_IMPACT, () => {
    fx.sparks(ix, 0.7, iz);
    anim.shakeStart = now();
    anim.shakeAmp = 0.09;
  });

  const ghosts: PieceItem[] = [];
  if (!atkLives && attacker) {
    const stop = CLASH_FRAC - 0.08;
    schedule(T_DEATH + SHATTER_DELAY, () =>
      fx.shards(fx0 + (tx - fx0) * stop, 0.1, fz0 + (tz - fz0) * stop, TEAM_COLOR[attacker.owner]),
    );
    ghosts.push({
      key: attacker.id,
      owner: attacker.owner,
      rank: attacker.rank,
      x: lm.from.x,
      y: lm.from.y,
      ghost: true,
      interactive: false,
    });
  }
  if (!defLives && defender) {
    schedule(T_DEATH + SHATTER_DELAY, () => fx.shards(tx, 0.1, tz, TEAM_COLOR[defender.owner]));
    ghosts.push({
      key: defender.id,
      owner: defender.owner,
      rank: defender.rank,
      x: lm.to.x,
      y: lm.to.y,
      ghost: true,
      interactive: false,
    });
  }
  return ghosts;
}

/**
 * Captured pieces stand in small grids beside the board, as the viewer sees it:
 * - your own lost pieces (with their rank labels) just outside the bottom-right corner;
 * - the enemy pieces you took (ranks stay hidden until the game ends) just outside the top-left
 *   corner, on the opponent's side.
 * Positions are in the viewer's frame; player 1 looks from the other side.
 */
const TROPHY_COLS = 3;
const TROPHY_GAP = 0.56;
const TROPHY_SIZE = 0.7;
function trophies(log: RoomView['log'], viewer: 0 | 1, tall: boolean): PieceItem[] {
  const items: PieceItem[] = [];
  const taken = capturedBy(log);
  for (const taker of [viewer, (1 - viewer) as 0 | 1]) {
    // The far (top-left) grid mirrors the near one through the board centre.
    const flip = taker === viewer ? -1 : 1;
    taken[taker].forEach((rank, i) => {
      const col = i % (tall ? 5 : TROPHY_COLS);
      const row = Math.floor(i / (tall ? 5 : TROPHY_COLS));
      // Wide screens: a grid beside the corner, growing away from the board's edge row.
      // Tall screens: rows below (or above) the board instead, growing away from it.
      const vx = flip * (tall ? 1.6 + col * TROPHY_GAP : 5.2 + col * TROPHY_GAP);
      const vz = flip * (tall ? 4.9 + row * TROPHY_GAP : 4.1 - row * TROPHY_GAP);
      const wx = viewer === 0 ? vx : -vx;
      const wz = viewer === 0 ? vz : -vz;
      items.push({
        key: `trophy-${taker}-${i}`,
        owner: (1 - taker) as 0 | 1,
        rank,
        // Board coordinates of that world spot (see squareToWorld).
        x: wx + 4,
        y: 3.5 - wz,
        interactive: false,
        size: TROPHY_SIZE,
      });
    });
  }
  return items;
}

/** A salute needs this many squares, in every direction, without an enemy. */
const SALUTE_CLEAR = 2;
/**
 * Only high ranks (Major and up) salute, and never near the enemy. Only the viewer's own pieces do:
 * a salute from a hidden enemy piece would give its rank away.
 */
function maySalute(p: PieceItem, enemies: { x: number; y: number }[], viewer: 0 | 1): boolean {
  return (
    p.owner === viewer &&
    p.rank !== null &&
    p.rank >= Rank.Major &&
    p.rank <= Rank.FiveStarGeneral &&
    !enemies.some((q) => Math.max(Math.abs(q.x - p.x), Math.abs(q.y - p.y)) <= SALUTE_CLEAR)
  );
}

export function Pieces() {
  const view = useGame((s) => s.view);
  const setup = useGame((s) => s.setup);
  const setupSubmitted = useGame((s) => s.setupSubmitted);
  const selectedId = useGame((s) => s.selectedId);
  const selectedSquare = useGame((s) => s.selectedSquare);
  const tall = useThree((s) => s.size.width < s.size.height);
  const [, rerender] = useReducer((n: number) => n + 1, 0);

  // Own bookkeeping of the last view seen, so animations work regardless of store timing.
  const seen = useRef<{ view: RoomView | null; ghosts: PieceItem[] }>({ view: null, ghosts: [] });
  if (seen.current.view !== view) {
    const prev = seen.current.view;
    seen.current.view = view;
    if (view?.phase === 'setup' && prev?.phase !== 'setup') anim.dropStart = now() + 0.15;
    if (view?.phase !== 'setup') anim.dropStart = -10;

    const lm = view?.lastMove ?? null;
    const isNewMove =
      !!view && !!lm && !!prev && prev.code === view.code && prev.phase === 'playing' && prev.lastMove?.seq !== lm.seq;
    if (isNewMove) {
      const ghosts = startMoveEvents(lm!, prev!);
      seen.current.ghosts = ghosts;
      if (ghosts.length) {
        setTimeout(
          () => {
            if (seen.current.ghosts === ghosts) {
              seen.current.ghosts = [];
              rerender();
            }
          },
          (T_END + 0.15) * 1000,
        );
      }
    } else if (!view || view.code !== prev?.code || view.phase === 'setup') {
      // Left the room or a new game: drop any running animation.
      anim.events.clear();
      anim.epoch++;
      anim.fight = null;
      seen.current.ghosts = [];
    }
  }

  const items = useMemo<PieceItem[]>(() => {
    if (!view) return LOBBY;
    if (view.phase === 'waiting') return [];
    if (view.phase === 'setup') {
      const counts = new Map<Rank, number>();
      const own: PieceItem[] = setup.map((p, i) => {
        const n = (counts.get(p.rank) ?? 0) + 1;
        counts.set(p.rank, n);
        // Key by rank + occurrence so pieces keep identity (and slide) on swap/randomize.
        return {
          key: `s${p.rank}-${n}`,
          owner: view.you,
          rank: p.rank,
          x: p.x,
          y: p.y,
          drop: i,
          interactive: !setupSubmitted,
        };
      });
      const enemy: PieceItem[] = view.pieces
        .filter((p) => p.owner !== view.you)
        .map((p) => ({ key: p.id, owner: p.owner, rank: null, x: p.x, y: p.y, interactive: false }));
      for (const p of own) p.salutes = maySalute(p, enemy, view.you);
      return [...own, ...enemy];
    }
    const live: PieceItem[] = view.pieces.map((p) => ({
      key: p.id,
      owner: p.owner,
      rank: p.rank,
      x: p.x,
      y: p.y,
      interactive: view.phase === 'playing',
    }));
    const foes = live.filter((p) => p.owner !== view.you);
    for (const p of live) p.salutes = maySalute(p, foes, view.you);
    const ids = new Set(live.map((p) => p.key));
    // While the last fight is still playing, its casualties aren't in the trophy rows yet.
    const log = seen.current.ghosts.length ? view.log.slice(0, -1) : view.log;
    return [...live, ...seen.current.ghosts.filter((g) => !ids.has(g.key)), ...trophies(log, view.you, tall)];
    // seen.current.ghosts changes are signalled via `rerender`, which the deps can't see.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [view, setup, setupSubmitted, seen.current.ghosts, tall]);

  return (
    <group>
      {items.map((it) => {
        const selected =
          view?.phase === 'setup'
            ? !!selectedSquare && selectedSquare.x === it.x && selectedSquare.y === it.y && it.owner === view.you
            : it.key === selectedId;
        return <Piece key={it.key} item={it} selected={selected} viewer={view?.you} />;
      })}
    </group>
  );
}

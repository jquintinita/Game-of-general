import { useMemo, useReducer, useRef } from 'react';
import { useTexture } from '@react-three/drei';
import * as THREE from 'three';
import { RANKS, Rank, type LastMove, type RoomView } from '@gog/shared';
import { squareToWorld, useGame } from '../store.ts';
import { anim, now, T_DEATH, T_END, T_IMPACT, HOP_DUR, CLASH_FRAC } from './anim.ts';
import { TEAM_COLOR } from './assets.ts';
import { clearScheduled, fx, schedule } from './Particles.tsx';
import { Piece, type PieceItem } from './Piece.tsx';
import { LOW_QUALITY } from './quality.ts';

const URLS = RANKS.map((r) => `/pieces/${r.art}.webp`);
useTexture.preload(URLS);

/** Rank -> loaded figurine texture. Suspends until all 15 images are loaded. */
function useFigurines(): Map<Rank, THREE.Texture> {
  const list = useTexture(URLS);
  return useMemo(() => {
    const map = new Map<Rank, THREE.Texture>();
    RANKS.forEach((r, i) => {
      const t = list[i];
      t.colorSpace = THREE.SRGBColorSpace;
      t.anisotropy = LOW_QUALITY ? 2 : 8;
      map.set(r.rank, t);
    });
    return map;
  }, [list]);
}

/** A small static muster for the lobby backdrop. */
const LOBBY: PieceItem[] = [
  { key: 'l1', owner: 0, rank: Rank.FiveStarGeneral, x: 4, y: 1, interactive: false },
  { key: 'l2', owner: 0, rank: Rank.Captain, x: 2, y: 2, interactive: false },
  { key: 'l3', owner: 0, rank: Rank.Spy, x: 6, y: 2, interactive: false },
  { key: 'l4', owner: 0, rank: Rank.Private, x: 3, y: 3, interactive: false },
  { key: 'l5', owner: 0, rank: Rank.Flag, x: 5, y: 0, interactive: false },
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
  anim.events.clear();
  anim.epoch++;
  clearScheduled();
  const t0 = now();
  const [fx0, , fz0] = squareToWorld(lm.from.x, lm.from.y);
  const [tx, , tz] = squareToWorld(lm.to.x, lm.to.y);
  const base = { fx: fx0, fz: fz0, tx, tz, start: t0 };

  if (!lm.challenge) {
    anim.events.set(lm.pieceId, { ...base, kind: 'hop', survives: true });
    schedule(HOP_DUR * 0.92, () => fx.dust(tx, tz));
    return [];
  }

  const { defenderId, outcome } = lm.challenge;
  const atkLives = outcome === 'attacker';
  const defLives = outcome === 'defender';
  anim.events.set(lm.pieceId, { ...base, kind: 'attack', survives: atkLives });
  anim.events.set(defenderId, { ...base, kind: 'defend', survives: defLives });

  // Clash point, a bit short of the defender.
  const ix = fx0 + (tx - fx0) * (CLASH_FRAC + 0.2);
  const iz = fz0 + (tz - fz0) * (CLASH_FRAC + 0.2);
  schedule(T_IMPACT, () => {
    fx.sparks(ix, 0.7, iz);
    anim.shakeStart = now();
    anim.shakeAmp = 0.09;
  });

  const ghosts: PieceItem[] = [];
  const attacker = prev.pieces.find((p) => p.id === lm.pieceId);
  const defender = prev.pieces.find((p) => p.id === defenderId);
  if (!atkLives && attacker) {
    const stop = CLASH_FRAC - 0.08;
    schedule(T_DEATH, () =>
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
    schedule(T_DEATH, () => fx.shards(tx, 0.1, tz, TEAM_COLOR[defender.owner]));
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

export function Pieces() {
  const view = useGame((s) => s.view);
  const setup = useGame((s) => s.setup);
  const setupSubmitted = useGame((s) => s.setupSubmitted);
  const selectedId = useGame((s) => s.selectedId);
  const selectedSquare = useGame((s) => s.selectedSquare);
  const textures = useFigurines();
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
    const ids = new Set(live.map((p) => p.key));
    return [...live, ...seen.current.ghosts.filter((g) => !ids.has(g.key))];
    // seen.current.ghosts changes are signalled via `rerender`, which the deps can't see.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [view, setup, setupSubmitted, seen.current.ghosts]);

  return (
    <group>
      {items.map((it) => {
        const selected =
          view?.phase === 'setup'
            ? !!selectedSquare && selectedSquare.x === it.x && selectedSquare.y === it.y && it.owner === view.you
            : it.key === selectedId;
        return (
          <Piece
            key={it.key}
            item={it}
            texture={it.rank === null ? null : (textures.get(it.rank) ?? null)}
            selected={selected}
          />
        );
      })}
    </group>
  );
}

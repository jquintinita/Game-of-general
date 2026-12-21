import { COLS, ROWS, homeRows, neighbors, type RoomView, type Square } from '@gog/shared';
import * as THREE from 'three';
import { useGame } from '../store.ts';

/** Orthogonal neighbours of the selected piece that are not occupied by your own pieces. */
export function legalTargets(view: RoomView | null, selectedId: string | null): Square[] {
  if (!view || view.phase !== 'playing' || view.turn !== view.you || !selectedId) return [];
  const piece = view.pieces.find((p) => p.id === selectedId && p.owner === view.you);
  if (!piece) return [];
  return neighbors(piece).filter((s) => !view.pieces.some((p) => p.owner === view.you && p.x === s.x && p.y === s.y));
}

/** Whether clicking this square would do something (drives the hover cursor). */
export function isClickable(x: number, y: number): boolean {
  const { view, selectedId, setupSubmitted } = useGame.getState();
  if (!view || x < 0 || y < 0 || x >= COLS || y >= ROWS) return false;
  if (view.phase === 'setup') return !setupSubmitted && homeRows(view.you).includes(y);
  if (view.phase !== 'playing' || view.turn !== view.you) return false;
  if (view.pieces.some((p) => p.owner === view.you && p.x === x && p.y === y)) return true;
  return legalTargets(view, selectedId).some((s) => s.x === x && s.y === y);
}

/** Single entry point for clicks on squares and pieces. */
export function clickSquare(x: number, y: number): void {
  const s = useGame.getState();
  const view = s.view;
  if (!view) return;
  if (view.phase === 'setup') {
    s.clickSetupSquare({ x, y });
    return;
  }
  if (view.phase !== 'playing') return;
  if (legalTargets(view, s.selectedId).some((q) => q.x === x && q.y === y)) {
    s.moveTo({ x, y });
    return;
  }
  const own = view.pieces.find((p) => p.owner === view.you && p.x === x && p.y === y);
  if (own && view.turn === view.you) s.selectPiece(own.id === s.selectedId ? null : own.id);
  else if (s.selectedId) s.selectPiece(null);
}

const GROUND = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
const hit = new THREE.Vector3();

/**
 * The legal move target on the board straight under the pointer, if any. Standing pieces (and
 * their pick cylinders) cover the squares behind them on screen, so a click that lands on a piece
 * but points at a highlighted square on the floor still moves there.
 */
export function targetUnderRay(ray: THREE.Ray): Square | null {
  const { view, selectedId } = useGame.getState();
  const targets = legalTargets(view, selectedId);
  if (!targets.length || !ray.intersectPlane(GROUND, hit)) return null;
  const x = Math.round(hit.x + 4);
  const y = Math.round(3.5 - hit.z);
  return targets.find((s) => s.x === x && s.y === y) ?? null;
}

/** Where a click on the piece at (x, y) goes: its own square if that is a move target, else a
 * move target on the floor under the pointer, else the piece itself (select or deselect). */
export function pieceClickTarget(x: number, y: number, ray: THREE.Ray): Square {
  const { view, selectedId } = useGame.getState();
  if (legalTargets(view, selectedId).some((s) => s.x === x && s.y === y)) return { x, y };
  return targetUnderRay(ray) ?? { x, y };
}

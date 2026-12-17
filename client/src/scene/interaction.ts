import { COLS, ROWS, homeRows, neighbors, type RoomView, type Square } from '@gog/shared';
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

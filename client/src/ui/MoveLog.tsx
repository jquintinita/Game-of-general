import { useEffect, useMemo, useRef } from 'react';
import type { RoomView } from '@gog/shared';
import { TEAM } from './common.tsx';
import { describe } from './battleLog.ts';
import { useViewMode } from '../scene/viewMode.ts';

/** Every move of the game, newest first, on the right side of the screen. Shown or hidden with the moves button. */
export function MoveLog({ view, delayLast = false }: { view: RoomView; delayLast?: boolean }) {
  const open = useViewMode((s) => s.moves);
  const hide = useViewMode((s) => s.toggleMoves);
  const lines = useMemo(() => describe(view.log, view.you).reverse(), [view.log, view.you]);
  const listRef = useRef<HTMLOListElement>(null);
  const them = view.you === 0 ? 1 : 0;

  // Keep the newest move in view.
  useEffect(() => {
    listRef.current?.scrollTo({ top: 0 });
  }, [lines.length]);

  if (!open) return null;
  return (
    <aside className="move-log panel open" aria-label="Moves">
      <div className="move-log-head">
        <span className="field-label">Moves</span>
        <span className="move-log-count">{lines.length}</span>
        <button className="move-log-close" onClick={hide} aria-label="Hide moves" title="Hide moves">
          ×
        </button>
      </div>
      <ol ref={listRef} className="move-log-list">
        {lines.length === 0 && <li className="move-log-empty">No moves yet</li>}
        {lines.map((l, i) => (
          <li key={l.n} className={`move-line ${l.tone ?? ''} ${delayLast && i === 0 ? 'late' : ''}`}>
            <span className="move-n">{l.n}</span>
            <span className={`team-dot ${TEAM[l.mine ? view.you : them]}`} />
            <span className="move-text">
              <b>{l.mine ? 'You' : 'Enemy'}</b>
              {l.piece && <span className="move-piece">{l.piece}</span>} {l.path}
              {l.result && <span className="move-result"> · {l.result}</span>}
            </span>
          </li>
        ))}
      </ol>
    </aside>
  );
}

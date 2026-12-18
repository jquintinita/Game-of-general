import { useEffect, useMemo, useRef, useState } from 'react';
import type { RoomView } from '@gog/shared';
import { TEAM } from './common.tsx';
import { describe } from './battleLog.ts';

/** Every move of the game, newest first, on the right side of the screen. */
export function MoveLog({ view, delayLast = false }: { view: RoomView; delayLast?: boolean }) {
  const [open, setOpen] = useState(() => typeof window === 'undefined' || window.innerWidth >= 900);
  const lines = useMemo(() => describe(view.log, view.you).reverse(), [view.log, view.you]);
  const listRef = useRef<HTMLOListElement>(null);
  const them = view.you === 0 ? 1 : 0;

  // Keep the newest move in view.
  useEffect(() => {
    listRef.current?.scrollTo({ top: 0 });
  }, [lines.length]);

  return (
    <aside className={`move-log panel ${open ? 'open' : ''}`} aria-label="Moves">
      <button className="move-log-head" onClick={() => setOpen(!open)} aria-expanded={open}>
        <span className="field-label">Moves</span>
        <span className="move-log-count">{lines.length}</span>
      </button>
      {open && (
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
      )}
    </aside>
  );
}

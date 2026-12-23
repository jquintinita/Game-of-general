import { useEffect, useState } from 'react';
import { resultDelayMs } from './hooks.ts';
import { MoveLog } from './MoveLog.tsx';
import { Sign } from './Metal.tsx';
import type { EndReason, RoomView } from '@gog/shared';
import { useGame } from '../store.ts';

function reasonText(reason: EndReason | null, won: boolean | null): string {
  switch (reason) {
    case 'flag-captured':
      return won ? 'You captured the enemy Flag.' : 'Your Flag was captured.';
    case 'flag-reached-far-row':
      return won ? 'Your Flag reached the far row.' : 'The enemy Flag reached the far row.';
    case 'resigned':
      return won ? 'Your opponent resigned.' : 'You resigned.';
    case 'draw-agreed':
      return 'Both commanders agreed to a draw.';
    case 'timeout':
      return won ? 'Your opponent ran out of time.' : 'You ran out of time.';
    case 'no-moves':
      return won ? 'Your opponent has no legal moves left.' : 'You have no legal moves left.';
    case 'abandoned':
      return won ? 'Your opponent abandoned the battle.' : 'You abandoned the battle.';
    default:
      return 'The battle is over.';
  }
}

export function GameOver({ view }: { view: RoomView }) {
  const rematch = useGame((s) => s.rematch);
  const leave = useGame((s) => s.leave);
  const [collapsed, setCollapsed] = useState(false);
  // Hold the result card back until the final move or fight has played out on the board.
  const [shown, setShown] = useState(false);
  const challenged = !!view.lastMove?.challenge;
  useEffect(() => {
    const t = setTimeout(() => setShown(true), resultDelayMs(challenged));
    return () => clearTimeout(t);
  }, [challenged]);

  const them = view.you === 0 ? 1 : 0;
  const won = view.winner == null ? null : view.winner === view.you;
  const outcome = won == null ? 'draw' : won ? 'victory' : 'defeat';
  const title = won == null ? 'Draw' : won ? 'Victory' : 'Defeat';
  const oppSeat = view.seats[them];
  const oppGone = !oppSeat || !oppSeat.connected;
  const requested = view.rematchFrom === view.you;
  const offered = view.rematchFrom === them;

  if (!shown) return null;

  if (collapsed) {
    return (
      <>
        <MoveLog view={view} />
        <div className="actions slide-up">
          <span className={`result-pill ${outcome}`}>{title}</span>
          <button className="btn btn-primary panel-btn" onClick={() => setCollapsed(false)}>
            Show result
          </button>
        </div>
      </>
    );
  }

  return (
    <div className="screen gameover">
      <div className={`panel result-card ${outcome} pop-in`}>
        <p className="eyebrow">Battle concluded</p>
        <h1 className="result-title">
          <Sign name={outcome} text={title} />
        </h1>
        <p className="result-reason">{reasonText(view.endReason, won)}</p>
        <p className="muted small">All ranks are now revealed on the board.</p>

        {offered && <p className="rematch-note">Opponent wants a rematch</p>}

        <div className="lobby-actions">
          <button className="btn btn-primary btn-lg" onClick={rematch} disabled={requested || oppGone}>
            {requested ? 'Rematch requested…' : offered ? 'Accept rematch' : 'Rematch'}
          </button>
          <div className="btn-row">
            <button className="btn btn-ghost grow" onClick={() => setCollapsed(true)}>
              View board
            </button>
            <button className="btn grow" onClick={leave}>
              Back to lobby
            </button>
          </div>
        </div>
        {oppGone && <p className="muted small">Your opponent has left.</p>}
      </div>
    </div>
  );
}

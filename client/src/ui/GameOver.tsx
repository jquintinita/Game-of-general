import { useEffect, useState } from 'react';
import { resultDelayMs, useSecondsLeft } from './hooks.ts';
import { MoveLog } from './MoveLog.tsx';
import { Sign } from './Metal.tsx';
import { PAIR_LIMIT, waitText, type EndReason, type RatingChange, type RoomView } from '@gog/shared';
import { useViewMode } from '../scene/viewMode.ts';
import { RankImg, rankInfo } from './Account.tsx';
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

/** What a ranked game did to the player's points, and any new military rank. */
function Points({ change }: { change: RatingChange | null }) {
  const blockedSecs = useSecondsLeft(change?.blockedUntil ?? null) ?? 0;
  if (!change) return <p className="points-line">Saving your points…</p>;
  const block = blockedSecs > 0 && (
    <span className="points-block">You quit early. Play ranked again in {waitText(blockedSecs * 1000)}.</span>
  );
  if (!change.counted) {
    return (
      <p className="points-line">
        Not counted: only {PAIR_LIMIT} games a day against the same player change points.{block}
      </p>
    );
  }
  const diff = change.after - change.before;
  const [was, is] = [rankInfo(change.before).name, rankInfo(change.after).name];
  return (
    <p className="points-line">
      <RankImg rank={rankInfo(change.after)} className="points-badge" />
      <b className={diff < 0 ? 'points-down' : 'points-up'}>{diff < 0 ? `−${-diff}` : `+${diff}`}</b> points, now{' '}
      {change.after}
      {was !== is && <span className="points-rank">{diff > 0 ? `Promoted to ${is}!` : `Now ${is}`}</span>}
      {block}
    </p>
  );
}

export function GameOver({ view }: { view: RoomView }) {
  const rematch = useGame((s) => s.rematch);
  const leave = useGame((s) => s.leave);
  const rankedMatch = useGame((s) => s.rankedMatch);
  const map = useViewMode((s) => s.theme);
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
        {view.ranked && <Points change={view.ratingChange} />}
        <p className="muted small">All ranks are now revealed on the board.</p>

        {offered && <p className="rematch-note">Opponent wants a rematch</p>}

        <div className="lobby-actions">
          {view.ranked && view.ratingChange?.blockedUntil ? null : view.ranked ? (
            <button
              className="btn btn-primary btn-lg"
              onClick={() => {
                leave();
                rankedMatch(map);
              }}
            >
              Next ranked match
            </button>
          ) : (
            <button className="btn btn-primary btn-lg" onClick={rematch} disabled={requested || oppGone}>
              {requested ? 'Rematch requested…' : offered ? 'Accept rematch' : 'Rematch'}
            </button>
          )}
          <div className="btn-row">
            <button className="btn btn-ghost grow" onClick={() => setCollapsed(true)}>
              View board
            </button>
            <button className="btn grow" onClick={leave}>
              Back to lobby
            </button>
          </div>
        </div>
        {oppGone && !view.ranked && <p className="muted small">Your opponent has left.</p>}
      </div>
    </div>
  );
}

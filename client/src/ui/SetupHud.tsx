import { useState } from 'react';
import { RANKS, type RoomView } from '@gog/shared';
import { useGame } from '../store.ts';
import { ConfirmDialog, PieceImg, TEAM } from './common.tsx';
import { Digits, Sign } from './Metal.tsx';
import { formatClock, useSecondsLeft } from './hooks.ts';

export function SetupHud({ view }: { view: RoomView }) {
  const randomize = useGame((s) => s.randomizeSetup);
  const submit = useGame((s) => s.submitSetup);
  const submitted = useGame((s) => s.setupSubmitted);
  const leave = useGame((s) => s.leave);
  const secs = useSecondsLeft(view.deadline);
  const [legend, setLegend] = useState(false);
  const [confirmLeave, setConfirmLeave] = useState(false);

  const opp = view.seats[view.you === 0 ? 1 : 0];
  const oppReady = !!opp?.ready;
  const urgent = secs != null && secs <= 20;

  return (
    <>
      <div className="setup-top panel slide-down">
        <div className="setup-title">
          <span className={`team-dot ${TEAM[view.you]}`} />
          <h2>
            <Sign name="deploy" text="Deploy your army" />
          </h2>
        </div>
        <p className="setup-instr">
          {submitted ? 'Your army is deployed.' : 'Tap a piece, then tap another square to swap.'}
        </p>
        {secs != null && (
          <div className={`clock ${urgent ? 'urgent' : ''}`} title="Time left for setup">
            <Digits text={formatClock(secs)} red={urgent} />
          </div>
        )}
      </div>

      <div className="setup-bottom panel slide-up">
        {legend && (
          <div className="legend" aria-label="Your pieces">
            {RANKS.map((r) => (
              <div className="legend-item" key={r.rank} title={r.name}>
                <PieceImg art={r.art} alt={r.name} className="legend-img" />
                <span className="legend-short">{r.short}</span>
                {r.count > 1 && <span className="legend-count">×{r.count}</span>}
              </div>
            ))}
          </div>
        )}
        <div className="setup-status">
          <span className={`ready-pill ${oppReady ? 'on' : ''}`}>
            <span className="ready-dot" />
            {opp?.name || 'Opponent'} {oppReady ? 'is ready' : 'is deploying…'}
          </span>
          <button className="link-btn" onClick={() => setLegend((v) => !v)}>
            {legend ? 'Hide ranks' : 'Show ranks'}
          </button>
        </div>
        <div className="btn-row">
          <button className="btn btn-ghost" onClick={() => setConfirmLeave(true)} title="Leave the room">
            Leave
          </button>
          {!submitted && (
            <button className="btn" onClick={randomize}>
              Randomize
            </button>
          )}
          <button
            className={`btn btn-primary grow ${submitted ? 'is-waiting' : ''}`}
            onClick={submit}
            disabled={submitted}
          >
            {submitted ? (
              <>
                <span className="spinner small" /> Waiting for opponent…
              </>
            ) : (
              'Ready'
            )}
          </button>
        </div>
      </div>

      {confirmLeave && (
        <ConfirmDialog
          title="Leave the battle?"
          message={
            view.ranked
              ? 'Leaving now loses points, and you cannot play ranked for a while: 5 minutes at first, and up to 24 hours if you do it often.'
              : 'Leaving now forfeits the game.'
          }
          confirmLabel="Leave"
          danger
          onCancel={() => setConfirmLeave(false)}
          onConfirm={() => {
            setConfirmLeave(false);
            leave();
          }}
        />
      )}
    </>
  );
}

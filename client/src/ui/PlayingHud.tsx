import { useEffect, useRef, useState } from 'react';
import { EARLY_MOVES, MOVE_SECONDS, PIECES_PER_PLAYER, cleanAvatar, type Player, type RoomView } from '@gog/shared';
import { useGame } from '../store.ts';
import { ConfirmDialog, TEAM } from './common.tsx';
import { useSecondsLeft } from './hooks.ts';
import { sfx } from './sound.ts';
import { T_DEATH } from '../scene/anim.ts';
import { MoveLog } from './MoveLog.tsx';
import { Digits, Sign, type SignName } from './Metal.tsx';
import { RankBadge } from './Account.tsx';
import { AVATAR_NAMES, avatarThumb } from './AvatarPicker.tsx';

function PlayerChip({ view, player, side }: { view: RoomView; player: Player; side: 'left' | 'right' }) {
  const seat = view.seats[player];
  const remaining = view.pieces.filter((p) => p.owner === player).length;
  const lost = PIECES_PER_PLAYER - remaining;
  const active = view.turn === player;
  const isYou = player === view.you;
  return (
    <div className={`chip ${side} ${TEAM[player]} ${active ? 'active' : ''}`}>
      <span className={`team-dot ${TEAM[player]}`} />
      {seat && (
        <img
          className="chip-avatar"
          src={avatarThumb(cleanAvatar(seat.avatar))}
          alt={`${AVATAR_NAMES[cleanAvatar(seat.avatar)]} commander`}
        />
      )}
      <div className="chip-text">
        <span className="chip-name">
          <span className="chip-name-text">{seat?.name || (isYou ? 'You' : 'Opponent')}</span>
          {isYou && <em className="you-tag">you</em>}
          {seat && !seat.connected && <span className="offline-dot" title="Disconnected" />}
        </span>
        <span className="chip-stats" title={`${remaining} pieces remaining, ${lost} lost`}>
          <b>
            <Digits text={String(remaining)} />
          </b>{' '}
          left<span className="chip-lost"> · {lost} lost</span>
        </span>
        {seat?.rating !== undefined && <RankBadge rating={seat.rating} className="chip-rank" />}
      </div>
    </div>
  );
}

function TurnRing({ deadline, mine }: { deadline: number | null; mine: boolean }) {
  const secs = useSecondsLeft(deadline);
  const r = 22;
  const c = 2 * Math.PI * r;
  const frac = secs == null ? 1 : Math.min(1, secs / MOVE_SECONDS);
  const urgent = secs != null && secs <= 10;

  // Tick for the last 10 seconds of your own move.
  const last = useRef(secs);
  useEffect(() => {
    if (mine && urgent && secs !== last.current && secs! > 0) sfx.tick();
    last.current = secs;
  }, [secs, mine, urgent]);

  return (
    <div className={`ring ${urgent ? 'urgent' : ''}`} title="Time left for this move">
      <svg viewBox="0 0 52 52" width="52" height="52">
        <circle className="ring-bg" cx="26" cy="26" r={r} />
        <circle
          className="ring-fg"
          cx="26"
          cy="26"
          r={r}
          strokeDasharray={c}
          strokeDashoffset={c * (1 - frac)}
          transform="rotate(-90 26 26)"
        />
      </svg>
      <span className="ring-num">
        <Digits text={secs == null ? '-' : String(secs)} red={urgent} />
      </span>
    </div>
  );
}

type Toast = { key: number; text: string; sign: SignName };

function useChallengeToast(view: RoomView): Toast | null {
  const lm = view.lastMove;
  const seq = lm?.seq ?? null;
  const prevSeq = useRef(seq);
  const [toast, setToast] = useState<Toast | null>(null);
  const [pending, setPending] = useState<Toast | null>(null);

  useEffect(() => {
    if (seq === prevSeq.current) return;
    prevSeq.current = seq;
    if (!lm?.challenge) return;
    const iAttacked = lm.player === view.you;
    const outcome = lm.challenge.outcome;
    let t: Toast;
    if (outcome === 'split') t = { key: lm.seq, text: 'Both pieces eliminated', sign: 'split' };
    else if ((outcome === 'attacker') === iAttacked)
      t = { key: lm.seq, text: 'Your piece won the challenge', sign: 'won' };
    else t = { key: lm.seq, text: 'Your piece was eliminated', sign: 'lost' };
    setPending(t);
  }, [seq, lm, view.you]);

  // Announce the result once the fight on the board has decided it.
  useEffect(() => {
    if (!pending) return;
    const timer = setTimeout(() => setToast(pending), T_DEATH * 1000);
    return () => clearTimeout(timer);
  }, [pending]);

  const key = toast?.key;
  useEffect(() => {
    if (key == null) return;
    const timer = setTimeout(() => setToast((cur) => (cur?.key === key ? null : cur)), 2600);
    return () => clearTimeout(timer);
  }, [key]);

  return toast;
}

export function PlayingHud({ view }: { view: RoomView }) {
  const resign = useGame((s) => s.resign);
  const offerDraw = useGame((s) => s.offerDraw);
  const respondDraw = useGame((s) => s.respondDraw);
  const [confirmResign, setConfirmResign] = useState(false);

  const me = view.you;
  const them: Player = me === 0 ? 1 : 0;
  const mine = view.turn === me;
  const oppSeat = view.seats[them];
  const oppOffline = !oppSeat || !oppSeat.connected;
  const incomingDraw = view.drawOfferFrom === them;
  const outgoingDraw = view.drawOfferFrom === me;
  const toast = useChallengeToast(view);

  return (
    <>
      <div className="topbar panel slide-down">
        <PlayerChip view={view} player={0} side="left" />
        <TurnRing deadline={view.deadline} mine={mine} />
        <PlayerChip view={view} player={1} side="right" />
      </div>

      <div className="banner-wrap">
        <div key={`${view.turn}`} className={`turn-banner ${mine ? 'mine' : 'theirs'}`}>
          {mine ? <Sign name="your-move" text="Your move" /> : <Sign name="their-move" text="Opponent's move" />}
        </div>
        {view.yourFlagPending && (
          <div className="flag-alert panel">Your Flag reached the far row — survive one turn!</div>
        )}
        {oppOffline && (
          <div className="warn panel">
            <span className="spinner small" /> Opponent disconnected — waiting for them to return…
          </div>
        )}
      </div>

      {toast && (
        <div key={toast.key} className="clash-toast" role="status">
          <Sign name={toast.sign} text={toast.text} />
        </div>
      )}

      {incomingDraw && (
        <div className="draw-offer panel pop-in" role="alertdialog" aria-label="Draw offer">
          <p>
            <b>{oppSeat?.name || 'Your opponent'}</b> offers a draw.
          </p>
          <div className="btn-row">
            <button className="btn btn-ghost" onClick={() => respondDraw(false)}>
              Decline
            </button>
            <button className="btn btn-primary" onClick={() => respondDraw(true)}>
              Accept
            </button>
          </div>
        </div>
      )}

      <MoveLog view={view} delayLast />

      <div className="actions slide-up">
        <button className="btn panel-btn" onClick={offerDraw} disabled={outgoingDraw || incomingDraw}>
          {outgoingDraw ? 'Draw offered…' : 'Offer draw'}
        </button>
        <button className="btn btn-danger panel-btn" onClick={() => setConfirmResign(true)}>
          Resign
        </button>
      </div>

      {confirmResign && (
        <ConfirmDialog
          title="Resign?"
          message={
            view.ranked && view.moveCount < EARLY_MOVES
              ? 'It is still early in this ranked game. If you resign now, you lose points and cannot play ranked for a while: 5 minutes at first, and up to 24 hours if you do it often.'
              : 'Surrender the battle? Your opponent will be declared the winner.'
          }
          confirmLabel="Resign"
          danger
          onCancel={() => setConfirmResign(false)}
          onConfirm={() => {
            setConfirmResign(false);
            resign();
          }}
        />
      )}
    </>
  );
}

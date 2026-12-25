import { useEffect, useRef, useState, type FormEvent } from 'react';
import { PAIR_LIMIT, RANKS, START_RATING, ladderStep, type AccountView, type RecentMatch } from '@gog/shared';
import { useAccount } from '../account.ts';
import { useGame } from '../store.ts';
import { ConfirmDialog, Modal, PieceImg } from './common.tsx';

const GOOGLE_SCRIPT = 'https://accounts.google.com/gsi/client';

interface GoogleId {
  initialize(options: { client_id: string; callback: (r: { credential: string }) => void }): void;
  renderButton(parent: HTMLElement, options: Record<string, string | number>): void;
}
declare global {
  interface Window {
    google?: { accounts: { id: GoogleId } };
  }
}

/** Google's code is loaded only once somebody opens the sign-in window. */
let script: Promise<GoogleId> | null = null;
function loadGoogle(): Promise<GoogleId> {
  script ??= new Promise((resolve, reject) => {
    const el = document.createElement('script');
    el.src = GOOGLE_SCRIPT;
    el.async = true;
    el.onload = () => (window.google ? resolve(window.google.accounts.id) : reject(new Error('No Google sign-in')));
    el.onerror = () => {
      script = null;
      el.remove();
      reject(new Error('Google sign-in did not load'));
    };
    document.head.appendChild(el);
  });
  return script;
}

/** Google refuses to sign people in inside the browsers of the Facebook, Messenger and Instagram apps. */
const IN_APP = /FBAN|FBAV|FB_IAB|Instagram/.test(navigator.userAgent);

const rankInfo = (rating: number) => RANKS.find((r) => r.rank === ladderStep(rating).rank)!;

/** A small figure of the military rank for these points. */
export function RankBadge({ rating, className = 'rank-badge' }: { rating: number; className?: string }) {
  const info = rankInfo(rating);
  return (
    <span className={className} title={`${info.name}, ${rating} points`}>
      <b>{info.short}</b> {rating}
    </span>
  );
}

export function SignIn({ onClose }: { onClose: () => void }) {
  const clientId = useAccount((s) => s.clientId);
  const signIn = useAccount((s) => s.signIn);
  const holder = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);
  const [test, setTest] = useState('');
  const close = useRef(onClose);
  close.current = onClose;

  const submit = async (credential: string) => {
    if (await signIn(credential)) close.current();
  };
  const latest = useRef(submit);
  latest.current = submit;

  useEffect(() => {
    if (!clientId || clientId === 'dev' || IN_APP) return;
    let live = true;
    loadGoogle()
      .then((google) => {
        if (!live || !holder.current) return;
        google.initialize({ client_id: clientId, callback: (r) => void latest.current(r.credential) });
        google.renderButton(holder.current, { theme: 'filled_black', size: 'large', text: 'signin_with', width: 260 });
      })
      .catch(() => live && setFailed(true));
    return () => {
      live = false;
    };
  }, [clientId]);

  return (
    <Modal title="Sign in to play ranked" onClose={onClose}>
      <p className="confirm-msg">
        Win points, climb from Private to 5-Star General, and keep your record on any device.
      </p>
      {IN_APP ? (
        <p className="account-note">
          Google does not allow sign-in inside this app. Open the menu (⋯) and choose <b>Open in browser</b>, then sign
          in there.
        </p>
      ) : clientId === 'dev' ? (
        <form
          className="join-form"
          onSubmit={(e) => {
            e.preventDefault();
            void submit(`dev:${test}#${Date.now()}`);
          }}
        >
          <input
            className="input"
            value={test}
            onChange={(e) => setTest(e.target.value)}
            placeholder="Test account"
            aria-label="Test account"
          />
          <button className="btn btn-primary" disabled={!test}>
            Test sign-in
          </button>
        </form>
      ) : (
        <div className="google-button" ref={holder} />
      )}
      {failed && <p className="account-note">Google sign-in did not load. Check your connection and try again.</p>}
      <p className="muted small">
        We keep a code from Google that identifies your account, not your email address or Google name. Other players
        see your player name, points and results. <PrivacyLink />
      </p>
    </Modal>
  );
}

export function PrivacyLink() {
  return (
    <a className="link-btn" href="/privacy.html" target="_blank" rel="noopener">
      Privacy notice
    </a>
  );
}

/** The signed-in player in the lobby: rank, name and points. */
export function AccountCard({ account, onOpen }: { account: AccountView; onOpen: () => void }) {
  const info = rankInfo(account.rating);
  return (
    <button className="account-card" onClick={onOpen} aria-label={`Your profile: ${account.name}, ${info.name}`}>
      <PieceImg art={info.art} alt="" className="account-figure" />
      <span className="map-pick-text">
        <span className="map-pick-name">{account.name}</span>
        <span className="map-pick-place">
          {info.name} · {account.rating} points
        </span>
      </span>
      <span className="map-pick-change">Profile</span>
    </button>
  );
}

const record = (r: { wins: number; losses: number; draws: number }) => `${r.wins} – ${r.losses} – ${r.draws}`;
const signed = (n: number) => (n > 0 ? `+${n}` : n < 0 ? `−${-n}` : '0');
const RESULT = { win: 'Won', loss: 'Lost', draw: 'Draw' };

function Recent({ match }: { match: RecentMatch }) {
  return (
    <li className="recent-row">
      <b className={`recent-${match.result}`}>{RESULT[match.result]}</b>
      <span className="recent-name">vs {match.opponent}</span>
      <span className="muted small">
        {new Date(match.at).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}
      </span>
      <span className="recent-change">{match.counted ? signed(match.change) : 'Not counted'}</span>
    </li>
  );
}

export function Profile({ account, onClose }: { account: AccountView; onClose: () => void }) {
  const { rename, signOut, remove, busy } = useAccount();
  const [name, setName] = useState(account.name);
  const [deleting, setDeleting] = useState(false);
  const step = ladderStep(account.rating);
  const info = rankInfo(account.rating);
  const next = step.next && RANKS.find((r) => r.rank === step.next!.rank)!;
  // A Private's bar starts at the points everyone starts with, not at zero.
  const from = Math.max(step.from, START_RATING);
  const done = step.next ? Math.max(0, Math.min(1, (account.rating - from) / (step.next.from - from))) : 1;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (await rename(name)) {
      setName(useAccount.getState().account?.name ?? name);
      useGame.getState().notify('Name changed');
    }
  };

  if (deleting) {
    return (
      <ConfirmDialog
        title="Delete your account?"
        message="This removes your name, points and sign-in for good. Past opponents keep their results, without your name."
        confirmLabel="Delete account"
        danger
        onCancel={() => setDeleting(false)}
        onConfirm={async () => {
          if (await remove()) onClose();
          else setDeleting(false);
        }}
      />
    );
  }
  return (
    <Modal title="Your profile" onClose={onClose} wide>
      <div className="profile-head">
        <PieceImg art={info.art} alt="" className="profile-figure" />
        <div className="profile-rank">
          <span className="profile-title">{info.name}</span>
          <span>{account.rating} points</span>
          <div className="rank-bar" aria-hidden="true">
            <span style={{ width: `${done * 100}%` }} />
          </div>
          <span className="muted small">
            {next ? `${step.next!.from - account.rating} more points to ${next.name}` : 'The highest rank'}
          </span>
        </div>
      </div>
      <dl className="profile-stats">
        <div>
          <dt>Won – lost – drawn</dt>
          <dd>{record(account)}</dd>
        </div>
        <div>
          <dt>Leaderboard</dt>
          <dd>{account.place ? `#${account.place}` : 'Play a ranked game'}</dd>
        </div>
      </dl>
      {account.recent.length > 0 && (
        <>
          <span className="field-label">Latest ranked games</span>
          <ul className="recent">
            {account.recent.map((m) => (
              <Recent key={m.id} match={m} />
            ))}
          </ul>
        </>
      )}
      <form className="profile-name" onSubmit={submit}>
        <label className="field">
          <span className="field-label">Player name</span>
          <input className="input" value={name} maxLength={20} onChange={(e) => setName(e.target.value)} />
        </label>
        <button className="btn" disabled={busy || name.trim() === account.name || name.trim().length < 3}>
          Save
        </button>
      </form>
      <div className="profile-links">
        <button
          className="link-btn"
          onClick={() => {
            void signOut();
            onClose();
          }}
        >
          Sign out
        </button>
        <PrivacyLink />
        <button className="link-btn" onClick={() => setDeleting(true)}>
          Delete account
        </button>
      </div>
    </Modal>
  );
}

export function Leaderboard({ onClose }: { onClose: () => void }) {
  const board = useAccount((s) => s.board);
  const loadBoard = useAccount((s) => s.loadBoard);
  useEffect(() => void loadBoard(), [loadBoard]);
  return (
    <Modal title="Leaderboard" onClose={onClose} wide>
      {!board ? (
        <p className="muted">Loading…</p>
      ) : board.length === 0 ? (
        <p className="muted">No ranked games yet. Win the first one and take the top spot.</p>
      ) : (
        <table className="board-table">
          <thead>
            <tr>
              <th scope="col">#</th>
              <th scope="col">Player</th>
              <th scope="col">Rank and points</th>
              <th scope="col" className="board-record">
                Won – lost – drawn
              </th>
            </tr>
          </thead>
          <tbody>
            {board.map((r) => (
              <tr key={r.name} className={r.you ? 'is-you' : ''}>
                <td>{r.place}</td>
                <td className="board-name">{r.name}</td>
                <td>
                  <RankBadge rating={r.rating} />
                </td>
                <td className="board-record">{record(r)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p className="muted small">
        Only ranked games count, and at most {PAIR_LIMIT} a day against the same player. Everyone starts at{' '}
        {START_RATING} points.
      </p>
    </Modal>
  );
}

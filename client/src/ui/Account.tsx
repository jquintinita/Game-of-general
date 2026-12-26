import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import {
  LADDER,
  PAIR_LIMIT,
  RANKS,
  START_RATING,
  ladderStep,
  type AccountView,
  type AvatarId,
  type LeaderboardRow,
  type RankInfo,
  type RecentMatch,
  waitText,
} from '@gog/shared';
import { goTo, type Page } from '../page.ts';
import { useSecondsLeft } from './hooks.ts';
import { useAccount } from '../account.ts';
import { useGame } from '../store.ts';
import { themeInfo } from '../scene/themes.ts';
import { AvatarPicker, avatarThumb } from './AvatarPicker.tsx';
import { MapThumb, ThemePicker } from './MapPicker.tsx';
import { ConfirmDialog, Modal } from './common.tsx';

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

export const rankInfo = (rating: number) => RANKS.find((r) => r.rank === ladderStep(rating).rank)!;

/** The badge of a military rank. */
export function RankImg({ rank, className }: { rank: RankInfo; className: string }) {
  return <img className={className} src={`/ranks/${rank.art}.webp`} alt="" draggable={false} />;
}

/** A player's commander in a frame, with the badge of their rank in the corner. */
function Portrait({ avatar, rating, className }: { avatar: AvatarId; rating?: number; className: string }) {
  return (
    <span className={`portrait ${className}`}>
      <img src={avatarThumb(avatar)} alt="" draggable={false} />
      {rating !== undefined && <RankImg rank={rankInfo(rating)} className="portrait-badge" />}
    </span>
  );
}

/** The badge, short rank name and points of a player. */
export function RankBadge({ rating, className = 'rank-badge' }: { rating: number; className?: string }) {
  const info = rankInfo(rating);
  return (
    <span className={className} title={`${info.name}, ${rating} points`}>
      <RankImg rank={info} className="rank-mini" />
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

/** How far the player is from one rank to the next. */
function RankBar({ rating }: { rating: number }) {
  const step = ladderStep(rating);
  // A Private's bar starts at the points everyone starts with, not at zero.
  const from = Math.max(step.from, START_RATING);
  const done = step.next ? Math.max(0, Math.min(1, (rating - from) / (step.next.from - from))) : 1;
  return (
    <div className="rank-bar" aria-hidden="true">
      <span style={{ width: `${done * 100}%` }} />
    </div>
  );
}

/** The signed-in player in the lobby: rank, name, points and the way to the profile. */
export function AccountCard({ account, onOpen }: { account: AccountView; onOpen: () => void }) {
  const info = rankInfo(account.rating);
  return (
    <section className="panel player-card has-badge" aria-label="Your account">
      <RankImg rank={info} className="player-badge" />
      <div className="player-text">
        <span className="player-name">{account.name}</span>
        <span className="player-rank">
          {info.name} · {account.rating} points
        </span>
      </div>
      <button className="btn btn-primary btn-small" onClick={onOpen}>
        Profile
      </button>
      <RankBar rating={account.rating} />
    </section>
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

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}

/** Every rank with its badge and the points it takes. Marks the player's own when signed in. */
function Ladder({ rating }: { rating?: number }) {
  const mine = rating === undefined ? null : ladderStep(rating);
  return (
    <section className="panel profile-panel">
      <h2 className="field-label">Ranks and points</h2>
      <ol className="ladder">
        {[...LADDER].reverse().map((l) => {
          const r = RANKS.find((x) => x.rank === l.rank)!;
          return (
            <li
              key={l.rank}
              className={l.rank === mine?.rank ? 'is-you' : mine && l.from > mine.from ? 'is-locked' : ''}
              aria-current={l.rank === mine?.rank || undefined}
            >
              <RankImg rank={r} className="ladder-figure" />
              <span className="recent-name">{r.name}</span>
              <span>{l.from || START_RATING}</span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

/** A full page over the board, with a way back to the lobby and across to the other page. */
function PageFrame({ title, other, children }: { title: string; other: [Page, string]; children: ReactNode }) {
  return (
    <div className="screen profile-page">
      <div className="profile-wrap rise-in">
        <header className="profile-top">
          <button className="btn" onClick={() => goTo('lobby')}>
            Back
          </button>
          <h1 className="display">{title}</h1>
          <button className="link-btn" onClick={() => goTo(other[0])}>
            {other[1]}
          </button>
        </header>
        {children}
      </div>
    </div>
  );
}

/** The profile page, at /profile. */
export function ProfilePage() {
  const { account, clientId, ready, refresh } = useAccount();
  const [signingIn, setSigningIn] = useState(false);
  useEffect(() => void refresh(), [refresh]);
  return (
    <>
      <PageFrame title="Your profile" other={['leaderboard', 'Leaderboard']}>
        {account ? (
          <ProfileBody key={account.name} account={account} />
        ) : (
          <section className="panel profile-panel profile-empty">
            {!ready ? (
              <p className="muted">Loading…</p>
            ) : clientId ? (
              <>
                <p>Sign in to see your rank, points and ranked games.</p>
                <button className="btn btn-primary" onClick={() => setSigningIn(true)}>
                  Sign in
                </button>
              </>
            ) : (
              <p>Profiles are not available right now.</p>
            )}
          </section>
        )}
      </PageFrame>
      {signingIn && <SignIn onClose={() => setSigningIn(false)} />}
    </>
  );
}

function ProfileBody({ account }: { account: AccountView }) {
  const { rename, setAvatar, setLobbyMap, signOut, remove, busy } = useAccount();
  const [name, setName] = useState(account.name);
  const [deleting, setDeleting] = useState(false);
  const [mapping, setMapping] = useState(false);
  const step = ladderStep(account.rating);
  const info = rankInfo(account.rating);
  const next = step.next && RANKS.find((r) => r.rank === step.next!.rank)!;
  const games = account.wins + account.losses + account.draws;
  const blockedSecs = useSecondsLeft(account.blockedUntil) ?? 0;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (await rename(name)) useGame.getState().notify('Name changed');
  };

  return (
    <div className="profile-grid">
      <section className="panel profile-panel">
        <div className="profile-head">
          <Portrait avatar={account.avatar} rating={account.rating} className="profile-figure" />
          <div className="profile-rank">
            <span className="profile-name-big">{account.name}</span>
            <span className="profile-title">{info.name}</span>
            <span>{account.rating} points</span>
            <RankBar rating={account.rating} />
            <span className="muted small">
              {next ? `${step.next!.from - account.rating} more points to ${next.name}` : 'The highest rank'}
            </span>
          </div>
        </div>
        {blockedSecs > 0 && (
          <p className="points-block">
            You quit a ranked game early. Play ranked again in {waitText(blockedSecs * 1000)}.
          </p>
        )}
        <dl className="profile-stats">
          <Stat label="Leaderboard" value={account.place ? `#${account.place}` : '–'} />
          <Stat label="Games won" value={games ? `${Math.round((account.wins / games) * 100)}%` : '–'} />
          <Stat label="Ranked games" value={games} />
          <Stat label="Won" value={account.wins} />
          <Stat label="Lost" value={account.losses} />
          <Stat label="Drawn" value={account.draws} />
        </dl>
        <AvatarPicker value={account.avatar} onPick={(a) => void setAvatar(a)} disabled={busy} />
        <div className="field lobby-map">
          <span className="field-label">Your lobby map</span>
          <button className="lobby-map-btn" onClick={() => setMapping(true)} disabled={busy}>
            <MapThumb id={account.lobbyMap} />
            <span>
              <b>{themeInfo(account.lobbyMap).name}</b>
              <span className="muted small">Only for your lobby. You pick each game's map when you start it.</span>
            </span>
            <span className="lobby-map-change">Change</span>
          </button>
        </div>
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
          <button className="link-btn" onClick={() => void signOut().then(() => goTo('lobby'))}>
            Sign out
          </button>
          <PrivacyLink />
          <button className="link-btn" onClick={() => setDeleting(true)}>
            Delete account
          </button>
        </div>
      </section>

      <section className="panel profile-panel">
        <h2 className="field-label">Latest ranked games</h2>
        {account.recent.length ? (
          <ul className="recent">
            {account.recent.map((m) => (
              <Recent key={m.id} match={m} />
            ))}
          </ul>
        ) : (
          <p className="muted">No ranked games yet. Your results will show here.</p>
        )}
      </section>

      <Ladder rating={account.rating} />

      {mapping && (
        <ThemePicker
          title="Your lobby map"
          value={account.lobbyMap}
          confirm="Use this map"
          onConfirm={(map) => void setLobbyMap(map)}
          onClose={() => setMapping(false)}
        />
      )}
      {deleting && (
        <ConfirmDialog
          title="Delete your account?"
          message="This removes your name, points and sign-in for good. Past opponents keep their results, without your name."
          confirmLabel="Delete account"
          danger
          onCancel={() => setDeleting(false)}
          onConfirm={async () => {
            if (await remove()) goTo('lobby');
            else setDeleting(false);
          }}
        />
      )}
    </div>
  );
}

/** The leaderboard page, at /leaderboard. */
export function LeaderboardPage() {
  const { account, board, loadBoard, refresh } = useAccount();
  useEffect(() => {
    void loadBoard();
    void refresh();
  }, [loadBoard, refresh]);
  // A signed-in player below the last row still sees where they stand.
  const outside = account?.place && board && !board.some((r) => r.you);
  return (
    <PageFrame title="Leaderboard" other={['profile', 'Your profile']}>
      <div className="board-grid">
        <section className="panel profile-panel">
          {!board ? (
            <p className="muted">Loading…</p>
          ) : board.length === 0 ? (
            <p className="muted">No ranked games yet. Win the first one and take the top spot.</p>
          ) : (
            <>
              <ol className="podium">
                {board.slice(0, 3).map((r) => {
                  const info = rankInfo(r.rating);
                  return (
                    <li key={r.name} className={r.you ? 'is-you' : ''}>
                      <span className="podium-place">#{r.place}</span>
                      <Portrait avatar={r.avatar} rating={r.rating} className="podium-figure" />
                      <b className="board-name">{r.name}</b>
                      <span className="muted small">{info.name}</span>
                      <span>{r.rating}</span>
                    </li>
                  );
                })}
              </ol>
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
                    <BoardRow key={r.name} row={r} you={r.you} />
                  ))}
                  {outside && <BoardRow row={{ ...account, place: account.place! }} you />}
                </tbody>
              </table>
            </>
          )}
          <p className="muted small">
            Only ranked games count, and at most {PAIR_LIMIT} a day against the same player. Everyone starts at{' '}
            {START_RATING} points.
          </p>
        </section>
        <Ladder rating={account?.rating} />
      </div>
    </PageFrame>
  );
}

function BoardRow({ row, you }: { row: Omit<LeaderboardRow, 'you'>; you: boolean }) {
  return (
    <tr className={you ? 'is-you' : ''}>
      <td>{row.place}</td>
      <td className="board-name">
        <span className="board-player">
          <Portrait avatar={row.avatar} className="board-figure" />
          {row.name}
        </span>
      </td>
      <td>
        <RankBadge rating={row.rating} />
      </td>
      <td className="board-record">{record(row)}</td>
    </tr>
  );
}

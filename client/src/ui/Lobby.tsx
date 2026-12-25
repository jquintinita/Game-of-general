import { useEffect, useRef, useState, type FormEvent } from 'react';
import { waitText } from '@gog/shared';
import { useSecondsLeft } from './hooks.ts';
import { goTo } from '../page.ts';
import { useAccount } from '../account.ts';
import { useGame } from '../store.ts';
import { AccountCard, PrivacyLink, SignIn } from './Account.tsx';
import { themeInfo } from '../scene/themes.ts';
import { useViewMode } from '../scene/viewMode.ts';
import { LevelPicker } from './LevelPicker.tsx';
import { ThemePicker } from './common.tsx';
import { AvatarPicker } from './AvatarPicker.tsx';
import { Sign } from './Metal.tsx';

/** The `?room=CODE` invite param is consumed once per page load. */
let inviteConsumed = false;

function readInviteCode(): string | null {
  if (inviteConsumed) return null;
  const code = new URLSearchParams(location.search).get('room');
  return code ? sanitizeCode(code) : null;
}

function clearInviteParam() {
  inviteConsumed = true;
  const url = new URL(location.href);
  if (url.searchParams.has('room')) {
    url.searchParams.delete('room');
    history.replaceState(null, '', url.pathname + url.search + url.hash);
  }
}

function sanitizeCode(raw: string) {
  return raw
    .toUpperCase()
    .replace(/[^A-Z0-9]/g, '')
    .slice(0, 6);
}

export function Lobby({ onRules }: { onRules: () => void }) {
  const name = useGame((s) => s.name);
  const setName = useGame((s) => s.setName);
  const queued = useGame((s) => s.queued);
  const connected = useGame((s) => s.connected);
  const quickMatch = useGame((s) => s.quickMatch);
  const cancelQueue = useGame((s) => s.cancelQueue);
  const createRoom = useGame((s) => s.createRoom);
  const playComputer = useGame((s) => s.playComputer);
  const joinRoom = useGame((s) => s.joinRoom);
  const map = useViewMode((s) => s.theme);
  const [picking, setPicking] = useState(false);
  const [leveling, setLeveling] = useState(false);
  const mapInfo = themeInfo(map);
  const queuedRanked = useGame((s) => s.queuedRanked);
  const rankedMatch = useGame((s) => s.rankedMatch);
  const { account, clientId, refresh } = useAccount();
  const avatar = useGame((s) => s.avatar);
  const setAvatar = useGame((s) => s.setAvatar);
  const [open, setOpen] = useState<'signIn' | null>(null);
  const close = () => setOpen(null);
  const blockedSecs = useSecondsLeft(account?.blockedUntil ?? null) ?? 0;
  const blocked = blockedSecs > 0;
  // Also after each game, for the new points.
  useEffect(() => void refresh(), [refresh]);

  const [invite] = useState(readInviteCode);
  const [code, setCode] = useState(invite ?? '');
  const [joinOpen, setJoinOpen] = useState(!!invite);
  const codeRef = useRef<HTMLInputElement>(null);
  const nameRef = useRef<HTMLInputElement>(null);

  // Invite link: focus the right field; auto-join if a name was already saved.
  const [hadName] = useState(() => name.trim().length > 0);
  useEffect(() => {
    if (!invite) return;
    if (hadName) codeRef.current?.focus();
    else nameRef.current?.focus();
  }, [invite, hadName]);

  useEffect(() => {
    if (!invite || !hadName || !connected || inviteConsumed) return;
    clearInviteParam();
    joinRoom(invite);
  }, [invite, hadName, connected, joinRoom]);

  const canJoin = code.length === 6 && connected;

  const submitJoin = (e: FormEvent) => {
    e.preventDefault();
    if (!canJoin) return;
    clearInviteParam();
    joinRoom(code);
  };

  return (
    <div className="screen lobby">
      {picking && <ThemePicker onClose={() => setPicking(false)} />}
      {leveling && <LevelPicker onClose={() => setLeveling(false)} onPick={(level) => playComputer(map, level)} />}
      {open === 'signIn' && <SignIn onClose={close} />}
      <div className="panel lobby-card rise-in">
        <h1 className="title">
          <Sign name="title" text="Game of the Generals. Salpakan, online 3D" />
        </h1>

        {account ? (
          <AccountCard account={account} onOpen={() => goTo('profile')} />
        ) : (
          <label className="field">
            <span className="field-label">Your name</span>
            <input
              ref={nameRef}
              className="input"
              value={name}
              maxLength={20}
              placeholder="Commander"
              autoComplete="nickname"
              onChange={(e) => setName(e.target.value)}
              disabled={queued}
            />
          </label>
        )}

        {/* Signed-in players choose it on their profile, and it goes with them to any device. */}
        {!account && <AvatarPicker value={avatar} onPick={setAvatar} disabled={queued} />}

        {!queued && (
          <div className="field">
            <span className="field-label">Map for your game</span>
            <button
              className="map-pick"
              onClick={() => setPicking(true)}
              aria-label={`Map: ${mapInfo.name}. Change map`}
            >
              {map === 'classic' ? (
                <span className="map-pick-thumb theme-thumb-classic" aria-hidden="true" />
              ) : (
                <img className="map-pick-thumb" src={`${import.meta.env.BASE_URL}themes/thumbs/${map}.webp`} alt="" />
              )}
              <span className="map-pick-text">
                <span className="map-pick-name">{mapInfo.name}</span>
                <span className="map-pick-place">{mapInfo.place}</span>
              </span>
              <span className="map-pick-change">Change</span>
            </button>
          </div>
        )}

        {queued ? (
          <div className="queue">
            <div className="radar" aria-hidden="true">
              <span />
            </div>
            <p className="queue-text">{queuedRanked ? 'Finding a ranked opponent…' : 'Finding an opponent…'}</p>
            <button className="btn btn-ghost" onClick={cancelQueue}>
              Cancel
            </button>
          </div>
        ) : (
          <div className="lobby-actions">
            {clientId && (
              <button
                className="btn btn-primary ranked-btn"
                onClick={() => (account ? rankedMatch(map) : setOpen('signIn'))}
                disabled={!connected || blocked}
              >
                {blocked
                  ? `Ranked opens in ${waitText(blockedSecs * 1000)}`
                  : account
                    ? 'Ranked match'
                    : 'Sign in to play ranked'}
              </button>
            )}
            <button className="btn btn-primary" onClick={() => quickMatch(map)} disabled={!connected}>
              Quick match
            </button>
            <button className="btn" onClick={() => setLeveling(true)}>
              Play vs computer
            </button>
            <button className="btn" onClick={() => createRoom(map)} disabled={!connected}>
              Create private room
            </button>
            {joinOpen ? (
              <form className="join-form" onSubmit={submitJoin}>
                <input
                  ref={codeRef}
                  className="input code-input"
                  value={code}
                  onChange={(e) => setCode(sanitizeCode(e.target.value))}
                  placeholder="CODE"
                  aria-label="Room code"
                  inputMode="text"
                  autoCapitalize="characters"
                  autoComplete="off"
                  spellCheck={false}
                  maxLength={6}
                />
                <button className="btn btn-primary" type="submit" disabled={!canJoin}>
                  Join
                </button>
              </form>
            ) : (
              <button
                className="btn"
                onClick={() => {
                  setJoinOpen(true);
                  requestAnimationFrame(() => codeRef.current?.focus());
                }}
              >
                Join with code
              </button>
            )}
          </div>
        )}

        <div className="lobby-links">
          <button className="link-btn" onClick={onRules}>
            How to play
          </button>
          {clientId && (
            <button className="link-btn" onClick={() => goTo('leaderboard')}>
              Leaderboard
            </button>
          )}
          <PrivacyLink />
        </div>
        {!connected && <p className="conn-note">Disconnected — reconnecting…</p>}
      </div>
    </div>
  );
}

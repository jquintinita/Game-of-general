import { useEffect, useRef, useState, type FormEvent } from 'react';
import { waitText } from '@gog/shared';
import { useSecondsLeft } from './hooks.ts';
import { goTo } from '../page.ts';
import { useAccount } from '../account.ts';
import { useGame } from '../store.ts';
import { AccountCard, PrivacyLink, SignIn } from './Account.tsx';
import { useViewMode } from '../scene/viewMode.ts';
import { LevelPicker } from './LevelPicker.tsx';
import { Modal } from './common.tsx';
import { GameMapPicker } from './MapPicker.tsx';
import { AVATAR_NAMES, AvatarPicker, avatarThumb } from './AvatarPicker.tsx';
import { ChatBar } from './Lounge.tsx';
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

/** The map picked last, which is the one just confirmed when a game starts. */
const pickedMap = () => useViewMode.getState().theme;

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
  // Every new game asks for its map first; a game against the computer then asks for the level.
  const [picking, setPicking] = useState<'ranked' | 'quick' | 'computer' | 'room' | null>(null);
  const [leveling, setLeveling] = useState(false);
  const queuedRanked = useGame((s) => s.queuedRanked);
  const rankedMatch = useGame((s) => s.rankedMatch);
  const { account, clientId, refresh } = useAccount();
  const avatar = useGame((s) => s.avatar);
  const setAvatar = useGame((s) => s.setAvatar);
  const [open, setOpen] = useState<'signIn' | 'commander' | null>(null);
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

  const newGame = {
    ranked: { confirm: 'Find opponent', start: () => rankedMatch(pickedMap()) },
    quick: { confirm: 'Find opponent', start: () => quickMatch(pickedMap()) },
    computer: { confirm: 'Next', start: () => setLeveling(true) },
    room: { confirm: 'Create room', start: () => createRoom(pickedMap()) },
  };

  const canJoin = code.length === 6 && connected;

  const submitJoin = (e: FormEvent) => {
    e.preventDefault();
    if (!canJoin) return;
    clearInviteParam();
    joinRoom(code);
  };

  return (
    <div className="screen lobby lobby-home">
      {picking && (
        <GameMapPicker
          confirm={newGame[picking].confirm}
          disabled={picking !== 'computer' && !connected}
          onConfirm={newGame[picking].start}
          onClose={() => setPicking(null)}
        />
      )}
      {leveling && (
        <LevelPicker onClose={() => setLeveling(false)} onPick={(level) => playComputer(pickedMap(), level)} />
      )}
      {open === 'signIn' && <SignIn onClose={close} />}
      {open === 'commander' && (
        <Modal
          title="Your commander"
          onClose={close}
          footer={
            <button className="btn btn-primary" onClick={close}>
              Done
            </button>
          }
        >
          <AvatarPicker value={avatar} onPick={setAvatar} />
        </Modal>
      )}

      <h1 className="title">
        <Sign name="title" text="Game of the Generals. Salpakan, online 3D" />
      </h1>

      {account ? (
        <AccountCard account={account} onOpen={() => goTo('profile')} />
      ) : (
        <section className="panel player-card" aria-label="You">
          {/* Signed-in players choose it on their profile, and it goes with them to any device. */}
          <button
            className="player-commander"
            onClick={() => setOpen('commander')}
            disabled={queued}
            aria-label={`Your commander: ${AVATAR_NAMES[avatar]}. Change commander`}
            title="Change commander"
          >
            <img src={avatarThumb(avatar)} alt="" />
          </button>
          <label className="field player-text">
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
          {clientId && (
            <button className="btn btn-small" onClick={() => setOpen('signIn')} disabled={queued}>
              Sign in
            </button>
          )}
        </section>
      )}

      <div className="panel lobby-main rise-in">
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
          <>
            {clientId && (
              <button
                className="btn btn-primary ranked-btn"
                onClick={() => (account ? setPicking('ranked') : setOpen('signIn'))}
                disabled={!connected || blocked}
              >
                <Wing />
                <span>{blocked ? `Ranked opens in ${waitText(blockedSecs * 1000)}` : 'Ranked match'}</span>
                <Wing />
              </button>
            )}
            <div className="lobby-actions">
              <button className="btn btn-primary" onClick={() => setPicking('quick')} disabled={!connected}>
                Quick match
              </button>
              <button className="btn" onClick={() => setPicking('computer')}>
                Play vs computer
              </button>
              <button className="btn" onClick={() => setPicking('room')} disabled={!connected}>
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
          </>
        )}
        {!connected && <p className="conn-note">Disconnected — reconnecting…</p>}
      </div>

      <ChatBar />

      <nav className="lobby-foot">
        <button className="link-btn" onClick={onRules}>
          How to play
        </button>
        {clientId && (
          <button className="link-btn" onClick={() => goTo('leaderboard')}>
            Leaderboard
          </button>
        )}
        <PrivacyLink />
      </nav>
    </div>
  );
}

/** Stamped wing beside the words on the ranked button; the second one is mirrored in CSS. */
function Wing() {
  return (
    <svg className="wing" viewBox="0 0 60 28" aria-hidden="true">
      <path d="M1 2h42l14 14v11l-5-6H40l-5-5h9l-3-4H25l-5-4h22l-3-3H8Z" />
    </svg>
  );
}

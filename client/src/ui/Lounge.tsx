import { useEffect, useRef, useState, type CSSProperties, type FormEvent } from 'react';
import { create } from 'zustand';
import { CHAT_MAX, type LobbyView } from '@gog/shared';
import { useLobby } from '../lobby.ts';
import { themeInfo } from '../scene/themes.ts';
import { GameMapPicker } from './MapPicker.tsx';
import { useViewMode } from '../scene/viewMode.ts';
import { useGame } from '../store.ts';
import { avatarThumb } from './AvatarPicker.tsx';
import { ChatIcon, SendIcon, useKeyboard } from './Chat.tsx';
import { sfx } from './sound.ts';

type Invite = LobbyView['invites'][number];

/** Whether the public chat is open. The bar in the lobby opens it. */
const useLounge = create<{ open: boolean }>(() => ({ open: false }));
const openLounge = () => useLounge.setState({ open: true });
const closeLounge = () => useLounge.setState({ open: false });

/** The way into the public chat, with the last message and how many are unread. */
export function ChatBar() {
  const view = useLobby((s) => s.view);
  const muted = useLobby((s) => s.muted);
  const open = useLounge((s) => s.open);

  const messages = view?.messages.filter((m) => !muted.includes(m.from)) ?? [];
  const latest = messages.at(-1);
  const last = latest?.id ?? '';

  // Unread: what others wrote since the chat was last open. Old messages do not count.
  const [read, setRead] = useState<string | null>(null);
  useEffect(() => {
    if (view && (open || read === null)) setRead(last);
  }, [view, open, read, last]);
  const unread = open || read === null ? 0 : messages.filter((m) => m.id > read && m.from !== view?.you).length;

  return (
    <button className="btn lounge-open" onClick={openLounge} aria-expanded={open}>
      <ChatIcon />
      <span>Public chat</span>
      {view && <span className="lounge-count">{view.players.length} online</span>}
      <span className="lounge-last">
        {latest && (
          <>
            <b>{latest.from === view?.you ? 'You' : latest.name}</b> {latest.text}
          </>
        )}
      </span>
      {unread > 0 && <span className="chat-badge">{unread > 9 ? '9+' : unread}</span>}
    </button>
  );
}

/** Public chat and players online, over the lobby while open. Invites show on top at any time. */
export function Lounge() {
  const view = useLobby((s) => s.view);
  const muted = useLobby((s) => s.muted);
  const open = useLounge((s) => s.open);
  useEffect(() => closeLounge, []);

  const messages = view?.messages.filter((m) => !muted.includes(m.from)) ?? [];
  const invites = view?.invites.filter((i) => !muted.includes(i.from.id)) ?? [];

  useDeclined(view);

  return (
    <>
      {open && <Panel view={view} messages={messages} onClose={closeLounge} />}
      <InviteCards invites={invites} />
    </>
  );
}

/** Says so when someone turns down your invite. */
function useDeclined(view: LobbyView | null) {
  const notify = useGame((s) => s.notify);
  const told = useRef(new Set<string>());
  useEffect(() => {
    if (!view) return;
    for (const { to, name, declined } of view.sent) {
      if (!declined) told.current.delete(to);
      else if (!told.current.has(to)) {
        told.current.add(to);
        notify(`${name} can't play right now`);
      }
    }
  }, [view, notify]);
}

function Panel({
  view,
  messages,
  onClose,
}: {
  view: LobbyView | null;
  messages: LobbyView['messages'];
  onClose: () => void;
}) {
  const { away, busy, muted, say, invite, report, setMuted } = useLobby();
  const inRoom = useGame((s) => !!s.view);
  // The player to invite once the map for the new game is chosen.
  const [inviting, setInviting] = useState<string | null>(null);
  const [text, setText] = useState('');
  const [sending, setSending] = useState(false);
  const [typing, setTyping] = useState(false);
  const keyboard = useKeyboard(typing);
  const [picked, setPicked] = useState<{ id: string; name: string } | null>(null);
  const list = useRef<HTMLOListElement>(null);
  const atEnd = useRef(true);

  // Follow new messages, unless the reader has scrolled up.
  const last = messages.at(-1)?.id;
  useEffect(() => {
    if (atEnd.current) list.current?.scrollTo({ top: list.current.scrollHeight });
  }, [last, keyboard, picked]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const message = text.trim();
    if (!message || sending) return;
    setSending(true);
    atEnd.current = true;
    const ok = await say(message);
    setSending(false);
    if (ok) setText(''); // otherwise the message stays in the box to try again
  };

  const you = view?.you;
  const others = view?.players.filter((p) => p.id !== you) ?? [];
  const here = (id: string) => others.some((p) => p.id === id);
  const invited = (id: string) => !!view?.sent.some((s) => s.to === id);
  const send = (id: string) => {
    onClose();
    void invite(id, useViewMode.getState().theme);
  };
  const inviteButton = (id: string, name: string) => (
    <button
      className="btn lounge-small"
      disabled={busy || view?.blocked || invited(id)}
      onClick={() => {
        setPicked(null);
        if (inRoom) send(id);
        else setInviting(id);
      }}
      aria-label={`Invite ${name} to a game`}
    >
      {invited(id) ? 'Invited' : 'Invite'}
    </button>
  );
  const pick = (id: string, name: string) => id !== you && setPicked(picked?.id === id ? null : { id, name });

  if (inviting) {
    return <GameMapPicker confirm="Send invite" onConfirm={() => send(inviting)} onClose={() => setInviting(null)} />;
  }

  return (
    <section
      className="panel lounge rise-in"
      style={{ '--keyboard': `${keyboard}px` } as CSSProperties}
      aria-label="Public chat"
    >
      <header className="lounge-head">
        <h2 className="display">Public chat</h2>
        {view && <span className="lounge-count">{view.players.length} online</span>}
        <button className="icon-btn lounge-close" onClick={onClose} aria-label="Close public chat">
          ✕
        </button>
      </header>

      <ul className="lounge-players" aria-label="Players online">
        {others.map((p) => (
          <li key={p.id} className={muted.includes(p.id) ? 'is-muted' : ''}>
            <img src={avatarThumb(p.avatar)} alt="" />
            <button className="lounge-name" onClick={() => pick(p.id, p.name)} aria-label={`Options for ${p.name}`}>
              {p.name} <Tag id={p.id} />
            </button>
            {muted.includes(p.id) ? (
              <button className="link-btn" onClick={() => setMuted(p.id, false)}>
                Unmute
              </button>
            ) : (
              inviteButton(p.id, p.name)
            )}
          </li>
        ))}
        {others.length === 0 && (
          <li className="lounge-empty">
            {away
              ? 'You were away. Touch the screen to come back.'
              : view
                ? 'No other players here yet'
                : 'Connecting…'}
          </li>
        )}
      </ul>

      <ol
        ref={list}
        className="chat-list lounge-messages"
        aria-live="polite"
        onScroll={(e) => {
          const el = e.currentTarget;
          atEnd.current = el.scrollHeight - el.scrollTop - el.clientHeight < 30;
        }}
      >
        {messages.length === 0 && <li className="chat-empty">Say hello and invite someone to a game</li>}
        {messages.map((m) => (
          <li key={m.id}>
            <span className="chat-line">
              <button
                className={`lounge-name ${m.from === you ? 'is-you' : ''}`}
                onClick={() => pick(m.from, m.name)}
                disabled={m.from === you}
              >
                {m.from === you ? 'You' : m.name}
              </button>{' '}
              {m.text}
            </span>
          </li>
        ))}
      </ol>

      {picked && (
        <div className="lounge-picked">
          <span className="lounge-picked-name">
            {picked.name} <Tag id={picked.id} />
          </span>
          {here(picked.id) && !muted.includes(picked.id) && inviteButton(picked.id, picked.name)}
          <button
            className="link-btn"
            onClick={() => {
              setMuted(picked.id, !muted.includes(picked.id));
              setPicked(null);
            }}
          >
            {muted.includes(picked.id) ? 'Unmute' : 'Mute'}
          </button>
          <button
            className="link-btn lounge-report"
            onClick={() => {
              void report(picked.id);
              setPicked(null);
            }}
          >
            Report
          </button>
        </div>
      )}

      <form className="chat-bar lounge-bar" onSubmit={submit}>
        <input
          className="input chat-input"
          value={text}
          onChange={(e) => setText(e.target.value)}
          onFocus={() => setTyping(true)}
          onBlur={() => setTyping(false)}
          maxLength={CHAT_MAX}
          placeholder={view?.blocked ? 'You were reported. Try again later' : 'Message everyone…'}
          disabled={!view || view.blocked}
          aria-label="Message everyone"
          autoComplete="off"
          enterKeyHint="send"
        />
        {/* Keeps the keyboard up on phones until the message has gone. */}
        <button
          className="icon-btn panel-btn"
          onPointerDown={(e) => e.preventDefault()}
          disabled={!view || view.blocked || sending || !text.trim()}
          aria-label="Send"
          title="Send"
        >
          <SendIcon />
        </button>
      </form>
      <p className="lounge-note">Public. Tap a name to mute or report.</p>
    </section>
  );
}

/** Tells two players with the same name apart. */
function Tag({ id }: { id: string }) {
  return <span className="lounge-tag">#{id.slice(0, 3)}</span>;
}

function InviteCards({ invites }: { invites: Invite[] }) {
  const answer = useLobby((s) => s.answer);
  const busy = useLobby((s) => s.busy);
  const ids = invites.map((i) => i.from.id).join();
  const known = useRef('');
  useEffect(() => {
    const fresh = ids.split(',').some((id) => id && !known.current.includes(id));
    known.current = ids;
    if (fresh) sfx.chat();
  }, [ids]);

  // The browser tab says so too, for players who are looking elsewhere.
  const first = invites[0]?.from.name;
  useEffect(() => {
    if (!first) return;
    const title = document.title;
    document.title = `⚔ ${first} invites you to play`;
    return () => {
      document.title = title;
    };
  }, [first]);

  return (
    <div className="invites" aria-live="assertive">
      {invites.slice(0, 3).map((i) => (
        <div key={i.from.id} className="panel invite-card" role="alertdialog" aria-label="Game invite">
          <img src={avatarThumb(i.from.avatar)} alt="" />
          <p>
            <b>{i.from.name}</b> invites you to a game
            <span className="muted small">Map: {themeInfo(i.map).name}</span>
          </p>
          <div className="btn-row">
            <button className="btn btn-ghost" disabled={busy} onClick={() => void answer(i.from.id, false)}>
              Decline
            </button>
            <button className="btn btn-primary" disabled={busy} onClick={() => void answer(i.from.id, true)}>
              Accept
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}

import { useEffect, useRef, useState, type CSSProperties, type FormEvent } from 'react';
import { CHAT_MAX, type LobbyView } from '@gog/shared';
import { useLobby } from '../lobby.ts';
import { themeInfo } from '../scene/themes.ts';
import { useViewMode } from '../scene/viewMode.ts';
import { useGame } from '../store.ts';
import { avatarThumb } from './AvatarPicker.tsx';
import { ChatIcon, SendIcon, useKeyboard } from './Chat.tsx';
import { sfx } from './sound.ts';

type Invite = LobbyView['invites'][number];

/**
 * Public chat and players online, beside the lobby card. On narrow screens it is a button at
 * the bottom that opens over the whole screen. Invites show on top of either.
 */
export function Lounge() {
  const view = useLobby((s) => s.view);
  const muted = useLobby((s) => s.muted);
  const [open, setOpen] = useState(false);

  const messages = view?.messages.filter((m) => !muted.includes(m.from)) ?? [];
  const invites = view?.invites.filter((i) => !muted.includes(i.from.id)) ?? [];
  const last = messages.at(-1)?.id ?? '';

  // Unread on phones: what others wrote since the panel was last open. Old messages do not count.
  const [read, setRead] = useState<string | null>(null);
  useEffect(() => {
    if (view && (open || read === null)) setRead(last);
  }, [view, open, read, last]);
  const unread = open || read === null ? 0 : messages.filter((m) => m.id > read && m.from !== view?.you).length;

  useDeclined(view);

  return (
    <>
      <button className={`btn lounge-open ${open ? 'is-open' : ''}`} onClick={() => setOpen(true)} aria-expanded={open}>
        <ChatIcon /> Public chat
        {view && <span className="lounge-count">{view.players.length} online</span>}
        {unread > 0 && <span className="chat-badge">{unread > 9 ? '9+' : unread}</span>}
      </button>
      <Panel view={view} messages={messages} open={open} onClose={() => setOpen(false)} />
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
  open,
  onClose,
}: {
  view: LobbyView | null;
  messages: LobbyView['messages'];
  open: boolean;
  onClose: () => void;
}) {
  const { away, busy, muted, say, invite, report, setMuted } = useLobby();
  const map = useViewMode((s) => s.theme);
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
    if (open) atEnd.current = true;
  }, [open]);
  useEffect(() => {
    if (atEnd.current) list.current?.scrollTo({ top: list.current.scrollHeight });
  }, [last, open, keyboard, picked]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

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
  const inviteButton = (id: string, name: string) => (
    <button
      className="btn lounge-small"
      disabled={busy || view?.blocked || invited(id)}
      onClick={() => {
        setPicked(null);
        onClose();
        void invite(id, map);
      }}
      aria-label={`Invite ${name} to a game`}
    >
      {invited(id) ? 'Invited' : 'Invite'}
    </button>
  );
  const pick = (id: string, name: string) => id !== you && setPicked(picked?.id === id ? null : { id, name });

  return (
    <section
      className={`panel lounge rise-in ${open ? 'is-open' : ''}`}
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

import { useEffect, useRef, useState, type CSSProperties, type FormEvent } from 'react';
import { CHAT_MAX, type ChatMessage, type Player, type RoomView } from '@gog/shared';
import { useGame } from '../store.ts';
import { TEAM } from './common.tsx';
import { SpeechBubble } from './SpeechBubble.tsx';
import { sfx } from './sound.ts';

/** Room whose opponent is muted: kept for this tab, so a reload does not unmute them. */
const MUTE_KEY = 'gog-chat-muted';
/** A bubble stays long enough to be read. */
const bubbleMs = (text: string) => 4500 + text.length * 60;

function storedMute(code: string): boolean {
  try {
    return sessionStorage.getItem(MUTE_KEY) === code;
  } catch {
    return false;
  }
}

const lastFrom = (chat: ChatMessage[], player: Player) => chat.filter((m) => m.player === player).at(-1) ?? null;

/** Height of the on-screen keyboard over the page, or 0. */
export function useKeyboard(active: boolean): number {
  const [height, setHeight] = useState(0);
  useEffect(() => {
    const vv = window.visualViewport;
    if (!active || !vv) return setHeight(0);
    const measure = () => {
      const gap = window.innerHeight - vv.height - vv.offsetTop;
      setHeight(vv.scale < 1.05 && gap > 80 ? Math.round(gap) : 0);
    };
    measure();
    vv.addEventListener('resize', measure);
    vv.addEventListener('scroll', measure);
    return () => {
      vv.removeEventListener('resize', measure);
      vv.removeEventListener('scroll', measure);
    };
  }, [active]);
  return height;
}

/** The latest message of one player, for as long as its bubble is up. Messages from before a reload stay quiet. */
function useBubble(chat: ChatMessage[], player: Player): ChatMessage | null {
  const latest = lastFrom(chat, player);
  const shown = useRef(latest?.id ?? 0);
  const [bubble, setBubble] = useState<ChatMessage | null>(null);
  const id = latest?.id ?? 0;
  useEffect(() => {
    if (!latest || id <= shown.current) return;
    shown.current = id;
    setBubble(latest);
    // `latest` is a new object on every poll; its id says when the message is a new one.
  }, [id]);
  useEffect(() => {
    if (!bubble) return;
    const t = setTimeout(() => setBubble(null), bubbleMs(bubble.text));
    return () => clearTimeout(t);
  }, [bubble]);
  return bubble;
}

/** Chat with the other player: a box at the bottom left, and speech bubbles over the commanders. */
export function Chat({ view }: { view: RoomView }) {
  const send = useGame((s) => s.sendChat);
  const me = view.you;
  const them: Player = me === 0 ? 1 : 0;
  const all = view.chat ?? []; // missing while an older server still answers
  const [text, setText] = useState('');
  const [sending, setSending] = useState(false);
  const [open, setOpen] = useState(false);
  const [muted, setMuted] = useState(() => storedMute(view.code));
  const [typing, setTyping] = useState(false);
  const keyboard = useKeyboard(typing);
  const input = useRef<HTMLInputElement>(null);
  const list = useRef<HTMLOListElement>(null);

  const lines = muted ? all.filter((m) => m.player === me) : all;
  const lastId = lines.at(-1)?.id ?? 0;
  const ownBubble = useBubble(all, me);
  const theirBubble = useBubble(all, them);

  // Unread: what they said since you last had the messages open or wrote back yourself.
  const [readId, setReadId] = useState(lastId);
  useEffect(() => {
    if (open) setReadId(lastId);
  }, [open, lastId]);
  const lastOwn = lastFrom(all, me)?.id ?? 0;
  const unread = open ? 0 : lines.filter((m) => m.player === them && m.id > Math.max(readId, lastOwn)).length;

  const theirId = theirBubble?.id;
  useEffect(() => {
    if (theirId && !muted) sfx.chat();
    // Only a new message makes a sound, not unmuting.
  }, [theirId]);

  useEffect(() => {
    if (open) list.current?.scrollTo({ top: list.current.scrollHeight });
  }, [open, lastId]);

  // The result card needs the room on a phone.
  const finished = view.phase === 'finished';
  useEffect(() => {
    if (finished) setOpen(false);
  }, [finished]);

  const toggleMute = () => {
    try {
      if (muted) sessionStorage.removeItem(MUTE_KEY);
      else sessionStorage.setItem(MUTE_KEY, view.code);
    } catch {
      /* private mode: lasts until the page is reloaded */
    }
    setMuted(!muted);
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const message = text.trim();
    if (!message || sending) return;
    setSending(true);
    const ok = await send(message);
    setSending(false);
    if (!ok) return; // the message stays in the box to try again
    setText('');
    // Put a phone's keyboard away, so the player sees the bubble and the board.
    if (window.matchMedia('(pointer: coarse)').matches) input.current?.blur();
  };

  const opponent = view.seats[them];
  const gone = finished && !opponent?.connected;
  const name = opponent?.name || 'Opponent';

  return (
    <>
      <div className="bubbles" aria-live="polite">
        {ownBubble && <SpeechBubble key={`own-${ownBubble.id}`} player={me} own text={ownBubble.text} />}
        {theirBubble && !muted && (
          <SpeechBubble key={`their-${theirBubble.id}`} player={them} own={false} text={theirBubble.text} />
        )}
      </div>

      {/* Nobody is there to answer any more. */}
      {!gone && (
        <div
          className={`chat ${keyboard ? 'over-keyboard' : ''}`}
          style={{ '--keyboard': `${keyboard}px` } as CSSProperties}
        >
          {open && (
            <section className="chat-log panel" aria-label="Chat messages">
              <div className="chat-log-head">
                <span className="field-label">Chat</span>
                <button className="link-btn" onClick={toggleMute} aria-pressed={muted}>
                  {muted ? 'Unmute' : 'Mute'} opponent
                </button>
              </div>
              <ol ref={list} className="chat-list">
                {lines.length === 0 && <li className="chat-empty">{muted ? `${name} is muted` : 'No messages yet'}</li>}
                {lines.map((m) => (
                  <li key={m.id}>
                    <span className={`team-dot ${TEAM[m.player]}`} />
                    <span className="chat-line">
                      <b>{m.player === me ? 'You' : name}</b> {m.text}
                    </span>
                  </li>
                ))}
              </ol>
            </section>
          )}
          <form className="chat-bar" onSubmit={submit}>
            <button
              type="button"
              className={`icon-btn panel-btn ${open ? 'is-on' : ''}`}
              onClick={() => setOpen(!open)}
              aria-expanded={open}
              aria-label={`${open ? 'Hide' : 'Show'} chat messages${unread ? `, ${unread} new` : ''}`}
              title={open ? 'Hide messages' : 'Show messages'}
            >
              <ChatIcon />
              {unread > 0 && <span className="chat-badge">{unread}</span>}
            </button>
            <input
              ref={input}
              className="input chat-input"
              value={text}
              onChange={(e) => setText(e.target.value)}
              onFocus={() => setTyping(true)}
              onBlur={() => setTyping(false)}
              maxLength={CHAT_MAX}
              placeholder="Say something…"
              aria-label="Chat message"
              autoComplete="off"
              enterKeyHint="send"
            />
            {/* Keeps the keyboard up on phones until the message has gone. */}
            <button
              className="icon-btn panel-btn"
              onPointerDown={(e) => e.preventDefault()}
              disabled={sending || !text.trim()}
              aria-label="Send"
              title="Send"
            >
              <SendIcon />
            </button>
          </form>
        </div>
      )}
    </>
  );
}

export function ChatIcon() {
  return (
    <svg viewBox="0 0 24 24" width="19" height="19" aria-hidden="true">
      <path
        d="M4 4.5h16v11h-8.5L7 20v-4.5H4z"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinejoin="round"
      />
      <path d="M8 8.5h8M8 11.8h5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  );
}

export function SendIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
      <path d="M3 4l18 8-18 8 3-8z" fill="currentColor" />
    </svg>
  );
}

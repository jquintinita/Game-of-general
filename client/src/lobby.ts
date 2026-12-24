import { create } from 'zustand';
import type { ApiResponse, LobbyIdentity, LobbyRequest, LobbyView, MapId } from '@gog/shared';
import { currentSession, post, useGame } from './store.ts';

/**
 * The public lobby: who is online, the public chat and game invites. It runs only while this
 * player is in the lobby or waiting for an opponent, and rests when they walk away, because
 * every visitor's polls share the server's free allowance.
 */
const KEY_KEY = 'gog-lobby-key';
const MUTED_KEY = 'gog-lobby-muted';
const POLL_MS = 4000;
/** Slower once nobody has touched the page for a while, or it is in the background. */
const POLL_IDLE_MS = 12_000;
const IDLE_MS = 2 * 60_000;
const AWAY_MS = 10 * 60_000;

/** One player per browser tab; kept through a reload. */
function loadKey(): string {
  const fresh = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, '0')).join('');
  try {
    const saved = sessionStorage.getItem(KEY_KEY);
    if (saved) return saved;
    sessionStorage.setItem(KEY_KEY, fresh);
  } catch {
    /* private mode: a new player after a reload */
  }
  return fresh;
}

function loadMuted(): string[] {
  try {
    const list = JSON.parse(localStorage.getItem(MUTED_KEY) ?? '[]');
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

export interface LobbyStore {
  /** Null until the first answer, and while a game is on. */
  view: LobbyView | null;
  /** Resting after a long time without a touch. Any touch wakes it. */
  away: boolean;
  /** Player ids whose messages and invites this browser hides. */
  muted: string[];
  /** A request is on its way, so buttons wait. */
  busy: boolean;
  say(text: string): Promise<boolean>;
  invite(to: string, map: MapId): Promise<void>;
  answer(from: string, accept: boolean): Promise<void>;
  report(player: string): Promise<void>;
  setMuted(player: string, muted: boolean): void;
}

const key = loadKey();
const me = (): LobbyIdentity => ({ key, name: useGame.getState().name, avatar: useGame.getState().avatar });

let asked = 0;
let shown = 0;

export const useLobby = create<LobbyStore>((set, get) => {
  /** Applies an answer unless a later request was already answered. */
  const apply = (order: number, res: ApiResponse | null) => {
    if (!res?.ok || !res.lobby || order < shown || !inLobby()) return;
    shown = order;
    set({ view: res.lobby });
  };

  const send = async (body: LobbyRequest): Promise<boolean> => {
    const order = ++asked;
    try {
      const res = await post(body);
      apply(order, res);
      if (!res.ok) useGame.getState().notify(res.error, 'error');
      return res.ok;
    } catch {
      useGame.getState().notify('Connection problem, please try again', 'error');
      return false;
    }
  };

  const enter = async (body: LobbyRequest) => {
    if (get().busy) return;
    set({ busy: true });
    const order = ++asked;
    const res = await useGame.getState().enterRoom(body);
    apply(order, res);
    set({ busy: false });
    if (!res?.ok) wake(); // an invite may have closed: show what is true now
  };

  return {
    view: null,
    away: false,
    muted: loadMuted(),
    busy: false,
    say: (text) => send({ action: 'lobbyChat', ...me(), text }),
    invite: (to, map) => enter({ action: 'lobbyInvite', ...me(), to, map, ...waitingSeat() }),
    answer: (from, accept) => enter({ action: 'lobbyAnswer', ...me(), from, accept }),
    async report(player) {
      get().setMuted(player, true);
      if (await send({ action: 'lobbyReport', ...me(), player })) {
        useGame.getState().notify('Reported. You will not see this player again');
      }
    },
    setMuted(player, on) {
      const muted = [...get().muted.filter((id) => id !== player), ...(on ? [player] : [])].slice(-200);
      set({ muted });
      try {
        localStorage.setItem(MUTED_KEY, JSON.stringify(muted));
      } catch {
        /* private mode: lasts until the page is reloaded */
      }
    },
  };
});

function inLobby(): boolean {
  const view = useGame.getState().view;
  return !view || view.phase === 'waiting';
}

/** The private room this player waits in, to invite people to. */
function waitingSeat() {
  return useGame.getState().view?.phase === 'waiting' ? (currentSession() ?? {}) : {};
}

let timer: ReturnType<typeof setTimeout> | undefined;
let touched = Date.now();
let polling = false;

async function poll() {
  clearTimeout(timer);
  if (polling || !inLobby()) return;
  const quiet = Date.now() - touched;
  if (quiet > AWAY_MS) {
    useLobby.setState({ away: true, view: null });
    void post({ action: 'lobbyLeave', ...me() }).catch(() => {});
    return;
  }
  polling = true;
  const order = ++asked;
  try {
    const room = useGame.getState().view?.phase === 'waiting' ? currentSession()?.code : undefined;
    const res = await post({ action: 'lobbyPoll', ...me(), room });
    if (res.ok && res.lobby && order >= shown && inLobby()) {
      shown = order;
      useLobby.setState({ view: res.lobby });
    }
  } catch {
    /* the game's own polling and notices show connection trouble */
  }
  polling = false;
  clearTimeout(timer);
  timer = setTimeout(() => void poll(), document.hidden || quiet > IDLE_MS ? POLL_IDLE_MS : POLL_MS);
}

/** Asks the server now instead of at the next turn. */
function wake() {
  useLobby.setState({ away: false });
  void poll();
}

if (typeof window !== 'undefined') {
  const touch = () => {
    touched = Date.now();
    if (useLobby.getState().away) wake();
  };
  for (const type of ['pointerdown', 'pointermove', 'keydown']) window.addEventListener(type, touch, { passive: true });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) return;
    touch();
    wake();
  });
  // Closing the page takes this player off the list at once.
  window.addEventListener('pagehide', () => {
    if (inLobby()) navigator.sendBeacon('/api/game', JSON.stringify({ action: 'lobbyLeave', ...me() }));
  });
  window.addEventListener('pageshow', (e) => {
    if (e.persisted) wake();
  });
  let was = inLobby();
  useGame.subscribe(() => {
    const now = inLobby();
    if (now === was) return;
    was = now;
    touched = Date.now();
    if (now) return wake();
    clearTimeout(timer);
    shown = asked + 1; // answers still on their way are about a lobby this player has left
    asked = shown;
    useLobby.setState({ view: null });
    void post({ action: 'lobbyLeave', ...me() }).catch(() => {});
  });
  setTimeout(() => void poll(), 0);
}

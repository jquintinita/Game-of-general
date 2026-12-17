import { create } from 'zustand';
import { io, type Socket } from 'socket.io-client';
import {
  randomPlacement,
  type ClientToServer,
  type Placement,
  type RoomView,
  type ServerToClient,
  type Square,
} from '@gog/shared';

type GameSocket = Socket<ServerToClient, ClientToServer>;

const SESSION_KEY = 'gog-session';
const NAME_KEY = 'gog-name';

export interface Notice {
  id: number;
  text: string;
  kind: 'info' | 'error';
}

export interface GameStore {
  connected: boolean;
  name: string;
  /** Latest filtered view of the room from the server. Null when in the lobby. */
  view: RoomView | null;
  /** The view before `view`, so the scene can animate pieces that just disappeared. */
  prevView: RoomView | null;
  queued: boolean;
  notices: Notice[];
  /** Piece selected for moving (playing) or square selected for swapping (setup). */
  selectedId: string | null;
  selectedSquare: Square | null;
  /** Local layout while arranging pieces in setup. Submitted with `submitSetup`. */
  setup: Placement[];
  setupSubmitted: boolean;

  setName(name: string): void;
  quickMatch(): void;
  cancelQueue(): void;
  createRoom(): void;
  joinRoom(code: string): void;
  leave(): void;

  randomizeSetup(): void;
  /** Click a square during setup: first click selects, second click swaps or moves the piece there. */
  clickSetupSquare(square: Square): void;
  submitSetup(): void;

  /** Click one of your own pieces while playing. */
  selectPiece(id: string | null): void;
  /** Move the selected piece to a square (empty or enemy). */
  moveTo(square: Square): void;

  resign(): void;
  offerDraw(): void;
  respondDraw(accept: boolean): void;
  rematch(): void;
  notify(text: string, kind?: Notice['kind']): void;
  dismissNotice(id: number): void;
}

let socket: GameSocket;
let noticeId = 0;

function saveSession(code: string, token: string) {
  localStorage.setItem(SESSION_KEY, JSON.stringify({ code, token }));
}
function loadSession(): { code: string; token: string } | null {
  try {
    return JSON.parse(localStorage.getItem(SESSION_KEY) ?? 'null');
  } catch {
    return null;
  }
}
function clearSession() {
  localStorage.removeItem(SESSION_KEY);
}

export const useGame = create<GameStore>((set, get) => {
  socket = io({ transports: ['websocket', 'polling'] });

  const fail = (error: string) => get().notify(error, 'error');

  socket.on('connect', () => {
    set({ connected: true });
    const session = loadSession();
    if (session) {
      socket.emit('rejoin', session.code, session.token, (res) => {
        if (!res.ok) clearSession();
      });
    }
  });
  socket.on('disconnect', () => set({ connected: false }));
  socket.on('queued', () => set({ queued: true }));
  socket.on('matched', (code, token) => {
    saveSession(code, token);
    set({ queued: false });
  });
  socket.on('notice', (text) => get().notify(text));
  socket.on('room', (view) => {
    const prev = get().view;
    const enteringSetup = view.phase === 'setup' && prev?.phase !== 'setup';
    set({
      prevView: prev,
      view,
      queued: false,
      ...(enteringSetup
        ? { setup: randomPlacement(view.you), setupSubmitted: false, selectedSquare: null, selectedId: null }
        : {}),
      ...(view.phase !== 'playing' ? { selectedId: null } : {}),
    });
  });

  return {
    connected: false,
    name: localStorage.getItem(NAME_KEY) ?? '',
    view: null,
    prevView: null,
    queued: false,
    notices: [],
    selectedId: null,
    selectedSquare: null,
    setup: [],
    setupSubmitted: false,

    setName(name) {
      localStorage.setItem(NAME_KEY, name);
      set({ name });
    },

    quickMatch() {
      socket.emit('quickMatch', get().name, (res) => {
        if (!res.ok) return fail(res.error);
        if (res.code && res.token) saveSession(res.code, res.token);
      });
    },
    cancelQueue() {
      socket.emit('cancelQueue');
      set({ queued: false });
    },
    createRoom() {
      socket.emit('createRoom', get().name, (res) => {
        if (!res.ok) return fail(res.error);
        saveSession(res.code!, res.token!);
      });
    },
    joinRoom(code) {
      socket.emit('joinRoom', code, get().name, (res) => {
        if (!res.ok) return fail(res.error);
        saveSession(res.code!, res.token!);
      });
    },
    leave() {
      socket.emit('leave');
      clearSession();
      set({ view: null, prevView: null, queued: false, selectedId: null, selectedSquare: null });
    },

    randomizeSetup() {
      const view = get().view;
      if (!view || get().setupSubmitted) return;
      set({ setup: randomPlacement(view.you), selectedSquare: null });
    },
    clickSetupSquare(square) {
      const { view, setup, selectedSquare, setupSubmitted } = get();
      if (!view || view.phase !== 'setup' || setupSubmitted) return;
      const rows = view.you === 0 ? [0, 1, 2] : [5, 6, 7];
      if (!rows.includes(square.y)) return;
      const at = (s: Square) => setup.findIndex((p) => p.x === s.x && p.y === s.y);
      if (!selectedSquare) {
        if (at(square) >= 0) set({ selectedSquare: square });
        return;
      }
      if (selectedSquare.x === square.x && selectedSquare.y === square.y) return set({ selectedSquare: null });
      const a = at(selectedSquare);
      const b = at(square);
      const next = setup.map((p, i) =>
        i === a ? { ...p, x: square.x, y: square.y } : i === b ? { ...p, x: selectedSquare.x, y: selectedSquare.y } : p,
      );
      set({ setup: next, selectedSquare: null });
    },
    submitSetup() {
      socket.emit('submitSetup', get().setup, (res) => {
        if (!res.ok) return fail(res.error);
        set({ setupSubmitted: true, selectedSquare: null });
      });
    },

    selectPiece(id) {
      set({ selectedId: id });
    },
    moveTo(square) {
      const { selectedId, view } = get();
      if (!selectedId || !view || view.phase !== 'playing' || view.turn !== view.you) return;
      socket.emit('move', selectedId, square, (res) => {
        if (!res.ok) fail(res.error);
      });
      set({ selectedId: null });
    },

    resign() {
      socket.emit('resign');
    },
    offerDraw() {
      socket.emit('offerDraw');
      get().notify('Draw offered');
    },
    respondDraw(accept) {
      socket.emit('respondDraw', accept);
    },
    rematch() {
      socket.emit('rematch');
    },
    notify(text, kind = 'info') {
      const id = ++noticeId;
      set((s) => ({ notices: [...s.notices, { id, text, kind }].slice(-4) }));
      setTimeout(() => get().dismissNotice(id), 3500);
    },
    dismissNotice(id) {
      set((s) => ({ notices: s.notices.filter((n) => n.id !== id) }));
    },
  };
});

/** Board coordinates to world space. One square = 1 unit. The board is centered at the origin. */
export function squareToWorld(x: number, y: number): [number, number, number] {
  return [x - 4, 0, -(y - 3.5)];
}

// Test hook: `?debug` exposes the store for automated end-to-end checks.
if (typeof window !== 'undefined' && new URLSearchParams(window.location.search).has('debug')) {
  (window as unknown as { __gog: typeof useGame }).__gog = useGame;
}

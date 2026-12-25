import { create } from 'zustand';
import {
  AVATAR_IDS,
  cleanAvatar,
  randomPlacement,
  Room,
  chooseMove,
  cleanDifficulty,
  computerPlacement,
  newMemory,
  observe,
  thinkHard,
  viewFor,
  type AiMemory,
  type ApiRequest,
  type Difficulty,
  type RoomData,
  type ApiResponse,
  type AvatarId,
  type MapId,
  type Placement,
  type RoomView,
  type Square,
  type VisiblePiece,
} from '@gog/shared';
import { ZOOM_HOLD, ZOOM_OUT } from './scene/anim.ts';

const SESSION_KEY = 'gog-session';
const NAME_KEY = 'gog-name';
const AVATAR_KEY = 'gog-avatar';
const LEVEL_KEY = 'gog-level';
/** Room code of a game against the computer. Real codes never contain a dash. */
export const CPU_CODE = 'VS-CPU';
const POLL_MS = 1000;
const POLL_HIDDEN_MS = 4000;
/** While waiting for a ranked opponent, ask the server to look again this often. */
const RANKED_RETRY_MS = 5000;

export interface Notice {
  id: number;
  text: string;
  kind: 'info' | 'error';
}

export interface GameStore {
  connected: boolean;
  name: string;
  /** The commander this player picked in the lobby. */
  avatar: AvatarId;
  /** How well the computer played last time, offered first next time. */
  level: Difficulty;
  /** Latest filtered view of the room from the server. Null when in the lobby. */
  view: RoomView | null;
  /** The view before `view`, so the scene can animate pieces that just disappeared. */
  prevView: RoomView | null;
  queued: boolean;
  /** The quick match being waited for is a ranked one. */
  queuedRanked: boolean;
  notices: Notice[];
  /** Piece selected for moving (playing) or square selected for swapping (setup). */
  selectedId: string | null;
  selectedSquare: Square | null;
  /** Local layout while arranging pieces in setup. Submitted with `submitSetup`. */
  setup: Placement[];
  setupSubmitted: boolean;

  setName(name: string): void;
  setAvatar(avatar: AvatarId): void;
  /** The map is used only if this player ends up creating the room. */
  quickMatch(map: MapId): void;
  /** Looks for an opponent with similar points. The player must be signed in. */
  rankedMatch(map: MapId): void;
  /** Starts a game against the computer, played entirely in this browser. */
  playComputer(map: MapId, level: Difficulty): void;
  cancelQueue(): void;
  createRoom(map: MapId): void;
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
  /** Sends a chat message; resolves to false if it was not accepted. */
  sendChat(text: string): Promise<boolean>;
  /** Sends a lobby request that may seat this player in a new room. The room they waited in before is left. */
  enterRoom(body: ApiRequest): Promise<ApiResponse | null>;
  notify(text: string, kind?: Notice['kind']): void;
  dismissNotice(id: number): void;
}

type Session = { code: string; token: string };
type SessionAction = Extract<ApiRequest, { token: string }>['action'];

let noticeId = 0;
/** A game against the computer. It never touches the server. */
let local: { room: RoomData; memory: AiMemory; level: Difficulty } | null = null;
/** Hard's longest think, and how much of it may run between two frames. */
const THINK_MS = 1200;
const SLICE_MS = 8;
const HUMAN = 0;
const CPU = 1;
const CPU_NAMES: Record<Difficulty, string> = {
  easy: 'Easy Computer',
  normal: 'Normal Computer',
  hard: 'Hard Computer',
};
let session: Session | null = loadSession();

function saveSession(s: Session) {
  session = s;
  localStorage.setItem(SESSION_KEY, JSON.stringify(s));
}
function loadSession(): Session | null {
  try {
    return JSON.parse(localStorage.getItem(SESSION_KEY) ?? 'null');
  } catch {
    return null;
  }
}
function clearSession() {
  session = null;
  localStorage.removeItem(SESSION_KEY);
}

/** The seat this browser holds on the server, if any. */
export const currentSession = (): Session | null => session;

export async function post(body: ApiRequest): Promise<ApiResponse> {
  const res = await fetch('/api/game', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return (await res.json()) as ApiResponse;
}

export const useGame = create<GameStore>((set, get) => {
  const fail = (error: string) => get().notify(error, 'error');

  /** Applies a fresh view from the server. Quick-match rooms still waiting show as "queued" in the lobby. */
  const applyView = (view: RoomView) => {
    const current = get().view;
    if (current && current.code === view.code && view.version < current.version) return; // stale reply
    if (view.phase === 'waiting' && view.isPublic) {
      set({ queued: true, queuedRanked: view.ranked, view: null, prevView: null });
      return;
    }
    const prev = current;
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
  };

  const handle = (res: ApiResponse) => {
    set({ connected: true });
    if (!res.ok) {
      if (res.gone) {
        clearSession();
        set({ view: null, prevView: null, queued: false });
      }
      fail(res.error);
      return false;
    }
    if (res.session) saveSession(res.session);
    if (res.view) applyView(res.view);
    return true;
  };

  const request = async (body: ApiRequest) => {
    try {
      return handle(await post(body));
    } catch {
      set({ connected: false });
      fail('Connection problem, please try again');
      return false;
    }
  };

  const showLocal = () => {
    if (!local) return;
    const now = Date.now();
    local.room.deadline = null; // no clocks against the computer
    local.room.version += 1;
    applyView(Room.roomView(local.room, HUMAN, now, [now, now]));
  };

  const cpuRanks = (room: RoomData) =>
    new Map(room.game?.pieces.filter((p) => p.owner === CPU).map((p) => [p.id, p.rank]) ?? []);

  /** The computer's move, from its own view. Hard thinks in small steps so the picture never freezes. */
  const cpuChoice = async (view: VisiblePiece[], memory: AiMemory, level: Difficulty) => {
    if (level !== 'hard') return chooseMove(view, CPU, memory, level);
    const thinking = thinkHard(view, CPU, memory);
    const start = performance.now();
    let slice = start;
    for (;;) {
      // Slow phones decide on fewer guesses rather than keep the player waiting.
      const step = thinking.next(performance.now() - start > THINK_MS);
      if (step.done) return step.value;
      if (performance.now() - slice > SLICE_MS) {
        await new Promise((r) => setTimeout(r, 0));
        slice = performance.now();
      }
    }
  };

  /** Lets the computer move after a short pause, so the human sees each move land. */
  const scheduleCpu = () => {
    const game = local?.room.game;
    if (!local || local.room.phase !== 'playing' || game?.turn !== CPU) return;
    const current = local;
    const { room, memory, level } = current;
    // The human may resign, leave or start again meanwhile.
    const stale = () => local !== current || room.phase !== 'playing' || room.game !== game;
    // After a fight, wait until it has played out and the camera is back, or the next move cuts it short.
    const fight = room.lastMove?.challenge ? (ZOOM_HOLD + ZOOM_OUT) * 1000 : 0;
    const pause = fight + (level === 'hard' ? 700 : 900);
    setTimeout(
      async () => {
        if (stale()) return;
        const choice = await cpuChoice(viewFor(game, CPU), memory, level);
        if (stale()) return;
        const before = cpuRanks(room);
        if (!choice || Room.move(room, CPU, choice.pieceId, choice.to, Date.now())) {
          Room.resignGame(room, CPU); // no legal move left
        } else if (room.lastMove) observe(memory, CPU, room.lastMove, before);
        showLocal();
      },
      pause + Math.random() * 700,
    );
  };

  const cpuSetup = () => {
    if (local && local.room.phase === 'setup')
      Room.submitSetup(local.room, CPU, computerPlacement(CPU, local.level), Date.now());
  };

  const localAct = (action: SessionAction, extra: Record<string, any>): boolean => {
    if (!local) return false;
    const room = local.room;
    const now = Date.now();
    let error: string | null = null;
    switch (action) {
      case 'submitSetup':
        error = Room.submitSetup(room, HUMAN, extra.placement, now);
        break;
      case 'move': {
        const before = cpuRanks(room);
        error = Room.move(room, HUMAN, extra.pieceId, extra.to, now);
        if (!error && room.lastMove) observe(local.memory, CPU, room.lastMove, before);
        break;
      }
      case 'resign':
        error = Room.resignGame(room, HUMAN);
        break;
      case 'offerDraw':
        get().notify('The computer declines the draw');
        return true;
      case 'rematch':
        Room.requestRematch(room, HUMAN, now);
        error = Room.requestRematch(room, CPU, now);
        local.memory = newMemory();
        cpuSetup();
        break;
      case 'leave':
        local = null;
        set({ view: null, prevView: null });
        return true;
      default:
        return true;
    }
    if (error) {
      fail(error);
      return false;
    }
    showLocal();
    scheduleCpu();
    return true;
  };

  /** Runs an action for the current seat. */
  const act = (action: SessionAction, extra: object = {}) => {
    if (local) return Promise.resolve(localAct(action, extra as Record<string, any>));
    if (!session) return Promise.resolve(false);
    if (action === 'leave') {
      // The answer is ignored: it still shows the room, and would bring the player back into it.
      void post({ action, ...session }).catch(() => {});
      return Promise.resolve(true);
    }
    return request({ action, ...session, ...extra } as ApiRequest);
  };

  /** Asks for a ranked opponent; `waiting` is the seat this browser already waits in. */
  let lastSearch = 0;
  const search = async (avatar: AvatarId, waiting: Session, map?: MapId) => {
    try {
      const res = await post({ action: 'rankedMatch', map, avatar, ...waiting });
      if (session?.token !== waiting.token) {
        // Cancelled, or in another room, meanwhile: give up the seat this found.
        if (res.ok && res.session) void post({ action: 'leave', ...res.session }).catch(() => {});
        return;
      }
      if (!res.ok) set({ queued: false });
      handle(res);
    } catch {
      set({ connected: false });
    }
  };

  // Polling loop: the server pushes nothing, so each client asks about once a second.
  const pollOnce = async () => {
    if (!session || local) return;
    const polled = session;
    if (get().queued && get().queuedRanked && Date.now() - lastSearch > RANKED_RETRY_MS) {
      lastSearch = Date.now();
      await search(get().avatar, polled);
      return;
    }
    const since = get().view?.code === polled.code ? get().view?.version : undefined;
    try {
      const res = await post({ action: 'poll', ...polled, since });
      if (session?.token !== polled.token) return; // moved to another room, or left, meanwhile
      set({ connected: true });
      if (!res.ok) {
        if (res.gone) {
          clearSession();
          set({ view: null, prevView: null, queued: false });
        }
        return;
      }
      if (res.view) applyView(res.view);
    } catch {
      set({ connected: false });
    }
  };
  const loop = async () => {
    await pollOnce();
    setTimeout(loop, document.hidden ? POLL_HIDDEN_MS : POLL_MS);
  };
  if (typeof window !== 'undefined') {
    // A quick health check so the lobby can show the connection state before any game.
    fetch('/api/game', { method: 'POST', body: '{}' })
      .then(() => set({ connected: true }))
      .catch(() => set({ connected: false }));
    // Start after the store exists: a saved session polls at once, and get() is empty until then.
    setTimeout(() => void loop(), 0);
  }

  return {
    connected: false,
    name: localStorage.getItem(NAME_KEY) ?? '',
    avatar: cleanAvatar(localStorage.getItem(AVATAR_KEY)),
    level: cleanDifficulty(localStorage.getItem(LEVEL_KEY)),
    view: null,
    prevView: null,
    queued: false,
    queuedRanked: false,
    notices: [],
    selectedId: null,
    selectedSquare: null,
    setup: [],
    setupSubmitted: false,

    setName(name) {
      localStorage.setItem(NAME_KEY, name);
      set({ name });
    },
    setAvatar(avatar) {
      localStorage.setItem(AVATAR_KEY, avatar);
      set({ avatar });
    },

    playComputer(map, level) {
      localStorage.setItem(LEVEL_KEY, level);
      set({ level });
      if (session) void act('leave');
      clearSession();
      const now = Date.now();
      const room = Room.newRoom(CPU_CODE, false, map);
      Room.join(room, get().name, now, get().avatar);
      // The computer commands a different service, picked at random.
      const others = AVATAR_IDS.filter((a) => a !== get().avatar);
      Room.join(room, CPU_NAMES[level], now, others[Math.floor(Math.random() * others.length)]);
      local = { room, memory: newMemory(), level };
      set({ view: null, prevView: null, queued: false });
      cpuSetup();
      showLocal();
    },
    quickMatch(map) {
      void request({ action: 'quickMatch', name: get().name, map, avatar: get().avatar });
    },
    rankedMatch(map) {
      lastSearch = Date.now();
      void request({ action: 'rankedMatch', map, avatar: get().avatar });
    },
    cancelQueue() {
      void act('leave');
      clearSession();
      set({ queued: false });
    },
    createRoom(map) {
      void request({ action: 'createRoom', name: get().name, map, avatar: get().avatar });
    },
    joinRoom(code) {
      void request({ action: 'joinRoom', code, name: get().name, avatar: get().avatar });
    },
    leave() {
      void act('leave');
      local = null;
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
      void act('submitSetup', { placement: get().setup }).then((ok) => {
        if (ok && get().view?.phase === 'setup') set({ setupSubmitted: true, selectedSquare: null });
      });
    },

    selectPiece(id) {
      set({ selectedId: id });
    },
    moveTo(square) {
      const { selectedId, view } = get();
      if (!selectedId || !view || view.phase !== 'playing' || view.turn !== view.you) return;
      void act('move', { pieceId: selectedId, to: square });
      set({ selectedId: null });
    },

    resign() {
      void act('resign');
    },
    offerDraw() {
      void act('offerDraw');
      get().notify('Draw offered');
    },
    respondDraw(accept) {
      void act('respondDraw', { accept });
    },
    rematch() {
      void act('rematch');
    },
    sendChat(text) {
      return act('chat', { text });
    },
    async enterRoom(body) {
      const before = session;
      let res: ApiResponse;
      try {
        res = await post(body);
      } catch {
        set({ connected: false });
        fail('Connection problem, please try again');
        return null;
      }
      handle(res);
      if (res.ok && res.session && before) void post({ action: 'leave', ...before }).catch(() => {});
      return res;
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
  // The vs-computer room, so tests can set up a position.
  (window as unknown as { __gogLocal: () => typeof local }).__gogLocal = () => local;
}

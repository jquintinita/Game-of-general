import { create } from 'zustand';
import { isThemeId, type ThemeId } from './themes.ts';

const LABELS_KEY = 'gog-labels';
const THEME_KEY = 'gog-theme';
const LOBBY_MAP_KEY = 'gog-lobby-map';
const MOVES_KEY = 'gog-moves';
const LABEL_SIZE_KEY = 'gog-label-size';

/** Rank label size range (1 = the default size). */
export const LABEL_SIZE_MIN = 0.6;
export const LABEL_SIZE_MAX = 2;

function storedLabelSize(): number {
  try {
    const v = Number(localStorage.getItem(LABEL_SIZE_KEY));
    return localStorage.getItem(LABEL_SIZE_KEY) !== null && v >= LABEL_SIZE_MIN && v <= LABEL_SIZE_MAX ? v : 1;
  } catch {
    return 1;
  }
}

function storedMap(key: string): ThemeId {
  try {
    const v = localStorage.getItem(key);
    return isThemeId(v) ? v : 'classic';
  } catch {
    return 'classic';
  }
}

function storedLabels(): boolean {
  try {
    return localStorage.getItem(LABELS_KEY) !== 'off';
  } catch {
    return true;
  }
}

/** Moves panel: what the player last chose, else open on wide screens only. */
function storedMoves(): boolean {
  try {
    const v = localStorage.getItem(MOVES_KEY);
    if (v === 'on' || v === 'off') return v === 'on';
  } catch {
    /* private mode */
  }
  return typeof window === 'undefined' || window.innerWidth >= 900;
}

/** Local view preferences: fixed or free camera, and floating rank labels. */
export interface ViewMode {
  /** When false the camera stays at the fixed view behind your army. */
  freeCam: boolean;
  /** Floating rank labels over pieces whose rank you can see. */
  labels: boolean;
  /** Rank label size, 1 = default. */
  labelSize: number;
  /** The moves panel on the right side. */
  moves: boolean;
  /** The map picked last for a new game. */
  theme: ThemeId;
  /** The scenery behind the lobby, chosen on the profile. Games never use it. */
  lobbyMap: ThemeId;
  toggleFreeCam(): void;
  setTheme(theme: ThemeId): void;
  setLobbyMap(map: ThemeId): void;
  toggleLabels(): void;
  setLabelSize(size: number): void;
  toggleMoves(): void;
}

export const useViewMode = create<ViewMode>((set, get) => ({
  freeCam: false,
  labels: storedLabels(),
  labelSize: storedLabelSize(),
  moves: storedMoves(),
  theme: storedMap(THEME_KEY),
  lobbyMap: storedMap(LOBBY_MAP_KEY),
  setTheme: (theme) => {
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch {
      /* private mode: keep it for this visit only */
    }
    set({ theme });
  },
  setLobbyMap: (lobbyMap) => {
    try {
      localStorage.setItem(LOBBY_MAP_KEY, lobbyMap);
    } catch {
      /* private mode: keep it for this visit only */
    }
    set({ lobbyMap });
  },
  toggleFreeCam: () => set({ freeCam: !get().freeCam }),
  toggleLabels: () => {
    const labels = !get().labels;
    try {
      localStorage.setItem(LABELS_KEY, labels ? 'on' : 'off');
    } catch {
      /* private mode: keep it for this visit only */
    }
    set({ labels });
  },
  setLabelSize: (size) => {
    const labelSize = Math.min(LABEL_SIZE_MAX, Math.max(LABEL_SIZE_MIN, size));
    try {
      localStorage.setItem(LABEL_SIZE_KEY, String(labelSize));
    } catch {
      /* private mode: keep it for this visit only */
    }
    set({ labelSize });
  },
  toggleMoves: () => {
    const moves = !get().moves;
    try {
      localStorage.setItem(MOVES_KEY, moves ? 'on' : 'off');
    } catch {
      /* private mode: keep it for this visit only */
    }
    set({ moves });
  },
}));

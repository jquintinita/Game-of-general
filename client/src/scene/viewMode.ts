import { create } from 'zustand';
import { isThemeId, type ThemeId } from './themes.ts';

const LABELS_KEY = 'gog-labels';
const THEME_KEY = 'gog-theme';
const MOVES_KEY = 'gog-moves';

function storedTheme(): ThemeId {
  try {
    const v = localStorage.getItem(THEME_KEY);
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
  /** The moves panel on the right side. */
  moves: boolean;
  /** Board theme (scenery around the board). */
  theme: ThemeId;
  toggleFreeCam(): void;
  setTheme(theme: ThemeId): void;
  toggleLabels(): void;
  toggleMoves(): void;
}

export const useViewMode = create<ViewMode>((set, get) => ({
  freeCam: false,
  labels: storedLabels(),
  moves: storedMoves(),
  theme: storedTheme(),
  setTheme: (theme) => {
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch {
      /* private mode: keep it for this visit only */
    }
    set({ theme });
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

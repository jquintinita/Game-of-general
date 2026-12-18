import { create } from 'zustand';
import { isThemeId, type ThemeId } from './themes.ts';

const LABELS_KEY = 'gog-labels';
const THEME_KEY = 'gog-theme';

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

/** Local view preferences: fixed or free camera, and floating rank labels. */
export interface ViewMode {
  /** When false the camera stays at the fixed view behind your army. */
  freeCam: boolean;
  /** Floating rank labels over pieces whose rank you can see. */
  labels: boolean;
  /** Board theme (scenery around the board). */
  theme: ThemeId;
  toggleFreeCam(): void;
  setTheme(theme: ThemeId): void;
  toggleLabels(): void;
}

export const useViewMode = create<ViewMode>((set, get) => ({
  freeCam: false,
  labels: storedLabels(),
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
}));

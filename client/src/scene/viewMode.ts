import { create } from 'zustand';

const LABELS_KEY = 'gog-labels';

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
  toggleFreeCam(): void;
  toggleLabels(): void;
}

export const useViewMode = create<ViewMode>((set, get) => ({
  freeCam: false,
  labels: storedLabels(),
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

/**
 * Keeps count of the files the game is downloading, for the loading screen (ui/LoadingScreen.tsx).
 * Every model, map, sound and picture the player is about to see goes through `tracked`.
 */
interface Item {
  /** Bytes so far, and in all (a guess until the server says). */
  loaded: number;
  total: number;
  done: boolean;
}
const items: Item[] = [];

/** Runs a download and counts it as finished when it ends, also when it fails. */
export function tracked<T>(guess: number, run: (onProgress: (e: ProgressEvent) => void) => Promise<T>): Promise<T> {
  const item: Item = { loaded: 0, total: guess, done: false };
  items.push(item);
  const p = run((e) => {
    item.loaded = e.loaded;
    item.total = Math.max(e.total, e.loaded) || guess;
  });
  const end = () => {
    item.done = true;
    item.loaded = item.total;
  };
  p.then(end, end);
  return p;
}

/** Downloads still running or being unpacked. */
export const pending = (): number => items.filter((i) => !i.done).length;

/** Bytes finished and expected since the start of the visit. */
export function counted(): { loaded: number; total: number } {
  let loaded = 0;
  let total = 0;
  for (const i of items) {
    loaded += i.loaded;
    total += i.total;
  }
  return { loaded, total };
}

/** Held on to, so the browser keeps them ready. */
const pictures: HTMLImageElement[] = [];

export function preloadPictures(urls: string[]): void {
  for (const url of urls) {
    void tracked(
      20_000,
      () =>
        new Promise<void>((resolve) => {
          const img = new Image();
          img.onload = img.onerror = () => resolve();
          img.src = url;
          pictures.push(img);
        }),
    );
  }
}

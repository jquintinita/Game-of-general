import { useSyncExternalStore } from 'react';

/** Pages with their own address, such as /profile. Any other address is the lobby. */
export type Page = 'lobby' | 'profile' | 'leaderboard';
const CHANGED = 'gog-page';

function current(): Page {
  const name = location.pathname.replace(/^\/|\/$/g, '');
  return name === 'profile' || name === 'leaderboard' ? name : 'lobby';
}

function subscribe(onChange: () => void) {
  window.addEventListener('popstate', onChange);
  window.addEventListener(CHANGED, onChange);
  return () => {
    window.removeEventListener('popstate', onChange);
    window.removeEventListener(CHANGED, onChange);
  };
}

export const usePage = (): Page => useSyncExternalStore(subscribe, current);

/** Moves to a page. The browser's back button returns to the one before. */
export function goTo(page: Page) {
  if (page === current()) return;
  history.pushState(null, '', (page === 'lobby' ? '/' : `/${page}`) + location.search);
  window.dispatchEvent(new Event(CHANGED));
}

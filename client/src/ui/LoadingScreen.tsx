import { useEffect, useLayoutEffect, useState } from 'react';
import { AVATAR_IDS, cleanAvatar } from '@gog/shared';
import { counted, pending, preloadPictures } from '../loading.ts';
import { usePage } from '../page.ts';
import { loadCommander } from '../scene/Commanders.tsx';
import { loadStandIn } from '../scene/glbPieces.ts';
import { loadTheme } from '../scene/themes.ts';
import { useGame } from '../store.ts';
import { avatarThumb } from './AvatarPicker.tsx';
import { prefetchMusic } from './ambience.ts';
import { mapThumbs } from './MapPicker.tsx';

/** About what opening the game downloads, so the bar does not start with a jump. */
const OPENING_BYTES = 11_000_000;
/** Nothing new to download for this long means that everything is in. */
const QUIET_MS = 300;
/** Slow connections may go on without waiting after this long. */
const SKIP_AFTER_MS = 8000;

// The pieces, commanders and maps start with the 3D scene. These have no other early start.
preloadPictures([...mapThumbs(), ...AVATAR_IDS.map(avatarThumb)]);
prefetchMusic();

/**
 * Covers the game while its files download: once when the game opens, and again before a battle
 * if its map or the opponent's soldiers are not there yet. index.html shows the same screen
 * until this code has arrived.
 */
export function LoadingScreen() {
  const page = usePage();
  const [stage, setStage] = useState<'opening' | 'battle' | null>(page === 'lobby' ? 'opening' : null);
  const phase = useGame((s) => s.view?.phase);
  const battle = phase === 'setup' || phase === 'playing';

  // Before the first paint of the battle, so the board never shows half empty.
  useLayoutEffect(() => {
    const view = useGame.getState().view;
    if (!battle || !view) return;
    if (view.map !== 'classic') void loadTheme(view.map).catch(() => {});
    for (const seat of view.seats) {
      const avatar = cleanAvatar(seat?.avatar);
      void loadStandIn(avatar).catch(() => {});
      void loadCommander(avatar).catch(() => {});
    }
    if (pending() > 0) setStage((s) => s ?? 'battle');
  }, [battle]);

  if (!stage) return null;
  // A move clock may be running after a reload, so nobody has to wait then.
  return <Screen key={stage} stage={stage} hurry={phase === 'playing'} onDone={() => setStage(null)} />;
}

function Screen({ stage, hurry, onDone }: { stage: 'opening' | 'battle'; hurry: boolean; onDone: () => void }) {
  const [percent, setPercent] = useState(0);
  const [slow, setSlow] = useState(false);
  const [leaving, setLeaving] = useState(false);

  useEffect(() => {
    const before = stage === 'opening' ? 0 : counted().loaded;
    const began = performance.now();
    let busy = began;
    const timer = setInterval(() => {
      const now = performance.now();
      if (pending() > 0) busy = now;
      if (now - busy >= QUIET_MS) {
        clearInterval(timer);
        setPercent(100);
        setLeaving(true);
        return;
      }
      const { loaded, total } = counted();
      const all = Math.max(total - before, stage === 'opening' ? OPENING_BYTES : 1);
      // More files can join on the way; the bar waits then, and never goes back.
      setPercent((p) => Math.max(p, Math.min(99, Math.floor(((loaded - before) / all) * 100))));
      if (now - began > SKIP_AFTER_MS) setSlow(true);
    }, 100);
    return () => clearInterval(timer);
  }, [stage]);

  useEffect(() => {
    if (!leaving) return;
    const timer = setTimeout(onDone, 350);
    return () => clearTimeout(timer);
  }, [leaving, onDone]);

  return (
    <div className={`loading-screen ${leaving ? 'is-leaving' : ''}`}>
      <img src={`${import.meta.env.BASE_URL}ui/title.webp`} width={1188} height={420} alt="Game of the Generals" />
      <p>{stage === 'opening' ? 'Preparing your army' : 'Preparing the battlefield'}</p>
      <div
        className="loading-bar"
        role="progressbar"
        aria-label="Loading"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
      >
        <span style={{ width: `${percent}%` }} />
      </div>
      <p className="loading-percent">{percent}%</p>
      {(slow || hurry) && !leaving && (
        <button className="link-btn" onClick={onDone}>
          Play without waiting
        </button>
      )}
    </div>
  );
}

import { useState, useSyncExternalStore } from 'react';

const UPRIGHT = window.matchMedia('(orientation: portrait) and (max-width: 700px) and (pointer: coarse)');
const SKIP_KEY = 'gog-upright-ok';

function wasSkipped() {
  try {
    return sessionStorage.getItem(SKIP_KEY) === '1';
  } catch {
    return false;
  }
}

type LockableOrientation = ScreenOrientation & { lock?: (to: 'landscape') => Promise<void> };
const orientation = screen.orientation as LockableOrientation | undefined;
/** Android browsers can turn the page themselves, but only in full screen. iPhones cannot. */
const CAN_TURN = !!orientation?.lock && document.fullscreenEnabled;

async function turn() {
  try {
    await document.documentElement.requestFullscreen({ navigationUI: 'hide' });
    await orientation!.lock!('landscape');
  } catch {
    /* The player turns the phone by hand instead. */
  }
}

/**
 * Asks players who hold their phone upright to turn it, because the game is laid out for a
 * sideways screen. It can be skipped, for phones whose rotation is locked.
 */
export function TurnPhone() {
  const upright = useSyncExternalStore(
    (changed) => {
      UPRIGHT.addEventListener('change', changed);
      return () => UPRIGHT.removeEventListener('change', changed);
    },
    () => UPRIGHT.matches,
  );
  const [skipped, setSkipped] = useState(wasSkipped);
  if (!upright || skipped) return null;
  const skip = () => {
    setSkipped(true);
    try {
      sessionStorage.setItem(SKIP_KEY, '1');
    } catch {
      /* private mode: asked again after a reload */
    }
  };
  return (
    <div className="turn-phone" role="dialog" aria-modal="true" aria-label="Turn your phone sideways">
      <svg className="turn-phone-icon" viewBox="0 0 64 64" aria-hidden="true">
        <rect x="18" y="6" width="28" height="52" rx="5" />
        <path d="M28 51h8" />
      </svg>
      <h2 className="display">Turn your phone sideways</h2>
      <p>The battlefield is bigger that way. If the screen does not turn, switch off your phone's rotation lock.</p>
      {CAN_TURN && (
        <button className="btn btn-primary" onClick={() => void turn()}>
          Turn it for me
        </button>
      )}
      <button className="link-btn" onClick={skip}>
        Play upright
      </button>
    </div>
  );
}

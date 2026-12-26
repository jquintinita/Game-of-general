import { useEffect, useRef, useState, useSyncExternalStore, type PointerEvent } from 'react';
import { loadTheme, THEMES } from '../scene/themes.ts';
import { useViewMode } from '../scene/viewMode.ts';
import { Modal } from './common.tsx';

type Theme = (typeof THEMES)[number];

/** Same phones as the map slider rules in styles.css. */
const PHONE = window.matchMedia(
  '(min-aspect-ratio: 1/1) and (max-height: 500px), (max-aspect-ratio: 1/1) and (max-width: 700px)',
);
const REDUCED_MOTION = window.matchMedia('(prefers-reduced-motion: reduce)');
const watchPhone = (changed: () => void) => {
  PHONE.addEventListener('change', changed);
  return () => PHONE.removeEventListener('change', changed);
};

const COUNT = THEMES.length;
const wrap = (n: number) => ((n % COUNT) + COUNT) % COUNT;

const thumb = (id: Theme['id']) => `${import.meta.env.BASE_URL}themes/thumbs/${id}.webp`;
export const mapThumbs = () => THEMES.filter((t) => t.id !== 'classic').map((t) => thumb(t.id));

export function MapThumb({ id }: { id: Theme['id'] }) {
  if (id === 'classic') return <span className="theme-thumb theme-thumb-classic" aria-hidden="true" />;
  return <img className="theme-thumb" src={thumb(id)} alt="" draggable={false} />;
}

function MapCard({ theme }: { theme: Theme }) {
  return (
    <>
      <MapThumb id={theme.id} />
      <span className="theme-name">{theme.name}</span>
      <span className="theme-place">{theme.place}</span>
    </>
  );
}

/**
 * One map in the middle, its neighbours beside it, looping without an end. The map in the
 * middle is the picked one. Arrows, dots, dragging and tapping a neighbour all move it.
 */
function MapSlider({ picked, onPick }: { picked: Theme['id']; onPick: (id: Theme['id']) => void }) {
  const index = THEMES.findIndex((t) => t.id === picked);
  const cards = useRef<(HTMLButtonElement | null)[]>([]);
  // Counted in maps and never wrapped, so quick taps add up and the row takes the short way round.
  const pos = useRef(index);
  const target = useRef(index);
  const frame = useRef(0);
  const drag = useRef<{ x: number; from: number; width: number; moved: boolean } | null>(null);
  const dragged = useRef(false);

  const place = () => {
    cards.current.forEach((card, i) => {
      const offset = wrap(i - pos.current + COUNT / 2) - COUNT / 2;
      if (card) card.style.transform = `translateX(${offset * 105}%)`;
    });
  };

  const goTo = (next: number) => {
    target.current = next;
    onPick(THEMES[wrap(next)].id);
    cancelAnimationFrame(frame.current);
    let last = performance.now();
    const step = (now: number) => {
      const left = next - pos.current;
      const done = REDUCED_MOTION.matches || Math.abs(left) < 0.002;
      pos.current = done ? next : pos.current + left * (1 - Math.exp(-Math.max(0, now - last) / 80));
      last = now;
      place();
      if (!done) frame.current = requestAnimationFrame(step);
    };
    frame.current = requestAnimationFrame(step);
  };
  /** To a given map, the short way round. */
  const goToMap = (i: number) =>
    goTo(target.current + wrap(i - target.current + Math.floor(COUNT / 2)) - Math.floor(COUNT / 2));

  useEffect(() => {
    place();
    return () => cancelAnimationFrame(frame.current);
  }, []);

  const down = (e: PointerEvent) => {
    if (e.button !== 0 || !e.isPrimary) return;
    dragged.current = false;
    drag.current = {
      x: e.clientX,
      from: pos.current,
      width: cards.current[0]!.getBoundingClientRect().width * 1.05,
      moved: false,
    };
  };
  const move = (e: PointerEvent) => {
    const d = drag.current;
    if (!d || !e.isPrimary) return;
    if (!d.moved) {
      if (Math.abs(e.clientX - d.x) < 6) return;
      d.moved = dragged.current = true;
      cancelAnimationFrame(frame.current);
      e.currentTarget.setPointerCapture(e.pointerId);
    }
    pos.current = d.from - (e.clientX - d.x) / d.width;
    place();
  };
  const up = () => {
    const d = drag.current;
    drag.current = null;
    if (!d?.moved) return;
    // A short flick is enough for one map; a long drag can pass several.
    const by = pos.current - d.from;
    goTo(Math.round(d.from) + (Math.abs(by) < 0.12 ? 0 : Math.sign(by) * Math.max(1, Math.round(Math.abs(by)))));
  };

  return (
    <div
      className="map-slider"
      onKeyDown={(e) => {
        if (e.key === 'ArrowLeft') goTo(target.current - 1);
        if (e.key === 'ArrowRight') goTo(target.current + 1);
      }}
    >
      <button className="icon-btn slide-btn" onClick={() => goTo(target.current - 1)} aria-label="Previous map">
        ‹
      </button>
      <div className="map-track" onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}>
        {THEMES.map((t, i) => (
          <button
            key={t.id}
            ref={(el) => {
              cards.current[i] = el;
            }}
            className={`theme-card ${i === index ? 'is-on' : ''}`}
            aria-pressed={i === index}
            tabIndex={i === index ? 0 : -1}
            onClick={() => !dragged.current && goToMap(i)}
          >
            <MapCard theme={t} />
          </button>
        ))}
      </div>
      <button className="icon-btn slide-btn" onClick={() => goTo(target.current + 1)} aria-label="Next map">
        ›
      </button>
      <div className="map-dots">
        {THEMES.map((t, i) => (
          <button
            key={t.id}
            className={i === index ? 'is-on' : ''}
            onClick={() => goToMap(i)}
            aria-label={t.name}
            aria-current={i === index}
          />
        ))}
      </div>
    </div>
  );
}

/** The maps, a grid on computers and a slider on phones: the classic table or a Philippine landmark. */
export function ThemePicker({
  title = 'Choose the map',
  value,
  confirm,
  disabled,
  onConfirm,
  onClose,
}: {
  title?: string;
  value: Theme['id'];
  /** Words on the button that goes on with the picked map. */
  confirm: string;
  disabled?: boolean;
  onConfirm: (id: Theme['id']) => void;
  onClose: () => void;
}) {
  const [picked, setPicked] = useState(value);
  const phone = useSyncExternalStore(watchPhone, () => PHONE.matches);
  const done = () => {
    onClose();
    onConfirm(picked);
  };
  return (
    <Modal
      title={title}
      onClose={onClose}
      wide
      footer={
        <button className="btn btn-primary" onClick={done} disabled={disabled}>
          {confirm}
        </button>
      }
    >
      {phone ? (
        <MapSlider picked={picked} onPick={setPicked} />
      ) : (
        <div className="theme-grid">
          {THEMES.map((t) => (
            <button
              key={t.id}
              className={`theme-card ${picked === t.id ? 'is-on' : ''}`}
              aria-pressed={picked === t.id}
              onClick={() => setPicked(t.id)}
            >
              <MapCard theme={t} />
            </button>
          ))}
        </div>
      )}
    </Modal>
  );
}

/** The picker for a new game. It opens on the map played last, and the picked one starts downloading. */
export function GameMapPicker(props: {
  confirm: string;
  disabled?: boolean;
  onConfirm: (id: Theme['id']) => void;
  onClose: () => void;
}) {
  const { theme, setTheme } = useViewMode();
  return (
    <ThemePicker
      {...props}
      value={theme}
      onConfirm={(id) => {
        setTheme(id);
        if (id !== 'classic') void loadTheme(id).catch(() => {});
        props.onConfirm(id);
      }}
    />
  );
}

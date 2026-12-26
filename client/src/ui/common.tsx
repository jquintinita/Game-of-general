import { useEffect, useRef, useState, type ReactNode } from 'react';
import { useGame } from '../store.ts';
import { useViewMode } from '../scene/viewMode.ts';
import { THEMES } from '../scene/themes.ts';

export const TEAM = ['gold', 'crimson'] as const;

export function Modal({
  title,
  onClose,
  children,
  footer,
  wide,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  /** Stays in view under the scrolling part. */
  footer?: ReactNode;
  /** 'full' uses the width of a computer screen. */
  wide?: boolean | 'full';
}) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className={`panel modal ${wide ? 'modal-wide' : ''} ${wide === 'full' ? 'modal-full' : ''}`}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onClick={(e) => e.stopPropagation()}
      >
        <header className="modal-head">
          <h2 className="display">{title}</h2>
          <button className="icon-btn" onClick={onClose} aria-label="Close">
            ✕
          </button>
        </header>
        <div className="modal-body">{children}</div>
        {footer && <footer className="modal-foot">{footer}</footer>}
      </div>
    </div>
  );
}

export function ConfirmDialog({
  title,
  message,
  confirmLabel,
  onConfirm,
  onCancel,
  danger,
}: {
  title: string;
  message: ReactNode;
  confirmLabel: string;
  onConfirm: () => void;
  onCancel: () => void;
  danger?: boolean;
}) {
  return (
    <Modal title={title} onClose={onCancel}>
      <p className="confirm-msg">{message}</p>
      <div className="btn-row">
        <button className="btn btn-ghost" onClick={onCancel} autoFocus>
          Cancel
        </button>
        <button className={`btn ${danger ? 'btn-danger' : 'btn-primary'}`} onClick={onConfirm}>
          {confirmLabel}
        </button>
      </div>
    </Modal>
  );
}

/** The gear that opens the settings, and the camera buttons during a game. */
export function UtilityButtons({ onSettings }: { onSettings: () => void }) {
  const phase = useGame((s) => s.view?.phase);
  const freeCam = useViewMode((s) => s.freeCam);
  const toggleFreeCam = useViewMode((s) => s.toggleFreeCam);
  const camera = {
    onClick: toggleFreeCam,
    'aria-pressed': freeCam,
    title: freeCam ? 'Go back to the normal view' : 'Move the camera: drag to turn, pinch or scroll to zoom',
  };
  return (
    <>
      <div className="utility">
        <button className="icon-btn panel-btn" onClick={onSettings} aria-label="Settings" title="Settings">
          <GearIcon />
        </button>
        {/* The setup panel fills the bottom, so the camera button is a round one up here until the battle starts. */}
        {phase === 'setup' && (
          <button
            className={`icon-btn panel-btn ${freeCam ? 'is-on' : ''}`}
            aria-label={freeCam ? 'Reset view' : 'Look around'}
            {...camera}
          >
            {freeCam ? <LockIcon /> : <CameraIcon />}
          </button>
        )}
      </div>
      {(phase === 'playing' || phase === 'finished') && (
        <div className="cam-dock">
          {freeCam && <div className="cam-hint">Drag to turn · Scroll or pinch to zoom</div>}
          <button className={`btn cam-btn ${freeCam ? 'is-on' : ''}`} {...camera}>
            {freeCam ? <LockIcon /> : <CameraIcon />}
            <span className="cam-long">{freeCam ? 'Reset view' : 'Look around'}</span>
            <span className="cam-short">{freeCam ? 'Reset' : 'View'}</span>
          </button>
        </div>
      )}
    </>
  );
}

/** Grid of maps: the classic table or a Philippine landmark. Sets the map for games you create, once confirmed. */
export function ThemePicker({ onClose }: { onClose: () => void }) {
  const theme = useViewMode((s) => s.theme);
  const setTheme = useViewMode((s) => s.setTheme);
  const [picked, setPicked] = useState(theme);
  // On phones the maps are one row that slides sideways (see .theme-slider in styles.css).
  const row = useRef<HTMLDivElement>(null);
  const [ends, setEnds] = useState({ left: true, right: false });
  const watchEnds = () => {
    const { scrollLeft, scrollWidth, clientWidth } = row.current!;
    setEnds({ left: scrollLeft < 4, right: scrollLeft + clientWidth > scrollWidth - 4 });
  };
  useEffect(() => {
    row.current!.querySelector('.is-on')?.scrollIntoView({ block: 'nearest', inline: 'center' });
    watchEnds();
  }, []);
  const slide = (way: 1 | -1) =>
    row.current!.scrollBy({ left: way * row.current!.clientWidth * 0.75, behavior: 'smooth' });
  const confirm = () => {
    setTheme(picked);
    onClose();
  };
  return (
    <Modal
      title="Choose the map"
      onClose={onClose}
      wide
      footer={
        <button className="btn btn-primary" onClick={confirm}>
          Confirm map
        </button>
      }
    >
      <div className="theme-slider">
        <button className="icon-btn slide-btn" onClick={() => slide(-1)} disabled={ends.left} aria-label="Earlier maps">
          ‹
        </button>
        <div className="theme-grid" ref={row} onScroll={watchEnds}>
          {THEMES.map((t) => (
            <button
              key={t.id}
              className={`theme-card ${picked === t.id ? 'is-on' : ''}`}
              aria-pressed={picked === t.id}
              onClick={() => setPicked(t.id)}
            >
              {t.id === 'classic' ? (
                <span className="theme-thumb theme-thumb-classic" aria-hidden="true" />
              ) : (
                <img className="theme-thumb" src={`${import.meta.env.BASE_URL}themes/thumbs/${t.id}.webp`} alt="" />
              )}
              <span className="theme-name">{t.name}</span>
              <span className="theme-place">{t.place}</span>
            </button>
          ))}
        </div>
        <button className="icon-btn slide-btn" onClick={() => slide(1)} disabled={ends.right} aria-label="More maps">
          ›
        </button>
      </div>
    </Modal>
  );
}

function CameraIcon() {
  // A movie camera: "look around the battlefield".
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
      <rect x="2.5" y="7" width="13" height="10" rx="2" fill="currentColor" />
      <path d="M16.5 10.5 21.5 7.5v9l-5-3z" fill="currentColor" />
      <circle cx="6.5" cy="5" r="2" fill="none" stroke="currentColor" strokeWidth="1.6" />
      <circle cx="11.5" cy="5" r="2" fill="none" stroke="currentColor" strokeWidth="1.6" />
    </svg>
  );
}

function LockIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
      <path d="M7 10V7a5 5 0 0 1 10 0v3" fill="none" stroke="currentColor" strokeWidth="2" />
      <rect x="5" y="10" width="14" height="10" rx="2" fill="currentColor" />
    </svg>
  );
}

function GearIcon() {
  return (
    <svg viewBox="0 0 24 24" width="19" height="19" aria-hidden="true">
      <path
        d="M12 2.5l1.6 2.6 3-.6.6 3 2.6 1.6-1.3 2.9 1.3 2.9-2.6 1.6-.6 3-3-.6L12 21.5l-1.6-2.6-3 .6-.6-3-2.6-1.6L5.5 12 4.2 9.1l2.6-1.6.6-3 3 .6z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      <circle cx="12" cy="12" r="3" fill="none" stroke="currentColor" strokeWidth="1.8" />
    </svg>
  );
}

export function ConnectionBanner() {
  const connected = useGame((s) => s.connected);
  if (connected) return null;
  return (
    <div className="conn-banner panel" role="status">
      <span className="spinner small" /> Connecting to headquarters…
    </div>
  );
}

export function Notices() {
  const notices = useGame((s) => s.notices);
  const dismiss = useGame((s) => s.dismissNotice);
  return (
    <div className="notices" aria-live="polite">
      {notices.map((n) => (
        <button
          key={n.id}
          className={`notice panel ${n.kind === 'error' ? 'notice-error' : ''}`}
          onClick={() => dismiss(n.id)}
        >
          {n.text}
        </button>
      ))}
    </div>
  );
}

/** A piece's picture, in the uniform of the player's own commander. */
export function PieceImg({ art, alt, className }: { art: string; alt: string; className?: string }) {
  const avatar = useGame((s) => s.avatar);
  return (
    <img
      className={className ?? 'piece-img'}
      src={`/pieces/${avatar}/${art}.webp`}
      alt={alt}
      draggable={false}
      loading="lazy"
    />
  );
}

import { useEffect, useState, type ReactNode } from 'react';
import { useAmbienceVolume, useMusicVolume } from './ambience.ts';
import { useGame } from '../store.ts';
import { useMuted } from './hooks.ts';
import { LABEL_SIZE_MAX, LABEL_SIZE_MIN, useViewMode } from '../scene/viewMode.ts';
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

export function UtilityButtons({ onRules, lobby }: { onRules: () => void; lobby?: ReactNode }) {
  const [muted, setMuted] = useMuted();
  const inGame = useGame((s) => !!s.view && s.view.phase !== 'waiting');
  const { freeCam, labels, moves, labelSize, toggleFreeCam, toggleLabels, toggleMoves, setLabelSize } = useViewMode();
  const [labelPanel, setLabelPanel] = useState(false);
  const hasMoves = useGame((s) => s.view?.phase === 'playing' || s.view?.phase === 'finished');
  const [mixer, setMixer] = useState(false);
  // Phones fold the round buttons into one settings button (CSS shows it only on narrow screens).
  const [menu, setMenu] = useState(false);
  // Camera button at the bottom centre once the battle starts: a labelled pill so players notice it.
  const camera = (
    <button
      className={`btn cam-btn ${freeCam ? 'is-on' : ''}`}
      onClick={toggleFreeCam}
      aria-pressed={freeCam}
      title={freeCam ? 'Go back to the normal view' : 'Move the camera: drag to turn, pinch or scroll to zoom'}
    >
      {freeCam ? <LockIcon /> : <CameraIcon />}
      <span className="cam-long">{freeCam ? 'Reset view' : 'Look around'}</span>
      <span className="cam-short">{freeCam ? 'Reset' : 'View'}</span>
    </button>
  );
  // During setup the camera control sits in the round icon column on the right, so it is round too.
  const cameraRound = (
    <button
      className={`icon-btn panel-btn ${freeCam ? 'is-on' : ''}`}
      onClick={toggleFreeCam}
      aria-pressed={freeCam}
      aria-label={freeCam ? 'Reset view' : 'Look around'}
      title={freeCam ? 'Go back to the normal view' : 'Move the camera: drag to turn, pinch or scroll to zoom'}
    >
      {freeCam ? <LockIcon /> : <CameraIcon />}
    </button>
  );
  const [ambience, setAmbienceVolume] = useAmbienceVolume();
  const [music, setMusicVolume] = useMusicVolume();
  return (
    <>
      <div className={`utility ${menu ? 'menu-open' : ''} ${lobby ? 'in-lobby' : ''}`}>
        <button
          className={`icon-btn panel-btn utility-gear ${menu ? 'is-on' : ''}`}
          onClick={() => setMenu(!menu)}
          aria-expanded={menu}
          aria-label={menu ? 'Close settings' : 'Settings'}
          title="Settings"
        >
          {menu ? '✕' : <GearIcon />}
        </button>
        <div className="utility-items">
        <button
          className="icon-btn panel-btn"
          onClick={() => setMuted(!muted)}
          aria-label={muted ? 'Unmute sound' : 'Mute sound'}
          title={muted ? 'Unmute sound' : 'Mute sound'}
        >
          {muted ? <SpeakerOff /> : <SpeakerOn />}
        </button>
        <div className="mixer-wrap">
          <button
            className={`icon-btn panel-btn ${mixer ? 'is-on' : ''}`}
            onClick={() => setMixer(!mixer)}
            aria-expanded={mixer}
            aria-label="Music and map sound volume"
            title="Music and map sound volume"
          >
            <NoteIcon />
          </button>
          {mixer && (
            <div className="panel mixer">
              <label className="mixer-row">
                <span className="field-label">
                  Music <span className="mixer-value">{Math.round(music * 100)}%</span>
                </span>
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.01}
                  value={music}
                  onChange={(e) => {
                    setMusicVolume(Number(e.target.value));
                    if (muted && Number(e.target.value) > 0) setMuted(false);
                  }}
                  aria-label="Music volume"
                />
              </label>
              <label className="mixer-row">
                <span className="field-label">
                  Map sound <span className="mixer-value">{Math.round(ambience * 100)}%</span>
                </span>
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.01}
                  value={ambience}
                  onChange={(e) => {
                    setAmbienceVolume(Number(e.target.value));
                    if (muted && Number(e.target.value) > 0) setMuted(false);
                  }}
                  aria-label="Map sound volume"
                />
              </label>
            </div>
          )}
        </div>
        <button className="icon-btn panel-btn rules-btn" onClick={onRules} aria-label="How to play" title="How to play">
          ?
        </button>
        {inGame && (
          <>
            {!hasMoves && cameraRound}
            <div className="mixer-wrap">
              <button
                className={`icon-btn panel-btn ${labels ? 'is-on' : ''}`}
                onClick={() => setLabelPanel(!labelPanel)}
                aria-expanded={labelPanel}
                aria-label="Rank labels: show or hide, and size"
                title="Rank labels: show or hide, and size"
              >
                <TagIcon />
              </button>
              {labelPanel && (
                <div className="panel mixer">
                  <label className="mixer-check">
                    <input type="checkbox" checked={labels} onChange={toggleLabels} />
                    <span className="field-label">Show rank labels</span>
                  </label>
                  <label className="mixer-row">
                    <span className="field-label">
                      Label size <span className="mixer-value">{Math.round(labelSize * 100)}%</span>
                    </span>
                    <input
                      type="range"
                      min={LABEL_SIZE_MIN}
                      max={LABEL_SIZE_MAX}
                      step={0.1}
                      value={labelSize}
                      disabled={!labels}
                      onChange={(e) => setLabelSize(Number(e.target.value))}
                      aria-label="Rank label size"
                    />
                  </label>
                </div>
              )}
            </div>
            {hasMoves && (
              <button
                className={`icon-btn panel-btn ${moves ? 'is-on' : ''}`}
                onClick={toggleMoves}
                aria-pressed={moves}
                aria-label={moves ? 'Hide moves' : 'Show moves'}
                title={moves ? 'Hide moves' : 'Show moves'}
              >
                <ListIcon />
              </button>
            )}
          </>
        )}
        </div>
        {lobby}
      </div>
      {inGame && hasMoves && (
        <div className="cam-dock">
          {freeCam && <div className="cam-hint">Drag to turn · Scroll or pinch to zoom</div>}
          {camera}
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
      <div className="theme-grid">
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
    </Modal>
  );
}

function NoteIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
      <path d="M9 18V5l11-2v13" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
      <circle cx="6.5" cy="18" r="2.6" fill="currentColor" />
      <circle cx="17.5" cy="16" r="2.6" fill="currentColor" />
    </svg>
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

function ListIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
      <path d="M9 6h11M9 12h11M9 18h11" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
      <circle cx="4.5" cy="6" r="1.5" fill="currentColor" />
      <circle cx="4.5" cy="12" r="1.5" fill="currentColor" />
      <circle cx="4.5" cy="18" r="1.5" fill="currentColor" />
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

function TagIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
      <path d="M3 12V4h8l10 10-8 8z" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
      <circle cx="7.5" cy="8.5" r="1.6" fill="currentColor" />
    </svg>
  );
}

function SpeakerOn() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
      <path d="M4 9h4l5-4v14l-5-4H4z" fill="currentColor" />
      <path
        d="M16 8.5a5 5 0 0 1 0 7M18.5 6a8.5 8.5 0 0 1 0 12"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
      />
    </svg>
  );
}
function SpeakerOff() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
      <path d="M4 9h4l5-4v14l-5-4H4z" fill="currentColor" />
      <path d="M16.5 9.5l5 5M21.5 9.5l-5 5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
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

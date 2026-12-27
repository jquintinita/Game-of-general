/**
 * Tiny WebAudio-synthesized sound effects. No audio files.
 * The AudioContext is created lazily on first use (after a user gesture).
 */

const MUTE_KEY = 'gog-muted';
const EFFECTS_KEY = 'gog-effects-volume';
/** Loudness of the effects with their slider at 100%. */
const FULL = 0.55;

let ctx: AudioContext | null = null;
let master: GainNode | null = null;
let muted = typeof localStorage !== 'undefined' && localStorage.getItem(MUTE_KEY) === '1';
let effects = storedEffects();
const listeners = new Set<() => void>();

/**
 * The effects volume saved in this browser. On the first visit since the slider was added, players
 * who already had both the music and the map sound at 0 wanted silence, so they start at 0 too.
 */
function storedEffects(): number {
  try {
    const saved = localStorage.getItem(EFFECTS_KEY);
    const v = Number(saved);
    if (saved !== null && v >= 0 && v <= 1) return v;
    const off = (key: string) => {
      const other = localStorage.getItem(key);
      return other !== null && Number(other) === 0;
    };
    const first = off('gog-music-level') && off('gog-map-volume') ? 0 : 1;
    localStorage.setItem(EFFECTS_KEY, String(first));
    return first;
  } catch {
    return 1;
  }
}

const level = () => (muted ? 0 : effects * FULL);

/** Applies the volume at once, also to a sound that is still playing. */
function applyLevel() {
  if (master && ctx) master.gain.setTargetAtTime(level(), ctx.currentTime, 0.03);
  listeners.forEach((l) => l());
}

function audio(): { ac: AudioContext; out: GainNode } | null {
  if (level() === 0) return null;
  try {
    if (!ctx) {
      const AC =
        window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AC) return null;
      ctx = new AC();
      master = ctx.createGain();
      master.gain.value = level();
      master.connect(ctx.destination);
    }
    if (ctx.state === 'suspended') void ctx.resume();
    return { ac: ctx, out: master! };
  } catch {
    return null;
  }
}

export function isMuted() {
  return muted;
}

export function setMuted(value: boolean) {
  muted = value;
  localStorage.setItem(MUTE_KEY, value ? '1' : '0');
  applyLevel();
}

export function getEffectsVolume() {
  return effects;
}

export function setEffectsVolume(value: number) {
  effects = Math.max(0, Math.min(1, value));
  try {
    localStorage.setItem(EFFECTS_KEY, String(effects));
  } catch {
    /* private mode: keep it for this visit only */
  }
  applyLevel();
}

/** Calls the listener when the mute button or the effects volume changes. */
export function subscribeMuted(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

interface ToneOpts {
  freq: number;
  to?: number;
  type?: OscillatorType;
  start?: number;
  dur: number;
  gain?: number;
  attack?: number;
  filter?: number;
  detune?: number;
}

function tone(ac: AudioContext, out: AudioNode, o: ToneOpts) {
  const t0 = ac.currentTime + (o.start ?? 0);
  const osc = ac.createOscillator();
  const g = ac.createGain();
  osc.type = o.type ?? 'sine';
  osc.frequency.setValueAtTime(o.freq, t0);
  if (o.to) osc.frequency.exponentialRampToValueAtTime(o.to, t0 + o.dur);
  if (o.detune) osc.detune.value = o.detune;
  const peak = o.gain ?? 0.3;
  const attack = o.attack ?? 0.005;
  g.gain.setValueAtTime(0.0001, t0);
  g.gain.exponentialRampToValueAtTime(peak, t0 + attack);
  g.gain.exponentialRampToValueAtTime(0.0001, t0 + o.dur);
  let node: AudioNode = osc;
  if (o.filter) {
    const f = ac.createBiquadFilter();
    f.type = 'lowpass';
    f.frequency.value = o.filter;
    osc.connect(f);
    node = f;
  }
  node.connect(g);
  g.connect(out);
  osc.start(t0);
  osc.stop(t0 + o.dur + 0.05);
}

function noise(
  ac: AudioContext,
  out: AudioNode,
  o: { start?: number; dur: number; gain?: number; freq: number; q?: number },
) {
  const t0 = ac.currentTime + (o.start ?? 0);
  const len = Math.max(1, Math.floor(ac.sampleRate * o.dur));
  const buf = ac.createBuffer(1, len, ac.sampleRate);
  const data = buf.getChannelData(0);
  for (let i = 0; i < len; i++) data[i] = (Math.random() * 2 - 1) * (1 - i / len) ** 2;
  const src = ac.createBufferSource();
  src.buffer = buf;
  const f = ac.createBiquadFilter();
  f.type = 'bandpass';
  f.frequency.value = o.freq;
  f.Q.value = o.q ?? 1;
  const g = ac.createGain();
  g.gain.value = o.gain ?? 0.4;
  src.connect(f).connect(g).connect(out);
  src.start(t0);
}

export const sfx = {
  click() {
    const a = audio();
    if (!a) return;
    tone(a.ac, a.out, { freq: 1500, to: 900, type: 'triangle', dur: 0.05, gain: 0.12 });
  },
  tick() {
    const a = audio();
    if (!a) return;
    tone(a.ac, a.out, { freq: 2200, type: 'square', dur: 0.03, gain: 0.05, filter: 3000 });
  },
  step() {
    const a = audio();
    if (!a) return;
    // Wooden thunk of a piece set down on the board.
    tone(a.ac, a.out, { freq: 220, to: 90, type: 'sine', dur: 0.14, gain: 0.45 });
    noise(a.ac, a.out, { dur: 0.05, freq: 1800, q: 0.8, gain: 0.25 });
  },
  clash() {
    const a = audio();
    if (!a) return;
    noise(a.ac, a.out, { dur: 0.35, freq: 2600, q: 2, gain: 0.6 });
    tone(a.ac, a.out, { freq: 880, to: 640, type: 'sawtooth', dur: 0.45, gain: 0.12, filter: 4000 });
    tone(a.ac, a.out, { freq: 1244, to: 900, type: 'sawtooth', dur: 0.5, gain: 0.09, filter: 5000, detune: 12 });
    tone(a.ac, a.out, { freq: 110, to: 55, type: 'sine', dur: 0.3, gain: 0.5 });
  },
  /** A rifle shot; `far` makes it the enemy's (quieter, duller). */
  shot(far = false) {
    const a = audio();
    if (!a) return;
    const k = far ? 0.65 : 1;
    noise(a.ac, a.out, { dur: 0.18, freq: far ? 1400 : 2000, q: 0.7, gain: 0.55 * k });
    noise(a.ac, a.out, { dur: 0.06, freq: 5200, q: 0.9, gain: 0.35 * k });
    tone(a.ac, a.out, { freq: 160, to: 45, type: 'sine', dur: 0.16, gain: 0.5 * k });
  },
  /** A punch or a brawling blow landing. */
  punch(far = false) {
    const a = audio();
    if (!a) return;
    const k = far ? 0.7 : 1;
    noise(a.ac, a.out, { dur: 0.09, freq: 900, q: 0.9, gain: 0.5 * k });
    tone(a.ac, a.out, { freq: 130, to: 60, type: 'sine', dur: 0.12, gain: 0.55 * k });
  },
  /** A swishing kick and its heavier thump. */
  kick(far = false) {
    const a = audio();
    if (!a) return;
    const k = far ? 0.7 : 1;
    noise(a.ac, a.out, { dur: 0.16, freq: 2400, q: 1.6, gain: 0.18 * k });
    noise(a.ac, a.out, { start: 0.08, dur: 0.1, freq: 700, q: 0.9, gain: 0.55 * k });
    tone(a.ac, a.out, { start: 0.08, freq: 110, to: 48, type: 'sine', dur: 0.16, gain: 0.6 * k });
  },
  /** A knife slash: a quick high swish and a metallic glint. */
  slash(far = false) {
    const a = audio();
    if (!a) return;
    const k = far ? 0.7 : 1;
    noise(a.ac, a.out, { dur: 0.14, freq: 4200, q: 2.2, gain: 0.32 * k });
    tone(a.ac, a.out, { start: 0.04, freq: 2600, to: 1900, type: 'triangle', dur: 0.18, gain: 0.06 * k });
  },
  /** A soft two-note pop: the opponent said something. */
  chat() {
    const a = audio();
    if (!a) return;
    tone(a.ac, a.out, { freq: 520, to: 760, type: 'sine', dur: 0.09, gain: 0.2 });
    tone(a.ac, a.out, { freq: 780, to: 1040, type: 'sine', start: 0.08, dur: 0.1, gain: 0.16 });
  },
  turn() {
    const a = audio();
    if (!a) return;
    tone(a.ac, a.out, { freq: 660, type: 'triangle', dur: 0.12, gain: 0.12 });
    tone(a.ac, a.out, { freq: 990, type: 'triangle', start: 0.09, dur: 0.18, gain: 0.12 });
  },
  victory() {
    const a = audio();
    if (!a) return;
    // Snare roll building up, then a brass fanfare over a timpani hit and a cymbal crash.
    for (let i = 0; i < 14; i++)
      noise(a.ac, a.out, { start: i * 0.045, dur: 0.06, freq: 3200, q: 1.2, gain: 0.06 + i * 0.012 });
    const T = 0.66;
    tone(a.ac, a.out, { freq: 98, to: 82, start: T, dur: 0.9, type: 'sine', gain: 0.55 });
    noise(a.ac, a.out, { start: T, dur: 1.6, freq: 7000, q: 0.4, gain: 0.16 });
    const fan: [number, number, number][] = [
      [392, 0, 0.14],
      [392, 0.15, 0.08],
      [523.25, 0.25, 0.22],
      [659.25, 0.5, 0.22],
      [783.99, 0.75, 0.5],
      [659.25, 1.28, 0.14],
      [783.99, 1.44, 0.14],
      [1046.5, 1.6, 1.2],
    ];
    for (const [freq, start, dur] of fan) {
      for (const d of [-6, 6]) {
        tone(a.ac, a.out, {
          freq,
          start: T + start,
          dur: dur + 0.12,
          type: 'sawtooth',
          gain: 0.1,
          filter: 2600,
          attack: 0.025,
          detune: d,
        });
      }
      tone(a.ac, a.out, {
        freq: freq / 2,
        start: T + start,
        dur: dur + 0.12,
        type: 'triangle',
        gain: 0.12,
        attack: 0.025,
      });
    }
    // Final chord: C major, held.
    for (const f of [261.63, 329.63, 392, 523.25])
      tone(a.ac, a.out, {
        freq: f,
        start: T + 1.6,
        dur: 1.6,
        type: 'sawtooth',
        gain: 0.05,
        filter: 1800,
        attack: 0.05,
      });
    tone(a.ac, a.out, { freq: 65.4, start: T + 1.6, dur: 1.2, type: 'sine', gain: 0.5 });
    noise(a.ac, a.out, { start: T + 1.6, dur: 1.8, freq: 6500, q: 0.4, gain: 0.18 });
  },
  defeat() {
    const a = audio();
    if (!a) return;
    // A lone bugle, slow and falling in a minor key, over a muffled funeral drum.
    const bugle: [number, number, number][] = [
      [392, 0, 0.55],
      [392, 0.6, 0.25],
      [311.13, 0.9, 0.7],
      [293.66, 1.7, 0.5],
      [261.63, 2.25, 0.5],
      [196, 2.8, 1.6],
    ];
    for (const [freq, start, dur] of bugle) {
      tone(a.ac, a.out, { freq, start, dur, type: 'sawtooth', gain: 0.09, filter: 1300, attack: 0.08 });
      tone(a.ac, a.out, { freq, start, dur, type: 'triangle', gain: 0.12, attack: 0.08, detune: 4 });
    }
    for (const t of [0, 0.9, 1.7, 2.8]) {
      tone(a.ac, a.out, { freq: 70, to: 48, start: t, dur: 0.7, type: 'sine', gain: 0.5 });
      noise(a.ac, a.out, { start: t, dur: 0.25, freq: 300, q: 0.8, gain: 0.25 });
    }
  },
  draw() {
    const a = audio();
    if (!a) return;
    tone(a.ac, a.out, { freq: 440, dur: 0.4, type: 'triangle', gain: 0.18, attack: 0.03 });
    tone(a.ac, a.out, { freq: 554.37, start: 0.3, dur: 0.6, type: 'triangle', gain: 0.18, attack: 0.03 });
  },
};

/**
 * Tiny WebAudio-synthesized sound effects. No audio files.
 * The AudioContext is created lazily on first use (after a user gesture).
 */

const MUTE_KEY = 'gog-muted';

let ctx: AudioContext | null = null;
let master: GainNode | null = null;
let muted = typeof localStorage !== 'undefined' && localStorage.getItem(MUTE_KEY) === '1';
const listeners = new Set<() => void>();

function audio(): { ac: AudioContext; out: GainNode } | null {
  if (muted) return null;
  try {
    if (!ctx) {
      const AC =
        window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AC) return null;
      ctx = new AC();
      master = ctx.createGain();
      master.gain.value = 0.55;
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
  listeners.forEach((l) => l());
}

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
  turn() {
    const a = audio();
    if (!a) return;
    tone(a.ac, a.out, { freq: 660, type: 'triangle', dur: 0.12, gain: 0.12 });
    tone(a.ac, a.out, { freq: 990, type: 'triangle', start: 0.09, dur: 0.18, gain: 0.12 });
  },
  victory() {
    const a = audio();
    if (!a) return;
    // Brass-like fanfare: G C E G ... C
    const notes: [number, number, number][] = [
      [392, 0, 0.16],
      [523.25, 0.16, 0.16],
      [659.25, 0.32, 0.16],
      [783.99, 0.48, 0.3],
      [659.25, 0.8, 0.14],
      [1046.5, 0.96, 0.8],
    ];
    for (const [freq, start, dur] of notes) {
      tone(a.ac, a.out, { freq, start, dur: dur + 0.1, type: 'sawtooth', gain: 0.16, filter: 2200, attack: 0.02 });
      tone(a.ac, a.out, { freq: freq / 2, start, dur: dur + 0.1, type: 'triangle', gain: 0.12, attack: 0.02 });
    }
    noise(a.ac, a.out, { start: 0.96, dur: 0.6, freq: 6000, q: 0.5, gain: 0.12 });
  },
  defeat() {
    const a = audio();
    if (!a) return;
    const notes: [number, number, number][] = [
      [392, 0, 0.35],
      [311.13, 0.38, 0.35],
      [261.63, 0.76, 0.35],
      [196, 1.14, 1.0],
    ];
    for (const [freq, start, dur] of notes) {
      tone(a.ac, a.out, { freq, start, dur, type: 'triangle', gain: 0.2, filter: 1400, attack: 0.04 });
      tone(a.ac, a.out, { freq: freq / 2, start, dur, type: 'sine', gain: 0.15, attack: 0.04 });
    }
  },
  draw() {
    const a = audio();
    if (!a) return;
    tone(a.ac, a.out, { freq: 440, dur: 0.4, type: 'triangle', gain: 0.18, attack: 0.03 });
    tone(a.ac, a.out, { freq: 554.37, start: 0.3, dur: 0.6, type: 'triangle', gain: 0.18, attack: 0.03 });
  },
};

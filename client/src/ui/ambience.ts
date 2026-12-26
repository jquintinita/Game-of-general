/**
 * Background audio for each map: client/public/audio/<map id>.mp3, looped.
 *
 * Plays through WebAudio (iOS ignores <audio>.volume), starts on the first tap or key press
 * (browser autoplay rules), crossfades when the map changes, follows the mute button, and has
 * its own volume, kept in localStorage. A missing file simply means silence.
 *
 * Map sound is nature only (birds, waves, wind; see assets/audio/ambience.py). On top of it plays
 * the background music (client/public/audio/music.mp3, see assets/audio/CREDITS.md) with its own
 * volume. Joseph set both defaults (2026-12-24): map sound below 15%, music at 50%.
 */
import { useSyncExternalStore } from 'react';
import { tracked } from '../loading.ts';
import { isMuted, subscribeMuted } from './sound.ts';

// Renamed when the defaults changed, so everyone starts from the new ones.
const VOLUME_KEY = 'gog-map-volume';
const MUSIC_KEY = 'gog-music-level';
const FADE = 1.6;

let ctx: AudioContext | null = null;
let out: GainNode | null = null;
let musicOut: GainNode | null = null;
let musicStarted = false;
let unlocked = false;
let wanted: { id: string; level: number } | null = null;
let current: { id: string; src: AudioBufferSourceNode; gain: GainNode } | null = null;
const buffers = new Map<string, Promise<AudioBuffer | null>>();
const listeners = new Set<() => void>();

function stored(key: string, fallback: number): number {
  try {
    const v = Number(localStorage.getItem(key));
    return localStorage.getItem(key) !== null && v >= 0 && v <= 1 ? v : fallback;
  } catch {
    return fallback;
  }
}
let volume = stored(VOLUME_KEY, 0.14);
let musicVolume = stored(MUSIC_KEY, 0.5);

function context(): AudioContext | null {
  if (ctx) return ctx;
  const AC =
    window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!AC) return null;
  ctx = new AC();
  out = ctx.createGain();
  out.gain.value = masterLevel();
  out.connect(ctx.destination);
  musicOut = ctx.createGain();
  musicOut.gain.value = musicLevel();
  musicOut.connect(ctx.destination);
  return ctx;
}

const masterLevel = () => (isMuted() ? 0 : volume);
const musicLevel = () => (isMuted() ? 0 : musicVolume * 0.6);

/** The background music loop, started once on the first tap and kept running (volume 0 = silent). */
async function startMusic() {
  if (musicStarted || !ctx || !musicOut) return;
  musicStarted = true;
  const buffer = await load('music');
  if (!buffer) return;
  const src = ctx.createBufferSource();
  src.buffer = buffer;
  src.loop = true;
  const fade = ctx.createGain();
  fade.gain.value = 0;
  fade.gain.linearRampToValueAtTime(1, ctx.currentTime + 3);
  src.connect(fade).connect(musicOut);
  src.start();
}

/** Sound files that are here but not decoded yet, because that has to wait for the first tap. */
const files = new Map<string, Promise<ArrayBuffer | null>>();

function download(id: string): Promise<ArrayBuffer | null> {
  let p = files.get(id);
  if (!p) {
    p = tracked(id === 'music' ? 1_800_000 : 580_000, () =>
      fetch(`${import.meta.env.BASE_URL}audio/${id}.mp3`).then((r) => (r.ok ? r.arrayBuffer() : null)),
    ).catch(() => null);
    files.set(id, p);
  }
  return p;
}

/** Fetches the music before the first tap, unless the player turned it off. */
export function prefetchMusic(): void {
  if (musicLevel() > 0) void download('music');
}

function load(id: string): Promise<AudioBuffer | null> {
  let p = buffers.get(id);
  if (!p) {
    p = download(id)
      .then((data) => (data && ctx ? ctx.decodeAudioData(data) : null))
      .catch(() => null)
      .finally(() => files.delete(id));
    buffers.set(id, p);
  }
  return p;
}

function fadeOut(node: { src: AudioBufferSourceNode; gain: GainNode }) {
  const t = ctx!.currentTime;
  node.gain.gain.cancelScheduledValues(t);
  node.gain.gain.setValueAtTime(node.gain.gain.value, t);
  node.gain.gain.linearRampToValueAtTime(0, t + FADE);
  node.src.stop(t + FADE + 0.05);
}

async function sync() {
  if (!unlocked || !context()) return;
  const want = wanted;
  if (current && current.id === want?.id) {
    current.gain.gain.setTargetAtTime(want.level, ctx!.currentTime, 0.3);
    return;
  }
  if (current) {
    fadeOut(current);
    current = null;
  }
  if (!want) return;
  const buffer = await load(want.id);
  // The map changed again while this one loaded, or it has no audio.
  if (!buffer || wanted?.id !== want.id || current) return;
  const src = ctx!.createBufferSource();
  src.buffer = buffer;
  src.loop = true;
  const gain = ctx!.createGain();
  gain.gain.value = 0;
  gain.gain.linearRampToValueAtTime(want.level, ctx!.currentTime + FADE);
  src.connect(gain).connect(out!);
  src.start();
  current = { id: want.id, src, gain };
}

/** Plays the map's background audio (or nothing for null). `level` is the map's own loudness. */
export function setAmbience(id: string | null, level = 0.5): void {
  wanted = id ? { id, level: Math.max(0, Math.min(1, level)) } : null;
  if (id && !buffers.has(id) && masterLevel() > 0) void download(id);
  void sync();
}

function unlock() {
  if (unlocked) return;
  if (!context()) return;
  unlocked = true;
  void ctx!.resume();
  window.removeEventListener('pointerdown', unlock, true);
  window.removeEventListener('keydown', unlock, true);
  void sync();
  void startMusic();
}

if (typeof window !== 'undefined') {
  window.addEventListener('pointerdown', unlock, true);
  window.addEventListener('keydown', unlock, true);
  subscribeMuted(applyMaster);
}

function applyMaster() {
  if (out && ctx) out.gain.setTargetAtTime(masterLevel(), ctx.currentTime, 0.15);
  if (musicOut && ctx) musicOut.gain.setTargetAtTime(musicLevel(), ctx.currentTime, 0.15);
  listeners.forEach((l) => l());
}

export function getAmbienceVolume(): number {
  return volume;
}

export function setAmbienceVolume(v: number): void {
  volume = Math.max(0, Math.min(1, v));
  try {
    localStorage.setItem(VOLUME_KEY, String(volume));
  } catch {
    /* private mode: keep it for this visit only */
  }
  applyMaster();
}

export function useAmbienceVolume(): [number, (v: number) => void] {
  const v = useSyncExternalStore((l) => {
    listeners.add(l);
    return () => listeners.delete(l);
  }, getAmbienceVolume);
  return [v, setAmbienceVolume];
}

export function getMusicVolume(): number {
  return musicVolume;
}

export function setMusicVolume(v: number): void {
  musicVolume = Math.max(0, Math.min(1, v));
  try {
    localStorage.setItem(MUSIC_KEY, String(musicVolume));
  } catch {
    /* private mode: keep it for this visit only */
  }
  applyMaster();
}

export function useMusicVolume(): [number, (v: number) => void] {
  const v = useSyncExternalStore((l) => {
    listeners.add(l);
    return () => listeners.delete(l);
  }, getMusicVolume);
  return [v, setMusicVolume];
}

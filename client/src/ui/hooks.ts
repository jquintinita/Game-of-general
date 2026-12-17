import { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { useGame } from '../store.ts';
import { isMuted, setMuted, sfx, subscribeMuted } from './sound.ts';

/** Current time, refreshed every `ms` while `active`. */
export function useNow(active: boolean, ms = 250) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!active) return;
    setNow(Date.now());
    const t = setInterval(() => setNow(Date.now()), ms);
    return () => clearInterval(t);
  }, [active, ms]);
  return now;
}

/** Whole seconds left until `deadline` (epoch ms), or null without a deadline. */
export function useSecondsLeft(deadline: number | null) {
  const now = useNow(deadline != null);
  if (deadline == null) return null;
  return Math.max(0, Math.ceil((deadline - now) / 1000));
}

export function formatClock(secs: number) {
  const m = Math.floor(secs / 60);
  const s = secs % 60;
  return `${m}:${s.toString().padStart(2, '0')}`;
}

export function useMuted(): [boolean, (v: boolean) => void] {
  const muted = useSyncExternalStore(subscribeMuted, isMuted, isMuted);
  return [muted, setMuted];
}

/** Plays sounds in response to store changes: moves, challenges, turn changes and the game result. */
export function useSoundEffects() {
  const view = useGame((s) => s.view);
  const seq = view?.lastMove?.seq ?? null;
  const challenged = !!view?.lastMove?.challenge;
  const phase = view?.phase ?? null;
  const myTurn = view?.phase === 'playing' && view.turn === view.you;
  const result =
    view?.phase === 'finished' ? (view.winner == null ? 'draw' : view.winner === view.you ? 'win' : 'loss') : null;

  const prevSeq = useRef(seq);
  useEffect(() => {
    if (seq != null && prevSeq.current != null && seq !== prevSeq.current) {
      if (challenged) sfx.clash();
      else sfx.step();
    }
    prevSeq.current = seq;
  }, [seq, challenged]);

  const prevPhase = useRef(phase);
  useEffect(() => {
    if (phase !== prevPhase.current && phase === 'finished' && prevPhase.current === 'playing') {
      // Let the final move/clash ring out first.
      const t = setTimeout(() => {
        if (result === 'win') sfx.victory();
        else if (result === 'loss') sfx.defeat();
        else sfx.draw();
      }, 450);
      prevPhase.current = phase;
      return () => clearTimeout(t);
    }
    prevPhase.current = phase;
  }, [phase, result]);

  const prevTurn = useRef(myTurn);
  useEffect(() => {
    if (myTurn && !prevTurn.current) {
      const t = setTimeout(() => sfx.turn(), 300);
      prevTurn.current = myTurn;
      return () => clearTimeout(t);
    }
    prevTurn.current = myTurn;
  }, [myTurn]);
}

import { useEffect, useRef } from 'react';
import type { Player } from '@gog/shared';
import { heads } from '../scene/heads.ts';

/** Length of the tail, and the gap kept to the edges of the screen. */
const TAIL = 18;
const EDGE = 12;
/** From the middle of the head to a bubble beside it. */
const BESIDE = 36;

type Side = 'bottom' | 'left' | 'right';
interface Place {
  x: number;
  y: number;
  /** The edge the tail comes out of, how far along it, and how far the tip leans from there. */
  side: Side;
  at: number;
  lean: number;
}

const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));

/**
 * Puts a w × h bubble above the head at (hx, hy), clear of the score bar and the round buttons,
 * and ending above `floor`.
 * Without the height for that, or when `beside` is asked for, it goes next to the head instead.
 */
function place(
  w: number,
  h: number,
  hx: number,
  hy: number,
  beside: boolean,
  bar: DOMRect | null,
  floor: number,
): Place {
  const W = window.innerWidth;
  const right = W - w - (W > 700 ? 56 : EDGE);
  // Level with the score bar if the commander stands past its end, else under it.
  const pastBar = !!bar && hx > bar.right;
  const top = bar && !pastBar && hx > bar.left ? bar.bottom + EDGE : EDGE;
  const y = hy - h - TAIL;
  if (!beside && y >= top) {
    const left = pastBar && y < bar.bottom ? bar.right + EDGE : EDGE;
    const x = clamp(hx - w / 2, Math.min(left, right), Math.max(left, right));
    const at = clamp(hx - x, 34, w - 34);
    return { x, y: Math.min(y, floor - h), side: 'bottom', at, lean: clamp(hx - x - at, -20, 20) };
  }
  const mid = hy + 26;
  const toRight = hx + BESIDE <= right;
  const x = clamp(toRight ? hx + BESIDE : hx - BESIDE - w, EDGE, Math.max(EDGE, W - w - EDGE));
  const by = clamp(mid - h / 2, top, floor - h);
  const at = clamp(mid - by, 20, h - 14);
  return { x, y: by, side: toRight ? 'left' : 'right', at, lean: clamp(mid - by - at, -10, 10) };
}

/** The outline: a rounded box drawn slightly out of true, as if by hand, with a curved tail. */
function outline(w: number, h: number, { side, at, lean }: Place): string {
  const r = Math.min(18, h / 2 - 2);
  const tail = {
    right: `L ${w - 1} ${at - 9} Q ${w + 8} ${at - 4} ${w + TAIL} ${at + lean} Q ${w + 5} ${at + 7} ${w - 1} ${at + 8}`,
    bottom: `L ${at + 11} ${h - 1} Q ${at + 2 + lean / 2} ${h + 5} ${at + lean} ${h + TAIL} Q ${at - 9 + lean / 2} ${h + 10} ${at - 13} ${h}`,
    left: `L 1 ${at + 8} Q -5 ${at + 7} ${-TAIL} ${at + lean} Q -8 ${at - 4} 1 ${at - 9}`,
  };
  const on = (s: Side) => (s === side ? tail[s] : '');
  return [
    `M ${r + 1} 1`,
    `Q ${w / 2} -2 ${w - r} 2 Q ${w} 2 ${w} ${r + 2}`,
    on('right'),
    `L ${w - 1} ${h - r} Q ${w - 2} ${h - 1} ${w - r - 2} ${h - 1}`,
    on('bottom'),
    `L ${r + 1} ${h} Q 1 ${h - 1} 1 ${h - r}`,
    on('left'),
    `L 0 ${r + 1} Q 1 1 ${r + 1} 1 Z`,
  ].join(' ');
}

/** The loose strokes around the outline. */
function accents(w: number, h: number, { side }: Place): string {
  const lines = [`M ${w * 0.24} -6 Q ${w * 0.45} -8 ${w * 0.68} -5`, `M ${w * 0.73} -5 L ${w * 0.8} -4`];
  if (side !== 'left') lines.push(`M -5 ${h * 0.2} Q -8 ${h * 0.4} -6 ${h * 0.66}`);
  if (side !== 'right') lines.push(`M ${w + 5} ${h * 0.6} Q ${w + 6} ${h - 4} ${w - 6} ${h + 5}`);
  return lines.join(' ');
}

/** A white cartoon speech bubble that follows a commander's head. */
export function SpeechBubble({ player, own, text }: { player: Player; own: boolean; text: string }) {
  const box = useRef<HTMLDivElement>(null);
  const line = useRef<SVGPathElement>(null);
  const extra = useRef<SVGPathElement>(null);

  useEffect(() => {
    let frame = 0;
    let last = '';
    const follow = () => {
      frame = requestAnimationFrame(follow);
      const el = box.current;
      if (!el) return;
      const head = heads[player];
      if (!head) {
        el.style.visibility = 'hidden';
        last = '';
        return;
      }
      const w = el.offsetWidth;
      const h = el.offsetHeight;
      const bar = document.querySelector('.topbar, .setup-top')?.getBoundingClientRect() ?? null;
      // On a tall screen your commander stands below the board, with free ground beside them.
      const beside = own && window.innerWidth < window.innerHeight;
      const chatBar = document.querySelector('.chat-bar')?.getBoundingClientRect();
      const floor = beside && chatBar ? chatBar.top - 14 : window.innerHeight - EDGE;
      const p = place(w, h, Math.round(head.x), Math.round(head.y), beside, bar, floor);
      const key = [w, h, ...Object.values(p)].join();
      if (key === last) return;
      last = key;
      el.style.visibility = 'visible';
      el.style.transform = `translate(${p.x}px, ${p.y}px)`;
      el.style.setProperty('--tail-x', p.side === 'bottom' ? `${p.at}px` : p.side === 'left' ? '0px' : '100%');
      el.style.setProperty('--tail-y', p.side === 'bottom' ? '100%' : `${p.at}px`);
      line.current?.setAttribute('d', outline(w, h, p));
      extra.current?.setAttribute('d', accents(w, h, p));
    };
    follow();
    return () => cancelAnimationFrame(frame);
  }, [player, own, text]);

  return (
    <div ref={box} className={`bubble ${own ? '' : 'theirs'}`} style={{ visibility: 'hidden' }}>
      <div className="bubble-pop">
        <svg className="bubble-art" aria-hidden="true">
          <path ref={line} fill="#fff" stroke="#0b0b0b" strokeWidth="3.5" strokeLinejoin="round" />
          <path ref={extra} fill="none" stroke="#0b0b0b" strokeWidth="2" strokeLinecap="round" />
        </svg>
        <p className="bubble-text">{text}</p>
      </div>
    </div>
  );
}

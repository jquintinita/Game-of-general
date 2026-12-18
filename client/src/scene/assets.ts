import * as THREE from 'three';
import type { Player } from '@gog/shared';

/** Team colors: player 0 gold, player 1 crimson. */
export const TEAM_COLOR: Record<Player, string> = { 0: '#d2a03a', 1: '#a3202f' };

function canvasTexture(w: number, h: number, draw: (ctx: CanvasRenderingContext2D) => void): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  draw(c.getContext('2d')!);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function lazy<T>(make: () => T): () => T {
  let v: T | undefined;
  return () => (v ??= make());
}

/** Soft radial blob used as a cheap contact shadow under each piece. */
export const blobTexture = lazy(() =>
  canvasTexture(64, 64, (ctx) => {
    const g = ctx.createRadialGradient(32, 32, 2, 32, 32, 32);
    g.addColorStop(0, 'rgba(0,0,0,0.75)');
    g.addColorStop(0.5, 'rgba(0,0,0,0.35)');
    g.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 64, 64);
  }),
);

/** Glow ring for selection / markers. White so it can be tinted. */
export const ringTexture = lazy(() =>
  canvasTexture(128, 128, (ctx) => {
    const g = ctx.createRadialGradient(64, 64, 30, 64, 64, 64);
    g.addColorStop(0, 'rgba(255,255,255,0)');
    g.addColorStop(0.5, 'rgba(255,255,255,0.3)');
    g.addColorStop(0.78, 'rgba(255,255,255,1)');
    g.addColorStop(0.9, 'rgba(255,255,255,0.35)');
    g.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 128, 128);
  }),
);

/** Procedural wood grain for the board frame and table. */
export const woodTexture = lazy(() => {
  const t = canvasTexture(512, 128, (ctx) => {
    ctx.fillStyle = '#6b4424';
    ctx.fillRect(0, 0, 512, 128);
    let seed = 7;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < 90; i++) {
      const y = rnd() * 128;
      const light = rnd() > 0.5;
      ctx.strokeStyle = light ? `rgba(160,110,60,${0.15 + rnd() * 0.2})` : `rgba(40,22,10,${0.15 + rnd() * 0.25})`;
      ctx.lineWidth = 0.5 + rnd() * 2.5;
      ctx.beginPath();
      ctx.moveTo(0, y);
      for (let x = 0; x <= 512; x += 32) ctx.lineTo(x, y + Math.sin(x * 0.01 + i) * 3 + (rnd() - 0.5) * 2);
      ctx.stroke();
    }
  });
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = 4;
  return t;
});

/** Shared geometries (never disposed: they live for the whole app). */
export const geo = {
  /** Plane lying flat on the board (XZ). */
  flat: lazy(() => new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2)),
};

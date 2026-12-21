import * as THREE from 'three';
import { rankInfo, type Player, type Rank } from '@gog/shared';
import { TEAM_ACCENT } from './models.ts';

/**
 * Floating rank labels drawn as sprites (pure WebGL: no DOM per piece). They keep a constant
 * size on screen and draw on top of the scene.
 */
const textures = new Map<string, { tex: THREE.CanvasTexture; aspect: number }>();

function labelTexture(rank: Rank, owner: Player) {
  const key = `${rank}:${owner}`;
  let t = textures.get(key);
  if (!t) {
    const text = rankInfo(rank).short;
    const scale = 4; // canvas pixels per CSS pixel, for crisp text on high-DPI screens
    const font = `700 ${11 * scale}px system-ui, -apple-system, 'Segoe UI', Roboto, Arial, sans-serif`;
    const c = document.createElement('canvas');
    const ctx = c.getContext('2d')!;
    ctx.font = font;
    const w = Math.ceil(ctx.measureText(text).width + 14 * scale);
    const h = 18 * scale;
    c.width = w;
    c.height = h;
    const r = 6 * scale;
    ctx.beginPath();
    ctx.roundRect(scale, scale, w - 2 * scale, h - 2 * scale, r);
    ctx.fillStyle = 'rgba(20, 22, 16, 0.78)';
    ctx.fill();
    ctx.lineWidth = scale;
    ctx.strokeStyle = TEAM_ACCENT[owner];
    ctx.stroke();
    ctx.font = font;
    ctx.fillStyle = '#fff8e6';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(text, w / 2, h / 2 + scale * 0.5);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 4;
    t = { tex, aspect: w / h };
    textures.set(key, t);
  }
  return t;
}

/** Height of a label on screen, as a fraction of the viewport height. */
const LABEL_H = 0.021;

/** A label sprite for one piece; the caller fades it through `material.opacity`. */
export function makeLabelSprite(rank: Rank, owner: Player): THREE.Sprite {
  const { tex, aspect } = labelTexture(rank, owner);
  const mat = new THREE.SpriteMaterial({
    map: tex,
    transparent: true,
    depthTest: false,
    depthWrite: false,
    sizeAttenuation: false,
    toneMapped: false,
    fog: false,
  });
  const s = new THREE.Sprite(mat);
  s.userData.aspect = aspect;
  sizeLabelSprite(s, 1);
  s.center.set(0.5, 0);
  s.renderOrder = 10;
  s.raycast = () => {};
  return s;
}

/** Scale a label sprite to the player's chosen label size (1 = default). */
export function sizeLabelSprite(s: THREE.Sprite, size: number): void {
  const aspect = (s.userData.aspect as number) ?? 1;
  s.scale.set(LABEL_H * aspect * size, LABEL_H * size, 1);
}

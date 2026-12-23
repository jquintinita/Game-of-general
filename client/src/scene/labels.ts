import * as THREE from 'three';
import { rankInfo, type Player, type Rank } from '@gog/shared';
import { TEAM_ACCENT } from './models.ts';

/**
 * Floating rank labels drawn as sprites (pure WebGL: no DOM per piece). They keep a constant
 * size on screen and draw on top of the scene.
 */
const textures = new Map<string, { tex: THREE.CanvasTexture; aspect: number }>();

/** Canvas pixels per CSS pixel, for crisp text on high-DPI screens. */
const PX = 4;
const FONT = `800 ${15 * PX}px 'Big Shoulders Display', 'Arial Narrow', Impact, sans-serif`;

/** A small metal tag: a dark plate with cut corners, a rim in the team's colour and raised gold letters. */
function draw(c: HTMLCanvasElement, text: string, owner: Player) {
  const ctx = c.getContext('2d')!;
  const { width: w, height: h } = c;
  const cut = 4.5 * PX;
  const e = PX;
  ctx.clearRect(0, 0, w, h);
  ctx.beginPath();
  ctx.moveTo(e + cut, e);
  ctx.lineTo(w - e - cut, e);
  ctx.lineTo(w - e, e + cut);
  ctx.lineTo(w - e, h - e - cut);
  ctx.lineTo(w - e - cut, h - e);
  ctx.lineTo(e + cut, h - e);
  ctx.lineTo(e, h - e - cut);
  ctx.lineTo(e, e + cut);
  ctx.closePath();
  ctx.fillStyle = 'rgba(33, 37, 26, 0.92)';
  ctx.fill();
  ctx.lineWidth = 1.4 * PX;
  ctx.strokeStyle = TEAM_ACCENT[owner];
  ctx.stroke();
  ctx.font = FONT;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const y = h / 2 + 0.4 * PX;
  ctx.fillStyle = '#7d5723';
  for (let d = 1.4 * PX; d > 0; d--) ctx.fillText(text, w / 2, y + d);
  const lit = ctx.createLinearGradient(0, h * 0.2, 0, h * 0.8);
  lit.addColorStop(0, '#fff0c4');
  lit.addColorStop(1, '#eebf69');
  ctx.fillStyle = lit;
  ctx.fillText(text, w / 2, y);
}

function labelTexture(rank: Rank, owner: Player) {
  const key = `${rank}:${owner}`;
  let t = textures.get(key);
  if (!t) {
    const text = rankInfo(rank).short;
    const c = document.createElement('canvas');
    c.width = Math.round((text.length * 7 + 15) * PX);
    c.height = 21 * PX;
    draw(c, text, owner);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 4;
    t = { tex, aspect: c.width / c.height };
    textures.set(key, t);
    // The first tags may come before the letters have been downloaded.
    if (!document.fonts.check(FONT))
      document.fonts.load(FONT).then(() => {
        draw(c, text, owner);
        tex.needsUpdate = true;
      });
  }
  return t;
}

/** Height of a label on screen, as a fraction of the viewport height. */
const LABEL_H = 0.024;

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

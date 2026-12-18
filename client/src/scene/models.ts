/**
 * Procedural 3D toy-soldier models, one per rank (plus a generic cloaked figure for hidden
 * enemy pieces). Every model is built once from three.js primitives, its static parts merged
 * into ONE indexed BufferGeometry carrying per-vertex colour and a per-vertex (metalness,
 * roughness) pair, so a whole piece (base disc + team ring + soldier) is a single draw call.
 */
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { Rank, type Player } from '@gog/shared';
import { LOW_QUALITY } from './quality.ts';

type V3 = [number, number, number];
/** [metalness, roughness] multipliers, read by the patched piece material. */
type PBR = [number, number];

const CLOTH: PBR = [0, 0.85];
const SKIN_P: PBR = [0, 0.55];
const LEATHER: PBR = [0.05, 0.42];
const GLOSS: PBR = [0.1, 0.22];
const GOLD_P: PBR = [0.85, 0.3];
const SILVER_P: PBR = [0.5, 0.28];
const BRONZE_P: PBR = [0.85, 0.38];
const GUN_P: PBR = [0.6, 0.4];
const WOOD_P: PBR = [0, 0.5];

/** Team accent colours for the base ring and on-soldier armbands. */
export const TEAM_ACCENT: Record<Player, string> = { 0: '#e8bd4f', 1: '#c43a3a' };
/** Cloak colours for hidden (sealed) pieces. */
const CLOAK: Record<Player, string> = { 0: '#9c7524', 1: '#8a2228' };
const CLOAK_DARK: Record<Player, string> = { 0: '#6b4f17', 1: '#5c161b' };

const C = {
  skin: '#f1c39a',
  skinDark: '#d9a27c',
  hair: '#4a3020',
  gray: '#b9b4aa',
  eye: '#1c1512',
  white: '#fbf7ee',
  mouth: '#8c3a2e',
  olive: '#626f3c',
  oliveDark: '#4d5830',
  oliveLight: '#7b8350',
  trousers: '#57623a',
  khaki: '#a59a6a',
  shirt: '#b8ad80',
  tie: '#4c4a2c',
  web: '#8a8458',
  boot: '#5e3b20',
  bootDark: '#3f2614',
  leather: '#6b4220',
  officer: '#6a7344',
  officerTrousers: '#7a7552',
  general: '#3b4426',
  generalTrousers: '#4a5230',
  gold: '#f1c75a',
  silver: '#dfe4ea',
  bronze: '#8f6331',
  bronzeLight: '#b07d40',
  gun: '#2b2d31',
  wood: '#7a4a24',
  visor: '#151618',
  spy: '#3e3e41',
  spyDark: '#252527',
  glove: '#141517',
  glasses: '#0b0c0e',
  paper: '#e4d7ae',
  red: '#b3262e',
  blue: '#2f4f9a',
};

// ---------------------------------------------------------------------------------------
// Builder

const Y_AXIS = new THREE.Vector3(0, 1, 0);

function mat(pos: V3 = [0, 0, 0], rot: V3 = [0, 0, 0], scale: V3 | number = 1): THREE.Matrix4 {
  const s = typeof scale === 'number' ? new THREE.Vector3(scale, scale, scale) : new THREE.Vector3(...scale);
  const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(rot[0], rot[1], rot[2]));
  return new THREE.Matrix4().compose(new THREE.Vector3(...pos), q, s);
}

/** Matrix placing a Y-axis primitive (centered at origin) along segment a -> b, plus its length. */
function seg(a: V3, b: V3, scaleXZ: [number, number] = [1, 1]): { m: THREE.Matrix4; len: number } {
  const va = new THREE.Vector3(...a);
  const vb = new THREE.Vector3(...b);
  const d = vb.clone().sub(va);
  const len = d.length();
  const q = new THREE.Quaternion().setFromUnitVectors(Y_AXIS, d.normalize());
  const m = new THREE.Matrix4().compose(
    va.add(vb).multiplyScalar(0.5),
    q,
    new THREE.Vector3(scaleXZ[0], 1, scaleXZ[1]),
  );
  return { m, len };
}

const lerp3 = (a: V3, b: V3, t: number): V3 => [
  a[0] + (b[0] - a[0]) * t,
  a[1] + (b[1] - a[1]) * t,
  a[2] + (b[2] - a[2]) * t,
];

class Builder {
  private parts: THREE.BufferGeometry[] = [];
  private stack: THREE.Matrix4[] = [new THREE.Matrix4()];

  private top(): THREE.Matrix4 {
    return this.stack[this.stack.length - 1];
  }
  push(m: THREE.Matrix4): void {
    this.stack.push(this.top().clone().multiply(m));
  }
  pop(): void {
    this.stack.pop();
  }
  /** Transform a local point by the current stack (for attaching hands to props). */
  point(p: V3, m?: THREE.Matrix4): V3 {
    const v = new THREE.Vector3(...p);
    if (m) v.applyMatrix4(m);
    return [v.x, v.y, v.z];
  }

  add(g: THREE.BufferGeometry, color: string, m?: THREE.Matrix4, pbr: PBR = CLOTH): void {
    for (const k of Object.keys(g.attributes)) if (k !== 'position' && k !== 'normal') g.deleteAttribute(k);
    if (!g.index) {
      const n = g.attributes.position.count;
      const idx = new Uint32Array(n);
      for (let i = 0; i < n; i++) idx[i] = i;
      g.setIndex(new THREE.BufferAttribute(idx, 1));
    }
    if (!g.attributes.normal) g.computeVertexNormals();
    g.applyMatrix4(m ? this.top().clone().multiply(m) : this.top());
    const n = g.attributes.position.count;
    const c = new THREE.Color(color);
    const col = new Float32Array(n * 3);
    const pm = new Float32Array(n * 2);
    for (let i = 0; i < n; i++) {
      col[i * 3] = c.r;
      col[i * 3 + 1] = c.g;
      col[i * 3 + 2] = c.b;
      pm[i * 2] = pbr[0];
      pm[i * 2 + 1] = pbr[1];
    }
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    g.setAttribute('aMat', new THREE.BufferAttribute(pm, 2));
    this.parts.push(g);
  }

  build(): THREE.BufferGeometry {
    const g = mergeGeometries(this.parts, false);
    if (!g) throw new Error('piece model merge failed');
    for (const p of this.parts) p.dispose();
    this.parts = [];
    g.computeBoundingSphere();
    g.computeBoundingBox();
    return g;
  }

  // --- primitive shorthands -------------------------------------------------------------
  sphere(
    r: number,
    color: string,
    pos: V3,
    scale: V3 | number = 1,
    pbr: PBR = CLOTH,
    rot: V3 = [0, 0, 0],
    ws = 12,
    hs = 8,
  ): void {
    this.add(new THREE.SphereGeometry(r, ws, hs), color, mat(pos, rot, scale), pbr);
  }
  box(size: V3, color: string, pos: V3, rot: V3 = [0, 0, 0], pbr: PBR = CLOTH, radius = 0.006): void {
    // Tiny parts don't need bevels: a plain box is 12 triangles instead of ~108.
    const small = Math.min(...size) < 0.02 || radius < 0.006;
    const r = Math.min(radius, Math.min(...size) / 2 - 1e-4);
    const g = small
      ? new THREE.BoxGeometry(size[0], size[1], size[2])
      : new RoundedBoxGeometry(size[0], size[1], size[2], 1, Math.max(r, 0.0005));
    this.add(g, color, mat(pos, rot), pbr);
  }
  cyl(
    rt: number,
    rb: number,
    h: number,
    color: string,
    pos: V3,
    rot: V3 = [0, 0, 0],
    scale: V3 | number = 1,
    pbr: PBR = CLOTH,
    segs = 16,
    open = false,
  ): void {
    this.add(new THREE.CylinderGeometry(rt, rb, h, segs, 1, open), color, mat(pos, rot, scale), pbr);
  }
  /** Capsule limb from a to b. */
  limb(a: V3, b: V3, r: number, color: string, pbr: PBR = CLOTH): void {
    const { m, len } = seg(a, b);
    this.add(new THREE.CapsuleGeometry(r, Math.max(0.001, len), 2, 8), color, m, pbr);
  }
  /** Short cylinder band around segment a -> b (armbands, cuffs). */
  band(a: V3, b: V3, r: number, color: string, pbr: PBR = CLOTH): void {
    const { m, len } = seg(a, b);
    this.add(new THREE.CylinderGeometry(r, r, len, 10, 1, true), color, m, pbr);
  }
  lathe(
    profile: [number, number][],
    color: string,
    m?: THREE.Matrix4,
    pbr: PBR = CLOTH,
    segs = 18,
    phiStart = 0,
    phiLength = Math.PI * 2,
  ): void {
    const pts = profile.map(([r, y]) => new THREE.Vector2(r, y));
    this.add(new THREE.LatheGeometry(pts, segs, phiStart, phiLength), color, m, pbr);
  }
  shape(shape: THREE.Shape, depth: number, color: string, m: THREE.Matrix4, pbr: PBR = GOLD_P): void {
    const g = new THREE.ExtrudeGeometry(shape, { depth, bevelEnabled: false, curveSegments: 6 });
    g.translate(0, 0, -depth / 2);
    this.add(g, color, m, pbr);
  }
}

// ---------------------------------------------------------------------------------------
// Shapes

function starShape(R: number, ratio = 0.42): THREE.Shape {
  const s = new THREE.Shape();
  for (let i = 0; i < 10; i++) {
    const r = i % 2 ? R * ratio : R;
    const a = (i / 10) * Math.PI * 2 + Math.PI / 2;
    if (i === 0) s.moveTo(Math.cos(a) * r, Math.sin(a) * r);
    else s.lineTo(Math.cos(a) * r, Math.sin(a) * r);
  }
  s.closePath();
  return s;
}

function leafShape(h: number): THREE.Shape {
  const s = new THREE.Shape();
  const n = 28;
  for (let i = 0; i <= n; i++) {
    const t = (i / n) * Math.PI * 2;
    const w = 1 + 0.16 * Math.cos(7 * t);
    const x = 0.34 * Math.sin(t) * w * h;
    const y = 0.5 * Math.cos(t) * w * h;
    if (i === 0) s.moveTo(x, y);
    else s.lineTo(x, y);
  }
  return s;
}

function eagleShape(w: number): THREE.Shape {
  const right: [number, number][] = [
    [0, 0.34],
    [0.07, 0.27],
    [0.07, 0.15],
    [0.5, 0.36],
    [0.43, 0.2],
    [0.5, 0.13],
    [0.39, 0.05],
    [0.44, -0.02],
    [0.12, -0.05],
    [0.15, -0.3],
    [0, -0.22],
  ];
  const left = right
    .slice(1, -1)
    .reverse()
    .map(([x, y]) => [-x, y] as [number, number]);
  const pts = [...right, ...left];
  const s = new THREE.Shape();
  pts.forEach(([x, y], i) => (i === 0 ? s.moveTo(x * w, y * w) : s.lineTo(x * w, y * w)));
  s.closePath();
  return s;
}

/** One "^" sergeant chevron of unit width. */
function chevronShape(): THREE.Shape {
  const s = new THREE.Shape();
  s.moveTo(-0.5, -0.2);
  s.lineTo(0, 0.18);
  s.lineTo(0.5, -0.2);
  s.lineTo(0.5, -0.36);
  s.lineTo(0, 0.02);
  s.lineTo(-0.5, -0.36);
  s.closePath();
  return s;
}

type Insignia = 'goldBar' | 'silverBar' | 'twoBars' | 'goldLeaf' | 'silverLeaf' | 'eagle';

/** Rank device facing +z at the current transform, roughly `size` wide. */
function insignia(b: Builder, kind: Insignia, m: THREE.Matrix4, size = 0.05): void {
  b.push(m);
  const d = 0.008;
  switch (kind) {
    case 'goldBar':
      b.box([size * 0.4, size * 0.85, d], C.gold, [0, 0, 0], [0, 0, 0], GOLD_P, 0.002);
      break;
    case 'silverBar':
      b.box([size * 0.4, size * 0.85, d], C.silver, [0, 0, 0], [0, 0, 0], SILVER_P, 0.002);
      break;
    case 'twoBars':
      b.box([size * 0.28, size * 0.85, d], C.silver, [-size * 0.22, 0, 0], [0, 0, 0], SILVER_P, 0.002);
      b.box([size * 0.28, size * 0.85, d], C.silver, [size * 0.22, 0, 0], [0, 0, 0], SILVER_P, 0.002);
      break;
    case 'goldLeaf':
    case 'silverLeaf':
      b.shape(
        leafShape(size * 1.05),
        d,
        kind === 'goldLeaf' ? C.gold : C.silver,
        mat(),
        kind === 'goldLeaf' ? GOLD_P : SILVER_P,
      );
      break;
    case 'eagle':
      b.shape(eagleShape(size * 1.2), d, C.silver, mat(), SILVER_P);
      break;
  }
  b.pop();
}

function stars(b: Builder, n: number, m: THREE.Matrix4, R: number, spacing: number): void {
  b.push(m);
  const star = starShape(R);
  for (let i = 0; i < n; i++) {
    const x = (i - (n - 1) / 2) * spacing;
    b.shape(star, 0.008, C.gold, mat([x, 0, 0]), GOLD_P);
  }
  b.pop();
}

/** "?" emblem built from a torus hook, a stem and a dot, facing +z. */
function questionMark(b: Builder, m: THREE.Matrix4, color: string, s = 1): void {
  b.push(m);
  const R = 0.03 * s;
  const t = 0.009 * s;
  b.add(
    new THREE.TorusGeometry(R, t, 6, 18, Math.PI * 1.45),
    color,
    mat([0, R * 1.2, 0], [0, 0, -Math.PI * 0.5]),
    GOLD_P,
  );
  b.limb([0, R * 0.2, 0], [0, -R * 0.45, 0], t, color, GOLD_P);
  b.sphere(t * 1.35, color, [0, -R * 1.25, 0], 1, GOLD_P, [0, 0, 0], 8, 6);
  b.pop();
}

// ---------------------------------------------------------------------------------------
// Body parts. Figure space: feet at y=0, facing +z, model's left is +x.

const BASE_H = 0.1;
const HEAD: V3 = [0, 0.76, 0];
const HEAD_R = 0.155;
const SH_L: V3 = [0.132, 0.545, 0];
const SH_R: V3 = [-0.132, 0.545, 0];
const TORSO_ZS = 0.78;

type Profile = [number, number][];

const FIELD_JACKET: Profile = [
  [0, 0.27],
  [0.118, 0.27],
  [0.126, 0.33],
  [0.128, 0.42],
  [0.132, 0.49],
  [0.122, 0.545],
  [0.085, 0.582],
  [0, 0.6],
];
const TUNIC: Profile = [
  [0, 0.23],
  [0.132, 0.23],
  [0.126, 0.3],
  [0.12, 0.37],
  [0.128, 0.45],
  [0.132, 0.5],
  [0.122, 0.545],
  [0.085, 0.582],
  [0, 0.6],
];
const COAT: Profile = [
  [0, 0.09],
  [0.168, 0.09],
  [0.152, 0.18],
  [0.136, 0.3],
  [0.128, 0.38],
  [0.134, 0.47],
  [0.134, 0.505],
  [0.124, 0.548],
  [0.085, 0.585],
  [0, 0.6],
];

function rAt(p: Profile, y: number): number {
  for (let i = 1; i < p.length; i++) {
    const [r0, y0] = p[i - 1];
    const [r1, y1] = p[i];
    if (y >= y0 && y <= y1 && y1 > y0) return r0 + ((r1 - r0) * (y - y0)) / (y1 - y0);
  }
  return 0.12;
}
/** Front surface z of a torso profile at height y (x offset approximated). */
const frontZ = (p: Profile, y: number, x = 0): number => {
  const r = rAt(p, y);
  return Math.sqrt(Math.max(0, r * r - x * x)) * TORSO_ZS;
};

function legs(b: Builder, trousers: string, boot: string, opts: { tallBoots?: boolean; shoe?: boolean } = {}): void {
  for (const sx of [-1, 1]) {
    const x = 0.058 * sx;
    b.limb([x, 0.1, 0], [x, 0.3, 0], 0.05, trousers);
    if (opts.shoe) {
      b.box([0.075, 0.05, 0.13], boot, [x, 0.025, 0.02], [0, 0, 0], GLOSS, 0.022);
    } else {
      b.box([0.08, 0.07, 0.14], boot, [x, 0.035, 0.022], [0, 0, 0], LEATHER, 0.025);
      const top = opts.tallBoots ? 0.22 : 0.14;
      b.cyl(0.054, 0.05, top - 0.04, boot, [x, (top + 0.04) / 2, 0], [0, 0, 0], 1, LEATHER, 14);
      b.cyl(0.056, 0.056, 0.012, C.bootDark, [x, top, 0], [0, 0, 0], 1, LEATHER, 14);
    }
  }
  b.sphere(0.105, trousers, [0, 0.3, 0], [1.12, 0.62, 0.82], CLOTH, [0, 0, 0], 12, 6);
}

function torso(b: Builder, p: Profile, color: string, collar = true): void {
  b.lathe(p, color, mat([0, 0, 0], [0, 0, 0], [1, 1, TORSO_ZS]), CLOTH, 18);
  b.sphere(0.052, color, SH_L, [1, 0.9, 1], CLOTH, [0, 0, 0], 10, 6);
  b.sphere(0.052, color, SH_R, [1, 0.9, 1], CLOTH, [0, 0, 0], 10, 6);
  if (collar)
    b.add(new THREE.TorusGeometry(0.052, 0.018, 6, 16), color, mat([0, 0.588, 0.004], [Math.PI / 2 - 0.15, 0, 0]));
}

function neckAndHead(
  b: Builder,
  o: { hair?: string; mustache?: string; hairCap?: boolean; sideburns?: boolean; smile?: number } = {},
): void {
  const [hx, hy, hz] = HEAD;
  b.cyl(0.042, 0.045, 0.1, C.skin, [0, 0.61, 0], [0, 0, 0], 1, SKIN_P, 12);
  b.sphere(HEAD_R, C.skin, HEAD, [1, 0.98, 0.95], SKIN_P, [0, 0, 0], 20, 12);
  for (const sx of [-1, 1]) {
    b.sphere(0.034, C.skin, [hx + sx * 0.151, hy - 0.005, hz], [0.45, 1, 0.75], SKIN_P, [0, 0, 0], 8, 6);
    b.sphere(0.02, C.eye, [hx + sx * 0.05, hy + 0.012, 0.137], [0.78, 1.12, 0.5], GLOSS, [0, 0, 0], 10, 6);
    b.sphere(0.0065, C.white, [hx + sx * 0.05 + 0.007, hy + 0.02, 0.146], 1, GLOSS, [0, 0, 0], 6, 4);
    b.limb([hx + sx * 0.032, hy + 0.05, 0.138], [hx + sx * 0.07, hy + 0.045, 0.128], 0.007, o.hair ?? C.hair);
  }
  b.sphere(0.024, C.skinDark, [hx, hy - 0.012, 0.152], [1, 0.9, 1], SKIN_P, [0, 0, 0], 10, 6);
  const smile = o.smile ?? 1;
  b.add(
    new THREE.TorusGeometry(0.024, 0.0055, 4, 10, Math.PI * 0.85),
    C.mouth,
    mat([hx, hy - 0.05, 0.138], [-0.3, 0, Math.PI + Math.PI * 0.075], [1, smile, 1]),
    SKIN_P,
  );
  if (o.mustache) {
    for (const sx of [-1, 1])
      b.limb([hx + sx * 0.006, hy - 0.035, 0.15], [hx + sx * 0.045, hy - 0.045, 0.138], 0.011, o.mustache);
  }
  if (o.hairCap) {
    b.add(
      new THREE.SphereGeometry(HEAD_R + 0.007, 18, 7, 0, Math.PI * 2, 0, 1.3),
      o.hair ?? C.hair,
      mat(HEAD, [-0.5, 0, 0], [1, 0.98, 0.96]),
    );
  }
  if (o.sideburns) {
    for (const sx of [-1, 1]) b.sphere(0.03, o.hair ?? C.hair, [hx + sx * 0.138, hy + 0.03, -0.01], [0.5, 1, 1]);
  }
}

/** Arm from shoulder to hand with an automatic elbow. `bias` pushes the elbow outward/down/back. */
function arm(
  b: Builder,
  sh: V3,
  hand: V3,
  sleeve: string,
  o: { bias?: V3; glove?: string; cuff?: string; armband?: string; chevrons?: boolean; handR?: number } = {},
): { elbow: V3 } {
  const sx = Math.sign(sh[0]);
  const bias = o.bias ?? [0.05, -0.03, -0.02];
  const mid = lerp3(sh, hand, 0.5);
  const elbow: V3 = [mid[0] + sx * bias[0], mid[1] + bias[1], mid[2] + bias[2]];
  b.limb(sh, elbow, 0.041, sleeve);
  const wrist = lerp3(elbow, hand, 0.82);
  b.limb(elbow, wrist, 0.037, sleeve);
  if (o.cuff) b.band(lerp3(elbow, hand, 0.68), lerp3(elbow, hand, 0.78), 0.041, o.cuff);
  if (o.armband) b.band(lerp3(sh, elbow, 0.42), lerp3(sh, elbow, 0.72), 0.046, o.armband);
  if (o.chevrons) {
    // Three gold chevrons on the outside of the upper arm.
    const p = lerp3(sh, elbow, 0.45);
    const shp = chevronShape();
    for (let i = 0; i < 3; i++)
      b.shape(
        shp,
        0.006,
        C.gold,
        mat([p[0] + sx * 0.042, p[1] + 0.02 - i * 0.017, p[2]], [0, sx * Math.PI * 0.5, 0], [0.06, 0.06, 1]),
        GOLD_P,
      );
  }
  b.sphere(o.handR ?? 0.037, o.glove ?? C.skin, hand, 1, o.glove ? LEATHER : SKIN_P, [0, 0, 0], 10, 6);
  return { elbow };
}

// --- headgear ---------------------------------------------------------------------------

const HELMET_Y = 0.81;

function helmet(b: Builder, color: string, chevrons = false): void {
  b.add(
    new THREE.SphereGeometry(0.176, 22, 10, 0, Math.PI * 2, 0, Math.PI / 2),
    color,
    mat([0, HELMET_Y, -0.006], [0.05, 0, 0], [1, 0.95, 1.06]),
    [0.05, 0.7],
  );
  b.add(
    new THREE.TorusGeometry(0.178, 0.017, 6, 26),
    color,
    mat([0, HELMET_Y + 0.001, -0.004], [Math.PI / 2 + 0.05, 0, 0], [1, 1.06, 1]),
    [0.05, 0.7],
  );
  // Chin strap, ear to ear under the chin.
  b.add(
    new THREE.TorusGeometry(0.157, 0.007, 4, 18, Math.PI),
    C.web,
    mat([0, HELMET_Y - 0.01, -0.01], [-0.25, 0, Math.PI], [1, 0.95, 1]),
  );
  if (chevrons) {
    const shp = chevronShape();
    for (const back of [false, true]) {
      const zs = back ? -1 : 1;
      for (let i = 0; i < 3; i++) {
        const a = 0.42 + i * 0.11;
        const y = HELMET_Y + Math.sin(a) * 0.176 * 0.95;
        const z = Math.cos(a) * 0.176 * 1.06 * zs + 0.002 * zs - 0.006;
        b.shape(shp, 0.008, C.gold, mat([0, y, z], [back ? a : -a, back ? Math.PI : 0, 0], [0.1, 0.1, 1]), GOLD_P);
      }
    }
  }
}

function garrisonCap(b: Builder, color: string, piping: string): void {
  b.push(mat([0.0, 0.895, -0.005], [0.06, 0, -0.14]));
  b.add(new THREE.CapsuleGeometry(0.08, 0.17, 4, 14), color, mat([0, 0, 0], [Math.PI / 2, 0, 0], [0.95, 1, 0.62]));
  b.add(new THREE.CapsuleGeometry(0.007, 0.2, 2, 6), piping, mat([0, 0.04, 0.01], [Math.PI / 2, 0, 0]));
  b.pop();
}

/** Peaked officer cap; returns the matrix of the badge spot on the crown front. */
function peakedCap(b: Builder, crown: string, band: string, bandPbr: PBR = LEATHER): THREE.Matrix4 {
  b.push(mat([0, 0, 0], [-0.08, 0, 0]));
  b.cyl(0.158, 0.158, 0.045, band, [0, 0.87, 0], [0, 0, 0], [1, 1, 1.04], bandPbr, 22);
  b.cyl(0.19, 0.16, 0.075, crown, [0, 0.928, 0.004], [0, 0, 0], [1, 1, 1.04], CLOTH, 22);
  b.sphere(0.19, crown, [0, 0.963, 0.004], [1, 0.16, 1.04], CLOTH, [0, 0, 0], 22, 8);
  b.add(
    new THREE.CylinderGeometry(0.162, 0.168, 0.01, 18, 1, false, -Math.PI / 2, Math.PI),
    C.visor,
    mat([0, 0.853, 0.0], [0.26, 0, 0], [1, 1, 1.22]),
    [0, 0.42],
  );
  b.pop();
  return new THREE.Matrix4().multiplyMatrices(mat([0, 0, 0], [-0.08, 0, 0]), mat([0, 0.93, 0.172], [-0.3, 0, 0]));
}

function fedora(b: Builder, color: string, band: string): void {
  b.push(mat([0, 0, 0], [0.06, 0, 0.04]));
  b.cyl(0.235, 0.235, 0.012, color, [0, 0.872, 0.01], [0, 0, 0], [1, 1, 1.02], CLOTH, 28);
  b.cyl(0.132, 0.155, 0.12, color, [0, 0.935, 0.0], [0, 0, 0], [1, 1, 0.92], CLOTH, 20);
  b.sphere(0.132, color, [0, 0.995, 0.0], [1, 0.22, 0.92], CLOTH, [0, 0, 0], 18, 8);
  b.cyl(0.157, 0.156, 0.03, band, [0, 0.893, 0.0], [0, 0, 0], [1, 1, 0.94], CLOTH, 20);
  b.pop();
}

// --- props --------------------------------------------------------------------------------

/** Rifle along local +y, origin at the pistol grip. */
function rifle(b: Builder, m: THREE.Matrix4): void {
  b.push(m);
  b.box([0.034, 0.17, 0.05], C.wood, [0, -0.125, -0.004], [0, 0, 0], WOOD_P, 0.01);
  b.box([0.03, 0.13, 0.042], C.gun, [0, 0.02, 0], [0, 0, 0], GUN_P, 0.006);
  b.box([0.03, 0.13, 0.036], C.wood, [0, 0.145, 0.002], [0, 0, 0], WOOD_P, 0.008);
  b.cyl(0.008, 0.008, 0.14, C.gun, [0, 0.27, 0.006], [0, 0, 0], 1, GUN_P, 8);
  b.box([0.022, 0.06, 0.03], C.gun, [0, 0.02, 0.035], [0.25, 0, 0], GUN_P, 0.004);
  b.box([0.008, 0.02, 0.008], C.gun, [0, 0.33, 0.016], [0, 0, 0], GUN_P, 0.002);
  b.pop();
}

// ---------------------------------------------------------------------------------------
// Ranks

interface Ctx {
  owner: Player;
  variant: number;
}

function base(b: Builder, owner: Player, nStars = 0): void {
  b.lathe(
    [
      [0, 0],
      [0.336, 0],
      [0.344, 0.008],
      [0.344, 0.07],
      [0.332, 0.084],
      [0.31, 0.096],
      [0.296, 0.1],
      [0, 0.1],
    ],
    C.bronze,
    undefined,
    BRONZE_P,
    36,
  );
  // Team-colour band and a thin bright rim.
  b.cyl(0.349, 0.349, 0.032, TEAM_ACCENT[owner], [0, 0.036, 0], [0, 0, 0], 1, [0.3, 0.45], 36, true);
  b.add(new THREE.TorusGeometry(0.31, 0.006, 4, 36), C.bronzeLight, mat([0, 0.096, 0], [Math.PI / 2, 0, 0]), BRONZE_P);
  if (nStars > 0) {
    // General's stars in a row along the base rim, front and back: readable from either side.
    const star = starShape(0.034);
    const sp = 0.3;
    for (const back of [0, 1]) {
      for (let i = 0; i < nStars; i++) {
        const a = (i - (nStars - 1) / 2) * sp + (back ? Math.PI : 0);
        const r = 0.236;
        b.shape(
          star,
          0.012,
          C.gold,
          mat([Math.sin(a) * r, 0.104, Math.cos(a) * r], [-Math.PI / 2, 0, a + (back ? 0 : Math.PI)]),
          GOLD_P,
        );
      }
    }
  }
}

function fieldSoldier(b: Builder, ctx: Ctx, o: { backpack: boolean; chevrons?: boolean }): void {
  legs(b, C.trousers, C.boot);
  torso(b, FIELD_JACKET, C.olive);
  // Chest pockets, web belt and buckle.
  for (const sx of [-1, 1]) {
    const x = sx * 0.058;
    b.box([0.052, 0.05, 0.014], C.oliveDark, [x, 0.46, frontZ(FIELD_JACKET, 0.46, x) + 0.002], [-0.08, sx * 0.25, 0]);
  }
  b.cyl(
    rAt(FIELD_JACKET, 0.33) + 0.007,
    rAt(FIELD_JACKET, 0.33) + 0.007,
    0.034,
    C.web,
    [0, 0.33, 0],
    [0, 0, 0],
    [1, 1, TORSO_ZS],
    CLOTH,
    20,
  );
  b.box([0.04, 0.032, 0.012], C.gold, [0, 0.33, frontZ(FIELD_JACKET, 0.33) + 0.008], [0, 0, 0], GOLD_P, 0.004);
  if (o.chevrons) {
    // Ammo pouches along the belt.
    for (const x of [-0.085, -0.04, 0.04, 0.085]) {
      b.box(
        [0.036, 0.045, 0.026],
        C.web,
        [x, 0.322, frontZ(FIELD_JACKET, 0.33, x) + 0.012],
        [0, Math.atan2(x, 0.1) * 0.9, 0],
        CLOTH,
        0.006,
      );
    }
  }
  if (o.backpack) {
    const bz = -frontZ(FIELD_JACKET, 0.45) - 0.045;
    b.box([0.2, 0.2, 0.1], C.oliveDark, [0, 0.44, bz], [0.05, 0, 0], CLOTH, 0.03);
    b.box([0.14, 0.07, 0.03], C.olive, [0, 0.39, bz - 0.055], [0.05, 0, 0], CLOTH, 0.012);
    b.cyl(0.036, 0.036, 0.24, C.khaki, [0, 0.565, bz + 0.005], [0, 0, Math.PI / 2], 1, CLOTH, 12);
    for (const sx of [-1, 1]) {
      const x = sx * 0.07;
      b.box(
        [0.026, 0.15, 0.012],
        C.oliveDark,
        [x, 0.5, frontZ(FIELD_JACKET, 0.5, x) + 0.003],
        [-0.12, sx * 0.3, 0],
        CLOTH,
        0.004,
      );
    }
  }
  neckAndHead(b, { hair: C.hair });
  helmet(b, C.oliveDark, o.chevrons);
}

function privateModel(b: Builder, ctx: Ctx): void {
  fieldSoldier(b, ctx, { backpack: true });
  const ang = [0.85, 1.0, 1.15][ctx.variant % 3];
  const pitch = [0.12, 0.05, 0.18][ctx.variant % 3];
  const m = mat([-0.05, 0.38, 0.16], [pitch, 0.1, -ang]);
  rifle(b, m);
  const grip = b.point([0, -0.005, 0.02], m);
  const fore = b.point([0, 0.15, 0.02], m);
  arm(b, SH_R, grip, C.olive, { bias: [0.06, -0.06, 0.0] });
  arm(b, SH_L, fore, C.olive, { bias: [0.05, -0.08, 0.02], armband: TEAM_ACCENT[ctx.owner] });
}

function sergeantModel(b: Builder, ctx: Ctx): void {
  fieldSoldier(b, ctx, { backpack: false, chevrons: true });
  const m = mat([-0.215, 0.3, 0.05], [0.05, Math.PI / 2, 0.04]);
  rifle(b, m);
  const hand = b.point([0, 0.12, 0.0], m);
  arm(b, SH_R, [hand[0] + 0.03, hand[1], hand[2]], C.olive, { bias: [0.02, 0.0, -0.03], chevrons: true });
  arm(b, SH_L, [0.12, 0.34, 0.09], C.olive, {
    bias: [0.11, 0.02, -0.05],
    chevrons: true,
    armband: TEAM_ACCENT[ctx.owner],
  });
}

type Pose = 'side' | 'map' | 'salute' | 'point' | 'hips' | 'behind' | 'stick' | 'baton';

interface OfficerOpts {
  tunic: string;
  trousers: string;
  cap: 'garrison' | 'peaked';
  capBand?: string;
  ins?: Insignia;
  pose: Pose;
  general?: number;
  mustache?: string;
  hair?: string;
}

function officerModel(b: Builder, ctx: Ctx, o: OfficerOpts): void {
  const P = TUNIC;
  legs(b, o.trousers, o.general ? C.bootDark : C.boot, { tallBoots: true });
  torso(b, P, o.tunic);
  // Shirt, tie, buttons.
  const zc = frontZ(P, 0.56);
  b.box([0.042, 0.042, 0.01], C.shirt, [0, 0.568, zc + 0.002], [-0.5, 0, Math.PI / 4]);
  b.box([0.026, 0.1, 0.01], C.tie, [0, 0.505, frontZ(P, 0.51) + 0.005], [-0.12, 0, 0], CLOTH, 0.004);
  for (const y of [0.31, 0.37, 0.43]) b.sphere(0.009, C.gold, [0, y, frontZ(P, y) + 0.002], 1, GOLD_P, [0, 0, 0], 6, 4);
  // Lapels.
  for (const sx of [-1, 1]) {
    const x = sx * 0.04;
    b.box([0.035, 0.09, 0.008], o.tunic, [x, 0.52, frontZ(P, 0.52, x) + 0.004], [-0.15, sx * 0.3, sx * 0.35]);
    // Lower pockets with flaps.
    const px = sx * 0.075;
    b.box([0.05, 0.05, 0.012], o.tunic, [px, 0.27, frontZ(P, 0.27, px) + 0.004], [0.05, sx * 0.5, 0], CLOTH, 0.005);
  }
  // Belt and buckle.
  const by = 0.36;
  b.cyl(rAt(P, by) + 0.006, rAt(P, by) + 0.006, 0.03, C.leather, [0, by, 0], [0, 0, 0], [1, 1, TORSO_ZS], LEATHER, 20);
  b.box([0.036, 0.03, 0.01], C.gold, [0, by, frontZ(P, by) + 0.008], [0, 0, 0], GOLD_P, 0.003);

  // Shoulder boards / epaulettes (on top of the shoulders, visible from above).
  for (const sx of [-1, 1]) {
    const sh = sx > 0 ? SH_L : SH_R;
    const bm = mat([sh[0] * 0.8, sh[1] + 0.046, 0], [0, 0, -sx * 0.32]);
    b.push(bm);
    b.box([0.1, 0.014, 0.065], o.general ? C.general : o.tunic, [0, 0, 0], [0, 0, 0], CLOTH, 0.006);
    if (o.general) {
      b.box([0.1, 0.006, 0.07], C.gold, [0, -0.006, 0], [0, 0, 0], GOLD_P, 0.002);
      // Stars on the board, lying flat, running outward from the neck.
      const n = o.general;
      const sp = Math.min(0.022, 0.09 / n);
      const star = starShape(Math.min(0.013, sp * 0.62));
      for (let i = 0; i < n; i++) {
        const x = (i - (n - 1) / 2) * sp;
        b.shape(star, 0.005, C.gold, mat([x, 0.009, 0], [-Math.PI / 2, 0, 0]), GOLD_P);
      }
    } else if (o.ins) {
      insignia(b, o.ins, mat([0.012, 0.009, 0], [-Math.PI / 2, 0, Math.PI / 2]), 0.042);
    }
    b.pop();
  }
  // Collar insignia.
  if (o.ins && !o.general) {
    for (const sx of [-1, 1])
      insignia(b, o.ins, mat([sx * 0.06, 0.56, frontZ(P, 0.56, 0.06) + 0.006], [-0.4, sx * 0.55, 0]), 0.026);
  }
  if (o.general) {
    // Ribbon bar on the left chest, medal below, gold aiguillette on the right.
    const rx = 0.062;
    const rz = frontZ(P, 0.47, rx) + 0.005;
    const cols = [C.red, C.blue, C.gold, '#2f7a4a', C.white, C.red];
    for (let i = 0; i < 6; i++) {
      const col = i % 3;
      const row = Math.floor(i / 3);
      b.box(
        [0.019, 0.012, 0.008],
        cols[i],
        [rx + (col - 1) * 0.02, 0.475 - row * 0.014, rz],
        [-0.08, 0.35, 0],
        CLOTH,
        0.002,
      );
    }
    b.cyl(0.012, 0.012, 0.006, C.gold, [rx, 0.43, rz + 0.002], [Math.PI / 2 - 0.08, 0, 0], 1, GOLD_P, 10);
    b.add(
      new THREE.TorusGeometry(0.05, 0.006, 4, 12, Math.PI),
      C.gold,
      mat([-0.085, 0.5, frontZ(P, 0.5, 0.085) + 0.004], [-0.1, 0.5, Math.PI]),
      GOLD_P,
    );
  }

  // Head and cap.
  neckAndHead(b, { hair: o.hair ?? C.hair, hairCap: true, mustache: o.mustache, sideburns: !!o.general });
  if (o.cap === 'garrison') {
    garrisonCap(b, o.tunic, TEAM_ACCENT[ctx.owner]);
    if (o.ins) insignia(b, o.ins, mat([0.07, 0.885, 0.105], [0, 0.5, -0.14]), 0.03);
  } else {
    const badge = peakedCap(
      b,
      o.general ? C.general : o.tunic,
      o.capBand ?? C.leather,
      o.capBand === C.gold ? GOLD_P : LEATHER,
    );
    if (o.general) {
      // Row of stars across the crown front, plus a matching row on the back.
      const n = o.general;
      const sp = 0.2;
      const star = starShape(0.02);
      for (const back of [0, 1]) {
        for (let i = 0; i < n; i++) {
          const a = (i - (n - 1) / 2) * sp + (back ? Math.PI : 0);
          const r = 0.18;
          b.push(mat([0, 0, 0], [-0.08, 0, 0]));
          b.shape(star, 0.008, C.gold, mat([Math.sin(a) * r, 0.93, Math.cos(a) * r * 1.04 + 0.004], [0, a, 0]), GOLD_P);
          b.pop();
        }
      }
      // Gold chin cord on the band.
      b.add(
        new THREE.TorusGeometry(0.16, 0.006, 4, 16, Math.PI * 0.7),
        C.gold,
        mat([0, 0.858, 0.012], [Math.PI / 2 - 0.08, 0, Math.PI * 0.15], [1, 1.04, 1]),
        GOLD_P,
      );
    } else if (o.ins) {
      insignia(b, o.ins, badge, 0.06);
    }
  }

  // Arms per pose.
  const band = TEAM_ACCENT[ctx.owner];
  const cuff = o.general ? C.gold : undefined;
  const sleeve = o.tunic;
  const side = (sh: V3, sx: number): V3 => [sh[0] + sx * 0.04, 0.3, 0.03];
  switch (o.pose) {
    case 'side':
      arm(b, SH_R, side(SH_R, -1), sleeve, { bias: [0.02, 0, -0.02], cuff });
      arm(b, SH_L, side(SH_L, 1), sleeve, { bias: [0.02, 0, -0.02], cuff, armband: band });
      break;
    case 'map': {
      // Folded map held open in front of the chest.
      const mz = 0.2;
      b.push(mat([0, 0.44, mz], [-0.7, 0, 0]));
      b.box([0.08, 0.1, 0.006], C.paper, [-0.038, 0, 0.0], [0, 0.25, 0], CLOTH, 0.002);
      b.box([0.08, 0.1, 0.006], C.paper, [0.038, 0, 0.0], [0, -0.25, 0], CLOTH, 0.002);
      b.box([0.02, 0.03, 0.007], '#7f9c6a', [-0.045, 0.02, 0.005], [0, 0.25, 0], CLOTH, 0.002);
      b.box([0.018, 0.02, 0.007], C.red, [0.04, -0.02, 0.005], [0, -0.25, 0], CLOTH, 0.002);
      b.pop();
      arm(b, SH_R, [-0.085, 0.42, mz - 0.02], sleeve, { bias: [0.07, -0.08, -0.02] });
      arm(b, SH_L, [0.085, 0.42, mz - 0.02], sleeve, { bias: [0.07, -0.08, -0.02], armband: band });
      break;
    }
    case 'salute':
      arm(b, SH_R, [-0.115, 0.8, 0.135], sleeve, { bias: [0.16, -0.02, 0.06] });
      arm(b, SH_L, side(SH_L, 1), sleeve, { bias: [0.02, 0, -0.02], armband: band });
      break;
    case 'point':
      arm(b, SH_R, [-0.2, 0.64, 0.3], sleeve, { bias: [0.02, -0.02, 0.0], cuff });
      b.limb([-0.2, 0.645, 0.32], [-0.205, 0.655, 0.37], 0.011, C.skin, SKIN_P);
      arm(b, SH_L, [0.125, 0.35, 0.07], sleeve, { bias: [0.1, 0.03, -0.05], cuff, armband: band });
      break;
    case 'hips':
      arm(b, SH_R, [-0.125, 0.35, 0.07], sleeve, { bias: [0.1, 0.03, -0.05], cuff });
      arm(b, SH_L, [0.125, 0.35, 0.07], sleeve, { bias: [0.1, 0.03, -0.05], cuff, armband: band });
      break;
    case 'behind':
      arm(b, SH_R, [-0.04, 0.34, -0.12], sleeve, { bias: [0.08, 0.0, -0.06], cuff });
      arm(b, SH_L, [0.04, 0.34, -0.12], sleeve, { bias: [0.08, 0.0, -0.06], cuff, armband: band });
      break;
    case 'stick': {
      const hand: V3 = [-0.17, 0.33, 0.08];
      arm(b, SH_R, hand, sleeve, { bias: [0.03, 0, -0.02] });
      b.limb(
        [hand[0] + 0.005, hand[1] + 0.05, hand[2] + 0.06],
        [hand[0] - 0.01, hand[1] - 0.14, hand[2] - 0.05],
        0.009,
        C.wood,
        WOOD_P,
      );
      b.sphere(0.014, C.gold, [hand[0] + 0.005, hand[1] + 0.06, hand[2] + 0.066], 1, GOLD_P, [0, 0, 0], 8, 6);
      arm(b, SH_L, [0.125, 0.35, 0.07], sleeve, { bias: [0.1, 0.03, -0.05], armband: band });
      break;
    }
    case 'baton': {
      const hand: V3 = [-0.16, 0.36, 0.12];
      arm(b, SH_R, hand, sleeve, { bias: [0.05, -0.04, -0.03], cuff });
      b.limb(
        [hand[0] - 0.01, hand[1] - 0.06, hand[2] - 0.02],
        [hand[0] + 0.02, hand[1] + 0.09, hand[2] + 0.05],
        0.013,
        C.red,
        CLOTH,
      );
      b.sphere(0.017, C.gold, [hand[0] + 0.022, hand[1] + 0.1, hand[2] + 0.055], 1, GOLD_P, [0, 0, 0], 8, 6);
      b.sphere(0.016, C.gold, [hand[0] - 0.012, hand[1] - 0.07, hand[2] - 0.022], 1, GOLD_P, [0, 0, 0], 8, 6);
      arm(b, SH_L, [0.125, 0.35, 0.07], sleeve, { bias: [0.1, 0.03, -0.05], cuff, armband: band });
      break;
    }
  }
}

function capeModel(b: Builder): void {
  // Short cape over the back: outer shell plus a crimson lining (reversed profile = inward normals).
  const outer: [number, number][] = [
    [0.19, 0.28],
    [0.172, 0.4],
    [0.168, 0.5],
    [0.15, 0.56],
    [0.1, 0.6],
  ];
  const inner = outer.map(([r, y]) => [r - 0.008, y] as [number, number]).reverse();
  const m = mat([0, 0, -0.01], [0, 0, 0], [1.05, 1, 0.85]);
  b.lathe(outer, C.general, m, CLOTH, 18, Math.PI * 0.5, Math.PI);
  b.lathe(inner, C.red, m, CLOTH, 18, Math.PI * 0.5, Math.PI);
  // Gold clasp chain across the chest.
  b.add(
    new THREE.TorusGeometry(0.11, 0.006, 4, 16, Math.PI),
    C.gold,
    mat([0, 0.585, 0.0], [Math.PI / 2 + 0.25, 0, 0], [1, 0.85, 1]),
    GOLD_P,
  );
}

function spyModel(b: Builder, ctx: Ctx): void {
  const P = COAT;
  const alt = ctx.variant % 2 === 1;
  legs(b, C.spyDark, C.glove, { shoe: true });
  torso(b, P, C.spy, false);
  // Turned-up collar, belt, double-breasted buttons, back vent seam.
  b.cyl(0.075, 0.06, 0.07, C.spy, [0, 0.6, -0.005], [-0.1, 0, 0], [1.05, 1, 0.95], CLOTH, 16, true);
  b.cyl(0.07, 0.055, 0.07, C.spy, [0, 0.6, -0.005], [-0.1, 0, 0], [1.05, 1, 0.95], CLOTH, 16, true);
  const by = 0.38;
  b.cyl(rAt(P, by) + 0.006, rAt(P, by) + 0.006, 0.032, C.spyDark, [0, by, 0], [0, 0, 0], [1, 1, TORSO_ZS], LEATHER, 20);
  b.box([0.034, 0.03, 0.01], '#8d8f94', [0, by, frontZ(P, by) + 0.008], [0, 0, 0], SILVER_P, 0.003);
  for (const sx of [-1, 1]) {
    for (const y of [0.29, 0.44])
      b.sphere(0.009, C.spyDark, [sx * 0.04, y, frontZ(P, y, 0.04) + 0.002], 1, GLOSS, [0, 0, 0], 6, 4);
    b.box([0.04, 0.11, 0.008], C.spy, [sx * 0.045, 0.52, frontZ(P, 0.52, 0.045) + 0.004], [-0.12, sx * 0.3, sx * 0.4]);
  }
  b.box([0.05, 0.04, 0.01], C.white, [0, 0.565, frontZ(P, 0.565) + 0.002], [-0.5, 0, Math.PI / 4]);
  b.box([0.02, 0.06, 0.008], alt ? '#6a1f28' : '#1c1d20', [0, 0.53, frontZ(P, 0.53) + 0.006], [-0.15, 0, 0]);

  neckAndHead(b, { hair: '#2a1d15', smile: 0.5 });
  // Sunglasses.
  for (const sx of [-1, 1])
    b.box([0.058, 0.036, 0.014], C.glasses, [sx * 0.05, 0.775, 0.142], [0, sx * 0.28, 0], GLOSS, 0.01);
  b.box([0.03, 0.008, 0.008], C.glasses, [0, 0.784, 0.152], [0, 0, 0], GLOSS, 0.003);
  for (const sx of [-1, 1]) b.limb([sx * 0.077, 0.78, 0.12], [sx * 0.15, 0.785, 0.02], 0.005, C.glasses, GLOSS);
  fedora(b, alt ? '#2c2e33' : C.spyDark, TEAM_ACCENT[ctx.owner]);

  // Binoculars in black gloves: at the chest, or raised (variant).
  const by2 = alt ? 0.6 : 0.47;
  const bz = alt ? 0.21 : 0.19;
  b.push(mat([0, by2, bz], [alt ? -0.25 : 0.35, 0, 0]));
  for (const sx of [-1, 1]) {
    b.cyl(0.027, 0.03, 0.085, C.gun, [sx * 0.032, 0, 0], [Math.PI / 2, 0, 0], 1, GUN_P, 12);
    b.cyl(0.031, 0.031, 0.012, '#5b6f86', [sx * 0.032, 0, 0.045], [Math.PI / 2, 0, 0], 1, GLOSS, 12);
  }
  b.box([0.03, 0.02, 0.03], C.gun, [0, 0, -0.01], [0, 0, 0], GUN_P, 0.006);
  b.pop();
  const hy = by2 - (alt ? 0.0 : 0.02);
  arm(b, SH_R, [-0.066, hy, bz - 0.02], C.spy, { glove: C.glove, bias: [0.08, -0.08, -0.02], cuff: C.spyDark });
  arm(b, SH_L, [0.066, hy, bz - 0.02], C.spy, { glove: C.glove, bias: [0.08, -0.08, -0.02], cuff: C.spyDark });
}

function hiddenModel(b: Builder, owner: Player): void {
  const cloak = CLOAK[owner];
  const dark = CLOAK_DARK[owner];
  // Long hooded cloak hiding everything: no rank, no weapon, one silhouette for all.
  const P: Profile = [
    [0, 0.0],
    [0.2, 0.0],
    [0.205, 0.03],
    [0.185, 0.12],
    [0.16, 0.26],
    [0.142, 0.4],
    [0.142, 0.48],
    [0.13, 0.54],
    [0.09, 0.59],
    [0, 0.62],
  ];
  b.lathe(P, cloak, mat([0, 0, 0], [0, 0, 0], [1, 1, 0.86]), CLOTH, 24);
  // Hem trim and a short shoulder capelet.
  b.cyl(0.207, 0.207, 0.022, dark, [0, 0.015, 0], [0, 0, 0], [1, 1, 0.86], CLOTH, 24, true);
  b.lathe(
    [
      [0.175, 0.45],
      [0.165, 0.53],
      [0.13, 0.59],
      [0.06, 0.62],
    ],
    dark,
    mat([0, 0, 0], [0, 0, 0], [1, 1, 0.88]),
    CLOTH,
    22,
  );
  b.add(new THREE.TorusGeometry(0.168, 0.008, 4, 24), dark, mat([0, 0.45, 0], [Math.PI / 2, 0, 0], [1, 0.88, 1]));
  // Hood with a shadowed face opening and two faint eyes.
  b.sphere(0.182, cloak, [0, 0.775, -0.012], [1, 1.04, 1.02], CLOTH, [0, 0, 0], 22, 14);
  b.sphere(0.122, '#120d0c', [0, 0.765, 0.112], [1, 1.12, 0.6], [0, 1], [0, 0, 0], 18, 12);
  b.add(new THREE.TorusGeometry(0.128, 0.022, 6, 22), dark, mat([0, 0.77, 0.12], [-0.08, 0, 0], [1, 1.14, 1]));
  for (const sx of [-1, 1])
    b.sphere(0.018, '#ffe6a6', [sx * 0.045, 0.78, 0.18], [0.8, 1.2, 0.5], [0, 0.4], [0, 0, 0], 8, 6);
  // Gold clasp and "?" emblems front and back.
  b.sphere(0.022, C.gold, [0, 0.585, frontZ(P, 0.585) * 1.1 + 0.02], [1, 1, 0.6], GOLD_P, [0, 0, 0], 10, 8);
  const zf = frontZ(P, 0.3) * (0.86 / TORSO_ZS) + 0.004;
  questionMark(b, mat([0, 0.3, zf], [-0.12, 0, 0], [1.6, 1.6, 1]), C.gold);
  questionMark(b, mat([0, 0.3, -zf], [0.12, Math.PI, 0], [1.6, 1.6, 1]), C.gold);
}

function flagModel(b: Builder): void {
  // Pole stand and pole; the cloth is a separate animated mesh (see FLAG_CLOTH).
  b.cyl(0.07, 0.085, 0.04, C.bronzeLight, [FLAG_POLE_X, 0.02, 0], [0, 0, 0], 1, BRONZE_P, 16);
  b.cyl(0.016, 0.018, FLAG_POLE_TOP, C.gold, [FLAG_POLE_X, FLAG_POLE_TOP / 2, 0], [0, 0, 0], 1, GOLD_P, 10);
  b.sphere(0.03, C.gold, [FLAG_POLE_X, FLAG_POLE_TOP + 0.02, 0], 1, GOLD_P, [0, 0, 0], 12, 8);
  b.cyl(0.024, 0.024, 0.016, C.gold, [FLAG_POLE_X, 0.04, 0], [0, 0, 0], 1, GOLD_P, 10);
}

// Flag cloth placement (figure space, feet at y=0).
const FLAG_POLE_X = -0.16;
const FLAG_POLE_TOP = 0.92;
export const FLAG_CLOTH = { x: FLAG_POLE_X + 0.016, top: FLAG_POLE_TOP - 0.01, w: 0.5, h: 0.32, segW: 14, segH: 7 };

// ---------------------------------------------------------------------------------------
// Public API

const cache = new Map<string, THREE.BufferGeometry>();

/** Number of distinct geometry variants for a rank (Privates and Spies vary by piece). */
export function variantCount(rank: Rank | null): number {
  return rank === Rank.Private ? 3 : rank === Rank.Spy ? 2 : 1;
}

/** Cached merged geometry for a rank (null = hidden enemy piece), owner and variant. */
export function pieceGeometry(rank: Rank | null, owner: Player, variant = 0): THREE.BufferGeometry {
  const v = variant % variantCount(rank);
  const key = `${rank ?? 'h'}|${owner}|${v}`;
  let g = cache.get(key);
  if (g) return g;
  const b = new Builder();
  const ctx: Ctx = { owner, variant: v };
  const stars = generalStars(rank);
  base(b, owner, stars);
  b.push(mat([0, BASE_H, 0]));
  buildFigure(b, rank, ctx);
  b.pop();
  g = b.build();
  cache.set(key, g);
  return g;
}

function generalStars(rank: Rank | null): number {
  switch (rank) {
    case Rank.OneStarGeneral:
      return 1;
    case Rank.TwoStarGeneral:
      return 2;
    case Rank.ThreeStarGeneral:
      return 3;
    case Rank.FourStarGeneral:
      return 4;
    case Rank.FiveStarGeneral:
      return 5;
    default:
      return 0;
  }
}

function buildFigure(b: Builder, rank: Rank | null, ctx: Ctx): void {
  if (rank === null) return hiddenModel(b, ctx.owner);
  const off = { tunic: C.officer, trousers: C.officerTrousers };
  const gen = { tunic: C.general, trousers: C.generalTrousers, cap: 'peaked' as const, capBand: C.gold };
  switch (rank) {
    case Rank.Flag:
      return flagModel(b);
    case Rank.Private:
      return privateModel(b, ctx);
    case Rank.Sergeant:
      return sergeantModel(b, ctx);
    case Rank.SecondLieutenant:
      return officerModel(b, ctx, { ...off, cap: 'garrison', ins: 'goldBar', pose: 'map' });
    case Rank.FirstLieutenant:
      return officerModel(b, ctx, { ...off, cap: 'garrison', ins: 'silverBar', pose: 'salute' });
    case Rank.Captain:
      return officerModel(b, ctx, { ...off, cap: 'peaked', ins: 'twoBars', pose: 'point' });
    case Rank.Major:
      return officerModel(b, ctx, { ...off, cap: 'peaked', ins: 'goldLeaf', pose: 'hips' });
    case Rank.LieutenantColonel:
      return officerModel(b, ctx, { ...off, cap: 'peaked', ins: 'silverLeaf', pose: 'behind', mustache: C.hair });
    case Rank.Colonel:
      return officerModel(b, ctx, { ...off, cap: 'peaked', ins: 'eagle', pose: 'stick', mustache: '#5a3b26' });
    case Rank.OneStarGeneral:
      return officerModel(b, ctx, { ...gen, general: 1, pose: 'side', hair: '#6b5a48' });
    case Rank.TwoStarGeneral:
      return officerModel(b, ctx, { ...gen, general: 2, pose: 'behind', hair: '#7d7064', mustache: '#7d7064' });
    case Rank.ThreeStarGeneral:
      return officerModel(b, ctx, { ...gen, general: 3, pose: 'hips', hair: C.gray });
    case Rank.FourStarGeneral:
      return officerModel(b, ctx, { ...gen, general: 4, pose: 'point', hair: C.gray, mustache: C.gray });
    case Rank.FiveStarGeneral:
      officerModel(b, ctx, { ...gen, general: 5, pose: 'baton', hair: '#d8d4cc', mustache: '#d8d4cc' });
      return capeModel(b);
    case Rank.Spy:
      return spyModel(b, ctx);
  }
}

/** Patch: per-vertex metalness/roughness multipliers from the `aMat` attribute. */
function patchShader(shader: THREE.WebGLProgramParametersWithUniforms): void {
  shader.vertexShader = shader.vertexShader
    .replace('#include <common>', '#include <common>\nattribute vec2 aMat;\nvarying vec2 vMat;')
    .replace('#include <begin_vertex>', '#include <begin_vertex>\n\tvMat = aMat;');
  shader.fragmentShader = shader.fragmentShader
    .replace('#include <common>', '#include <common>\nvarying vec2 vMat;')
    .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = roughness * vMat.y;')
    .replace('#include <metalnessmap_fragment>', 'float metalnessFactor = metalness * vMat.x;');
}

/** One material per piece (so each can tint, flash and fade); all share a single shader program. */
export function makePieceMaterial(): THREE.MeshStandardMaterial {
  const m = new THREE.MeshStandardMaterial({
    vertexColors: true,
    roughness: 1,
    // Without the environment map (low quality) full metals read as black: tone them down.
    metalness: LOW_QUALITY ? 0.45 : 0.9,
  });
  m.onBeforeCompile = patchShader;
  m.customProgramCacheKey = () => 'gog-piece-v1';
  return m;
}

/** Flag cloth texture per team: team field, darker border, contrasting star. */
const clothTex = new Map<Player, THREE.CanvasTexture>();
export function flagTexture(owner: Player): THREE.CanvasTexture {
  let t = clothTex.get(owner);
  if (t) return t;
  const c = document.createElement('canvas');
  c.width = 160;
  c.height = 104;
  const ctx = c.getContext('2d')!;
  ctx.fillStyle = TEAM_ACCENT[owner];
  ctx.fillRect(0, 0, 160, 104);
  ctx.fillStyle = owner === 0 ? '#8c6516' : '#6e1419';
  ctx.fillRect(0, 0, 160, 10);
  ctx.fillRect(0, 94, 160, 10);
  ctx.fillRect(0, 0, 12, 104);
  ctx.fillStyle = owner === 0 ? '#fff6dc' : '#ffd35a';
  ctx.beginPath();
  for (let i = 0; i < 10; i++) {
    const r = i % 2 ? 13 : 32;
    const a = (i / 10) * Math.PI * 2 - Math.PI / 2;
    ctx.lineTo(84 + Math.cos(a) * r, 52 + Math.sin(a) * r);
  }
  ctx.closePath();
  ctx.fill();
  t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  clothTex.set(owner, t);
  return t;
}

/** Fresh (per flag) subdivided cloth plane; left edge at x=0, top edge at y=0. */
export function makeClothGeometry(): THREE.PlaneGeometry {
  const { w, h, segW, segH } = FLAG_CLOTH;
  const g = new THREE.PlaneGeometry(w, h, segW, segH);
  g.translate(w / 2, -h / 2, 0);
  return g;
}

/** Wave the cloth in place: amplitude grows away from the pole. */
export function waveCloth(g: THREE.BufferGeometry, rest: Float32Array, t: number, phase: number, strength = 1): void {
  const pos = g.attributes.position as THREE.BufferAttribute;
  const a = pos.array as Float32Array;
  const { w } = FLAG_CLOTH;
  for (let i = 0; i < pos.count; i++) {
    const x = rest[i * 3];
    const y = rest[i * 3 + 1];
    const u = x / w;
    const k = u * strength;
    a[i * 3] = x - k * 0.03 * (1 + Math.sin(t * 2.1 + phase));
    a[i * 3 + 1] = y - k * k * 0.03 + Math.sin(t * 3.4 - u * 4 + phase) * 0.008 * k;
    a[i * 3 + 2] = Math.sin(u * 6.5 - t * 5.2 + phase + y * 3) * 0.045 * k;
  }
  pos.needsUpdate = true;
  g.computeVertexNormals();
}

/** Model height constants for Piece.tsx. */
export const MODEL = { baseH: BASE_H, baseR: 0.345, height: 1.08 };

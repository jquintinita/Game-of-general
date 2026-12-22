import { useLayoutEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { paintTile } from './themeMaterials.ts';

/**
 * Ground for the War Room (classic) map: trampled dirt under the table and camp, grass
 * further out, a ring of low faceted hills, and low-poly trees. Built in code, no assets. Map guide
 * (2026-12-22): layered pines, a broken stone arch and low wall, slate boulders.
 * Heights are relative to the floor the table stands on (y = 0 here).
 */

// Small deterministic hash noise so the landscape is the same on every load.
function hash(x: number, z: number): number {
  const s = Math.sin(x * 127.1 + z * 311.7) * 43758.5453;
  return s - Math.floor(s);
}
function valueNoise(x: number, z: number): number {
  const xi = Math.floor(x);
  const zi = Math.floor(z);
  const xf = x - xi;
  const zf = z - zi;
  const u = xf * xf * (3 - 2 * xf);
  const v = zf * zf * (3 - 2 * zf);
  const a = hash(xi, zi);
  const b = hash(xi + 1, zi);
  const c = hash(xi, zi + 1);
  const d = hash(xi + 1, zi + 1);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}
function fbm(x: number, z: number): number {
  return valueNoise(x, z) * 0.6 + valueNoise(x * 2.1, z * 2.1) * 0.3 + valueNoise(x * 4.3, z * 4.3) * 0.1;
}

/** Flat camp clearing, gentle rolls past it, then low mountains from about 30 units out. */
const FLAT = 11.5;
export function terrainHeight(x: number, z: number): number {
  const r = Math.hypot(x, z);
  if (r < FLAT) return 0;
  const t = Math.min((r - FLAT) / 8, 1);
  const roll = (fbm(x * 0.12, z * 0.12) - 0.35) * 1.6 * t;
  const m = Math.max(0, r - 21);
  const ridge = fbm(x * 0.07 + 7, z * 0.07 - 3);
  const mountain = m > 0 ? Math.min(m * 0.38, 10) * (0.35 + ridge * 1.1) : 0;
  return Math.max(-0.05, roll) + mountain;
}

// Map guide palette: ochre dirt, muted olive grass, slate-grey rock.
const DIRT = new THREE.Color('#7a5c3c');
const MUD = new THREE.Color('#5c452e');
const GRASS = new THREE.Color('#687040');
const GRASS_DARK = new THREE.Color('#4f5732');
const ROCK = new THREE.Color('#6c6f72');

function groundGeometry(): THREE.BufferGeometry {
  const size = 150;
  const seg = 190;
  const g = new THREE.PlaneGeometry(size, size, seg, seg).toNonIndexed();
  g.rotateX(-Math.PI / 2);
  const pos = g.getAttribute('position') as THREE.BufferAttribute;
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const z = pos.getZ(i);
    pos.setY(i, terrainHeight(x, z));
  }
  // One colour per facet, for the faceted low-poly look.
  const colors = new Float32Array(pos.count * 3);
  const c = new THREE.Color();
  for (let f = 0; f < pos.count; f += 3) {
    const x = (pos.getX(f) + pos.getX(f + 1) + pos.getX(f + 2)) / 3;
    const z = (pos.getZ(f) + pos.getZ(f + 1) + pos.getZ(f + 2)) / 3;
    const y = (pos.getY(f) + pos.getY(f + 1) + pos.getY(f + 2)) / 3;
    const r = Math.hypot(x, z);
    const n = fbm(x * 0.4, z * 0.4);
    // Dirt in the camp clearing, ragged at the edge, with muddy patches.
    const dirtEdge = FLAT - 1.5 + (n - 0.5) * 4;
    if (r < dirtEdge) c.copy(DIRT).lerp(MUD, n > 0.55 ? 0.8 : n * 0.5);
    else c.copy(GRASS).lerp(GRASS_DARK, Math.min(1, n * 0.9 + y * 0.05));
    if (y > 4.5) c.lerp(ROCK, Math.min(1, (y - 4.5) / 4));
    const shade = 0.92 + hash(x, z) * 0.16;
    c.multiplyScalar(shade);
    for (let k = 0; k < 3; k++) c.toArray(colors, (f + k) * 3);
  }
  g.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  g.computeVertexNormals();
  return g;
}

type Tree = { x: number; z: number; y: number; s: number; rot: number; tone: number };

function placeTrees(): Tree[] {
  const trees: Tree[] = [];
  let seed = 1;
  const rnd = () => {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  };
  for (let tries = 0; tries < 900 && trees.length < 170; tries++) {
    const a = rnd() * Math.PI * 2;
    const r = 9.8 + Math.pow(rnd(), 1.3) * 30;
    const x = Math.cos(a) * r;
    const z = Math.sin(a) * r;
    // Keep the camp and the commanders' platforms clear.
    if (Math.abs(x) < 8.8 && Math.abs(z) < 7.6) continue;
    // Groves: keep trees where the noise says woodland.
    if (r > 14 && fbm(x * 0.09 + 11, z * 0.09) < 0.42) continue;
    if (trees.some((t) => Math.hypot(t.x - x, t.z - z) < 1.6)) continue;
    trees.push({ x, z, y: terrainHeight(x, z), s: 0.8 + rnd() * 0.7, rot: rnd() * Math.PI, tone: rnd() });
  }
  return trees;
}

const TRUNK = new THREE.Color('#5c3f26');
const NEEDLES = ['#3e5f2c', '#4a6a31', '#557438', '#36552a'].map((c) => new THREE.Color(c));
/** Pine tiers, bottom to top: [height above the ground, radius, cone height], per unit scale. */
const TIERS: [number, number, number][] = [
  [0.75, 0.78, 1.0],
  [1.3, 0.6, 0.85],
  [1.8, 0.42, 0.7],
];

/** A cone whose rim droops a little below its base, like a pine bough. */
function boughGeometry(): THREE.BufferGeometry {
  const g = new THREE.ConeGeometry(1, 1, 7, 2);
  const p = g.getAttribute('position');
  for (let i = 0; i < p.count; i++) {
    const y = p.getY(i);
    const r = Math.hypot(p.getX(i), p.getZ(i));
    if (y < -0.49) p.setY(i, y - 0.12 * r);
  }
  g.computeVertexNormals();
  return g;
}

/** Layered drooping-cone pines on straight trunks, flat-shaded. */
function Trees({ avoid }: { avoid: [number, number, number][] }) {
  const trees = useMemo(
    () => placeTrees().filter((t) => avoid.every(([x, z, r]) => Math.hypot(t.x - x, t.z - z) > r)),
    [avoid],
  );
  const trunks = useRef<THREE.InstancedMesh>(null);
  const boughs = useRef<THREE.InstancedMesh>(null);
  const trunkGeo = useMemo(() => new THREE.CylinderGeometry(0.09, 0.13, 1, 6), []);
  const boughGeo = useMemo(boughGeometry, []);

  useLayoutEffect(() => {
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const e = new THREE.Euler();
    const p = new THREE.Vector3();
    const sc = new THREE.Vector3();
    const c = new THREE.Color();
    trees.forEach((t, i) => {
      q.setFromEuler(e.set(0, t.rot, 0));
      m.compose(p.set(t.x, t.y + 0.5 * t.s, t.z), q, sc.set(t.s, t.s, t.s));
      trunks.current!.setMatrixAt(i, m);
      trunks.current!.setColorAt(i, TRUNK);
      const base = NEEDLES[Math.floor(t.tone * NEEDLES.length)];
      TIERS.forEach(([h, r, ch], k) => {
        q.setFromEuler(e.set(0, t.rot + k * 0.9, 0));
        m.compose(p.set(t.x, t.y + h * t.s, t.z), q, sc.set(r * t.s, ch * t.s, r * t.s));
        boughs.current!.setMatrixAt(i * 3 + k, m);
        boughs.current!.setColorAt(i * 3 + k, c.copy(base).multiplyScalar(0.92 + k * 0.08));
      });
    });
    for (const im of [trunks.current!, boughs.current!]) {
      im.instanceMatrix.needsUpdate = true;
      if (im.instanceColor) im.instanceColor.needsUpdate = true;
      im.computeBoundingSphere();
    }
  }, [trees]);

  return (
    <>
      <instancedMesh ref={trunks} args={[trunkGeo, undefined, trees.length]} castShadow raycast={() => null}>
        <meshStandardMaterial roughness={0.9} />
      </instancedMesh>
      <instancedMesh ref={boughs} args={[boughGeo, undefined, trees.length * 3]} castShadow raycast={() => null}>
        <meshStandardMaterial roughness={0.88} flatShading />
      </instancedMesh>
    </>
  );
}

type Brick = { p: [number, number, number]; r: number; tilt: number; s: [number, number, number] };

/**
 * Ruins of chamfered stone bricks: a broken arch on two pillars and a low crumbling wall.
 * `x, z, yaw` place each piece; bricks are laid in the piece's own frame.
 */
function ruinBricks(): Brick[] {
  let seed = 7;
  const rnd = () => {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  };
  const out: Brick[] = [];
  const BW = 0.5;
  const BH = 0.26;
  const place = (ox: number, oz: number, yaw: number, lx: number, ly: number, rot = 0, w = BW, tilt = 0) => {
    const c = Math.cos(yaw);
    const sn = Math.sin(yaw);
    const jitter = (rnd() - 0.5) * 0.04;
    out.push({
      p: [ox + lx * c, ly, oz - lx * sn + jitter],
      r: yaw + rot + (rnd() - 0.5) * 0.06,
      tilt,
      s: [w * (0.94 + rnd() * 0.08), BH, 0.34],
    });
  };
  // Arch: two pillars and a half-broken semicircle on top.
  {
    const [ox, oz, yaw] = [-10.6, -5.2, 0.9];
    for (const side of [-1, 1]) {
      for (let row = 0; row < 6; row++) {
        if (side === 1 && row > 4) continue; // one pillar a little lower
        place(ox, oz, yaw, side * 0.95 + (row % 2 ? 0.06 : -0.06), BH / 2 + row * BH);
      }
    }
    const R = 0.95;
    for (let k = 0; k <= 8; k++) {
      if (k >= 6) continue; // broken: the right side of the arch has fallen
      const a = Math.PI - (k / 8) * Math.PI;
      place(ox, oz, yaw, Math.cos(a) * R, 6 * BH + Math.sin(a) * R, 0, 0.42, a - Math.PI / 2);
    }
    // Fallen bricks at the foot.
    for (let k = 0; k < 4; k++) place(ox + 0.4 + rnd() * 0.8, oz + 0.6 + rnd() * 0.6, rnd() * 3, 0, BH / 2, rnd());
  }
  // Low wall, crumbling toward both ends.
  {
    const [ox, oz, yaw] = [10.2, -4.2, -1.25];
    for (let col = -5; col <= 5; col++) {
      const rows = Math.max(1, Math.round(3.4 - Math.abs(col) * 0.45 + (rnd() - 0.5) * 1.2));
      for (let row = 0; row < rows; row++) place(ox, oz, yaw, col * BW + (row % 2) * BW * 0.5, BH / 2 + row * BH);
    }
  }
  return out;
}

const RUIN_STONE = ['#9a958a', '#8b877e', '#a59f92', '#7f7c76'].map((c) => new THREE.Color(c));

function Ruins() {
  const bricks = useMemo(ruinBricks, []);
  const ref = useRef<THREE.InstancedMesh>(null);
  const geo = useMemo(() => new RoundedBoxGeometry(1, 1, 1, 2, 0.12), []);
  useLayoutEffect(() => {
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const e = new THREE.Euler();
    const p = new THREE.Vector3();
    const sc = new THREE.Vector3();
    bricks.forEach((b, i) => {
      q.setFromEuler(e.set(0, b.r, b.tilt, 'YXZ'));
      m.compose(p.set(b.p[0], b.p[1] + terrainHeight(b.p[0], b.p[2]), b.p[2]), q, sc.set(...b.s));
      ref.current!.setMatrixAt(i, m);
      ref.current!.setColorAt(i, RUIN_STONE[i % RUIN_STONE.length]);
    });
    ref.current!.instanceMatrix.needsUpdate = true;
    if (ref.current!.instanceColor) ref.current!.instanceColor.needsUpdate = true;
    ref.current!.computeBoundingSphere();
  }, [bricks]);
  return (
    <instancedMesh ref={ref} args={[geo, undefined, bricks.length]} castShadow receiveShadow raycast={() => null}>
      <meshStandardMaterial roughness={0.9} metalness={0} onUpdate={(mat) => paintTile(mat, 0.5)} />
    </instancedMesh>
  );
}

/** Slate-grey faceted boulders scattered round the clearing. */
function Boulders() {
  const ref = useRef<THREE.InstancedMesh>(null);
  const rocks = useMemo(() => {
    let seed = 3;
    const rnd = () => {
      seed = (seed * 16807) % 2147483647;
      return seed / 2147483647;
    };
    const out: { x: number; z: number; s: number; r: number }[] = [];
    for (let k = 0; k < 40; k++) {
      const a = rnd() * Math.PI * 2;
      const r = 9.6 + rnd() * 9;
      const x = Math.cos(a) * r;
      const z = Math.sin(a) * r;
      if (Math.abs(x) < 8.8 && Math.abs(z) < 7.6) continue;
      out.push({ x, z, s: 0.25 + rnd() * rnd() * 0.9, r: rnd() * 6 });
    }
    return out;
  }, []);
  const geo = useMemo(() => new THREE.DodecahedronGeometry(1, 0), []);
  useLayoutEffect(() => {
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const e = new THREE.Euler();
    const p = new THREE.Vector3();
    const sc = new THREE.Vector3();
    const c = new THREE.Color();
    rocks.forEach((b, i) => {
      q.setFromEuler(e.set(b.r, b.r * 1.7, b.r * 0.6));
      m.compose(p.set(b.x, terrainHeight(b.x, b.z) + b.s * 0.45, b.z), q, sc.set(b.s * 1.2, b.s * 0.8, b.s));
      ref.current!.setMatrixAt(i, m);
      ref.current!.setColorAt(i, c.copy(ROCK).multiplyScalar(0.85 + (i % 4) * 0.08));
    });
    ref.current!.instanceMatrix.needsUpdate = true;
    if (ref.current!.instanceColor) ref.current!.instanceColor.needsUpdate = true;
    ref.current!.computeBoundingSphere();
  }, [rocks]);
  return (
    <instancedMesh ref={ref} args={[geo, undefined, rocks.length]} castShadow receiveShadow raycast={() => null}>
      <meshStandardMaterial roughness={0.95} flatShading />
    </instancedMesh>
  );
}

const RUIN_CLEAR: [number, number, number][] = [
  [-10.6, -5.2, 2.6],
  [10.2, -4.2, 3.4],
];

export function WarRoomTerrain({ y }: { y: number }) {
  const ground = useMemo(groundGeometry, []);
  return (
    <group position-y={y}>
      <mesh geometry={ground} receiveShadow raycast={() => null}>
        <meshStandardMaterial vertexColors roughness={0.96} flatShading />
      </mesh>
      <Trees avoid={RUIN_CLEAR} />
      <Ruins />
      <Boulders />
    </group>
  );
}

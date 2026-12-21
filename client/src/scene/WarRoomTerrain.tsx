import { useLayoutEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';

/**
 * Ground for the War Room (classic) map: trampled dirt under the table and camp, grass
 * further out, a ring of low faceted hills, and low-poly trees. Built in code, no assets.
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

const DIRT = new THREE.Color('#5b4630');
const MUD = new THREE.Color('#463424');
const GRASS = new THREE.Color('#5a6a2e');
const GRASS_DARK = new THREE.Color('#3f4f24');
const ROCK = new THREE.Color('#6d6455');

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

const TRUNK = new THREE.Color('#5a3d24');
const LEAVES = ['#3f6b2a', '#4d7a30', '#5b8236', '#35602a'].map((c) => new THREE.Color(c));

function Trees() {
  const trees = useMemo(placeTrees, []);
  const trunks = useRef<THREE.InstancedMesh>(null);
  const crowns = useRef<THREE.InstancedMesh>(null);
  const tops = useRef<THREE.InstancedMesh>(null);
  const trunkGeo = useMemo(() => new THREE.CylinderGeometry(0.12, 0.18, 1, 5), []);
  const crownGeo = useMemo(() => new THREE.IcosahedronGeometry(0.75, 0), []);

  useLayoutEffect(() => {
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const e = new THREE.Euler();
    const p = new THREE.Vector3();
    const sc = new THREE.Vector3();
    trees.forEach((t, i) => {
      q.setFromEuler(e.set(0, t.rot, 0));
      m.compose(p.set(t.x, t.y + 0.5 * t.s, t.z), q, sc.set(t.s, t.s, t.s));
      trunks.current!.setMatrixAt(i, m);
      trunks.current!.setColorAt(i, TRUNK);
      m.compose(p.set(t.x, t.y + 1.35 * t.s, t.z), q, sc.set(t.s * 1.1, t.s * 1.0, t.s * 1.1));
      crowns.current!.setMatrixAt(i, m);
      crowns.current!.setColorAt(i, LEAVES[Math.floor(t.tone * LEAVES.length)]);
      q.setFromEuler(e.set(0.3, t.rot + 1, 0.2));
      m.compose(p.set(t.x + 0.1 * t.s, t.y + 1.95 * t.s, t.z - 0.05 * t.s), q, sc.set(t.s * 0.7, t.s * 0.75, t.s * 0.7));
      tops.current!.setMatrixAt(i, m);
      tops.current!.setColorAt(i, LEAVES[(Math.floor(t.tone * LEAVES.length) + 1) % LEAVES.length]);
    });
    for (const im of [trunks.current!, crowns.current!, tops.current!]) {
      im.instanceMatrix.needsUpdate = true;
      if (im.instanceColor) im.instanceColor.needsUpdate = true;
      im.computeBoundingSphere();
    }
  }, [trees]);

  return (
    <>
      <instancedMesh ref={trunks} args={[trunkGeo, undefined, trees.length]} castShadow raycast={() => null}>
        <meshStandardMaterial roughness={0.9} flatShading />
      </instancedMesh>
      <instancedMesh ref={crowns} args={[crownGeo, undefined, trees.length]} castShadow raycast={() => null}>
        <meshStandardMaterial roughness={0.85} flatShading />
      </instancedMesh>
      <instancedMesh ref={tops} args={[crownGeo, undefined, trees.length]} castShadow raycast={() => null}>
        <meshStandardMaterial roughness={0.85} flatShading />
      </instancedMesh>
    </>
  );
}

export function WarRoomTerrain({ y }: { y: number }) {
  const ground = useMemo(groundGeometry, []);
  return (
    <group position-y={y}>
      <mesh geometry={ground} receiveShadow raycast={() => null}>
        <meshStandardMaterial vertexColors roughness={0.96} flatShading />
      </mesh>
      <Trees />
    </group>
  );
}

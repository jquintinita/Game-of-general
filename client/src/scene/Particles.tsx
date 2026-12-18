import { useMemo } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { now } from './anim.ts';
import { LOW_QUALITY } from './quality.ts';

/**
 * Pooled GPU point particles. Two pools: additive "glow" (sparks, fireworks) and
 * alpha-blended "soft" (dust, shards, confetti). Emitting writes into a ring buffer,
 * so nothing is allocated per frame.
 */
class Pool {
  readonly n: number;
  readonly geometry = new THREE.BufferGeometry();
  private pos: Float32Array;
  private vel: Float32Array;
  private col: Float32Array;
  private size: Float32Array;
  private baseSize: Float32Array;
  private alpha: Float32Array;
  private shape: Float32Array;
  private life: Float32Array;
  private maxLife: Float32Array;
  private drag: Float32Array;
  private grav: Float32Array;
  private cursor = 0;
  private alive = 0;

  constructor(n: number) {
    this.n = n;
    this.pos = new Float32Array(n * 3);
    this.vel = new Float32Array(n * 3);
    this.col = new Float32Array(n * 3);
    this.size = new Float32Array(n);
    this.baseSize = new Float32Array(n);
    this.alpha = new Float32Array(n);
    this.shape = new Float32Array(n);
    this.life = new Float32Array(n);
    this.maxLife = new Float32Array(n);
    this.drag = new Float32Array(n);
    this.grav = new Float32Array(n);
    const g = this.geometry;
    g.setAttribute('position', new THREE.BufferAttribute(this.pos, 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('color', new THREE.BufferAttribute(this.col, 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('aSize', new THREE.BufferAttribute(this.size, 1).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('aAlpha', new THREE.BufferAttribute(this.alpha, 1).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('aShape', new THREE.BufferAttribute(this.shape, 1).setUsage(THREE.DynamicDrawUsage));
    g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 100);
  }

  emit(
    x: number,
    y: number,
    z: number,
    vx: number,
    vy: number,
    vz: number,
    r: number,
    g: number,
    b: number,
    size: number,
    life: number,
    gravity = -9,
    drag = 1.5,
    square = false,
  ): void {
    const i = this.cursor;
    this.cursor = (i + 1) % this.n;
    const i3 = i * 3;
    this.pos[i3] = x;
    this.pos[i3 + 1] = y;
    this.pos[i3 + 2] = z;
    this.vel[i3] = vx;
    this.vel[i3 + 1] = vy;
    this.vel[i3 + 2] = vz;
    this.col[i3] = r;
    this.col[i3 + 1] = g;
    this.col[i3 + 2] = b;
    this.baseSize[i] = size;
    this.size[i] = size;
    this.alpha[i] = 1;
    this.shape[i] = square ? 1 : 0;
    this.life[i] = life;
    this.maxLife[i] = life;
    this.grav[i] = gravity;
    this.drag[i] = drag;
    this.alive = Math.max(this.alive, 1);
  }

  update(dt: number): void {
    if (!this.alive) return;
    let alive = 0;
    for (let i = 0; i < this.n; i++) {
      if (this.life[i] <= 0) continue;
      this.life[i] -= dt;
      if (this.life[i] <= 0) {
        this.alpha[i] = 0;
        this.size[i] = 0;
        continue;
      }
      alive++;
      const i3 = i * 3;
      const k = Math.max(0, 1 - this.drag[i] * dt);
      this.vel[i3] *= k;
      this.vel[i3 + 1] = this.vel[i3 + 1] * k + this.grav[i] * dt;
      this.vel[i3 + 2] *= k;
      this.pos[i3] += this.vel[i3] * dt;
      this.pos[i3 + 1] += this.vel[i3 + 1] * dt;
      this.pos[i3 + 2] += this.vel[i3 + 2] * dt;
      // Bounce off the board top so shards and confetti settle.
      if (this.pos[i3 + 1] < 0.02) {
        this.pos[i3 + 1] = 0.02;
        this.vel[i3 + 1] *= -0.3;
        this.vel[i3] *= 0.6;
        this.vel[i3 + 2] *= 0.6;
      }
      const f = this.life[i] / this.maxLife[i];
      this.alpha[i] = f < 0.35 ? f / 0.35 : 1;
    }
    this.alive = alive;
    const a = this.geometry.attributes;
    a.position.needsUpdate = true;
    a.color.needsUpdate = true;
    a.aSize.needsUpdate = true;
    a.aAlpha.needsUpdate = true;
    a.aShape.needsUpdate = true;
  }
}

const vertexShader = /* glsl */ `
  attribute float aSize;
  attribute float aAlpha;
  attribute float aShape;
  uniform float uScale;
  varying vec3 vColor;
  varying float vAlpha;
  varying float vShape;
  void main() {
    vColor = color;
    vAlpha = aAlpha;
    vShape = aShape;
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    gl_PointSize = aSize * uScale / max(0.001, -mv.z);
    gl_Position = projectionMatrix * mv;
  }
`;
const fragmentShader = /* glsl */ `
  varying vec3 vColor;
  varying float vAlpha;
  varying float vShape;
  void main() {
    vec2 p = gl_PointCoord - 0.5;
    float a = vShape > 0.5
      ? step(max(abs(p.x), abs(p.y * 1.6)), 0.45)
      : smoothstep(0.5, 0.0, length(p));
    a *= vAlpha;
    if (a < 0.01) discard;
    gl_FragColor = vec4(vColor, a);
    #include <colorspace_fragment>
  }
`;

function makeMaterial(additive: boolean): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    uniforms: { uScale: { value: 400 } },
    vertexShader,
    fragmentShader,
    vertexColors: true,
    transparent: true,
    depthWrite: false,
    blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending,
  });
}

const glow = new Pool(LOW_QUALITY ? 400 : 900);
const soft = new Pool(LOW_QUALITY ? 400 : 900);

// Delayed effect callbacks (e.g. sparks at impact time). Cleared when events snap.
const scheduled: { at: number; fn: () => void }[] = [];
export function schedule(delay: number, fn: () => void): void {
  scheduled.push({ at: now() + delay, fn });
}
export function clearScheduled(): void {
  scheduled.length = 0;
}

const tmp = new THREE.Color();
const rgb = (hex: string): [number, number, number] => {
  tmp.set(hex);
  return [tmp.r, tmp.g, tmp.b];
};
const rand = (a: number, b: number) => a + Math.random() * (b - a);
const CONFETTI = ['#ffd23f', '#ff5964', '#35a7ff', '#6bf178', '#ffffff', '#f49d37'].map(rgb);

/** Effect emitters. Call from event handlers or scheduled callbacks, not every frame. */
export const fx = {
  dust(x: number, z: number): void {
    const count = LOW_QUALITY ? 8 : 16;
    for (let i = 0; i < count; i++) {
      const a = (i / count) * Math.PI * 2;
      const s = rand(0.6, 1.4);
      const c = rand(0.55, 0.7);
      soft.emit(
        x,
        0.06,
        z,
        Math.cos(a) * s,
        rand(0.3, 0.9),
        Math.sin(a) * s,
        c,
        c * 0.9,
        c * 0.7,
        rand(0.12, 0.22),
        rand(0.5, 0.8),
        -0.6,
        3,
      );
    }
  },
  sparks(x: number, y: number, z: number): void {
    const count = LOW_QUALITY ? 40 : 90;
    for (let i = 0; i < count; i++) {
      const u = rand(-1, 1);
      const a = rand(0, Math.PI * 2);
      const r = Math.sqrt(1 - u * u);
      const s = rand(2, 6);
      const hot = Math.random();
      glow.emit(
        x,
        y,
        z,
        Math.cos(a) * r * s,
        u * s + 1.5,
        Math.sin(a) * r * s,
        1,
        0.55 + hot * 0.4,
        0.15 + hot * 0.3,
        rand(0.05, 0.12),
        rand(0.35, 0.8),
        -7,
        2.2,
      );
    }
    // Central flash.
    glow.emit(x, y, z, 0, 0, 0, 1, 0.9, 0.6, 1.6, 0.18, 0, 0);
  },
  shards(x: number, y: number, z: number, hex: string): void {
    const [r, g, b] = rgb(hex);
    const count = LOW_QUALITY ? 18 : 36;
    for (let i = 0; i < count; i++) {
      const a = rand(0, Math.PI * 2);
      const s = rand(0.8, 2.6);
      const k = rand(0.6, 1.1);
      soft.emit(
        x + rand(-0.15, 0.15),
        y + rand(0, 0.9),
        z + rand(-0.15, 0.15),
        Math.cos(a) * s,
        rand(1, 3.5),
        Math.sin(a) * s,
        r * k,
        g * k,
        b * k,
        rand(0.06, 0.12),
        rand(0.9, 1.4),
        -9,
        1.2,
        true,
      );
    }
  },
  /** A rifle shot: muzzle flash at (x0, y, z0), a tracer streaking to (x1, y, z1), a puff where it hits. */
  shot(x0: number, y: number, z0: number, x1: number, z1: number): void {
    const dx = x1 - x0;
    const dz = z1 - z0;
    const dist = Math.hypot(dx, dz) || 1;
    const speed = 16;
    const vx = (dx / dist) * speed;
    const vz = (dz / dist) * speed;
    const life = dist / speed;
    // Muzzle flash: a bright pop and a few hot sparks thrown forward.
    glow.emit(x0, y, z0, 0, 0, 0, 1, 0.85, 0.45, 0.55, 0.07, 0, 0);
    for (let i = 0; i < (LOW_QUALITY ? 4 : 8); i++)
      glow.emit(
        x0,
        y,
        z0,
        vx * rand(0.08, 0.2) + rand(-0.6, 0.6),
        rand(-0.3, 0.8),
        vz * rand(0.08, 0.2) + rand(-0.6, 0.6),
        1,
        0.7,
        0.25,
        rand(0.04, 0.07),
        rand(0.08, 0.16),
        0,
        1,
      );
    // Tracer: a short streak of glowing points flying together.
    for (let i = 0; i < 5; i++) {
      const back = i * 0.07;
      glow.emit(
        x0 - (dx / dist) * back,
        y,
        z0 - (dz / dist) * back,
        vx,
        0,
        vz,
        1,
        0.9 - i * 0.1,
        0.5 - i * 0.08,
        0.09 - i * 0.012,
        life,
        0,
        0,
      );
    }
    // Puff of smoke at the muzzle, and a small hit spark at the far end.
    soft.emit(x0, y, z0, vx * 0.03, 0.35, vz * 0.03, 0.75, 0.74, 0.7, 0.12, 0.6, -0.3, 2);
    schedule(life, () => {
      for (let i = 0; i < (LOW_QUALITY ? 5 : 10); i++)
        glow.emit(
          x1,
          y,
          z1,
          rand(-1.5, 1.5) - vx * 0.05,
          rand(0, 1.8),
          rand(-1.5, 1.5) - vz * 0.05,
          1,
          0.75,
          0.3,
          rand(0.03, 0.06),
          rand(0.15, 0.3),
          -6,
          2,
        );
    });
  },
  confetti(): void {
    const count = LOW_QUALITY ? 60 : 140;
    for (let i = 0; i < count; i++) {
      const [r, g, b] = CONFETTI[i % CONFETTI.length];
      soft.emit(
        rand(-4.5, 4.5),
        rand(5, 8),
        rand(-4, 4),
        rand(-0.6, 0.6),
        rand(-0.5, 0.5),
        rand(-0.6, 0.6),
        r,
        g,
        b,
        rand(0.05, 0.08),
        rand(3, 5),
        -1.6,
        1.8,
        true,
      );
    }
  },
  firework(x: number, y: number, z: number): void {
    const [r, g, b] = CONFETTI[Math.floor(Math.random() * CONFETTI.length)];
    const count = LOW_QUALITY ? 50 : 110;
    for (let i = 0; i < count; i++) {
      const u = rand(-1, 1);
      const a = rand(0, Math.PI * 2);
      const q = Math.sqrt(1 - u * u);
      const s = rand(2.6, 3.4);
      glow.emit(
        x,
        y,
        z,
        Math.cos(a) * q * s,
        u * s,
        Math.sin(a) * q * s,
        r,
        g,
        b,
        rand(0.1, 0.16),
        rand(1, 1.6),
        -1.5,
        1.4,
      );
    }
  },
};

const glowMat = makeMaterial(true);
const softMat = makeMaterial(false);

/** Renders both pools and runs scheduled effects. */
export function Particles({ celebrate }: { celebrate: boolean }) {
  const size = useThree((s) => s.size);
  const dpr = useThree((s) => s.viewport.dpr);
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  const state = useMemo(() => ({ nextBurst: 0, celebrating: false }), []);

  useFrame((_, delta) => {
    const dt = Math.min(delta, 0.05);
    const t = now();
    for (let i = scheduled.length - 1; i >= 0; i--) {
      if (scheduled[i].at <= t) {
        const fn = scheduled[i].fn;
        scheduled.splice(i, 1);
        fn();
      }
    }
    // Victory: an opening confetti drop, then periodic fireworks over the board.
    if (celebrate && !state.celebrating) {
      state.celebrating = true;
      state.nextBurst = t + 0.6;
      fx.confetti();
    } else if (!celebrate) {
      state.celebrating = false;
    }
    if (state.celebrating && t >= state.nextBurst) {
      state.nextBurst = t + rand(0.5, 1.1);
      fx.firework(rand(-3.5, 3.5), rand(3.5, 5.5), rand(-3, 3));
      if (Math.random() < 0.25) fx.confetti();
    }
    // Pixel scale for point sizes: world size -> screen pixels.
    const scale = (size.height * dpr) / (2 * Math.tan(((camera.fov ?? 50) * Math.PI) / 360));
    glowMat.uniforms.uScale.value = scale;
    softMat.uniforms.uScale.value = scale;
    glow.update(dt);
    soft.update(dt);
  });

  return (
    <>
      <points geometry={soft.geometry} material={softMat} frustumCulled={false} renderOrder={5} />
      <points geometry={glow.geometry} material={glowMat} frustumCulled={false} renderOrder={6} />
    </>
  );
}

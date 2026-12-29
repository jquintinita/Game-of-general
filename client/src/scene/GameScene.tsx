import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Environment, Lightformer, OrbitControls } from '@react-three/drei';
import * as THREE from 'three';
import type { Player } from '@gog/shared';
import { useGame } from '../store.ts';
import { anim, clamp01, easeInOut, now, ZOOM_HOLD, ZOOM_IN, ZOOM_OUT } from './anim.ts';
import { Board } from './Board.tsx';
import { Pieces } from './Pieces.tsx';
import { Commanders, LOBBY_SCALE, LOBBY_SPOT, LOBBY_VIEW } from './Commanders.tsx';
import { Particles } from './Particles.tsx';
import { LOW_QUALITY } from './quality.ts';
import { useViewMode } from './viewMode.ts';
import { loadTheme, type LoadedTheme, type ThemeId } from './themes.ts';
import { tickThemeMaterials } from './themeMaterials.ts';
import { Camp } from './Camp.tsx';
import { PostFX } from './PostFX.tsx';
import { setAmbience } from '../ui/ambience.ts';

// Golden-hour look on every map (Joseph's environment and map guides, 2026-12-22): warm haze with
// exponential horizon fog separating the background from the board, a low warm sun, a cool sky
// fill, a soft rim light, and ACES Filmic tone mapping.
const SKY_TOP = '#D9B58A';
const SKY_HORIZON = '#E9D3A6';
const FOG = '#DCC59E';
const SUN = '#FFD59C';
const SKY_FILL = '#9CB8D4';
const FOG_DENSITY = 0.0075;

/** Procedural gradient dome (no network assets). */
function Sky({ top, horizon, bottom }: { top: string; horizon: string; bottom: string }) {
  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        side: THREE.BackSide,
        depthWrite: false,
        fog: false,
        uniforms: {
          top: { value: new THREE.Color(SKY_TOP) },
          horizon: { value: new THREE.Color(SKY_HORIZON) },
          bottom: { value: new THREE.Color(FOG) },
          dim: { value: 1 },
        },
        vertexShader: /* glsl */ `
          varying vec3 vDir;
          void main() {
            vDir = normalize(position);
            gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
          }
        `,
        fragmentShader: /* glsl */ `
          uniform vec3 top; uniform vec3 horizon; uniform vec3 bottom; uniform float dim;
          varying vec3 vDir;
          void main() {
            float h = vDir.y;
            vec3 c = h > 0.0 ? mix(horizon, top, pow(smoothstep(0.0, 0.6, h), 0.7)) : mix(horizon, bottom, smoothstep(0.0, 0.15, -h));
            gl_FragColor = vec4(c * dim, 1.0);
            #include <colorspace_fragment>
          }
        `,
      }),
    [],
  );
  useEffect(() => {
    material.uniforms.top.value.set(top);
    material.uniforms.horizon.value.set(horizon);
    material.uniforms.bottom.value.set(bottom);
  }, [material, top, horizon, bottom]);
  useFrame(() => {
    material.uniforms.dim.value = 0.6 + 0.4 * anim.light;
  });
  return (
    <mesh material={material} renderOrder={-1} frustumCulled={false}>
      <sphereGeometry args={[90, 32, 16]} />
    </mesh>
  );
}

/** Warm key light with soft shadows, cool rim, hemisphere fill. Intensities follow the mood. */
function Lights({ side, sunAt }: { side: Player | null; sunAt?: [number, number] }) {
  const key = useRef<THREE.DirectionalLight>(null);
  const hemi = useRef<THREE.HemisphereLight>(null);
  useFrame((_, dt) => {
    anim.light += (anim.mood - anim.light) * Math.min(1, dt * 2);
    if (key.current) key.current.intensity = 2.9 * anim.light;
    if (hemi.current) hemi.current.intensity = 0.98 * anim.light;
  });
  // Low sun behind the hills on the viewer's left (about 18 degrees up), so it rims the pieces
  // and throws long soft shadows across the board. Mirrored for player 1, whose view is turned.
  // A map that paints its own sun (Boracay) moves the light there instead. The scenery is turned
  // half a turn for player 0, so Blender (x, y) lands at (-x, y) in the scene.
  const s = side === 1 ? -1 : 1;
  let kx = -15,
    kz = -11;
  if (sunAt) {
    const len = Math.hypot(sunAt[0], sunAt[1]) || 1;
    kx = (-sunAt[0] / len) * 18.6;
    kz = (sunAt[1] / len) * 18.6;
  }
  return (
    <>
      <hemisphereLight ref={hemi} args={[SKY_FILL, '#6E6048', 1]} />
      <ambientLight intensity={0.1} color="#8C7A6B" />
      <directionalLight
        ref={key}
        color={SUN}
        position={[kx * s, 4.6, kz * s]}
        intensity={2.4}
        castShadow={!LOW_QUALITY}
        shadow-mapSize={[2048, 2048]}
        shadow-camera-left={-11}
        shadow-camera-right={11}
        shadow-camera-top={11}
        shadow-camera-bottom={-11}
        shadow-camera-near={1}
        shadow-camera-far={50}
        shadow-bias={-0.0004}
        shadow-normalBias={0.03}
        shadow-radius={5}
      />
      {/* Soft warm fill from the viewer's side so faces facing the camera stay readable. */}
      <directionalLight color={SUN} position={[5 * s, 7, 10 * s]} intensity={0.9} />
      {/* Soft rim from behind on the opposite side to the sun, outlining pieces against the haze. */}
      <directionalLight color="#FFF0DA" position={[-kx * 0.7 * s, 6.5, -Math.abs(kz) * s]} intensity={0.75} />
    </>
  );
}

/** Fight close-up: how far the camera swings round from behind the player, and how steeply it looks down. */
const CLOSE_SWING = 0.85;
const CLOSE_ELEV = 0.6;
/** Height the close-up looks at, about chest level. */
const CLOSE_AIM_Y = 0.55;
/** Close-up distance, and the half width that must stay in view on narrow screens. */
const CLOSE_DIST = 5;
const CLOSE_HALF_WIDTH = 1.35;
const REDUCED_MOTION = window.matchMedia('(prefers-reduced-motion: reduce)');

/**
 * Positions the camera behind the local player (rotated 180° for player 1); watches the player's commander in the lobby.
 * In a game the view is fixed unless the player turns on free view, and it glides back when they
 * turn it off. Fights pull it in for a close-up from either view, then it returns to where it was.
 */
function CameraRig({ side, themed }: { side: Player | null; themed: boolean }) {
  const camera = useThree((s) => s.camera);
  const controls = useThree((s) => s.controls) as unknown as {
    target: THREE.Vector3;
    enabled: boolean;
    update(): void;
  } | null;
  const size = useThree((s) => s.size);
  const aspect = size.width / Math.max(1, size.height);
  const freeCam = useViewMode((s) => s.freeCam);
  const fixed = side !== null && !freeCam;
  const home = useRef(new THREE.Vector3());
  const aim = useRef(new THREE.Vector3());
  const returning = useRef(false);
  // Fight close-up: how far in the camera is (0..1), its close pose and the view it goes back to.
  const close = useRef({
    amount: 0,
    pos: new THREE.Vector3(),
    aim: new THREE.Vector3(),
    fromPos: new THREE.Vector3(),
    fromAim: new THREE.Vector3(),
    wantPos: new THREE.Vector3(),
    wantAim: new THREE.Vector3(),
    look: new THREE.Vector3(),
  });
  // Test hook: `?debug` exposes the camera so automated checks can aim clicks at squares.
  useEffect(() => {
    if (new URLSearchParams(window.location.search).has('debug')) {
      (window as unknown as { __gogCamera: THREE.Camera }).__gogCamera = camera;
    }
  }, [camera]);

  // Fit the 9-wide board (about 10.6 units with frame) into the horizontal field of view.
  // Portrait screens get a steeper, more top-down view so the board fills the tall screen.
  const vfov = ((camera as THREE.PerspectiveCamera).fov * Math.PI) / 180;
  const hfov = 2 * Math.atan(Math.tan(vfov / 2) * aspect);
  const fit = Math.max(11.5, 5.6 / Math.tan(hfov / 2));
  // Landmark themes pull the camera back and lower, aimed past the board, so the landmark
  // on the far side shows above it. Portrait screens stay steeper so the board stays large.
  const portrait = aspect < 1;
  // A phone held sideways is short: closer and steeper, so the squares stay big enough to tap.
  const short = !portrait && size.height <= 500;
  // In a game the classic board backs off a little so the commanders and captured pieces
  // beside the board stay in view.
  const dist = portrait ? fit : themed ? fit * (short ? 1.12 : 1.38) : side !== null ? fit * 1.2 : fit;
  const elev = ((portrait ? (themed ? 54 : 62) : themed ? (short ? 37 : 25) : 47) * Math.PI) / 180;
  const sign = side === 1 ? -1 : 1;
  if (themed && side !== null) {
    aim.current.set(0, portrait ? 0.2 : short ? 0.5 : 1.6, -sign * (portrait ? 0.8 : short ? 0.9 : 3.2));
  } else aim.current.set(0, 0, 0);
  if (side === null) {
    // The lobby: a close view of the player's own commander, with the battlefield behind.
    aim.current.copy(LOBBY_SPOT).setY(LOBBY_SCALE);
    home.current
      .copy(LOBBY_VIEW)
      .setY(LOBBY_VIEW.y - LOBBY_SCALE)
      .multiplyScalar(portrait ? 2 : 1)
      .add(aim.current);
  } else home.current.set(0, Math.sin(elev) * dist, sign * Math.cos(elev) * dist);

  // In the lobby the picture is shifted so the commander stands clear of the panels: on the left
  // of a wide screen, and between the name and the buttons of a tall one.
  const { width, height } = size;
  useEffect(() => {
    if (side !== null) return;
    const cam = camera as THREE.PerspectiveCamera;
    const [x, y] = portrait ? [0, 0.14 * height] : [0.17 * width, (short ? -0.045 : -0.06) * height];
    cam.setViewOffset(width, height, x, y, width, height);
    return () => cam.clearViewOffset();
  }, [camera, side, portrait, short, width, height]);

  useEffect(() => {
    // Snap on side change (new game) and when the controls are ready; each game starts fixed.
    useViewMode.setState({ freeCam: false });
    camera.position.copy(home.current);
    camera.lookAt(aim.current);
    if (controls) {
      controls.target.copy(aim.current);
      controls.update();
    }
    returning.current = false;
    close.current.amount = 0;
  }, [side, controls, camera, side === null && portrait]);

  useEffect(() => {
    // Leaving free view, or resizing while fixed: glide back to the fixed view.
    if (fixed) returning.current = true;
  }, [fixed, dist, elev, themed]);

  const closeDist = Math.max(CLOSE_DIST, CLOSE_HALF_WIDTH / Math.tan(hfov / 2));

  /** Runs the fight close-up. True while it has the camera. */
  const closeUp = (dt: number): boolean => {
    const c = close.current;
    const f = anim.fight;
    const on = !!f && side !== null && !REDUCED_MOTION.matches && now() - f.start < ZOOM_HOLD;
    if (!on && c.amount === 0) return false;
    if (on) {
      // Fights up or down the board are seen from the side, so the near piece doesn't hide the far
      // one; the camera swings toward the middle of the board, clear of the scenery at the edges.
      const swing = Math.abs(f.dz) > Math.abs(f.dx) ? CLOSE_SWING : CLOSE_SWING * 0.3;
      const flat = Math.cos(CLOSE_ELEV) * closeDist;
      c.wantAim.set(f.x, CLOSE_AIM_Y, f.z);
      c.wantPos.set(
        f.x + (f.x > 0 ? -1 : 1) * Math.sin(swing) * flat,
        CLOSE_AIM_Y + Math.sin(CLOSE_ELEV) * closeDist,
        f.z + sign * Math.cos(swing) * flat,
      );
      if (c.amount === 0) {
        c.fromPos.copy(camera.position);
        c.fromAim.copy(controls ? controls.target : aim.current);
        c.pos.copy(c.wantPos);
        c.aim.copy(c.wantAim);
      } else {
        // A new fight began before the camera was back: drift over to it.
        const k = 1 - Math.exp(-dt * 6);
        c.pos.lerp(c.wantPos, k);
        c.aim.lerp(c.wantAim, k);
      }
    }
    c.amount = clamp01(c.amount + (on ? dt / ZOOM_IN : -dt / ZOOM_OUT));
    const w = easeInOut(c.amount);
    camera.position.lerpVectors(c.fromPos, c.pos, w);
    camera.lookAt(c.look.lerpVectors(c.fromAim, c.aim, w));
    // Dragging must not fight the close-up; free view gets its controls back at the end.
    if (controls) controls.enabled = c.amount === 0 && !fixed;
    return true;
  };

  useFrame((_, dt) => {
    if (closeUp(dt) || !returning.current) return;
    const k = 1 - Math.exp(-dt * 6);
    camera.position.lerp(home.current, k);
    if (controls) {
      controls.target.lerp(aim.current, k);
      camera.lookAt(controls.target);
    } else camera.lookAt(aim.current);
    if (camera.position.distanceToSquared(home.current) < 1e-4) {
      camera.position.copy(home.current);
      if (controls) controls.target.copy(aim.current);
      camera.lookAt(aim.current);
      returning.current = false;
    }
  });

  return (
    <OrbitControls
      makeDefault
      enabled={!fixed && side !== null}
      enablePan={freeCam && side !== null}
      enableDamping
      dampingFactor={0.08}
      minDistance={4}
      maxDistance={40}
      minPolarAngle={0.15}
      maxPolarAngle={1.32}
      rotateSpeed={0.6}
      zoomSpeed={0.8}
      panSpeed={0.8}
      screenSpacePanning={false}
    />
  );
}

/** Shakes the whole world briefly on challenge impact (camera stays under OrbitControls). */
function Shaker({ children }: { children: ReactNode }) {
  const ref = useRef<THREE.Group>(null);
  useFrame(() => {
    const g = ref.current;
    if (!g) return;
    const e = now() - anim.shakeStart;
    if (e >= 0 && e < anim.shakeDur) {
      const a = anim.shakeAmp * (1 - e / anim.shakeDur);
      g.position.set(Math.sin(e * 93) * a, Math.cos(e * 71) * a * 0.5, Math.sin(e * 117 + 1) * a);
    } else if (g.position.x !== 0 || g.position.y !== 0 || g.position.z !== 0) {
      g.position.set(0, 0, 0);
    }
  });
  return <group ref={ref}>{children}</group>;
}

/** Landmark scenery loader. The landmark is modelled at +Z, so it is turned to sit on the far side. */
function useThemeScenery(): (LoadedTheme & { id: ThemeId }) | null {
  // In a game: the room's map. In the lobby: the one chosen on the profile.
  const lobbyMap = useViewMode((s) => s.lobbyMap);
  const roomMap = useGame((s) => s.view?.map ?? null);
  const theme = roomMap ?? lobbyMap;
  const [loaded, setLoaded] = useState<{ id: ThemeId; theme: LoadedTheme } | null>(null);
  useEffect(() => {
    if (theme === 'classic') return;
    let alive = true;
    loadTheme(theme)
      .then((t) => alive && setLoaded({ id: theme, theme: t }))
      .catch((err) => {
        console.warn('board theme failed to load', err);
        useGame.getState().notify('Could not load that board theme.', 'error');
      });
    return () => {
      alive = false;
    };
  }, [theme]);
  // Background audio follows the map; a landmark's .json may set its loudness.
  const level = loaded?.id === theme ? loaded.theme.look.audioVolume : undefined;
  useEffect(() => setAmbience(theme, level ?? 0.5), [theme, level]);
  return theme !== 'classic' && loaded?.id === theme ? { ...loaded.theme, id: theme } : null;
}

// Floor level around the War Room table (Board's floor disc sits at -FRAME_H + 0.06).
const TABLE_FLOOR_Y = -0.28;

export function World() {
  const side = useGame((s) => s.view?.you ?? null);
  const phase = useGame((s) => s.view?.phase ?? null);
  const won = useGame((s) => !!s.view && s.view.phase === 'finished' && s.view.winner === s.view.you);
  const finished = phase === 'finished';
  const scenery = useThemeScenery();
  const look = scenery?.look;
  const lobbyMap = useViewMode((s) => s.lobbyMap);
  const roomMap = useGame((s) => s.view?.map ?? null);
  const classic = (roomMap ?? lobbyMap) === 'classic';

  useFrame((_, dt) => {
    if (scenery) tickThemeMaterials(Math.min(dt, 0.1));
  });

  useEffect(() => {
    anim.mood = finished ? (won ? 1.12 : 0.55) : 1;
  }, [finished, won]);

  return (
    <>
      <color attach="background" args={[FOG]} />
      {/* Golden haze that thickens with distance, separating the hills from the board. */}
      <fogExp2 attach="fog" args={[FOG, FOG_DENSITY]} />
      <Sky top={SKY_TOP} horizon={SKY_HORIZON} bottom={FOG} />
      <Lights side={side} sunAt={look?.sunAt} />
      {!LOW_QUALITY && (
        // Procedural studio reflections; Lightformers render locally, nothing is fetched.
        <Environment resolution={64} frames={1} environmentIntensity={0.35}>
          <Lightformer form="rect" intensity={2} color="#ffe2b8" position={[0, 6, 4]} scale={[10, 4, 1]} />
          <Lightformer form="rect" intensity={1} color="#ffc9a0" position={[-6, 3, -6]} scale={[6, 3, 1]} />
          <Lightformer form="ring" intensity={1.5} color="#ffb070" position={[6, 4, -2]} scale={3} />
        </Environment>
      )}
      {!(window as any).__film && <CameraRig side={side} themed={!!look} />}
      {!LOW_QUALITY && <PostFX />}
      {scenery && (
        <primitive
          object={scenery.scene}
          rotation-y={side === 1 ? 0 : Math.PI}
          // A board set into the floor needs the scenery's ground just under the lowest square
          // (Board's tileLift goes down to -0.011), or the floor covers some of the squares.
          position-y={look?.board ? -(look.ground ?? -0.3) - 0.03 : 0}
        />
      )}
      {scenery && look?.board && (
        !(window as any).__nocamp && <Camp theme={scenery.id} side={side} scenery={scenery.scene} ground={look.ground ?? -0.3} />
      )}
      {/* The War Room table stands in an army camp too, on the floor around it. */}
      {classic && <Camp theme="classic" side={side} y={TABLE_FLOOR_Y} />}
      <Shaker>
        <Board themed={!!look?.hideTable} inlaid={look?.board ?? null} />
        <Pieces />
        <Commanders />
        <Particles celebrate={won} />
      </Shaker>
    </>
  );
}

/** Full-viewport 3D battlefield. Sits under the UI overlay. */
export function GameScene() {
  return (
    <Canvas
      style={{ position: 'fixed', inset: 0, touchAction: 'none' }}
      shadows={LOW_QUALITY ? false : 'percentage'}
      dpr={LOW_QUALITY ? [1, 1.5] : [1, 2]}
      camera={{ fov: 42, near: 0.1, far: 200, position: [0, 10, 7.5] }}
      gl={{
        antialias: true,
        powerPreference: 'high-performance',
        toneMapping: THREE.ACESFilmicToneMapping,
        toneMappingExposure: 1.0,
      }}
      onPointerMissed={() => {
        const s = useGame.getState();
        if (s.selectedId) s.selectPiece(null);
      }}
    >
      <World />
    </Canvas>
  );
}

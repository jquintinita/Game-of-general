import { useLayoutEffect, useMemo, useRef } from 'react';
import { useFrame, type ThreeEvent } from '@react-three/fiber';
import * as THREE from 'three';
import { COLS, ROWS, homeRows, type Player, type Square } from '@gog/shared';
import { squareToWorld, useGame } from '../store.ts';
import { geo, squareTexture, TEAM_COLOR } from './assets.ts';
import { clickSquare, isClickable, legalTargets } from './interaction.ts';
import { setHover } from './anim.ts';
import { WarRoomTerrain } from './WarRoomTerrain.tsx';
import { paintTile } from './themeMaterials.ts';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';

// Golden-hour diorama board (Joseph's environment guide, 2026-12-22): sage olive and warm cream
// tiles as separate micro-bevelled blocks, inside a terracotta brick curb, on every map.
// Map guide (2026-12-22): warm sandstone squares alternating with ochre dirt squares.
const OLIVE = new THREE.Color('#B48A5C');
const KHAKI = new THREE.Color('#D8C8A2');
/** Deepest that a square may sit below the board's level (see tileLift). */
const TILE_STEP = 0.012;
/**
 * How far a map's floor sits below the board's level. It must clear the lowest squares plus the
 * floor's own bumps (up to 0.02 on Mayon), or the floor covers them.
 */
export const FLOOR_DROP = 0.036;
/**
 * Small per-square height step, so the tiles read as separate hand-laid blocks. It only goes down:
 * the highlights lie a few thousandths above the board's level and must not end up under a square.
 */
function tileLift(x: number, y: number): number {
  const s = Math.sin(x * 12.9898 + y * 78.233) * 43758.5453;
  return -(s - Math.floor(s)) * TILE_STEP;
}
const TILE = 0.94;
const TILE_BEVEL = 0.05; // chunky chamfer that catches the low sun
const BRICK = '#8C4A2E';
const UNKNOWN = new THREE.Color('#2f3440');
const SQUARE_H = 0.12;
const FRAME_W = 0.45;
const FRAME_H = 0.34;

/** Colours for a board set into the floor (landmark themes); null for the wooden table. */
export type InlaidBoard = { light: string; dark: string; line: string; corner?: string } | null;


let tileGeo: THREE.BufferGeometry | null = null;
function tileGeometry() {
  return (tileGeo ??= new RoundedBoxGeometry(TILE, SQUARE_H, TILE, 2, TILE_BEVEL));
}

/** 72 board squares in one instanced draw call, tinted per phase. */
function Squares({ inlaid }: { inlaid: InlaidBoard }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const hoverRef = useRef<THREE.Mesh>(null);
  const phase = useGame((s) => s.view?.phase ?? null);
  const you = useGame((s) => s.view?.you ?? null);

  useLayoutEffect(() => {
    const mesh = ref.current!;
    const m = new THREE.Matrix4();
    const c = new THREE.Color();
    const mine = you === null ? [] : homeRows(you);
    const theirs = you === null ? [] : homeRows((1 - you) as Player);
    const team = you === null ? null : new THREE.Color(TEAM_COLOR[you]);
    const light = KHAKI;
    const dark = OLIVE;
    const h = SQUARE_H;
    for (let y = 0; y < ROWS; y++) {
      for (let x = 0; x < COLS; x++) {
        const i = y * COLS + x;
        const [wx, , wz] = squareToWorld(x, y);
        m.makeTranslation(wx, -h / 2 + tileLift(x, y), wz);
        mesh.setMatrixAt(i, m);
        c.copy((x + y) % 2 ? light : dark);
        // During setup: warm your home rows, cloak the enemy's as unknown ground.
        if (phase === 'setup' && team) {
          if (mine.includes(y)) c.lerp(team, 0.12).multiplyScalar(1.08);
          else if (theirs.includes(y)) c.lerp(UNKNOWN, 0.6);
        }
        mesh.setColorAt(i, c);
      }
    }
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    mesh.computeBoundingSphere();
  }, [phase, you, inlaid]);

  const squareOf = (e: ThreeEvent<PointerEvent | MouseEvent>): Square | null => {
    if (e.instanceId === undefined) return null;
    return { x: e.instanceId % COLS, y: Math.floor(e.instanceId / COLS) };
  };

  const onMove = (e: ThreeEvent<PointerEvent>) => {
    const sq = squareOf(e);
    const h = hoverRef.current!;
    if (!sq) return;
    const can = isClickable(sq.x, sq.y);
    const [wx, , wz] = squareToWorld(sq.x, sq.y);
    h.position.set(wx, 0.006, wz);
    h.visible = can;
    setHover('board', can);
  };
  const onOut = () => {
    hoverRef.current!.visible = false;
    setHover('board', false);
  };
  const onClick = (e: ThreeEvent<MouseEvent>) => {
    if (e.delta > 8) return; // a drag of the camera, not a click
    e.stopPropagation();
    const sq = squareOf(e);
    if (sq) clickSquare(sq.x, sq.y);
  };

  return (
    <>
      <instancedMesh
        ref={ref}
        args={[undefined, undefined, COLS * ROWS]}
        receiveShadow
        onPointerMove={onMove}
        onPointerOut={onOut}
        onClick={onClick}
      >
        <primitive object={tileGeometry()} attach="geometry" />
        <meshStandardMaterial roughness={0.85} metalness={0} onUpdate={(m) => paintTile(m, TILE / 2)} />
      </instancedMesh>
      <mesh ref={hoverRef} geometry={geo.flat()} visible={false} raycast={() => null} scale={0.96}>
        <meshBasicMaterial color="#fff6d8" transparent opacity={0.18} depthWrite={false} />
      </mesh>
    </>
  );
}

/** Legal move markers, setup selection, last move trail. Purely visual (not raycast). */
function Markers() {
  const view = useGame((s) => s.view);
  const selectedId = useGame((s) => s.selectedId);
  const selectedSquare = useGame((s) => s.selectedSquare);
  const targets = useMemo(() => legalTargets(view, selectedId), [view, selectedId]);
  const enemyAt = (s: Square) => !!view?.pieces.some((p) => p.owner !== view.you && p.x === s.x && p.y === s.y);
  const lm = view?.phase === 'playing' || view?.phase === 'finished' ? view.lastMove : null;

  const moveMat = useMemo(
    () =>
      new THREE.MeshBasicMaterial({
        map: squareTexture(),
        color: '#8dffa8',
        transparent: true,
        depthWrite: false,
        toneMapped: false,
      }),
    [],
  );
  const attackMat = useMemo(
    () =>
      new THREE.MeshBasicMaterial({
        map: squareTexture(),
        color: '#ff5040',
        transparent: true,
        depthWrite: false,
        toneMapped: false,
      }),
    [],
  );
  const selMat = useMemo(
    () =>
      new THREE.MeshBasicMaterial({
        map: squareTexture(),
        color: '#ffd76a',
        transparent: true,
        depthWrite: false,
        toneMapped: false,
      }),
    [],
  );
  const group = useRef<THREE.Group>(null);

  useFrame(({ clock }) => {
    const t = clock.elapsedTime;
    const pulse = 0.5 + 0.5 * Math.sin(t * 5);
    moveMat.opacity = 0.55 + 0.45 * pulse;
    attackMat.opacity = 0.6 + 0.4 * pulse;
    selMat.opacity = 0.7 + 0.3 * pulse;
  });

  return (
    <group ref={group}>
      {targets.map((s) => {
        const [x, , z] = squareToWorld(s.x, s.y);
        return (
          <mesh
            key={`t${s.x},${s.y}`}
            geometry={geo.flat()}
            material={enemyAt(s) ? attackMat : moveMat}
            position={[x, 0.012, z]}
            scale={0.97}
            raycast={() => null}
            renderOrder={2}
          />
        );
      })}
      {view?.phase === 'setup' && selectedSquare && (
        <mesh
          geometry={geo.flat()}
          material={selMat}
          position={[
            squareToWorld(selectedSquare.x, selectedSquare.y)[0],
            0.012,
            squareToWorld(selectedSquare.x, selectedSquare.y)[2],
          ]}
          scale={0.97}
          raycast={() => null}
          renderOrder={2}
        />
      )}
      {lm &&
        [lm.from, lm.to].map((s, i) => {
          const [x, , z] = squareToWorld(s.x, s.y);
          return (
            <mesh key={`lm${i}`} geometry={geo.flat()} position={[x, 0.004, z]} scale={0.96} raycast={() => null}>
              <meshBasicMaterial color="#ffcf70" transparent opacity={i ? 0.22 : 0.12} depthWrite={false} />
            </mesh>
          );
        })}
    </group>
  );
}

/** Dark grout under the tiles plus a terracotta brick curb around the board. */
function BrickCurb() {
  const ref = useRef<THREE.InstancedMesh>(null);
  const bricks = useMemo(() => {
    const out: [number, number, number, number][] = []; // x, z, length, rotated (0/1)
    const halfW = COLS / 2;
    const halfD = ROWS / 2;
    const off = 0.27; // curb centre line outside the tiles
    const L = 1.0;
    // Long sides along x, short sides along z; corners belong to the long sides.
    const nx = COLS + 1;
    for (let i = 0; i < nx; i++) {
      const x = -((nx - 1) * L) / 2 + i * L;
      out.push([x, halfD + off, L, 0], [x, -halfD - off, L, 0]);
    }
    for (let j = 0; j < ROWS; j++) {
      const z = -halfD + 0.5 + j;
      out.push([halfW + off, z, L, 1], [-halfW - off, z, L, 1]);
    }
    return out;
  }, []);
  const brickGeo = useMemo(() => new RoundedBoxGeometry(0.96, 0.3, 0.5, 2, 0.045), []);
  useLayoutEffect(() => {
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const v = new THREE.Vector3();
    const sc = new THREE.Vector3(1, 1, 1);
    const c = new THREE.Color();
    bricks.forEach(([x, z, , rot], i) => {
      q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), rot ? Math.PI / 2 : 0);
      m.compose(v.set(x, 0.04 - 0.15, z), q, sc);
      ref.current!.setMatrixAt(i, m);
      // Slight tone variation so the curb reads as separate bricks.
      const k = Math.sin(i * 12.9898) * 43758.5453;
      c.set(BRICK).multiplyScalar(0.92 + (k - Math.floor(k)) * 0.16);
      ref.current!.setColorAt(i, c);
    });
    ref.current!.instanceMatrix.needsUpdate = true;
    if (ref.current!.instanceColor) ref.current!.instanceColor.needsUpdate = true;
    ref.current!.computeBoundingSphere();
  }, [bricks]);
  return (
    <group>
      <mesh position={[0, -SQUARE_H + 0.01, 0]} receiveShadow raycast={() => null}>
        <boxGeometry args={[COLS + 0.02, 0.02, ROWS + 0.02]} />
        <meshStandardMaterial color="#2e241a" roughness={0.95} />
      </mesh>
      <instancedMesh ref={ref} args={[brickGeo, undefined, bricks.length]} castShadow receiveShadow raycast={() => null}>
        <meshStandardMaterial roughness={0.85} metalness={0} onUpdate={(m) => paintTile(m, 0.48)} />
      </instancedMesh>
      {/* Divider between the two halves. */}
      <mesh position={[0, 0.003, 0]} raycast={() => null}>
        <boxGeometry args={[COLS, 0.006, 0.05]} />
        <meshStandardMaterial color="#efe6c2" emissive="#6a5520" emissiveIntensity={0.4} roughness={0.6} />
      </mesh>
    </group>
  );
}

/** Small team pennant on a pole, swaying. */
function Pennant({ position, color }: { position: [number, number, number]; color: string }) {
  const cloth = useRef<THREE.Mesh>(null);
  const phase = useMemo(() => Math.random() * 6, []);
  useFrame(({ clock }) => {
    if (cloth.current) cloth.current.rotation.y = Math.sin(clock.elapsedTime * 1.7 + phase) * 0.25;
  });
  return (
    <group position={position}>
      <mesh position={[0, 0.9, 0]} castShadow>
        <cylinderGeometry args={[0.025, 0.035, 1.8, 8]} />
        <meshStandardMaterial color="#3b2b1c" roughness={0.7} />
      </mesh>
      <mesh position={[0, 1.8, 0]}>
        <sphereGeometry args={[0.05, 12, 8]} />
        <meshStandardMaterial color="#c9a24a" metalness={0.8} roughness={0.3} />
      </mesh>
      <group ref={cloth} position={[0, 1.55, 0]}>
        <mesh position={[0.28, 0, 0]} castShadow>
          <planeGeometry args={[0.56, 0.34]} />
          <meshStandardMaterial color={color} side={THREE.DoubleSide} roughness={0.8} />
        </mesh>
      </group>
    </group>
  );
}

/** Static diorama: frame, base slab, divider, table, a few props. */
function Diorama({ themed }: { themed: boolean }) {
  const halfW = COLS / 2;
  const halfD = ROWS / 2;
  return (
    <group>
      {/* Base slab under the tiles and curb. */}
      <mesh position={[0, -SQUARE_H - 0.05, 0]} receiveShadow>
        <boxGeometry args={[COLS + 1.2, 0.1, ROWS + 1.2]} />
        <meshStandardMaterial color="#2a2416" roughness={0.9} />
      </mesh>
      {/* Tabletop and props: only on the classic table; landmark themes bring their own ground. */}
      {!themed && (
        <>
          {/* Ground, hills and trees around the War Room table. */}
          <WarRoomTerrain y={-FRAME_H + 0.06} />
          <Pennant position={[-halfW - FRAME_W - 0.5, -FRAME_H + 0.06, halfD - 0.2]} color={TEAM_COLOR[0]} />
          <Pennant position={[halfW + FRAME_W + 0.5, -FRAME_H + 0.06, -halfD + 0.2]} color={TEAM_COLOR[1]} />
        </>
      )}
    </group>
  );
}

export function Board({ themed = false, inlaid = null }: { themed?: boolean; inlaid?: InlaidBoard }) {
  return (
    <group>
      <Squares inlaid={inlaid} />
      <Markers />
      <BrickCurb />
      {!inlaid && <Diorama themed={themed} />}
    </group>
  );
}

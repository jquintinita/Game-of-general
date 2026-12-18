import { useLayoutEffect, useMemo, useRef } from 'react';
import { useFrame, type ThreeEvent } from '@react-three/fiber';
import * as THREE from 'three';
import { COLS, ROWS, homeRows, type Player, type Square } from '@gog/shared';
import { squareToWorld, useGame } from '../store.ts';
import { geo, ringTexture, TEAM_COLOR, woodTexture } from './assets.ts';
import { clickSquare, isClickable, legalTargets } from './interaction.ts';
import { setHover } from './anim.ts';

const OLIVE = new THREE.Color('#6d7b3a');
const KHAKI = new THREE.Color('#b8aa6a');
const UNKNOWN = new THREE.Color('#2f3440');
const SQUARE_H = 0.12;
const FRAME_W = 0.45;
const FRAME_H = 0.34;

/** Colours for a board set into the floor (landmark themes); null for the wooden table. */
export type InlaidBoard = { light: string; dark: string; line: string; corner?: string } | null;

const INLAY_H = 0.02;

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
    const light = inlaid ? new THREE.Color(inlaid.light) : KHAKI;
    const dark = inlaid ? new THREE.Color(inlaid.dark) : OLIVE;
    const h = inlaid ? INLAY_H : SQUARE_H;
    for (let y = 0; y < ROWS; y++) {
      for (let x = 0; x < COLS; x++) {
        const i = y * COLS + x;
        const [wx, , wz] = squareToWorld(x, y);
        m.makeTranslation(wx, -h / 2, wz);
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
        {inlaid ? <boxGeometry args={[1, INLAY_H, 1]} key="inlay" /> : <boxGeometry args={[0.965, SQUARE_H, 0.965]} key="table" />}
        <meshStandardMaterial roughness={0.88} metalness={0.02} />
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
        map: ringTexture(),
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
        map: ringTexture(),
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
        map: ringTexture(),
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
    const s = 0.82 + 0.1 * pulse;
    const g = group.current;
    if (g) for (const child of g.children) if (child.userData.pulse) child.scale.set(s, 1, s);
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
            userData={{ pulse: true }}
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
          userData={{ pulse: true }}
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

/** Painted grid lines and corner marks for a board set into the floor. */
function InlayLines({ inlaid }: { inlaid: NonNullable<InlaidBoard> }) {
  const halfW = COLS / 2;
  const halfD = ROWS / 2;
  const lineMat = useMemo(() => new THREE.MeshStandardMaterial({ color: inlaid.line, roughness: 0.7 }), [inlaid.line]);
  const cornerMat = useMemo(
    () => new THREE.MeshStandardMaterial({ color: inlaid.corner ?? '#e2b43c', roughness: 0.6 }),
    [inlaid.corner],
  );
  const y = 0.003;
  const W = 0.045;
  const bars: [number, number, number, number, THREE.Material][] = [];
  for (let i = 0; i <= COLS; i++) bars.push([i - halfW, 0, i === 0 || i === COLS ? W * 2 : W, ROWS + W * 2, lineMat]);
  for (let j = 0; j <= ROWS; j++) bars.push([0, j - halfD, COLS + W * 2, j === 0 || j === ROWS ? W * 2 : W, lineMat]);
  bars.push([0, 0, COLS, W * 2.2, lineMat]); // the centre line between the two halves
  const o = 0.32; // corner marks just outside the border
  const L = 0.7;
  const T = 0.1;
  for (const [sx, sz] of [[1, 1], [1, -1], [-1, 1], [-1, -1]]) {
    bars.push([sx * (halfW + o), sz * (halfD + o - L / 2 + T / 2), T, L, cornerMat]);
    bars.push([sx * (halfW + o - L / 2 + T / 2), sz * (halfD + o), L, T, cornerMat]);
  }
  return (
    <group>
      {bars.map(([x, z, w, d, mat], i) => (
        <mesh key={i} position={[x, y, z]} material={mat} receiveShadow raycast={() => null}>
          <boxGeometry args={[w, 0.006, d]} />
        </mesh>
      ))}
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
  const wood = woodTexture();
  const halfW = COLS / 2;
  const halfD = ROWS / 2;
  const frameY = FRAME_H / 2 - FRAME_H + 0.06; // frame top sits slightly above the squares
  return (
    <group>
      {/* Base slab: dark gaps between squares read as grid lines. */}
      <mesh position={[0, -SQUARE_H - 0.05, 0]} receiveShadow>
        <boxGeometry args={[COLS, 0.1, ROWS]} />
        <meshStandardMaterial color="#2a2416" roughness={0.9} />
      </mesh>
      {/* Raised wooden frame. */}
      {[1, -1].map((s) => (
        <mesh key={`fz${s}`} position={[0, frameY, s * (halfD + FRAME_W / 2)]} castShadow receiveShadow>
          <boxGeometry args={[COLS + FRAME_W * 2, FRAME_H, FRAME_W]} />
          <meshStandardMaterial map={wood} color="#e2b47e" roughness={0.55} />
        </mesh>
      ))}
      {[1, -1].map((s) => (
        <mesh key={`fx${s}`} position={[s * (halfW + FRAME_W / 2), frameY, 0]} castShadow receiveShadow>
          <boxGeometry args={[FRAME_W, FRAME_H, ROWS]} />
          <meshStandardMaterial map={wood} color="#e2b47e" roughness={0.55} />
        </mesh>
      ))}
      {/* Brass corner caps. */}
      {[
        [1, 1],
        [1, -1],
        [-1, 1],
        [-1, -1],
      ].map(([sx, sz]) => (
        <mesh key={`c${sx}${sz}`} position={[sx * (halfW + FRAME_W / 2), 0.07, sz * (halfD + FRAME_W / 2)]} castShadow>
          <cylinderGeometry args={[0.16, 0.2, 0.08, 16]} />
          <meshStandardMaterial color="#b8913d" metalness={0.85} roughness={0.35} />
        </mesh>
      ))}
      {/* Divider between the two halves. */}
      <mesh position={[0, 0.003, 0]} raycast={() => null}>
        <boxGeometry args={[COLS, 0.006, 0.05]} />
        <meshStandardMaterial color="#e8d9a0" emissive="#6a5520" emissiveIntensity={0.6} roughness={0.5} />
      </mesh>
      {/* Tabletop and props: only on the classic table; landmark themes bring their own ground. */}
      {!themed && (
        <>
      <mesh rotation-x={-Math.PI / 2} position={[0, -FRAME_H + 0.06, 0]} receiveShadow raycast={() => null}>
        <circleGeometry args={[40, 48]} />
        <meshStandardMaterial color="#3a2a1e" roughness={0.92} />
      </mesh>
      {/* Props around the board. */}
      {[
        [-6.1, 2.6, 0.4, 0.5],
        [-6.4, 1.9, -0.3, 0.38],
        [6.3, -2.4, 0.9, 0.5],
        [5.9, -3.2, 0.2, 0.34],
      ].map(([x, z, r, s], i) => (
        <mesh key={`crate${i}`} position={[x, -FRAME_H + 0.06 + s / 2, z]} rotation-y={r} castShadow receiveShadow>
          <boxGeometry args={[s, s, s]} />
          <meshStandardMaterial map={wood} color="#e8c08a" roughness={0.75} />
        </mesh>
      ))}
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
      {inlaid ? <InlayLines inlaid={inlaid} /> : <Diorama themed={themed} />}
    </group>
  );
}

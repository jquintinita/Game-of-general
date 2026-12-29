import { createRoot } from 'react-dom/client';
import { Canvas, advance, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { Rank, randomPlacement, type RoomView, type VisiblePiece, type MapId, type AvatarId } from '@gog/shared';
import { World } from './scene/GameScene.tsx';
import { Overlay } from './ui/Overlay.tsx';
import { useViewMode } from './scene/viewMode.ts';
import { useGame } from './store.ts';
import { anim, type FightStyle } from './scene/anim.ts';
import { sfx } from './ui/sound.ts';
import { SHOTS as OLD, type Shot } from './shots.ts';
import { HL } from './hl.ts';
import { tall } from './portrait.ts';
import { useAccount } from './account.ts';
const SHOTS: Record<string, any> = { ...OLD, ...HL };
import './ui/styles.css';

const W = window as any;
const q = new URLSearchParams(location.search);
const shot: Shot & { rig?: boolean; chat?: boolean } = SHOTS[q.get('shot')!];
W.__film = !shot.rig;
let tOut = 0;
for (const k of Object.keys(sfx) as (keyof typeof sfx)[]) (sfx as any)[k] = (far = false) => W.__sfx.push([tOut, k, !!far]);

let state: any = null;
const Grab = () => { state = useThree(); return null; };
let n = 0;
const base = (): RoomView => ({
  code: 'FILM', version: ++n, isPublic: false, map: shot.map as MapId, you: shot.you ?? 0,
  seats: [
    { name: 'You', avatar: (shot.avatars?.[0] ?? 'army') as AvatarId, connected: true, ready: true },
    { name: 'Rival', avatar: (shot.avatars?.[1] ?? 'navy') as AvatarId, connected: true, ready: true },
  ],
  phase: 'playing', pieces: [], turn: 0, deadline: null, winner: null, endReason: null, lastMove: null,
  drawOfferFrom: null, rematchFrom: null, yourFlagPending: false, moveCount: 0, log: [], chat: [], ranked: false, ratingChange: null,
});
const pieces = (): VisiblePiece[] => {
  if (shot.pieces) return shot.pieces.map((p, i) => ({ id: p[4] ?? `p${i}`, owner: p[0], rank: p[1], x: p[2], y: p[3] }));
  const out: VisiblePiece[] = [];
  for (const o of [0, 1] as const)
    randomPlacement(o).forEach((p, i) => out.push({ id: `${o}-${i}`, owner: o, rank: o === 0 || shot.reveal ? p.rank : null, x: p.x, y: p.y }));
  return out;
};
let seq = 0;
function move(id: string, x: number, y: number, outcome?: 'attacker' | 'defender' | 'split', style?: FightStyle) {
  const v = useGame.getState().view!;
  const p = v.pieces.find((a) => a.id === id)!;
  const d = v.pieces.find((a) => a.x === x && a.y === y && a.owner !== p.owner);
  anim.forceStyle = style ?? null;
  const o = d ? outcome ?? 'attacker' : undefined;
  let ps = v.pieces;
  if (d && o !== 'defender') ps = ps.filter((a) => a !== d);
  if (d && o !== 'attacker') ps = ps.filter((a) => a !== p);
  ps = ps.map((a) => (a === p ? { ...a, x, y } : a));
  const ch = d ? { defenderId: d.id, outcome: o! } : undefined;
  useGame.setState({ prevView: v, selectedId: null, view: { ...v, version: ++n, pieces: ps, turn: (1 - p.owner) as 0 | 1, moveCount: v.moveCount + 1,
    lastMove: { seq: ++seq, player: p.owner, pieceId: id, from: { x: p.x, y: p.y }, to: { x, y }, challenge: ch },
    log: shot.hud || shot.trophies ? [...v.log, { player: p.owner, from: { x: p.x, y: p.y }, to: { x, y }, rank: p.owner === 0 ? p.rank : null, challenge: d ? { outcome: o!, defenderRank: d.owner === 0 ? d.rank : null } : undefined }] : [] } });
}
const api = {
  say: (player: 0 | 1, text: string) => { const v = useGame.getState().view!; useGame.setState({ prevView: v, view: { ...v, version: ++n, chat: [...v.chat, { id: v.chat.length + 1, player, text, at: Date.now() }] } }); },
  move,
  select: (id: string | null) => useGame.setState({ selectedId: id }),
  set: (o: Partial<RoomView>) => { const v = useGame.getState().view!; useGame.setState({ prevView: v, view: { ...v, version: ++n, ...o } }); },
  reveal: (rk: any) => { const v = useGame.getState().view!; useGame.setState({ prevView: v, view: { ...v, version: ++n, pieces: v.pieces.map((p) => (p.id in rk ? { ...p, rank: rk[p.id] } : p)) } }); },
  at: (x: number, y: number) => useGame.getState().view!.pieces.find((p) => p.x === x && p.y === y),
};
useViewMode.setState({ theme: shot.map as MapId, lobbyMap: shot.map as MapId, labels: !!shot.hud });
useAccount.setState({ clientId: 'x', ready: true });
if (shot.avatars) useGame.setState({ avatar: shot.avatars[0] as AvatarId });
useGame.setState({ connected: true, name: 'Player 1', view: shot.lobby ? null : { ...base(), pieces: pieces() } });

createRoot(document.getElementById('root')!).render(
  <>
    <Canvas style={{ position: 'fixed', inset: 0 }} frameloop="never" shadows="percentage" dpr={window.devicePixelRatio}
      camera={{ fov: 42, near: 0.05, far: 200, position: [0, 10, 7.5] }}
      gl={{ antialias: true, preserveDrawingBuffer: true }}>
      <World /><Grab />
    </Canvas>
    <style>{'.loading-screen,.turn-phone,.connection-banner{display:none!important}' + (shot.chat ? '.ui-root>*:not(.bubble){visibility:hidden}.bubble{visibility:visible}' : '')}</style>
    {(shot.hud || shot.lobby || shot.chat) && <Overlay />}
  </>,
);
const settle = async (k = 3) => { for (let i = 0; i < k; i++) await new Promise((r) => W.__rst(r, 0)); };
let fired = 0;
const look = new THREE.Vector3();
const evs = [...(shot.events ?? [])].sort((a, b) => a[0] - b[0]);
W.__shot = { dur: shot.dur };
W.__warm = async () => {
  for (let i = 0; i < 6; i++) { W.__vt += 0.05; advance(W.__vt); await settle(2); }
  W.__virt = true;
  W.__sfx.length = 0;
};
W.__pre = async () => {
  W.__skip = true;
  for (let i = 0; i < Math.round((shot.pre ?? 0) * 30); i++) {
    W.__gt = (W.__gt ?? 0) + 1 / 30; W.__vt += 1 / 30;
    const due = W.__q.filter((e: any) => e.at <= W.__vt); W.__q = W.__q.filter((e: any) => e.at > W.__vt);
    due.forEach((e: any) => e.f());
    let ch = due.length > 0;
    while (fired < evs.length && evs[fired][0] <= W.__gt + 1e-6) { evs[fired++][1](api); ch = true; }
    if (ch) await settle();
    advance(W.__vt);
  }
  W.__skip = false; W.__sfx.length = 0;
};
W.__state = () => state;
/** Moves the film to output time t. draw=false only advances the game. */
W.__frame = async (t: number, draw = true) => {
  const dt = Math.max(0, t - tOut);
  const rate = shot.rate ? shot.rate(t) : 1;
  tOut = t;
  W.__gt = (W.__gt ?? 0) + dt * rate;
  W.__vt += dt * rate;
  const due = W.__q.filter((e: any) => e.at <= W.__vt); W.__q = W.__q.filter((e: any) => e.at > W.__vt);
  due.forEach((e: any) => e.f());
  let ch = due.length > 0;
  while (fired < evs.length && evs[fired][0] <= W.__gt + 1e-6) { evs[fired++][1](api); ch = true; }
  if (ch) await settle();
  if (shot.rig) { advance(W.__vt); return; }
  const c = tall(q.get('shot')!, shot.cam(t / shot.dur, t), t / shot.dur);
  const cam = state.camera as THREE.PerspectiveCamera;
  const a = c.hand ?? 0.012;
  cam.position.set(c.p[0] + a * Math.sin(t * 1.7 + 1), c.p[1] + a * Math.sin(t * 2.3), c.p[2] + a * Math.cos(t * 1.3));
  look.set(...c.l);
  cam.lookAt(look);
  if (c.roll) cam.rotateZ(c.roll);
  if (cam.fov !== c.fov) { cam.fov = c.fov ?? 40; cam.updateProjectionMatrix(); }
  if (!draw) { const r = state.gl.getContext(); void r; }
  advance(W.__vt);
};
W.__jpg = () => state.gl.domElement.toDataURL('image/jpeg', 0.94);
W.__ready = true;
W.__track = () => ((shot as any).track ?? []).map((p: any) => { const v = new THREE.Vector3(...(p as [number, number, number])).project(state.camera); return [(v.x + 1) / 2, (1 - v.y) / 2]; });

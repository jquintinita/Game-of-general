import { Rank as R } from '@gog/shared';
import { SHOTS } from './shots.ts';
const S = SHOTS as any;
type V3 = [number, number, number];
type C = [V3, V3, number, number?];
const ease = (u: number) => { u = Math.max(0, Math.min(1, u)); return u * u * (3 - 2 * u); };
/** Move between two cameras [position, look, fov, roll]. */
const go = (a: C, b: C, e = false) => (u: number) => {
  const k = e ? ease(u) : u, m = (x: number, y: number) => x + (y - x) * k;
  return { p: a[0].map((v, i) => m(v, b[0][i])) as V3, l: a[1].map((v, i) => m(v, b[1][i])) as V3, fov: m(a[2], b[2]), roll: m(a[3] ?? 0, b[3] ?? 0) };
};
const own = [R.Captain, R.Private, R.Major, R.Colonel, R.TwoStarGeneral, R.Sergeant, R.FirstLieutenant, R.Private, R.LieutenantColonel];
const rows = (r0: number[], r1: number[], skip: (x: number, y: number) => boolean = () => false): any[] => {
  const o: any[] = [];
  for (const y of r0) for (let x = 0; x < 9; x++) if (!skip(x, y)) o.push([0, own[(x + y * 4) % 9], x, y]);
  for (const y of r1) for (let x = 0; x < 9; x++) if (!skip(x, y)) o.push([1, null, x, y]);
  return o;
};
const A: [string, string] = ['army', 'navy'];
// Front view of one of our own pieces, standing ahead of its army.
const front = (r: R, map: string, a: C, b: C, dur = 1.6, av = A): any => ({ map, dur, you: 1, avatars: av, pieces: [[0, r, 4, 4, 'A'], ...rows([1, 2], [], (x, y) => (x + y) % 3 === 0)], cam: go(a, b) });
const duelRows = rows([0, 1], [6, 7], (x, y) => y < 2 && x > 1 && x < 7);
export const HL: Record<string, any> = {
  // hook: the General from the front, the Spy walks up behind
  hook: { map: 'mayon', dur: 5.2, avatars: A, pieces: [[1, R.FiveStarGeneral, 4, 4, 'B'], [0, R.Spy, 4, 5, 'A'], ...rows([0], [7])],
    events: [[2.6, (a: any) => a.move('A', 4, 4, 'attacker', 'knife')]],
    cam: go([[0.5, 0.62, 1.5], [-0.05, 0.72, -0.5], 36], [[1.05, 0.72, 0.95], [-0.02, 0.62, -0.62], 36]) },
  rise: { map: 'mayon', dur: 2.0, avatars: A, cam: go([[0, 1.2, 5.6], [0.1, 1.2, -6], 42], [[0, 5.6, 10.6], [0.3, 1.8, -6], 42], true) },
  game: { ...S.hud, map: 'mayon', rig: true, dur: 5.0, events: [[0.3, (a: any) => a.select('A')], [0.9, (a: any) => a.move('A', 4, 4, 'attacker', 'kick')]] },
  game2: { ...S.hud, map: 'boracay', rig: true, dur: 6.0, events: [[0.2, (a: any) => a.select('A')], [0.7, (a: any) => a.move('A', 4, 4, 'attacker', 'box')], [4.6, (a: any) => { const p = a.at(2, 5); if (p) a.move(p.id, 2, 4); }]] },
  m_mayon: { ...S.map_mayon, dur: 1.6 }, m_intramuros: { ...S.map_intramuros, dur: 1.6 }, m_banaue: { ...S.map_banaue, dur: 1.6 },
  m_chocolate: { ...S.map_chocolate_hills, dur: 1.6 }, m_nido: { ...S.g_nido, dur: 2.6 },
  left: { map: 'intramuros', dur: 1.2, you: 1, avatars: A, pieces: [[0, R.FiveStarGeneral, 5, 4, 'A'], ...rows([1, 2], [])], events: [[0, (a: any) => a.move('A', 4, 4)]], cam: go([[1.6, 0.35, -1.9], [0.2, 0.75, -0.4], 36, 0.06], [[1.0, 0.35, -2.1], [0.0, 0.75, -0.4], 36, 0.03]) },
  gen: front(R.FiveStarGeneral, 'intramuros', [[-0.25, 0.75, -2.3], [-0.42, 0.68, -0.5], 32], [[-0.1, 0.72, -2.05], [-0.36, 0.7, -0.5], 32], 2.8),
  genq: front(R.FiveStarGeneral, 'intramuros', [[0.35, 0.62, -1.85], [0.0, 0.8, -0.5], 32], [[-0.15, 0.6, -1.6], [0, 0.84, -0.5], 32], 4.4),
  right: { map: 'banaue', dur: 1.2, you: 1, avatars: A, pieces: [[0, R.Spy, 3, 4, 'A'], ...rows([1, 2], [])], events: [[0, (a: any) => a.move('A', 4, 4)]], cam: go([[-1.6, 0.35, -1.9], [-0.2, 0.75, -0.4], 36, -0.06], [[-1.0, 0.35, -2.1], [0.0, 0.75, -0.4], 36, -0.03]) },
  spy: front(R.Spy, 'banaue', [[0.25, 0.75, -2.3], [0.42, 0.68, -0.5], 32], [[0.1, 0.72, -2.05], [0.36, 0.7, -0.5], 32], 2.8),
  // the Spy's line: General in front, Spy leaning in from behind
  spyq: { map: 'banaue', dur: 4.4, you: 1, avatars: A, pieces: [[0, R.FiveStarGeneral, 4, 4], [0, R.Spy, 3, 3], ...rows([1], [])], cam: go([[0.5, 0.72, -2.0], [-0.25, 0.78, 0], 32], [[0.15, 0.74, -1.5], [-0.5, 0.8, 0.2], 28], true) },
  c_private: front(R.Private, 'el_nido', [[-0.5, 0.7, -2.0], [0, 0.72, -0.5], 34], [[-0.1, 0.7, -1.8], [0, 0.74, -0.5], 34], 1.4),
  c_sergeant: front(R.Sergeant, 'chocolate_hills', [[0.5, 0.7, -2.0], [0, 0.72, -0.5], 34], [[0.1, 0.7, -1.8], [0, 0.74, -0.5], 34], 1.4, ['marines', 'navy']),
  c_colonel: front(R.Colonel, 'boracay', [[-0.5, 0.7, -2.0], [0, 0.72, -0.5], 34], [[-0.1, 0.7, -1.8], [0, 0.74, -0.5], 34], 1.4, ['navy', 'army']),
  c_flag: { ...front(R.Flag, 'rizal_park', [[0.7, 0.85, -2.6], [0, 0.95, -0.5], 36], [[0.2, 0.85, -2.3], [0, 0.98, -0.5], 36], 1.4, ['airforce', 'army']) },
  army: { map: 'el_nido', dur: 3.0, you: 1, avatars: ['army', 'navy'], pieces: rows([0, 1, 2], []).slice(0, 21), cam: go([[-4.6, 0.9, -1.0], [-1.6, 0.7, 2.0], 38], [[0.6, 1.5, -2.4], [0, 0.6, 2.2], 40]) },
  secret: { map: 'intramuros', dur: 4.4, avatars: ['army', 'airforce'], pieces: [...rows([0], [7]), ...[1, 2, 3, 4, 5, 6, 7].map((x) => [1, null, x, 5])], track: [1, 2, 3, 4, 5, 6, 7].map((x) => [x - 4, 1.28, -1.5]),
    cam: go([[-1.9, 0.8, 1.7], [-0.5, 0.75, -1.5], 38], [[0.7, 0.85, 1.3], [0.2, 0.78, -1.5], 38]) },
  r1: { ...S.fight_box, pre: 0.6, map: 'mayon', avatars: A, rate: undefined, pieces: [[0, R.Major, 3, 4, 'A'], [1, R.Sergeant, 4, 4, 'B'], ...duelRows], dur: 2.8, track: [[-1, 1.3, -0.5], [0, 1.3, -0.5]] },
  r2: { ...S.spy, rate: undefined, dur: 3.6, pre: 0.2, pieces: [[0, R.Spy, 3, 4, 'A'], [1, R.Colonel, 4, 4, 'B'], ...duelRows] },
  r3: { ...S.private, map: 'chocolate_hills', rate: undefined, dur: 3.2, pre: 0.4, pieces: [[0, R.Private, 3, 4, 'A'], [1, R.Spy, 4, 4, 'B'], ...duelRows] },
  f_shoot: { ...S.fight_shoot, pre: 0.2, rate: undefined, map: 'el_nido', avatars: ['marines', 'navy'], dur: 2.0, cam: go([[-1.5, 0.7, 1.4], [-0.4, 0.6, -0.5], 38], [[-1.0, 0.6, 1.2], [-0.35, 0.58, -0.5], 36]) },
  f_box: { ...S.fight_box, rate: undefined, pre: 0.8, dur: 2.0 },
  f_kick: { ...S.fight_kick, rate: undefined, pre: 0.8, dur: 2.0 },
  still: { map: 'rizal_park', dur: 3.6, avatars: A, pieces: [[0, R.FiveStarGeneral, 3, 3], [1, null, 4, 5, 'B'], ...rows([], [])], cam: go([[-1.15, 1.02, 1.9], [0.0, 0.72, -1.5], 34], [[-0.95, 0.95, 1.4], [0.02, 0.74, -1.5], 30], true) },
  flag: { ...S.flag_take, avatars: A, rate: undefined, pre: 0.8, dur: 3.2 },
  fo_g: { map: 'mayon', dur: 1.6, avatars: A, you: 1, pieces: [[0, R.FiveStarGeneral, 4, 4], ...rows([1], [])], cam: go([[-0.75, 0.55, -1.5], [0.12, 0.82, -0.5], 32, 0.05], [[-0.65, 0.6, -1.3], [0.1, 0.84, -0.5], 30, 0.03]) },
  fo_s: { map: 'mayon', dur: 1.6, avatars: ['navy', 'army'], you: 1, pieces: [[0, R.Spy, 4, 4], ...rows([1], [])], cam: go([[0.75, 0.55, -1.5], [-0.12, 0.82, -0.5], 32, -0.05], [[0.65, 0.6, -1.3], [-0.1, 0.84, -0.5], 30, -0.03]) },
  clash: { map: 'mayon', dur: 4.0, avatars: A, pieces: [[0, R.FiveStarGeneral, 3, 4, 'A'], [1, R.Spy, 4, 4, 'B'], ...duelRows], events: [[0.2, (a: any) => a.move('A', 4, 4, 'split', 'box')]], cam: go([[-0.3, 0.85, 2.0], [-0.35, 0.62, -0.5], 36], [[-0.35, 0.66, 1.15], [-0.32, 0.6, -0.5], 36]) },
  vs_g: { map: 'mayon', dur: 4.2, avatars: A, you: 1, pieces: [[0, R.FiveStarGeneral, 4, 4], ...rows([1], [])], cam: go([[-0.5, 0.7, -1.9], [0, 0.72, -0.5], 34], [[-0.3, 0.7, -1.75], [0, 0.74, -0.5], 34]) },
  vs_s: { map: 'mayon', dur: 4.2, avatars: ['navy', 'army'], you: 1, pieces: [[0, R.Spy, 4, 4], ...rows([1], [])], cam: go([[0.5, 0.7, -1.9], [0, 0.72, -0.5], 34], [[0.3, 0.7, -1.75], [0, 0.74, -0.5], 34]) },
  end: { ...S.end, map: 'el_nido', dur: 6.0 },
};
(window as any).__nocamp = false;

import { Rank as R } from '@gog/shared';
export type V3 = [number, number, number];
export interface Cam { p: V3; l: V3; fov?: number; roll?: number; hand?: number }
type P = [0 | 1, R | null, number, number, string?];
export interface Shot {
  map: string; dur: number; you?: 0 | 1; avatars?: [string, string]; pieces?: P[]; reveal?: boolean;
  hud?: boolean; lobby?: boolean; trophies?: boolean; pre?: number;
  events?: [number, (a: any) => void][]; rate?: (t: number) => number; cam: (u: number, t: number) => Cam;
}
const ease = (u: number) => { u = Math.max(0, Math.min(1, u)); return u * u * (3 - 2 * u); };
const mix = (a: number, b: number, u: number) => a + (b - a) * u;
const m3 = (a: V3, b: V3, u: number): V3 => [mix(a[0], b[0], u), mix(a[1], b[1], u), mix(a[2], b[2], u)];
/** Straight dolly between two cameras; `e` picks eased or steady speed. */
const dolly = (a: Cam, b: Cam, e = true) => (u: number): Cam => {
  const k = e ? ease(u) : u;
  return { p: m3(a.p, b.p, k), l: m3(a.l, b.l, k), fov: mix(a.fov ?? 40, b.fov ?? 40, k), roll: mix(a.roll ?? 0, b.roll ?? 0, k) };
};
const cut = (at: number, a: (u: number) => Cam, b: (u: number) => Cam, dur: number) => (_: number, t: number) =>
  t < at ? a(t / at) : b((t - at) / (dur - at));
/** Slow motion between a and b (output seconds). */
const slow = (a: number, b: number, k = 0.35) => (t: number) => (t >= a && t < b ? k : 1);

const own = [R.Captain, R.Private, R.Major, R.Colonel, R.TwoStarGeneral, R.Sergeant, R.FirstLieutenant, R.Private, R.LieutenantColonel];
/** Two background armies in their back rows, leaving the fight area open. */
const crowd = (rows0 = [0, 1], rows1 = [6, 7], skip: (x: number, y: number) => boolean = () => false): P[] => {
  const out: P[] = [];
  for (const y of rows0) for (let x = 0; x < 9; x++) if (!skip(x, y) && (x + y * 2) % 5 !== 4) out.push([0, own[(x + y * 4) % 9], x, y]);
  for (const y of rows1) for (let x = 0; x < 9; x++) if (!skip(x, y) && (x + y * 2) % 5 !== 1) out.push([1, null, x, y]);
  return out;
};
const near = (x: number, y: number) => y < 2 && x > 1 && x < 7;
/** A duel along x (side-on to the camera, landmark behind): A at x=3 attacks B at x=4, row 4 (z=-0.5). */
const duel = (a: P, b: P, extra: P[] = []): P[] => [a, b, ...crowd([0, 1], [6, 7], near), ...extra];
const sides: P[] = [[0, R.Private, 0, 3], [0, R.Sergeant, 1, 2], [1, null, 7, 5], [1, null, 8, 4]];

/** A legal 21 a side for the shot that shows the real interface. */
function hudArmy(): P[] {
  const r = [R.FiveStarGeneral, R.Private, R.Spy, R.FourStarGeneral, R.Private, R.Colonel, R.Private, R.Captain, R.Sergeant, R.FirstLieutenant,
    R.ThreeStarGeneral, R.Private, R.Flag, R.Private, R.LieutenantColonel, R.TwoStarGeneral, R.Spy, R.OneStarGeneral, R.Private, R.SecondLieutenant];
  const out: P[] = [[0, R.Major, 4, 3, 'A'], [1, null, 4, 4, 'B']];
  r.forEach((k, i) => { const x = i < 18 ? i % 9 : i === 18 ? 2 : 6; const y = i < 18 ? Math.floor(i / 9) : 2; out.push([0, k, x, y]); out.push([1, null, x, 7 - y]); });
  return out;
}

export const SHOTS: Record<string, Shot> = {
  open_a: { map: 'mayon', dur: 4.2, avatars: ['army', 'navy'],
    cam: dolly({ p: [-4.6, 0.75, -0.6], l: [-1.0, 0.72, 2.3], fov: 36 }, { p: [-0.6, 0.62, -0.5], l: [1.6, 0.66, 2.4], fov: 34 }, false) },
  open_b: { map: 'mayon', dur: 4.2, avatars: ['army', 'navy'],
    cam: dolly({ p: [-7.2, 1.25, 1.4], l: [0, 0.7, -0.6], fov: 38 }, { p: [-5.4, 0.85, 0.5], l: [0, 0.75, -0.4], fov: 34 }) },
  title: { map: 'mayon', dur: 3.6, avatars: ['army', 'navy'],
    cam: dolly({ p: [0, 1.6, 6.6], l: [0.3, 2.0, -6], fov: 42 }, { p: [0, 3.9, 9.6], l: [0.3, 2.5, -6], fov: 42 }) },
  ranks: { map: 'chocolate_hills', dur: 6.6, you: 1, avatars: ['army', 'navy'],
    pieces: [R.Private, R.Sergeant, R.SecondLieutenant, R.Captain, R.Major, R.Colonel, R.OneStarGeneral, R.ThreeStarGeneral, R.FiveStarGeneral].map((r, x) => [0, r, x, 3, `r${x}`] as P),
    cam: (u) => { const k = ease(u * 1.12); const x = mix(-4, 4, k); return { p: [x - 0.7, 0.9, -1.35], l: [x + 0.02, 0.76, 0.5], fov: mix(40, 33, k) }; } },
  secret_a: { map: 'intramuros', dur: 3.6, avatars: ['army', 'airforce'],
    cam: dolly({ p: [-3.6, 0.95, 0.5], l: [-1.4, 0.68, -2.2], fov: 36 }, { p: [0.4, 0.85, 0.35], l: [1.4, 0.68, -2.2], fov: 34 }, false) },
  secret_b: { map: 'intramuros', dur: 4.2, avatars: ['army', 'airforce'],
    pieces: [...crowd([0], [7]), [1, null, 2, 5, 'e0'], [1, null, 3, 5, 'e1'], [1, null, 4, 5, 'e2'], [1, null, 5, 5, 'e3'], [1, null, 6, 5, 'e4']],
    events: [[2.2, (a) => { const v = a.at(2, 5); void v; const rk: Record<string, R> = { e0: R.Spy, e1: R.Colonel, e2: R.FiveStarGeneral, e3: R.Sergeant, e4: R.TwoStarGeneral };
      a.reveal(rk); }]],
    cam: dolly({ p: [-0.9, 0.8, 1.9], l: [0, 0.62, -1.5], fov: 38 }, { p: [-0.2, 0.75, 1.0], l: [0, 0.62, -1.5], fov: 38 }) },
  strike: { map: 'banaue', dur: 3.0, avatars: ['army', 'navy'],
    pieces: [[0, R.Captain, 4, 3, 'A'], [1, null, 4, 5, 'B'], ...crowd([0, 1], [6, 7], near), ...sides],
    events: [[1.7, (a) => a.move('A', 4, 4)]],
    cam: dolly({ p: [-1.5, 0.95, 2.7], l: [0, 0.65, -0.3], fov: 38 }, { p: [-0.95, 0.72, 2.0], l: [0.05, 0.62, -0.8], fov: 34 }) },
  fight_shoot: { map: 'banaue', dur: 3.0, pre: 0.3, avatars: ['army', 'navy'],
    pieces: duel([0, R.Captain, 3, 4, 'A'], [1, null, 4, 4, 'B'], sides), rate: slow(1.75, 2.6, 0.7),
    events: [[0, (a) => a.move('A', 4, 4, 'attacker', 'shoot')]],
    cam: cut(0.98, dolly({ p: [-1.95, 0.85, 0.35], l: [0, 0.6, -0.55], fov: 36 }, { p: [-1.8, 0.8, 0.25], l: [0, 0.6, -0.55], fov: 34 }),
      dolly({ p: [-0.5, 0.7, 1.9], l: [-0.45, 0.58, -0.5], fov: 36 }, { p: [-0.3, 0.6, 1.45], l: [-0.3, 0.5, -0.5], fov: 36, roll: 0.03 }), 3.0) },
  fight_box: { map: 'intramuros', dur: 3.0, pre: 0.45, avatars: ['army', 'airforce'],
    pieces: duel([0, R.Major, 3, 4, 'A'], [1, null, 4, 4, 'B'], sides), rate: slow(1.6, 2.5, 0.7),
    events: [[0, (a) => a.move('A', 4, 4, 'attacker', 'box')]],
    cam: dolly({ p: [0.5, 0.75, 1.55], l: [-0.35, 0.55, -0.5], fov: 34, roll: -0.03 }, { p: [-0.9, 0.6, 1.25], l: [-0.3, 0.52, -0.5], fov: 36, roll: 0.03 }, false) },
  fight_kick: { map: 'rizal_park', dur: 3.0, pre: 0.45, avatars: ['navy', 'army'],
    pieces: duel([0, R.Sergeant, 3, 4, 'A'], [1, null, 4, 4, 'B'], sides), rate: slow(1.6, 2.5, 0.7),
    events: [[0, (a) => a.move('A', 4, 4, 'defender', 'kick')]],
    cam: dolly({ p: [-1.7, 0.45, 0.9], l: [-0.4, 0.62, -0.5], fov: 36 }, { p: [-0.1, 0.5, 1.45], l: [-0.35, 0.55, -0.5], fov: 34 }, false) },
  fight_brawl: { map: 'chocolate_hills', dur: 3.0, pre: 0.45, avatars: ['airforce', 'navy'],
    pieces: duel([0, R.Colonel, 3, 4, 'A'], [1, null, 4, 4, 'B'], sides), rate: slow(1.6, 2.5, 0.7),
    events: [[0, (a) => a.move('A', 4, 4, 'attacker', 'brawl')]],
    cam: dolly({ p: [-0.4, 1.7, 1.5], l: [-0.35, 0.5, -0.5], fov: 36, roll: 0.04 }, { p: [-0.7, 0.65, 1.3], l: [-0.3, 0.52, -0.5], fov: 34 }) },
  commander: { map: 'boracay', dur: 4.2, avatars: ['army', 'navy'], pre: 1.75,
    pieces: duel([0, R.Captain, 3, 4, 'A'], [1, null, 4, 4, 'B'], sides), rate: slow(1.8, 3.9, 0.6),
    events: [[0, (a) => a.move('A', 4, 4, 'attacker', 'shoot')]],
    cam: cut(1.75, dolly({ p: [-3.75, 1.35, 1.55], l: [-5.5, 1.15, 3.75], fov: 38 }, { p: [-3.95, 1.3, 1.8], l: [-5.5, 1.15, 3.75], fov: 36 }),
      dolly({ p: [3.65, 1.3, -2.3], l: [5.75, 1.27, -4.35], fov: 40 }, { p: [3.85, 1.2, -2.55], l: [5.75, 1.25, -4.35], fov: 39 }), 4.2) },
  spy: { map: 'intramuros', dur: 4.2, avatars: ['army', 'navy'],
    pieces: duel([0, R.Spy, 3, 4, 'A'], [1, R.FiveStarGeneral, 4, 4, 'B'], sides), rate: slow(2.75, 3.9, 0.5),
    events: [[0.75, (a) => a.move('A', 4, 4, 'attacker', 'knife')]],
    cam: dolly({ p: [-1.75, 0.8, 1.25], l: [-0.35, 0.62, -0.5], fov: 34 }, { p: [0.35, 0.6, 1.35], l: [-0.25, 0.52, -0.5], fov: 34 }) },
  private: { map: 'banaue', dur: 4.2, avatars: ['army', 'navy'],
    pieces: duel([0, R.Private, 3, 4, 'A'], [1, R.Spy, 4, 4, 'B'], sides), rate: slow(2.75, 3.9, 0.5),
    events: [[0.75, (a) => a.move('A', 4, 4, 'attacker', 'knife')]],
    cam: dolly({ p: [0.75, 0.75, 1.4], l: [-0.4, 0.6, -0.5], fov: 34 }, { p: [-1.2, 0.55, 1.2], l: [-0.25, 0.52, -0.5], fov: 35 }) },
  lobby: { map: 'mayon', dur: 1.8, lobby: true, avatars: ['army', 'navy'],
    cam: (u) => { const a = 0.75 + u * 0.12; return { p: [Math.sin(a) * 9.5, 5.2, Math.cos(a) * 9.5], l: [0, 0.6, 0], fov: 42, hand: 0 }; } },
  hud: { map: 'mayon', dur: 3.0, hud: true, avatars: ['army', 'navy'], pieces: hudArmy(),
    events: [[0.25, (a) => a.select('A')], [0.95, (a) => a.move('A', 4, 4, 'attacker', 'shoot')]],
    cam: () => ({ p: [0, 7.05, 15.0], l: [0, 1.6, -3.2], fov: 42, hand: 0 }) },
  flag_own: { map: 'rizal_park', dur: 2.4, you: 1, avatars: ['army', 'navy'],
    pieces: [[0, R.Flag, 4, 3, 'F'], [0, R.FiveStarGeneral, 3, 3], [0, R.Colonel, 5, 3], [0, R.Private, 2, 3], [0, R.Private, 6, 3], [0, R.Major, 3, 2], [0, R.Captain, 5, 2], ...crowd([0, 1], [])],
    cam: dolly({ p: [-1.9, 0.8, -2.9], l: [-0.1, 1.02, 0.5], fov: 36 }, { p: [-0.7, 0.9, -2.3], l: [-0.1, 1.06, 0.5], fov: 34 }) },
  flag_take: { map: 'rizal_park', dur: 3.0, pre: 0.4, avatars: ['army', 'navy'],
    pieces: duel([0, R.TwoStarGeneral, 3, 4, 'A'], [1, R.Flag, 4, 4, 'B'], sides), rate: slow(1.65, 2.55, 0.7),
    events: [[0, (a) => a.move('A', 4, 4, 'attacker', 'kick')]],
    cam: dolly({ p: [-1.6, 0.9, 1.4], l: [-0.2, 0.66, -0.5], fov: 36 }, { p: [-0.9, 0.6, 1.4], l: [-0.1, 0.62, -0.5], fov: 34 }) },
  victory: { map: 'mayon', dur: 3.0, avatars: ['army', 'navy'], pre: 1.2,
    events: [[0, (a) => a.set({ phase: 'finished', winner: 0, endReason: 'flag-captured' })]],
    cam: cut(1.2, dolly({ p: [-3.0, 1.0, 1.0], l: [-5.4, 1.3, 3.6], fov: 34 }, { p: [-3.2, 1.05, 1.2], l: [-5.4, 1.35, 3.6], fov: 32 }),
      dolly({ p: [-2.6, 1.5, 8.6], l: [0.4, 2.9, -4], fov: 46 }, { p: [-1.4, 2.0, 9.2], l: [0.4, 3.1, -4], fov: 46 }), 3.0) },
  end: { map: 'boracay', dur: 7.2, avatars: ['army', 'navy'],
    cam: dolly({ p: [0, 2.2, 8.6], l: [0, 2.3, -8], fov: 42 }, { p: [0, 4.4, 11.4], l: [0, 2.6, -8], fov: 42 }) },
};
/** One short crane move for each map. */
const mapCam: Record<string, [Cam, Cam]> = {
  mayon: [{ p: [-2.5, 1.8, 8.6], l: [2.2, 2.6, -8], fov: 40 }, { p: [-1.4, 2.6, 9.0], l: [2.6, 3.0, -8], fov: 40 }],
  chocolate_hills: [{ p: [2.2, 5.6, 12.4], l: [0.2, 1.3, -5], fov: 42 }, { p: [0.8, 6.2, 11.6], l: [0.2, 1.3, -5], fov: 42 }],
  banaue: [{ p: [-3.0, 2.0, 8.0], l: [2.0, 2.4, -8], fov: 44 }, { p: [-1.6, 3.2, 8.4], l: [2.4, 3.0, -8], fov: 44 }],
  intramuros: [{ p: [2.6, 3.4, 9.4], l: [-1, 1.8, -6], fov: 42 }, { p: [1.0, 2.2, 8.2], l: [-0.6, 2.2, -6], fov: 42 }],
  rizal_park: [{ p: [-2.0, 1.6, 8.0], l: [0.5, 2.2, -8], fov: 42 }, { p: [-0.6, 2.8, 8.8], l: [0.8, 2.6, -8], fov: 42 }],
  boracay: [{ p: [2.4, 2.8, 9.0], l: [0.5, 1.8, -8], fov: 42 }, { p: [0.8, 2.0, 8.0], l: [0.5, 2.2, -8], fov: 42 }],
};
const av: [string, string][] = [['army', 'navy'], ['marines', 'navy'], ['army', 'marines'], ['army', 'airforce'], ['navy', 'army'], ['airforce', 'marines']];
Object.entries(mapCam).forEach(([m, c], i) => { SHOTS['map_' + m] = { map: m, dur: 1.5, avatars: av[i], cam: dolly(c[0], c[1], false) }; });

// ---- history video ----
SHOTS.g_rise = { map: 'mayon', dur: 5.0, avatars: ['army', 'navy'], cam: dolly({ p: [0, 1.0, 4.6], l: [0.1, 1.0, -6], fov: 42 }, { p: [0, 4.0, 9.8], l: [0.3, 2.4, -6], fov: 42 }) };
SHOTS.g_march = { map: 'intramuros', dur: 2.7, avatars: ['army', 'airforce'], you: 0,
  pieces: [[0, R.Private, 2, 3, 'm0'], [0, R.Sergeant, 3, 3, 'm1'], [0, R.Captain, 4, 3, 'm2'], [0, R.Colonel, 5, 3, 'm3'], [0, R.Private, 6, 3, 'm4'], ...crowd([0, 1], [7])],
  events: [0, 1, 2, 3, 4].map((i) => [0.15 + i * 0.4, (a) => a.move('m' + [2, 1, 3, 0, 4][i], [4, 3, 5, 2, 6][i], 4)]),
  cam: dolly({ p: [-3.4, 0.75, -2.6], l: [0, 0.6, 0.3], fov: 38 }, { p: [-2.2, 0.8, -3.2], l: [0.3, 0.62, 0.2], fov: 38 }, false) };
SHOTS.g_fight1 = { ...SHOTS.fight_box, map: 'mayon', avatars: ['army', 'navy'], dur: 2.4 };
SHOTS.g_fight2 = { ...SHOTS.fight_shoot, map: 'el_nido', avatars: ['marines', 'navy'] };
SHOTS.g_int = { ...SHOTS.map_intramuros, dur: 1.8 };
SHOTS.g_mayon = { ...SHOTS.map_mayon, dur: 1.8 };
SHOTS.g_nido = { map: 'el_nido', dur: 2.6, avatars: ['army', 'marines'], cam: dolly({ p: [-2.6, 2.0, 8.6], l: [1.0, 2.0, -8], fov: 44 }, { p: [-0.8, 3.0, 9.2], l: [1.0, 2.4, -8], fov: 44 }, false) };
SHOTS.g_hud = { ...SHOTS.hud, map: 'el_nido', dur: 3.6 };
SHOTS.g_secret = { ...SHOTS.secret_a, dur: 4.9 };
SHOTS.g_end = { ...SHOTS.end };
if (innerWidth < innerHeight) SHOTS.g_fight2.cam = dolly({ p: [-1.95, 0.85, 0.35], l: [0, 0.6, -0.55], fov: 36 }, { p: [-1.65, 0.78, 0.45], l: [0, 0.58, -0.55], fov: 35 }, false);
if (innerWidth < innerHeight) SHOTS.g_fight2.pre = 0;

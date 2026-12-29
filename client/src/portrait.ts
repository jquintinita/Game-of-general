/** Tall 9:16 framing. h = share of the wide shot's width kept, d = camera distance factor, x/y = shift of the look point (start, end). */
type F = { h?: number; d?: number; x?: number | [number, number]; y?: number | [number, number]; px?: number; py?: number };
export const TALL: Record<string, F> = {
  flood: { h: 0.66, x: [0, -0.9] }, march: { h: 0.55 }, hide: { h: 0.82, x: -0.3 }, spies: { h: 0.8, x: [0, -0.35] }, launch: { h: 0.58 }, versus: { h: 0.82 },
  arbiter: { h: 0.68, x: 0.5 }, machine: { h: 0.8, x: [0, 0.15] }, quiet: { h: 0.55 }, awaken: { h: 0.6 }, legacy: { h: 0.62 },
  g_hud: { h: 0.5, d: 0.92, py: 6, y: -1.2 }, g_fight1: { h: 0.55 }, g_fight2: { h: 0.62, x: -0.2 }, g_march: { h: 0.56 }, g_int: { h: 0.52 }, g_secret: { h: 0.55 },
};
const at = (v: number | [number, number] | undefined, u: number) => (v === undefined ? 0 : typeof v === 'number' ? v : v[0] + (v[1] - v[0]) * u);
export function tall(name: string, c: any, u: number) {
  const asp = innerWidth / innerHeight; if (asp >= 1) return c;
  const f = TALL[name] ?? {}, d = f.d ?? 1, dx = at(f.x, u), dy = at(f.y, u);
  const l = [c.l[0] + dx, c.l[1] + dy, c.l[2]], p = [0, 1, 2].map((i) => c.l[i] + (c.p[i] - c.l[i]) * d); p[0] += f.px ?? 0; p[1] += f.py ?? 0;
  const v = ((c.fov ?? 40) * Math.PI) / 360; return { ...c, p, l, fov: (Math.atan(Math.tan(v) * (16 / 9 / asp) * (f.h ?? 0.5)) * 360) / Math.PI };
}

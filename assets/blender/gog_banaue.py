"""Detailed blocky Banaue Rice Terraces (Ifugao) backdrop for the Game of the Generals board.

Usage:
  blender --background --factory-startup --python gog_banaue.py -- banaue <out_dir> [render] [pieces_dir]
  (or with the bpy module: python gog_banaue.py -- banaue <out_dir>)

Reuses the builder, props and export code of gog_themes.py (same folder) without running its
build loop, so this theme lives in its own file and replaces the older Banaue build. Same
conventions: 1 board square = 1 unit, landmark side is Blender -Y, laid out as seen from the
player's seat (screen right = +x) and mirrored on export. The board is set into the stone floor
of a terrace viewing deck (inlaid squares drawn by the game); the valley lies below the deck.
"""
import os, sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_src = open(os.path.join(_HERE, "gog_themes.py"), encoding="utf-8").read()
_src = _src[: _src.index("\nfor t in (THEMES if")]
exec(compile(_src, os.path.join(_HERE, "gog_themes.py"), "exec"), globals())

# ------------------------------------------------------------------ BANAUE (Ifugao), detailed
VALLEY = G - 6.0           # valley floor, below the deck
ROCK = (0.46, 0.43, 0.38)
ROCK_LT = (0.58, 0.55, 0.49)
ROCK_DK = (0.34, 0.31, 0.27)
MOSS = (0.3, 0.42, 0.17)
WOOD = (0.38, 0.25, 0.14)
WOOD_DK = (0.22, 0.14, 0.08)
WOOD_LT = (0.55, 0.4, 0.22)
THATCH = (0.6, 0.47, 0.24)
THATCH_DK = (0.46, 0.35, 0.17)
MUD = [(0.3, 0.46, 0.15), (0.36, 0.5, 0.17), (0.26, 0.42, 0.13), (0.42, 0.34, 0.2), (0.33, 0.44, 0.17)]
PADDY = {"water": (0.7, 0.8, 0.84), "young": (0.5, 0.78, 0.16), "green": (0.28, 0.6, 0.1),
         "deep": (0.18, 0.44, 0.1), "gold": (0.8, 0.72, 0.24)}

def with_ground(z, fn, *a, **k):
    """Run a prop builder with its ground level moved to z (props read the global G)."""
    global G
    old = G
    G = z
    try:
        fn(*a, **k)
    finally:
        G = old

# ---------------------------------------------------------------- terraces
def terraces(cx, cy, R, steps, dz, z0, seed, stretch=(1.0, 1.0), segs=48, top_r=1.2, forest=True,
             states=None, cap=None, rows=True):
    """Stacked rice terraces following wavy contour lines. Each level: an earth wall, then a flat
    shelf (grass dike along the edge, the paddy, rice rows) up to the next wall. Returns the rings
    as (points, top z) so props can stand on a shelf."""
    r = random.Random(seed)
    harm = [(r.uniform(0.05, 0.12), r.randint(2, 5), r.uniform(0, TAU)) for _ in range(3)]
    states = states or ["water", "water", "young", "green", "green", "deep", "gold"]
    def ring(k):
        t = k / steps
        rr = (R - top_r) * (1 - t) ** 0.9 + top_r
        pts = []
        for i in range(segs):
            th = i * TAU / segs
            q = rr * (1 + sum(a * math.sin(n * th + p) for a, n, p in harm) + 0.012 * math.sin(3 * th + k * 1.7))
            pts.append((cx + q * math.cos(th) * stretch[0], cy + q * math.sin(th) * stretch[1]))
        return pts
    rings = [ring(k) for k in range(steps + 1)]
    out = []
    bm = B.bm
    for k in range(steps):
        a, b = rings[k], rings[k + 1]
        zb, zt = z0 + k * dz, z0 + (k + 1) * dz
        # earth wall with a few stones showing
        lo = [bm.verts.new((x, y, zb - 0.02)) for x, y in a]
        hi = [bm.verts.new((x, y, zt)) for x, y in a]
        walls = [bm.faces.new((lo[i], lo[(i + 1) % segs], hi[(i + 1) % segs], hi[i])) for i in range(segs)]
        B._paint(walls, lambda f: jit(r.choice(MUD), 0.1, r), "matte", 0.06)
        top = k >= steps - (2 if forest else 0)
        st = "deep" if top else r.choice(states)
        col = PADDY[st]
        kind = "water" if st == "water" else "matte"
        def lerp_ring(f):
            return [(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f) for (x0, y0), (x1, y1) in zip(a, b)]
        dike = lerp_ring(0.16)
        bands = [(a, dike, jit(MOSS, 0.1, r), "matte", 0.06)]
        if rows and st not in ("water",) and not top:
            m1 = lerp_ring(0.58)
            dk = tuple(c * 0.82 for c in col)
            bands += [(dike, m1, col, kind, 0.0), (m1, b, dk, kind, 0.0)]
        else:
            bands.append((dike, b, col, kind, 0.0))
        for (pa, pb, c, kd, lift) in bands:
            va = [bm.verts.new((x, y, zt + lift)) for x, y in pa]
            vb = [bm.verts.new((x, y, zt + lift)) for x, y in pb]
            fs = [bm.faces.new((va[i], va[(i + 1) % segs], vb[(i + 1) % segs], vb[i])) for i in range(segs)]
            B._paint(fs, lambda f, c=c: jit(c, 0.05, r), kd, 0.03)
        if st == "water" and not top:  # seedlings dotted in the flooded paddies
            for i in range(0, segs, 6):
                p = lerp_ring(0.55)[i]
                B.box((0.12, 0.12, 0.1), (p[0], p[1], zt + 0.04), (0.42, 0.66, 0.2), jitter=0.1)
        out.append((a, b, zt))
    # cap
    capz = z0 + steps * dz
    c_ = cap or (0.16, 0.36, 0.12)
    v = [bm.verts.new((x, y, capz)) for x, y in rings[-1]]
    B._paint([bm.faces.new(v)], c_, "matte", 0.04)
    if forest:  # forest crown on the summit
        xs = [p[0] for p in rings[-3]]; ys = [p[1] for p in rings[-3]]
        n = int((max(xs) - min(xs)) * 1.2) + 4
        for _ in range(n):
            tx = r.uniform(min(xs) + 0.3, max(xs) - 0.3); ty = r.uniform(min(ys) + 0.3, max(ys) - 0.3)
            hz = z0 + (steps - 2) * dz
            s = r.uniform(0.8, 1.3)
            # faceted low-poly crowns (same random draws as the old boxes, so the layout is unchanged)
            B.blob(0.75 * s, (tx, ty, hz + 0.45 * s), mix(jit((0.12, 0.3, 0.1), 0.15, r), LEAF_TINT, 0.3), scale=(1.1, 1.1, 0.9), subdiv=1,
                   kind=K("leaf"), seed=int(tx * 1000) ^ int(ty * 977), rot_z=r.uniform(0, 1))
            B.blob(0.5 * s, (tx + 0.15, ty, hz + 1.15 * s), mix(jit((0.16, 0.36, 0.12), 0.15, r), LEAF_TINT, 0.3), scale=(1.1, 1.1, 0.9), subdiv=1,
                   kind=K("leaf"), seed=int(tx * 991) ^ int(ty * 1013), rot_z=r.uniform(0, 1))
    return out

def on_shelf(rings, k, th, f=0.6):
    """A point on terrace shelf k at angle th (radians from the hill centre), f across the shelf."""
    a, b, z = rings[k]
    n = len(a)
    i = int(round((th % TAU) / TAU * n)) % n
    return (a[i][0] + (b[i][0] - a[i][0]) * f, a[i][1] + (b[i][1] - a[i][1]) * f, z)

# ---------------------------------------------------------------- deck props
def flagstones(x0, y0, x1, y1, r, z=0.006):
    """Big irregular flagstones on a dark mortar bed, staggered rows of varied widths."""
    B.quad([(x0, y0, G + z - 0.003), (x1, y0, G + z - 0.003), (x1, y1, G + z - 0.003), (x0, y1, G + z - 0.003)], (0.3, 0.27, 0.23))
    y = y0
    row = 0
    while y < y1 - 1e-6:
        h = min(r.uniform(0.75, 1.15), y1 - y)
        x = x0 - (r.uniform(0.2, 0.6) if row % 2 else 0)
        while x < x1 - 1e-6:
            w = r.uniform(0.9, 1.7)
            xa, xb = max(x0, x) + 0.05, min(x1, x + w) - 0.05
            if xb > xa:
                c = jit(mix((0.56, 0.52, 0.45), (0.66, 0.61, 0.52), r.random()), 0.07, r)
                if r.random() < 0.12:
                    c = mix(c, MOSS, 0.25)
                B.quad([(xa, y + 0.05, G + z), (xb, y + 0.05, G + z), (xb, y + h - 0.05, G + z), (xa, y + h - 0.05, G + z)], c)
            x += w
        y += h
        row += 1

def stone_wall(x0, y0, x1, y1, h=1.0, thick=0.8, r=None, cap=True):
    """Dry-stacked fieldstone wall: courses of rough blocks, a mossy flat cap course."""
    r = r or rnd
    L = math.hypot(x1 - x0, y1 - y0); a = math.atan2(y1 - y0, x1 - x0)
    courses = 3
    ch = h / courses
    for row in range(courses):
        x = -L / 2 + (0.25 if row % 2 else 0)
        while x < L / 2 - 0.05:
            w = r.uniform(0.5, 0.95)
            xa, xb = max(-L / 2, x), min(L / 2, x + w)
            c = jit(mix(ROCK, ROCK_DK, r.random() * 0.7), 0.06, r)
            px, py, pz = at((x0 + x1) / 2, (y0 + y1) / 2, a, (xa + xb) / 2, r.uniform(-0.03, 0.03), G + ch * (row + 0.5))
            B.box((xb - xa - 0.04, thick + r.uniform(-0.04, 0.06), ch - 0.03), (px, py, pz), c, rot=(0, 0, a + r.uniform(-0.03, 0.03)), jitter=0.03)
            x += w
    if cap:
        n = max(1, int(L / 1.1))
        for k in range(n):
            t = (k + 0.5) / n
            px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            c = jit(mix(ROCK_LT, MOSS, 0.35 if r.random() < 0.3 else 0.05), 0.05, r)
            B.box((L / n - 0.05, thick + 0.18, 0.18), (px, py, G + h + 0.09), c, rot=(0, 0, a), jitter=0.03)

def stone_pillar(x, y, h=1.6, w=0.95, r=None):
    r = r or rnd
    for k in range(4):
        B.box((w + r.uniform(-0.05, 0.05), w + r.uniform(-0.05, 0.05), h / 4 - 0.03), (x, y, G + h / 8 + k * h / 4),
              jit(mix(ROCK, ROCK_DK, r.random() * 0.6), 0.05, r), rot=(0, 0, r.uniform(-0.06, 0.06)))
    B.box((w + 0.2, w + 0.2, 0.18), (x, y, G + h + 0.09), jit(ROCK_LT, 0.04, r))

def rail_fence(x0, y0, x1, y1, h=1.25, r=None, z=None):
    """Rustic wooden fence: rough posts and two lashed rails."""
    r = r or rnd
    zb = G if z is None else z
    L = math.hypot(x1 - x0, y1 - y0); a = math.atan2(y1 - y0, x1 - x0)
    n = max(1, int(round(L / 1.8)))
    for k in range(n + 1):
        t = k / n
        px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        B.box((0.2, 0.2, h + 0.1), (px, py, zb + (h + 0.1) / 2), jit(WOOD, 0.1, r), rot=(0, 0, a + r.uniform(-0.1, 0.1)))
        B.box((0.24, 0.24, 0.06), (px, py, zb + h + 0.13), WOOD_DK, rot=(0, 0, a))
    for zr in (0.45, h - 0.12):
        for k in range(n):
            t = (k + 0.5) / n
            px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            B.box((L / n + 0.12, 0.12, 0.12), (px, py, zb + zr + r.uniform(-0.03, 0.03)), jit(WOOD_LT, 0.1, r),
                  rot=(r.uniform(-0.03, 0.03), 0, a))

def bale(x, y, a=0.0, s=1.0, r=None, z=None):
    """Ifugao house (bale): four posts with round rat guards, a flared wooden body, a tall steep
    pyramid of layered cogon thatch, and a removable ladder."""
    r = r or rnd
    zb = G if z is None else z
    ph = 1.6 * s
    for dx in (-0.6, 0.6):
        for dy in (-0.6, 0.6):
            B.box((0.24 * s, 0.24 * s, ph), at(x, y, a, dx * s, dy * s, zb + ph / 2), jit(WOOD_DK, 0.08, r), rot=(0, 0, a))
            B.cone(0.36 * s, 0.36 * s, 0.09 * s, at(x, y, a, dx * s, dy * s, zb + ph * 0.72), (0.3, 0.2, 0.11), segs=10)
            B.box((0.4 * s, 0.4 * s, 0.12 * s), at(x, y, a, dx * s, dy * s, zb + 0.06 * s), jit(ROCK, 0.05, r), rot=(0, 0, a))
    for dy in (-0.6, 0.6):  # girders
        B.box((1.65 * s, 0.18 * s, 0.18 * s), at(x, y, a, 0, dy * s, zb + ph + 0.05 * s), WOOD, rot=(0, 0, a))
    B.box((1.85 * s, 1.85 * s, 0.12 * s), at(x, y, a, 0, 0, zb + ph + 0.2 * s), WOOD_LT, rot=(0, 0, a))
    # body flares outward to the eaves
    B.cone(1.0 * s, 1.25 * s, 0.85 * s, (x, y, zb + ph + 0.68 * s), WOOD, segs=4, rot=(0, 0, a + D(45)), jitter=0.04)
    for k in range(3):  # plank lines
        B.cone(1.03 * s + k * 0.08 * s, 1.03 * s + k * 0.08 * s, 0.03 * s, (x, y, zb + ph + 0.4 * s + k * 0.25 * s), WOOD_DK,
               segs=4, rot=(0, 0, a + D(45)))
    B.box((0.42 * s, 0.06, 0.55 * s), at(x, y, a, 0, 0.83 * s, zb + ph + 0.62 * s), (0.06, 0.04, 0.03), rot=(D(-14), 0, a))
    # carved beam ends
    for sx in (-1, 1):
        B.box((0.12 * s, 0.25 * s, 0.12 * s), at(x, y, a, sx * 0.7 * s, 0.98 * s, zb + ph + 0.05 * s), WOOD_LT, rot=(0, 0, a))
    # thatch: skirt, three layered tiers and a ridge cap
    eave = zb + ph + 1.1 * s
    B.cone(2.0 * s, 1.75 * s, 0.35 * s, (x, y, eave), jit(THATCH_DK, 0.05, r), segs=4, rot=(0, 0, a + D(45)), jitter=0.05)
    tiers = [(1.8, 1.25, 1.0), (1.3, 0.75, 1.0), (0.82, 0.08, 1.15)]
    zt = eave + 0.15 * s
    for (r1, r2, hh) in tiers:
        B.cone(r1 * s, r2 * s, hh * s, (x, y, zt + hh * s / 2), jit(THATCH, 0.06, r), segs=4, rot=(0, 0, a + D(45)), jitter=0.06)
        B.cone(r1 * s + 0.05, r1 * s + 0.05, 0.08 * s, (x, y, zt + 0.04), THATCH_DK, segs=4, rot=(0, 0, a + D(45)))
        zt += hh * s * 0.92
    B.box((0.16 * s, 0.16 * s, 0.4 * s), (x, y, zt + 0.1 * s), WOOD_DK)
    for k in range(10):  # thatch tufts
        th = r.uniform(0, TAU)
        B.box((0.3 * s, 0.05, 0.25 * s), (x + 1.45 * s * math.cos(th), y + 1.45 * s * math.sin(th), eave + r.uniform(0.2, 0.6) * s),
              jit(THATCH, 0.1, r), rot=(D(30), 0, th + D(90)))
    # ladder leaning to the door
    for dx in (-0.22, 0.22):
        B.box((0.09 * s, 0.09 * s, 2.0 * s), at(x, y, a, dx * s, 1.45 * s, zb + 0.95 * s), WOOD_LT, rot=(D(-22), 0, a))
    for k in range(5):
        B.box((0.5 * s, 0.07 * s, 0.07 * s), at(x, y, a, 0, (1.75 - k * 0.15) * s, zb + (0.25 + k * 0.36) * s), WOOD, rot=(0, 0, a))

def bulol(x, y, z, a=0.0, s=1.0):
    """Seated bulol rice-guardian carving: knees up, arms crossed over them, flat-topped head."""
    w, dk = (0.33, 0.2, 0.11), (0.2, 0.12, 0.06)
    B.box((0.55 * s, 0.5 * s, 0.12 * s), at(x, y, a, 0, 0, z + 0.06 * s), dk, rot=(0, 0, a))
    for sx in (-1, 1):
        B.box((0.16 * s, 0.38 * s, 0.16 * s), at(x, y, a, sx * 0.12 * s, 0.06 * s, z + 0.2 * s), w, rot=(0, 0, a))   # thighs
        B.box((0.15 * s, 0.15 * s, 0.38 * s), at(x, y, a, sx * 0.12 * s, 0.2 * s, z + 0.32 * s), w, rot=(0, 0, a))    # shins
        B.box((0.11 * s, 0.11 * s, 0.38 * s), at(x, y, a, sx * 0.19 * s, 0.07 * s, z + 0.55 * s), w, rot=(D(-40), 0, a))  # arms
    B.box((0.36 * s, 0.26 * s, 0.5 * s), at(x, y, a, 0, -0.08 * s, z + 0.52 * s), w, rot=(0, 0, a))
    B.box((0.3 * s, 0.28 * s, 0.34 * s), at(x, y, a, 0, -0.06 * s, z + 0.94 * s), w, rot=(0, 0, a))
    B.box((0.34 * s, 0.32 * s, 0.06 * s), at(x, y, a, 0, -0.06 * s, z + 1.13 * s), dk, rot=(0, 0, a))
    for sx in (-1, 1):
        B.box((0.06 * s, 0.03, 0.04 * s), at(x, y, a, sx * 0.07 * s, 0.08 * s, z + 0.98 * s), (0.08, 0.05, 0.03), rot=(0, 0, a))
    B.box((0.05 * s, 0.05, 0.1 * s), at(x, y, a, 0, 0.09 * s, z + 0.92 * s), dk, rot=(0, 0, a))

def basket(x, y, z, s=1.0, r=None):
    """Tall woven rattan basket with dark weave bands."""
    r = r or rnd
    B.cone(0.42 * s, 0.55 * s, 0.75 * s, (x, y, z + 0.375 * s), (0.62, 0.46, 0.24), segs=12, jitter=0.05)
    for k in range(4):
        B.cone(0.45 * s + k * 0.03 * s, 0.45 * s + k * 0.03 * s, 0.05 * s, (x, y, z + (0.12 + k * 0.17) * s), (0.38, 0.26, 0.13), segs=12)
    B.cone(0.58 * s, 0.58 * s, 0.07 * s, (x, y, z + 0.75 * s), (0.45, 0.32, 0.16), segs=12)

def winnow(x, y, z, a, s=1.0):
    """Round winnowing tray (bilao) leaning on the fence."""
    B.cone(0.6 * s, 0.6 * s, 0.06, (x, y, z + 0.6 * s), (0.68, 0.53, 0.29), segs=14, rot=(D(70), 0, a))
    B.cone(0.66 * s, 0.66 * s, 0.05, (x, y, z + 0.6 * s), (0.44, 0.31, 0.15), segs=14, rot=(D(70), 0, a))

def jar(x, y, z, s=1.0):
    """Clay rice-wine jar."""
    prof = [(0.0, 0.2), (0.05, 0.3), (0.25, 0.4), (0.5, 0.38), (0.7, 0.26), (0.78, 0.16), (0.86, 0.19), (0.9, 0.19)]
    rings = [[(x + pr * s * math.cos(i * TAU / 10), y + pr * s * math.sin(i * TAU / 10), z + pz * s) for i in range(10)] for pz, pr in prof]
    B.loft(rings, (0.5, 0.33, 0.2), jitter=0.04)
    B.cone(0.42 * s, 0.42 * s, 0.03, (x, y, z + 0.5 * s), (0.36, 0.22, 0.13), segs=10)

def fern_pot(x, y, z, s=1.0, r=None):
    r = r or rnd
    B.cone(0.36 * s, 0.46 * s, 0.6 * s, (x, y, z + 0.3 * s), (0.66, 0.36, 0.22), segs=10)
    B.cone(0.5 * s, 0.5 * s, 0.09 * s, (x, y, z + 0.6 * s), (0.58, 0.3, 0.18), segs=10)
    for k in range(12):
        th = k * TAU / 12 + r.uniform(-0.2, 0.2)
        el = r.uniform(0.25, 0.75)
        dv = V((math.cos(th) * math.cos(el), math.sin(th) * math.cos(el), math.sin(el)))
        q = dv.to_track_quat("Y", "Z").to_matrix()
        B.box((0.16 * s, 0.85 * s, 0.03), V((x, y, z + 0.62 * s)) + dv * 0.42 * s, jit((0.2, 0.48, 0.14), 0.12, r), mat=q, kind=K("leaf"))

def farmer(x, y, z, a, r):
    shirt = jit(r.choice([(0.62, 0.12, 0.1), (0.85, 0.82, 0.74), (0.18, 0.22, 0.38), (0.55, 0.45, 0.3)]), 0.1, r)
    with_ground(z, person, x, y, a, shirt=shirt, pants=(0.14, 0.12, 0.12), hat="salakot", s=0.62)

def mist(x, y, z, w, d, r, color=(0.97, 0.93, 0.86)):
    """Low bank of valley mist: flattened faceted lumps."""
    for k in range(r.randint(4, 7)):
        rr = r.uniform(0.35, 0.6) * w
        B.cone(rr, rr * 0.7, r.uniform(0.6, 1.2), (x + r.uniform(-w, w), y + r.uniform(-d, d), z + r.uniform(0, 0.5)),
               jit(color, 0.02, r), segs=6, rot=(0, 0, r.uniform(0, 1)), scale=(1.8, 0.7, 1.0), jitter=0.02)

def K(kind):
    """Material kind, falling back to matte where the shared builder doesn't have it yet."""
    return kind if kind in KINDS else "matte"

def rice_tufts(rings, ks, r, every=2, view=6):
    """Clumps of rice plants standing in rows on the paddy shelves (sway in the breeze)."""
    for k in ks:
        a, b, z = rings[k]
        n = len(a)
        for i in range(0, n, every):
            f = r.uniform(0.3, 0.8)
            x = a[i][0] + (b[i][0] - a[i][0]) * f; y = a[i][1] + (b[i][1] - a[i][1]) * f
            if not in_view(x, y, view):
                continue
            h = r.uniform(0.28, 0.42)
            B.box((0.22, 0.22, h), (x, y, z + h / 2), jit((0.36, 0.66, 0.14), 0.15, r), kind=K("leaf"),
                  rot=(r.uniform(-0.15, 0.15), r.uniform(-0.15, 0.15), r.uniform(0, 1)))

def egret(x, y, z, a=0.0):
    w = (0.95, 0.95, 0.92)
    B.box((0.2, 0.42, 0.22), at(x, y, a, 0, 0, z + 0.5), w, rot=(D(-15), 0, a))
    B.box((0.07, 0.07, 0.3), at(x, y, a, 0, -0.2, z + 0.72), w, rot=(D(20), 0, a))
    B.box((0.08, 0.14, 0.08), at(x, y, a, 0, -0.27, z + 0.88), w, rot=(0, 0, a))
    B.box((0.03, 0.16, 0.03), at(x, y, a, 0, -0.4, z + 0.87), (0.9, 0.7, 0.2), rot=(0, 0, a))
    for dx in (-0.05, 0.05):
        B.box((0.03, 0.03, 0.4), at(x, y, a, dx, 0.02, z + 0.2), (0.15, 0.15, 0.12), rot=(0, 0, a))

def stone_steps(rings, k0, k1, th, r):
    """A stone stairway climbing the terrace walls."""
    for k in range(k0, k1):
        x, y, z = on_shelf(rings, k, th, 0.0)
        x2, y2, _ = on_shelf(rings, k, th, 1.0)
        ang = math.atan2(y2 - y, x2 - x)
        for j in range(2):
            B.box((0.55, 0.7, 0.24), at(x, y, ang, -0.15 + j * 0.5, 0, z - 0.24 * (1 - j) + 0.02), jit(ROCK_LT, 0.08, r),
                  rot=(0, 0, ang))

def lusong(x, y, a=0.0):
    """Wooden rice mortar with two pestles."""
    B.cone(0.42, 0.5, 0.7, (x, y, G + 0.35), WOOD, segs=10)
    B.cone(0.3, 0.3, 0.05, (x, y, G + 0.71), (0.12, 0.08, 0.05), segs=10)
    B.box((0.1, 0.1, 1.6), at(x, y, a, 0.12, 0, G + 1.4), WOOD_LT, rot=(0, D(8), a))
    B.box((0.1, 0.1, 1.6), at(x, y, a, 0.75, 0.3, G + 0.8), WOOD_LT, rot=(D(4), D(-22), a))

def bench(x, y, a=0.0):
    B.box((2.0, 0.55, 0.12), (x, y, G + 0.5), WOOD_LT, rot=(0, 0, a))
    for dx in (-0.75, 0.75):
        B.box((0.14, 0.45, 0.45), at(x, y, a, dx, 0, G + 0.22), WOOD, rot=(0, 0, a))

def firewood(x, y, a=0.0, r=None):
    r = r or rnd
    for row in range(3):
        for k in range(4 - row):
            B.cone(0.1, 0.1, 1.1, at(x, y, a, (k - (3 - row) / 2) * 0.21, 0, G + 0.1 + row * 0.18), jit(WOOD, 0.15, r),
                   segs=6, rot=(D(90), 0, a))

def palay_bundles(x, y, z, a, n, r):
    """Bundles of harvested rice hanging to dry."""
    for k in range(n):
        dx = (k - (n - 1) / 2) * 0.32
        B.box((0.05, 0.05, 0.25), at(x, y, a, dx, 0, z - 0.12), (0.45, 0.35, 0.18), rot=(0, 0, a))
        B.box((0.2, 0.2, 0.5), at(x, y, a, dx, 0, z - 0.5), jit((0.85, 0.7, 0.3), 0.08, r), kind=K("leaf"), rot=(0, 0, a))

def woven_cloth(x, y, z, a, w=1.5, h=1.0):
    """Ifugao woven blanket hung over a rail: red, black and white bands."""
    bands = [(0.12, 0.08, 0.07), (0.65, 0.1, 0.08), (0.92, 0.9, 0.82), (0.65, 0.1, 0.08), (0.12, 0.08, 0.07),
             (0.82, 0.6, 0.12), (0.12, 0.08, 0.07), (0.65, 0.1, 0.08), (0.92, 0.9, 0.82), (0.65, 0.1, 0.08), (0.12, 0.08, 0.07)]
    n = len(bands)
    for i, c in enumerate(bands):
        B.box((w, 0.04, h / n + 0.002), at(x, y, a, 0, 0.1, z - (i + 0.5) * h / n), c, kind=K("cloth"), rot=(0, 0, a), jitter=0.02)

def hearth(x, y, r):
    """Small cooking fire in a ring of stones, with a pot."""
    for k in range(7):
        th = k * TAU / 7
        B.box((0.26, 0.22, 0.2), (x + 0.42 * math.cos(th), y + 0.42 * math.sin(th), G + 0.1), jit(ROCK_DK, 0.1, r), rot=(0, 0, th))
    for k in range(3):
        B.box((0.08, 0.08, 0.6), (x, y, G + 0.12), WOOD_DK, rot=(D(80), 0, k * TAU / 3))
    B.cone(0.22, 0.03, 0.55, (x, y, G + 0.4), (1.0, 0.55, 0.12), segs=6, kind=K("flame"))
    B.cone(0.12, 0.02, 0.4, (x + 0.08, y, G + 0.5), (1.0, 0.85, 0.3), segs=5, kind=K("flame"))

def theme_banaue_detail():
    """Golden-hour Banaue: the board set into the flagstone floor of a viewing deck on a terrace
    shoulder, with dry-stone walls, wooden rail fences, a bale on stilts with its ladder, bulol
    carvings, baskets and a jar; below and around, the rice terraces curve along the mountain
    contours down to a valley stream, with a waterfall, terrace huts, farmers in salakot,
    palms and forest, and misty ridges behind."""
    r = random.Random(23)
    # valley floor
    ground(lambda x, y: (0.22, 0.4, 0.14), extent=110, cell=6.0)
    for f in B.bm.faces:  # drop the plain ground to the valley floor
        for v in f.verts:
            v.co.z = VALLEY
    # the deck's shoulder: terraces stepping down from the deck in every direction
    terraces(0, 3, 34, 11, 0.52, VALLEY, 101, stretch=(1.05, 0.95), segs=28, top_r=16.5, forest=False, rows=False,
             cap=(0.3, 0.27, 0.22))
    # deck platform with retaining walls
    DX0, DX1, DY0, DY1 = -12.4, 12.4, -10.2, 17.0
    for (sx, sy, cx_, cy_) in ((DX1 - DX0, 0.6, 0, DY0 - 0.3), (0.6, DY1 - DY0, DX0 - 0.3, (DY0 + DY1) / 2),
                               (0.6, DY1 - DY0, DX1 + 0.3, (DY0 + DY1) / 2)):
        B.box((sx + 0.6, sy, 2.4), (cx_, cy_, G - 1.2), lambda f: jit(mix(ROCK, ROCK_DK, r.random()), 0.06, r), jitter=0.05)
    B.box((DX1 - DX0, DY1 - DY0, 0.1), (0, (DY0 + DY1) / 2, G - 0.06), (0.3, 0.27, 0.22))
    flagstones(DX0, DY0, DX1, DY1, r)
    # low dry-stone side walls and the far edge
    stone_wall(-10.8, 6.0, -10.8, -9.6, h=0.95, r=r)
    stone_wall(10.8, 6.0, 10.8, -9.6, h=0.95, r=r)
    stone_wall(-10.8, -9.7, -3.2, -9.7, h=0.95, r=r)
    stone_wall(3.4, -9.7, 6.0, -9.7, h=0.95, r=r)
    for (px, py) in ((-10.8, -9.7), (-3.0, -9.7), (3.2, -9.7), (10.8, -9.7), (-10.8, -1.8), (10.8, -1.8), (-10.8, 5.6), (10.8, 5.6)):
        stone_pillar(px, py, r=r)
    rail_fence(-3.0, -9.75, 3.2, -9.75, r=r)
    rail_fence(6.0, -9.75, 10.8, -9.75, r=r)
    # fences on the shelves just outside the deck walls
    rail_fence(-13.4, 6.0, -13.4, -11.0, r=r, z=G - 0.52)
    rail_fence(13.4, 6.0, 13.4, -11.0, r=r, z=G - 0.52)
    # deck furniture
    bale(9.4, -6.6, D(-8), s=1.05, r=r)
    basket(-7.6, -9.7, G + 1.13, s=1.15, r=r)
    bulol(-5.4, -9.7, G + 1.13, a=0, s=1.1)
    winnow(1.6, -9.5, G, D(0), s=1.0)
    with_ground(G, banana, -9.4, -8.2, 0.9, r=r)
    fern_pot(-9.6, -6.2, G, s=1.1, r=r)
    jar(9.6, -2.6, G, s=1.1)
    bulol(9.7, -1.0, G + 1.13, a=D(-90), s=1.15)
    fern_pot(9.6, 4.4, G, s=1.2, r=r)
    basket(-9.5, 3.2, G, s=0.8, r=r)
    fern_pot(-9.7, -0.8, G, s=0.9, r=r)
    # village life on the deck
    lusong(-9.0, -3.8)
    bench(-9.6, 1.6, D(90))
    firewood(7.9, -8.9, 0, r=r)
    hearth(7.8, -3.9, r)
    palay_bundles(9.4, -5.5, G + 2.95, D(-8), 4, r)
    woven_cloth(-1.6, -9.75, G + 1.1, 0, w=1.6, h=0.95)
    woven_cloth(8.4, -9.75, G + 1.1, 0, w=1.3, h=0.85)
    # palms and greenery on the shelves beside the deck
    for (x, y, h, ang) in ((-15.2, -3.0, 4.8, D(160)), (-16.5, 3.5, 4.2, D(200)), (15.4, -2.0, 5.2, D(20)), (16.8, 4.0, 4.4, D(-15)),
                           (-17.5, -10.0, 4.6, D(140)), (18.0, -9.0, 4.4, D(40))):
        with_ground(G - 0.52, palm, x, y, h=h, lean=0.25, ang=ang, r=r, s=1.1)
    for (x, y) in ((-14.6, 0.5), (14.8, 1.5), (-15.0, -7.0), (15.2, -6.0)):
        with_ground(G - 0.52, banana, x, y, 1.0, r=r)
    # LEFT: the great amphitheatre of terraces
    left = terraces(-36, -30, 28, 22, 0.46, VALLEY, 201, stretch=(1.1, 1.0), segs=40, top_r=2.0)
    # RIGHT: a steep terraced mountain with a waterfall down its face
    right = terraces(24, -40, 22, 26, 0.5, VALLEY, 202, stretch=(1.0, 1.1), segs=44, top_r=1.8)
    right2 = terraces(40, -14, 15, 16, 0.5, VALLEY, 208, stretch=(1.0, 1.2), segs=36, top_r=1.6)
    # middle distance and back
    mid = terraces(-4, -54, 15, 16, 0.42, VALLEY, 203, stretch=(1.3, 0.8), segs=40, top_r=2.0, rows=False)
    terraces(-18, -72, 20, 20, 0.55, VALLEY, 204, stretch=(1.2, 0.9), segs=28, top_r=2.0, rows=False)
    terraces(26, -70, 18, 20, 0.55, VALLEY, 205, stretch=(1.1, 0.9), segs=28, top_r=2.0, rows=False)
    terraces(-58, -6, 16, 14, 0.5, VALLEY, 206, segs=20, rows=False)
    terraces(56, -6, 16, 14, 0.5, VALLEY, 207, segs=20, rows=False)
    far_ridge(-84, -130, 130, 9, 14, (0.22, 0.42, 0.24), 31, step=10)
    far_ridge(-112, -150, 150, 12, 18, (0.42, 0.54, 0.54), 32, step=12)
    far_ridge(-128, -160, 160, 15, 22, (0.6, 0.66, 0.68), 33, step=14)
    # waterfall: cascades down the right mountain's face into a pool
    th_w = D(146)
    pts = []
    for k in range(25, -1, -1):
        x, y, z = on_shelf(right, k, th_w, 0.05)
        pts.append((x, y, z))
        B.box((1.4, 0.4, 0.64), (x, y, z - 0.3), (0.8, 0.92, 1.0), kind="glow", jitter=0.06, rot=(0, 0, th_w + D(90)))
        B.box((1.7, 0.5, 0.18), (x, y, z - 0.56), (1.0, 1.0, 1.0), kind="glow", jitter=0.03, rot=(0, 0, th_w + D(90)))
        x2, y2, _ = on_shelf(right, k, th_w, 0.6)
        B.box((1.3, math.hypot(x2 - x, y2 - y) + 0.2, 0.04), ((x + x2) / 2, (y + y2) / 2, z + 0.02), (0.55, 0.78, 0.9), kind="water",
              rot=(0, 0, th_w + D(90)), jitter=0.02)
    bx, by, _ = on_shelf(right, 0, th_w, -0.4)
    B.cone(1.8, 1.8, 0.06, (bx, by, VALLEY + 0.03), (0.5, 0.68, 0.74), segs=10, kind="water")
    for k in range(8):
        B.box((0.4, 0.4, 0.3), (bx + r.uniform(-1.6, 1.6), by + r.uniform(-1.6, 1.6), VALLEY + 0.12), jit(ROCK, 0.1, r))
    # stream from the pool across the valley floor
    path = [(bx, by), (bx - 5, by - 2), (-6, -32), (-12, -40), (-16, -50), (-15, -66)]
    for (x0, y0), (x1, y1) in zip(path, path[1:]):
        L = math.hypot(x1 - x0, y1 - y0); ang = math.atan2(y1 - y0, x1 - x0)
        B.box((L + 1.0, 1.4, 0.05), ((x0 + x1) / 2, (y0 + y1) / 2, VALLEY + 0.03), (0.5, 0.68, 0.74), kind="water",
              rot=(0, 0, ang), jitter=0.02)
        for k in range(int(L / 2)):
            t = r.random()
            B.box((0.35, 0.3, 0.2), (x0 + (x1 - x0) * t + r.uniform(-0.9, 0.9), y0 + (y1 - y0) * t + r.uniform(-0.9, 0.9), VALLEY + 0.08),
                  jit(ROCK_LT, 0.1, r))
    # huts, farmers and trees on the terraces
    for (rings, k, th, s) in ((left, 14, D(-20), 0.55), (left, 18, D(-40), 0.5), (left, 8, D(10), 0.6),
                              (right, 15, D(175), 0.55), (right, 20, D(120), 0.5), (right, 9, D(195), 0.6), (right2, 9, D(170), 0.55),
                              (mid, 12, D(80), 0.55), (mid, 6, D(110), 0.6)):
        x, y, z = on_shelf(rings, k, th, 0.55)
        bale(x, y, r.uniform(-0.4, 0.4), s=s, r=r, z=z)
    for (rings, k, th) in ((left, 4, D(-5)), (left, 5, D(5)), (left, 11, D(-15)), (left, 16, D(-30)), (right, 3, D(170)),
                           (right, 6, D(185)), (right, 13, D(130)), (right2, 4, D(180)), (right2, 6, D(200)), (mid, 3, D(70)), (mid, 4, D(95)), (mid, 9, D(120))):
        x, y, z = on_shelf(rings, k, th, 0.6)
        farmer(x, y, z, r.uniform(0, TAU), r)
    for (rings, ks, ths) in ((left, (2, 6, 12, 18), (D(-55), D(25), D(-70))), (right, (2, 8, 16, 21), (D(110), D(200), D(185))), (right2, (3, 8, 12), (D(150), D(215))),
                             (mid, (2, 8, 12), (D(40), D(140)))):
        for k in ks:
            for th in ths:
                x, y, z = on_shelf(rings, k, th, 0.55)
                if not in_view(x, y, 8):
                    continue
                if r.random() < 0.5:
                    with_ground(z, palm, x, y, lean=0.2, r=r, s=0.9)
                else:
                    with_ground(z, tree, x, y, r.uniform(0.8, 1.2), palette=((0.12, 0.32, 0.1), (0.17, 0.4, 0.13)), r=r)
    # rice in rows, egrets in the paddies, a stone stairway and carabao
    rice_tufts(left, range(1, 18, 2), r, every=2)
    rice_tufts(right, range(1, 22, 2), r, every=2)
    rice_tufts(right2, range(1, 13, 2), r, every=2)
    rice_tufts(mid, range(1, 13, 3), r, every=3)
    stone_steps(left, 0, 18, D(15), r)
    for (rings, k, th) in ((left, 3, D(-25)), (left, 7, D(30)), (right, 4, D(160)), (right, 9, D(175)), (mid, 5, D(85)), (right2, 5, D(185))):
        x, y, z = on_shelf(rings, k, th, 0.5)
        egret(x, y, z, r.uniform(0, TAU))
    for (rings, k, th, a) in ((left, 2, D(10), 0.8), (mid, 2, D(100), -0.6)):
        x, y, z = on_shelf(rings, k, th, 0.5)
        with_ground(z, carabao, x, y, a, s=0.8)
    # valley trees and mist
    for k in range(26):
        x = r.uniform(-30, 30); y = r.uniform(-60, -22)
        if math.hypot((x + 4) / 1.3, (y + 54) / 0.8) < 16 or math.hypot(x - 24, y + 40) < 23 or math.hypot(x + 36, y + 30) < 30:
            continue
        with_ground(VALLEY, tree, x, y, r.uniform(1.0, 1.5), palette=((0.1, 0.3, 0.1), (0.15, 0.36, 0.12)), r=r)
    for (x, y, z, w, d) in ((-6, -58, VALLEY + 1.5, 9, 3), (16, -54, VALLEY + 2.2, 8, 3), (-30, -60, VALLEY + 5, 10, 3),
                            (0, -84, VALLEY + 7, 16, 4), (40, -60, VALLEY + 6, 9, 3), (-46, -80, VALLEY + 8, 12, 4)):
        mist(x, y, z, w, d, r)
    for (x, y, z, s_) in ((-28, -86, 16, 2.0), (-6, -100, 21, 1.7), (24, -90, 15, 2.1), (48, -80, 18, 1.6), (-52, -76, 13, 1.5)):
        lowpoly_cloud(x, y, z, s_, r)
    return dict(sky="#93bfd8", fog="#efd6ac", sun="#ffcf8a", fill=0.6, skyLight="#ffe6c4", hideTable=True, mirror=True, audioVolume=0.6,
                board=dict(light="#cfc6b0", dark="#a59a83", line="#f5f0e4", corner="#e0b23a"))

THEMES["banaue"] = theme_banaue_detail

for t in (THEMES if THEME == "all" else [THEME]):
    build(t)

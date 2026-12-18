"""Detailed blocky Rizal Park (Luneta, Manila) backdrop for the Game of the Generals board.

Usage:
  blender --background --factory-startup --python gog_rizal.py -- rizal_park <out_dir> [render] [pieces_dir]
  (or with the bpy module: python gog_rizal.py -- rizal_park <out_dir>)

Reuses the builder, props and export code of gog_themes.py (same folder) without running its
build loop, so this theme lives in its own file. Same conventions: 1 board square = 1 unit,
landmark side is Blender -Y, laid out as seen from the player's seat (screen right = +x) and
mirrored on export. The board is set into the plaza floor (inlaid squares drawn by the game).
"""
import os, sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_src = open(os.path.join(_HERE, "gog_themes.py"), encoding="utf-8").read()
_src = _src[: _src.index("\nfor t in (THEMES if")]
exec(compile(_src, os.path.join(_HERE, "gog_themes.py"), "exec"), globals())

# ------------------------------------------------------------------ RIZAL PARK (Luneta, Manila)
GRANITE = (0.64, 0.62, 0.58)
GRANITE_LT = (0.75, 0.73, 0.69)
BRONZE = (0.3, 0.25, 0.18)
BRONZE_LT = (0.42, 0.34, 0.22)
PAVER = (0.68, 0.62, 0.56)
PAVER_DK = (0.56, 0.5, 0.45)
BRICK = (0.62, 0.36, 0.26)
BLOOMS = [(0.95, 0.35, 0.55), (0.98, 0.82, 0.25), (0.9, 0.2, 0.22), (0.97, 0.95, 0.9)]

def pavers(x0, y0, x1, y1, r, size=1.0, base=PAVER, alt=PAVER_DK, z=0.006, skip=None, grout=(0.5, 0.47, 0.42)):
    """Running-bond paving: oblong slabs (size x size/2) in staggered rows on a grout bed, a few darker
    ones mixed in. Oblong slabs keep the paving from reading as more board squares."""
    B.quad([(x0, y0, G + z - 0.003), (x1, y0, G + z - 0.003), (x1, y1, G + z - 0.003), (x0, y1, G + z - 0.003)], grout)
    h = size / 2
    g = 0.035
    ny = int(round((y1 - y0) / h))
    for j in range(ny):
        ya = y0 + j * h
        x = x0 - (size / 2 if j % 2 else 0)
        while x < x1 - 1e-6:
            xa, xb = max(x0, x), min(x1, x + size)
            cx, cy = (xa + xb) / 2, ya + h / 2
            x += size
            if skip and skip(cx, cy):
                continue
            c = jit(mix(base, alt, r.random() * 0.35 + (0.45 if r.random() < 0.12 else 0)), 0.05, r)
            B.quad([(xa + g, ya + g, G + z), (xb - g, ya + g, G + z), (xb - g, ya + h - g, G + z), (xa + g, ya + h - g, G + z)], c)

def band(x0, y0, x1, y1, z, color, r, step=0.5):
    """Brick border band made of short slabs."""
    L = math.hypot(x1 - x0, y1 - y0); a = math.atan2(y1 - y0, x1 - x0)
    n = max(1, int(L / step))
    w = 0.55
    for k in range(n):
        t0, t1 = k / n, (k + 1) / n
        xa, ya = x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0
        xb, yb = x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1
        ox, oy = rot2(0, w / 2, a)
        c = jit(color, 0.1, r)
        gx, gy = rot2(0.025, 0, a)
        B.quad([(xa - ox + gx, ya - oy + gy, G + z), (xb - ox - gx, yb - oy - gy, G + z),
                (xb + ox - gx, yb + oy - gy, G + z), (xa + ox + gx, ya + oy + gy, G + z)], c)

def balustrade(x0, y0, x1, y1, r, h=1.05, piers=3.2, stone=(0.86, 0.84, 0.78)):
    """White stone balustrade: plinth, turned balusters, handrail and square piers with caps."""
    L = math.hypot(x1 - x0, y1 - y0); a = math.atan2(y1 - y0, x1 - x0)
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    shade = mix(stone, (0.6, 0.58, 0.54), 0.35)
    B.box((L, 0.55, 0.24), (mx, my, G + 0.12), shade, rot=(0, 0, a))
    B.box((L + 0.1, 0.5, 0.16), (mx, my, G + h - 0.08), stone, rot=(0, 0, a))
    nb = int(L / 0.3)
    for k in range(nb):
        t = (k + 0.5) / nb
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        B.cone(0.08, 0.13, 0.3, (x, y, G + 0.39), stone, segs=6, jitter=0.02)
        B.cone(0.13, 0.07, 0.32, (x, y, G + 0.7), stone, segs=6, jitter=0.02)
    m = max(1, int(round(L / piers)))
    for k in range(m + 1):
        t = k / m
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        B.box((0.66, 0.66, h + 0.3), (x, y, G + (h + 0.3) / 2), jit(stone, 0.03, r), rot=(0, 0, a))
        B.box((0.82, 0.82, 0.14), (x, y, G + h + 0.37), (0.92, 0.9, 0.86), rot=(0, 0, a))
        B.box((0.5, 0.5, 0.12), (x, y, G + h + 0.5), (0.92, 0.9, 0.86), rot=(0, 0, a))

def park_bench(x, y, a):
    """Slatted wooden bench on cast-iron legs; faces local -y."""
    wood, iron = (0.55, 0.34, 0.17), (0.12, 0.12, 0.12)
    for dx in (-0.95, 0.95):
        B.box((0.1, 0.55, 0.45), at(x, y, a, dx, 0, G + 0.22), iron, rot=(0, 0, a), kind="metal")
        B.box((0.1, 0.1, 0.5), at(x, y, a, dx, 0.28, G + 0.7), iron, rot=(0, 0, a), kind="metal")
    for k in range(3):
        B.box((2.2, 0.16, 0.06), at(x, y, a, 0, -0.18 + k * 0.18, G + 0.48), jit(wood, 0.06), rot=(0, 0, a))
    for k in range(2):
        B.box((2.2, 0.06, 0.15), at(x, y, a, 0, 0.3, G + 0.68 + k * 0.2), jit(wood, 0.06), rot=(D(-10), 0, a))

def luneta_lamp(x, y, z=None, double=True, s=1.0):
    """Black cast-iron park lamp with one or two lantern heads on a scrolled crossarm."""
    z = G if z is None else z
    iron = (0.08, 0.08, 0.08)
    B.cone(0.3 * s, 0.2 * s, 0.5 * s, (x, y, z + 0.25 * s), iron, segs=8, kind="metal")
    B.cone(0.09 * s, 0.07 * s, 3.4 * s, (x, y, z + 2.2 * s), iron, segs=6, kind="metal")
    B.cone(0.16 * s, 0.16 * s, 0.14 * s, (x, y, z + 1.2 * s), iron, segs=8, kind="metal")
    heads = (-0.5 * s, 0.5 * s) if double else (0.0,)
    top = z + 3.9 * s
    if double:
        B.box((1.1 * s, 0.08 * s, 0.08 * s), (x, y, top - 0.1 * s), iron, kind="metal")
        B.cone(0.12 * s, 0.02, 0.4 * s, (x, y, top + 0.15 * s), iron, segs=6, kind="metal")
    for dx in heads:
        hx = x + dx
        B.box((0.42 * s, 0.42 * s, 0.06 * s), (hx, y, top), iron, kind="metal")
        B.box((0.34 * s, 0.34 * s, 0.5 * s), (hx, y, top + 0.3 * s), (1.0, 0.88, 0.6), kind="glow")
        for ox, oy in ((-0.17, -0.17), (0.17, -0.17), (-0.17, 0.17), (0.17, 0.17)):
            B.box((0.04 * s, 0.04 * s, 0.52 * s), (hx + ox * s, y + oy * s, top + 0.3 * s), iron, kind="metal")
        B.cone(0.32 * s, 0.05 * s, 0.3 * s, (hx, y, top + 0.7 * s), iron, segs=4, rot=(0, 0, D(45)), kind="metal")
        B.box((0.06 * s, 0.06 * s, 0.14 * s), (hx, y, top + 0.9 * s), iron, kind="metal")

def urn(x, y, z, r, bloom):
    """Stone urn with a flowering shrub, set on a balustrade pier."""
    stone = (0.88, 0.86, 0.8)
    B.cone(0.18, 0.3, 0.2, (x, y, z + 0.1), stone, segs=8)
    B.cone(0.45, 0.22, 0.5, (x, y, z + 0.45), (0.68, 0.36, 0.22), segs=10)
    B.cone(0.5, 0.5, 0.08, (x, y, z + 0.72), (0.6, 0.3, 0.18), segs=10)
    for k in range(7):
        sz = r.uniform(0.25, 0.4)
        B.box((sz, sz, sz), (x + r.uniform(-0.3, 0.3), y + r.uniform(-0.3, 0.3), z + 0.9 + r.uniform(0, 0.35)), jit((0.2, 0.45, 0.14), 0.1, r),
              rot=(0, 0, r.uniform(0, 1)), kind="leaf")
    for k in range(16):
        B.box((0.13, 0.13, 0.13), (x + r.uniform(-0.42, 0.42), y + r.uniform(-0.42, 0.42), z + 1.0 + r.uniform(0, 0.45)), jit(bloom, 0.08, r), kind="leaf")

def hedge(x0, y0, x1, y1, r, h=0.75, w=0.9, flowers=None):
    """Clipped hedge in short blocks; optional blooms along the top."""
    L = math.hypot(x1 - x0, y1 - y0); a = math.atan2(y1 - y0, x1 - x0)
    n = max(1, int(L / 1.1))
    for k in range(n):
        t = (k + 0.5) / n
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        B.box((L / n + 0.04, w, h + r.uniform(-0.05, 0.05)), (x, y, G + h / 2), jit((0.17, 0.4, 0.13), 0.08, r), rot=(0, 0, a), kind="leaf")
        if flowers:
            for q in range(4):
                B.box((0.16, 0.16, 0.12), at(x, y, a, r.uniform(-0.5, 0.5), r.uniform(-0.35, 0.35), G + h + 0.04),
                      jit(r.choice(flowers), 0.08, r), rot=(0, 0, a), kind="leaf")

def flower_bed(x0, y0, x1, y1, r, colors):
    """Raised bed with a stone curb and rows of bright blooms."""
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w, d = x1 - x0, y1 - y0
    B.box((w, d, 0.22), (cx, cy, G + 0.11), (0.78, 0.76, 0.7))
    B.box((w - 0.25, d - 0.25, 0.05), (cx, cy, G + 0.23), (0.3, 0.22, 0.14))
    nx, ny = max(1, int((w - 0.4) / 0.36)), max(1, int((d - 0.4) / 0.36))
    for i in range(nx):
        for j in range(ny):
            x = x0 + 0.3 + (i + 0.5) * (w - 0.6) / nx
            y = y0 + 0.3 + (j + 0.5) * (d - 0.6) / ny
            c = colors[(i // 2 + j) % len(colors)]
            B.box((0.24, 0.24, 0.22), (x, y, G + 0.36), jit(c, 0.1, r), rot=(0, 0, r.uniform(0, 1)), kind="leaf")

def ph_flag_pole(x, y, h=9.0, fw=3.4, fh=1.75):
    """Flagpole with the Philippine flag: blue over red, white triangle at the hoist with the golden
    sun and three stars; stepped plinth with a chain barrier round it."""
    B.box((2.0, 2.0, 0.3), (x, y, G + 0.15), GRANITE_LT)
    B.box((1.3, 1.3, 0.3), (x, y, G + 0.45), GRANITE)
    B.box((0.7, 0.7, 0.4), (x, y, G + 0.8), GRANITE_LT)
    B.cone(0.09, 0.055, h, (x, y, G + 1.0 + h / 2), (0.88, 0.88, 0.88), segs=8, kind="metal")
    B.cone(0.16, 0.16, 0.22, (x, y, G + 1.0 + h + 0.11), (0.9, 0.72, 0.25), segs=8, kind="metal")
    B.box((0.32, 0.32, 0.04), (x, y, G + 1.0 + h - 0.2), (0.88, 0.88, 0.88))
    top = G + 1.0 + h - 0.25
    x0 = x + 0.1
    def P(u, v, dz=0.0):  # u along the fly, v down from the top; the fly end ripples in y
        k = max(0.0, u - 0.9)
        return (x0 + u - 0.04 * k * k, y + 0.16 * k * math.sin(u * 2.2) + dz, top - v - 0.05 * k * k)
    blue, red, white, gold = (0.03, 0.2, 0.62), (0.82, 0.08, 0.13), (0.97, 0.97, 0.95), (0.99, 0.8, 0.12)
    steps = 8
    for i in range(steps):
        u0, u1 = fw * i / steps, fw * (i + 1) / steps
        for (v0, v1, c) in ((0, fh / 2, blue), (fh / 2, fh, red)):
            B.quad([P(u0, v1), P(u1, v1), P(u1, v0), P(u0, v0)], c, kind="cloth")
            B.quad([P(u0, v0, -0.012), P(u1, v0, -0.012), P(u1, v1, -0.012), P(u0, v1, -0.012)], c, kind="cloth")
    tri_w = fh * 0.87
    for dz, flip in ((0.014, False), (-0.026, True)):
        pts = [P(0, fh, dz), P(tri_w, fh / 2, dz), P(0, 0, dz)]
        B.tri(pts[::-1] if flip else pts, white, kind="cloth")
    for dz in (0.024, -0.036):
        cx_, cy_, cz_ = P(tri_w * 0.36, fh / 2, dz)
        B.cone(0.17, 0.17, 0.015, (cx_, cy_, cz_), gold, segs=8, rot=(D(90), 0, 0), kind="cloth", jitter=0)
        for k in range(8):
            ra = k * TAU / 8
            B.box((0.05, 0.015, 0.16), (cx_ + 0.25 * math.cos(ra), cy_, cz_ + 0.25 * math.sin(ra)), gold,
                  rot=(0, -ra + D(90), 0), kind="cloth", jitter=0)
        for (u, v) in ((0.13, 0.17), (0.13, fh - 0.17), (tri_w - 0.2, fh / 2)):
            sx, sy, sz = P(u, v, dz)
            B.cone(0.09, 0.09, 0.015, (sx, sy, sz), gold, segs=5, rot=(D(90), 0, 0), kind="cloth", jitter=0)
    for k in range(8):  # brass posts with a red rope
        a = k * TAU / 8 + TAU / 16
        px, py = x + 2.1 * math.cos(a), y + 2.1 * math.sin(a)
        B.box((0.11, 0.11, 0.75), (px, py, G + 0.38), (0.82, 0.66, 0.25), kind="metal")
        B.cone(0.1, 0.1, 0.1, (px, py, G + 0.8), (0.82, 0.66, 0.25), segs=8, kind="metal")
        a2 = a + TAU / 8
        qx, qy = x + 2.1 * math.cos(a2), y + 2.1 * math.sin(a2)
        L = math.hypot(qx - px, qy - py)
        B.box((L, 0.05, 0.05), ((px + qx) / 2, (py + qy) / 2, G + 0.6), (0.62, 0.12, 0.1), rot=(0, 0, math.atan2(qy - py, qx - px)))

def bronze_figure(x, y, z, a, s=1.0, seated=False, coat=True):
    """Blocky bronze statue: legs, long coat, arms, head."""
    c = BRONZE
    if seated:
        B.box((0.7 * s, 0.9 * s, 0.5 * s), at(x, y, a, 0, 0.1 * s, z + 0.25 * s), c, rot=(0, 0, a), kind="metal")
        B.box((0.6 * s, 0.4 * s, 0.75 * s), at(x, y, a, 0, -0.2 * s, z + 0.85 * s), c, rot=(0, 0, a), kind="metal")
        B.box((0.34 * s, 0.34 * s, 0.36 * s), at(x, y, a, 0, -0.18 * s, z + 1.42 * s), BRONZE_LT, rot=(0, 0, a), kind="metal")
        return
    for dx in (-0.14, 0.14):
        B.box((0.2 * s, 0.24 * s, 0.8 * s), at(x, y, a, dx * s, 0, z + 0.4 * s), c, rot=(0, 0, a), kind="metal")
    B.box((0.62 * s, 0.4 * s, (1.1 if coat else 0.75) * s), at(x, y, a, 0, 0, z + (1.2 if coat else 1.15) * s), c, rot=(0, 0, a), kind="metal")
    if coat:  # overcoat skirt flaring below the waist
        B.box((0.7 * s, 0.46 * s, 0.55 * s), at(x, y, a, 0, 0, z + 0.78 * s), c, rot=(0, 0, a), kind="metal")
    for dx in (-0.4, 0.4):
        B.box((0.17 * s, 0.2 * s, 0.75 * s), at(x, y, a, dx * s, 0, z + 1.32 * s), c, rot=(0, 0, a), kind="metal")
    B.box((0.32 * s, 0.32 * s, 0.38 * s), at(x, y, a, 0, 0, z + 1.97 * s), BRONZE_LT, rot=(0, 0, a), kind="metal")

def rizal_monument(x, y, s=1.0):
    """The Rizal Monument: stepped granite platform, pedestal with bronze plaques, the bronze group
    (Rizal in his overcoat holding a book, seated figures either side) and the granite obelisk with
    its bronze stars; sentry boxes and honour guards in front. Facing +y (towards the board)."""
    def Z(v):
        return G + v * s
    for k, w in enumerate((11.0, 9.4, 7.8)):
        B.box((w * s, w * s, 0.45 * s), (x, y, Z(0.225 + k * 0.45)), jit(GRANITE_LT, 0.02))
        B.box((w * s + 0.05, 0.08, 0.06), (x, y + w * s / 2, Z(0.45 + k * 0.45)), mix(GRANITE_LT, (1, 1, 1), 0.3), jitter=0)
    B.box((6.0 * s, 6.0 * s, 0.3 * s), (x, y, Z(1.5)), GRANITE)
    B.box((5.2 * s, 5.2 * s, 2.4 * s), (x, y, Z(2.85)), GRANITE)
    for side in range(4):
        a = side * math.pi / 2
        ox, oy = rot2(0, 2.62 * s, a)
        B.box((2.2 * s, 0.08, 1.1 * s), (x + ox, y + oy, Z(2.8)), BRONZE, rot=(0, 0, a), kind="metal")
        ox, oy = rot2(0, 2.66 * s, a)
        B.box((1.6 * s, 0.06, 0.5 * s), (x + ox, y + oy, Z(2.8)), BRONZE_LT, rot=(0, 0, a), kind="metal")
    B.box((5.7 * s, 5.7 * s, 0.3 * s), (x, y, Z(4.2)), GRANITE_LT)
    # obelisk: plinth, tapering shaft, pyramidion
    B.box((2.4 * s, 2.4 * s, 1.6 * s), (x, y - 0.5 * s, Z(5.15)), GRANITE)
    B.box((2.6 * s, 2.6 * s, 0.25 * s), (x, y - 0.5 * s, Z(6.05)), GRANITE_LT)
    rings = []
    for (hw, z) in ((1.0, 6.15), (0.92, 8.2), (0.82, 10.4), (0.72, 12.2)):
        hw *= s
        rings.append([(x + hw, y - 0.5 * s + hw, Z(z)), (x - hw, y - 0.5 * s + hw, Z(z)),
                      (x - hw, y - 0.5 * s - hw, Z(z)), (x + hw, y - 0.5 * s - hw, Z(z))])
    B.loft(rings, GRANITE_LT, jitter=0.01, cap_top=False)
    B.cone(1.02 * s, 0.02, 1.1 * s, (x, y - 0.5 * s, Z(12.75)), GRANITE_LT, segs=4, rot=(0, 0, D(45)))
    for k, z in enumerate((8.6, 9.7, 10.8)):  # the three bronze stars on the front face
        hw = (1.0 - (z - 6.15) * 0.046) * s
        B.cone(0.24 * s, 0.24 * s, 0.06, (x, y - 0.5 * s + hw + 0.03, Z(z)), BRONZE_LT, segs=5, rot=(D(90), 0, 0), kind="metal")
    B.box((1.3 * s, 0.06, 0.4 * s), (x, y - 0.5 * s + 1.22 * s, Z(5.5)), BRONZE_LT, kind="metal")  # inscription
    # the bronze group on the pedestal top
    bronze_figure(x, y + 1.35 * s, Z(4.35), math.pi, s=1.05 * s)
    B.box((0.32 * s, 0.12 * s, 0.4 * s), (x - 0.45 * s, y + 1.65 * s, Z(5.55)), BRONZE_LT, kind="metal")  # the book
    for dx in (-1.75, 1.75):
        bronze_figure(x + dx * s, y + 1.0 * s, Z(4.35), math.pi, s=0.95 * s, seated=True)
    bronze_figure(x, y - 2.0 * s, Z(4.35), 0, s=0.9 * s, coat=False)  # mother and child at the back
    # sentry boxes with honour guards
    for dx in (-4.2, 4.2):
        bx, by = x + dx * s, y + 6.4 * s
        B.box((1.2, 1.2, 0.2), (bx, by, G + 0.1), GRANITE)
        B.box((1.1, 1.1, 2.1), (bx, by, G + 1.25), (0.92, 0.9, 0.85))
        B.box((1.25, 1.25, 0.12), (bx, by, G + 2.36), (0.75, 0.72, 0.66))
        B.cone(0.95, 0.06, 0.75, (bx, by, G + 2.8), (0.35, 0.32, 0.3), segs=4, rot=(0, 0, D(45)))
        B.box((0.66, 0.05, 1.5), (bx, by + 0.56, G + 1.0), (0.14, 0.12, 0.1))
        B.box((0.08, 0.05, 1.6), (bx - 0.36, by + 0.57, G + 1.05), (0.82, 0.68, 0.3))
        B.box((0.08, 0.05, 1.6), (bx + 0.36, by + 0.57, G + 1.05), (0.82, 0.68, 0.3))
        gx = x + dx * 0.6 * s
        person(gx, by + 0.6, D(180), shirt=(0.96, 0.96, 0.93), pants=(0.1, 0.12, 0.22), hat=(0.96, 0.96, 0.93), s=0.8)
        B.box((0.05, 0.05, 0.9), (gx + 0.22, by + 0.66, G + 1.05), (0.15, 0.12, 0.1))  # rifle
    for k in range(9):  # wreath stands at the foot of the steps
        kx = x + (k - 4) * 0.9 * s
        B.box((0.06, 0.06, 0.6), (kx, y + 6.0 * s, G + 0.3), (0.2, 0.15, 0.1))
        if k % 2 == 0:
            B.cone(0.32, 0.32, 0.1, (kx, y + 6.02 * s, G + 0.8), (0.16, 0.38, 0.14), segs=8, rot=(D(90), 0, 0))
            B.cone(0.12, 0.12, 0.11, (kx, y + 6.03 * s, G + 0.8), (0.9, 0.85, 0.4), segs=8, rot=(D(90), 0, 0))

def fountain(x, y, r, R=5.5):
    """Round park fountain: stone basin, two tiers of bowls, a tall central plume and a ring of
    arching jets falling into the pool."""
    stone, water, spray = (0.82, 0.8, 0.75), (0.32, 0.58, 0.7), (0.86, 0.94, 1.0)
    B.cone(R + 0.4, R + 0.4, 0.2, (x, y, G + 0.1), (0.7, 0.68, 0.63), segs=28)
    B.cone(R, R, 0.6, (x, y, G + 0.3), stone, segs=28)
    B.cone(R - 0.35, R - 0.35, 0.62, (x, y, G + 0.32), water, segs=28, kind="water", jitter=0)
    B.cone(1.2, 0.8, 1.4, (x, y, G + 1.0), stone, segs=12)
    B.cone(2.2, 1.0, 0.5, (x, y, G + 1.85), stone, segs=16)
    B.cone(2.0, 2.0, 0.05, (x, y, G + 2.1), water, segs=16, kind="water", jitter=0)
    B.cone(0.45, 0.35, 0.9, (x, y, G + 2.5), stone, segs=10)
    B.cone(1.1, 0.5, 0.35, (x, y, G + 3.05), stone, segs=12)
    # central plume: stacked tapering water columns with a spray cap
    z = G + 3.2
    for rr, h in ((0.32, 1.4), (0.24, 1.3), (0.16, 1.2), (0.1, 0.9)):
        B.cone(rr, rr * 0.8, h, (x, y, z + h / 2), spray, segs=6, kind="glow", jitter=0)
        z += h
    for k in range(6):
        a = k * TAU / 6
        B.box((0.16, 0.16, 0.16), (x + 0.3 * math.cos(a), y + 0.3 * math.sin(a), G + 7.0 - 0.3 * (k % 2)), spray, kind="glow", jitter=0)
    # ring of arching jets from the rim towards the centre
    n = 12
    for k in range(n):
        a = k * TAU / n
        prev = None
        for i in range(7):
            t = i / 6
            d = (R - 0.6) * (1 - 0.55 * t)
            z = G + 0.6 + 3.0 * t * (1 - t) * 1.6
            p = (x + d * math.cos(a), y + d * math.sin(a), z)
            if prev:
                dv = V(p) - V(prev)
                q = dv.normalized().to_track_quat("Z", "Y").to_matrix()
                B.box((0.1, 0.1, dv.length * 1.1), (V(p) + V(prev)) / 2, spray, mat=q, kind="glow", jitter=0)
            prev = p
        B.box((0.3, 0.3, 0.06), (x + (R - 0.6) * 0.45 * math.cos(a), y + (R - 0.6) * 0.45 * math.sin(a), G + 0.64), spray, kind="glow", jitter=0)
    for k in range(10):  # spray falling off the upper bowl
        a = k * TAU / 10
        B.box((0.08, 0.3, 0.9), (x + 2.15 * math.cos(a), y + 2.15 * math.sin(a), G + 1.55), spray, rot=(0, 0, a), kind="glow", jitter=0)

def skyline(r):
    """Manila's skyline far beyond the park, fading into the haze."""
    for k in range(30):
        x = r.uniform(-110, 110); y = r.uniform(-105, -135)
        if abs(x) < 10:
            continue
        w, d, h = r.uniform(5, 10), r.uniform(5, 9), r.uniform(8, 22)
        c = jit(r.choice([(0.78, 0.78, 0.8), (0.72, 0.74, 0.78), (0.84, 0.8, 0.74), (0.68, 0.7, 0.74)]), 0.03, r)
        B.box((w, d, h), (x, y, G + h / 2), c)
        for i in range(int(h / 1.8)):
            B.box((w + 0.04, d * 0.2, 0.35), (x, y + d / 2 - d * 0.1, G + 1.2 + i * 1.8), (0.5, 0.56, 0.62))
        if r.random() < 0.3:
            B.box((w * 0.5, d * 0.5, 1.4), (x, y, G + h + 0.7), c)

def sorbetes_cart(x, y, a=0.0):
    """Dirty-ice-cream (sorbetes) cart: painted wooden box in bright stripes, three canisters with
    lids, bicycle wheels, a push handle, the vendor beside it and a striped umbrella."""
    body = [(0.98, 0.82, 0.2), (0.9, 0.2, 0.25), (0.2, 0.45, 0.85), (0.95, 0.45, 0.7)]
    for k, c in enumerate(body):
        B.box((1.5, 0.8, 0.18), at(x, y, a, 0, 0, G + 0.55 + k * 0.18), c, rot=(0, 0, a))
    B.box((1.56, 0.86, 0.08), at(x, y, a, 0, 0, G + 1.28), (0.95, 0.95, 0.9), rot=(0, 0, a))
    for k in range(3):
        B.cone(0.17, 0.17, 0.22, at(x, y, a, -0.45 + k * 0.45, 0, G + 1.42), (0.85, 0.85, 0.85), segs=8, kind="metal")
        B.cone(0.19, 0.05, 0.12, at(x, y, a, -0.45 + k * 0.45, 0, G + 1.59), body[k], segs=8)
    for dy in (-0.45, 0.45):
        B.cone(0.36, 0.36, 0.06, at(x, y, a, 0.3, dy, G + 0.36), (0.1, 0.1, 0.1), segs=12, rot=(D(90), 0, a), kind="metal")
    B.box((0.06, 0.8, 0.06), at(x, y, a, -1.0, 0, G + 1.15), (0.3, 0.3, 0.3), rot=(0, 0, a), kind="metal")
    B.box((0.06, 0.06, 2.4), at(x, y, a, 0.55, 0.3, G + 1.6), (0.3, 0.3, 0.3), kind="metal")
    for k in range(8):  # umbrella panels
        ang = k * TAU / 8
        cx, cy, cz = at(x, y, a, 0.55 + 0.5 * math.cos(ang), 0.3 + 0.5 * math.sin(ang), G + 2.72)
        B.box((0.9, 0.42, 0.05), (cx, cy, cz), (0.92, 0.2, 0.22) if k % 2 else (0.97, 0.95, 0.9),
              rot=(0, D(-14), ang + a), kind="cloth", jitter=0)
    hx, hy, _ = at(x, y, a, -1.5, 0.2, 0)
    person(hx, hy, a, shirt=(0.95, 0.95, 0.9), pants=(0.25, 0.22, 0.2), hat=(0.85, 0.75, 0.45), s=0.75)

def balloon_vendor(x, y, r):
    """Vendor with a bunch of bright balloons on strings."""
    person(x, y, r.uniform(0, TAU), shirt=(0.3, 0.6, 0.45), pants=(0.2, 0.2, 0.25), hat="salakot", s=0.75)
    cols = [(0.95, 0.2, 0.25), (0.98, 0.82, 0.2), (0.2, 0.5, 0.9), (0.95, 0.45, 0.75), (0.35, 0.8, 0.4), (0.98, 0.55, 0.15)]
    for k in range(9):
        bx, by = x + 0.25 + r.uniform(-0.6, 0.6), y + r.uniform(-0.6, 0.6)
        bz = G + 2.3 + r.uniform(0, 0.9)
        dv = V((bx - (x + 0.25), by - y, bz - (G + 1.05)))
        q = dv.normalized().to_track_quat("Z", "Y").to_matrix()
        B.box((0.015, 0.015, dv.length), V((x + 0.25, y, G + 1.05)) + dv / 2, (0.9, 0.9, 0.9), mat=q, jitter=0)
        B.cone(0.22, 0.17, 0.4, (bx, by, bz + 0.2), cols[k % len(cols)], segs=8, kind="gloss")
        B.cone(0.17, 0.04, 0.12, (bx, by, bz - 0.04), cols[k % len(cols)], segs=8, kind="gloss")

def pigeon(x, y, a, r):
    grey = jit((0.5, 0.52, 0.56), 0.1, r)
    B.box((0.16, 0.26, 0.14), at(x, y, a, 0, 0, G + 0.12), grey, rot=(0, 0, a))
    B.box((0.1, 0.1, 0.1), at(x, y, a, 0, 0.15, G + 0.22), (0.4, 0.45, 0.5), rot=(0, 0, a))
    B.box((0.03, 0.05, 0.03), at(x, y, a, 0, 0.22, G + 0.21), (0.8, 0.55, 0.3), rot=(0, 0, a))
    B.box((0.1, 0.12, 0.03), at(x, y, a, 0, -0.17, G + 0.14), (0.35, 0.36, 0.4), rot=(D(10), 0, a))

def km_zero(x, y):
    """Kilometre Zero marker: small granite obelisk on a step."""
    B.box((0.9, 0.9, 0.18), (x, y, G + 0.09), GRANITE)
    B.cone(0.36, 0.2, 1.4, (x, y, G + 0.88), GRANITE_LT, segs=4, rot=(0, 0, D(45)))
    B.cone(0.2, 0.02, 0.22, (x, y, G + 1.69), GRANITE_LT, segs=4, rot=(0, 0, D(45)))
    B.box((0.3, 0.02, 0.18), (x, y + 0.27, G + 0.7), BRONZE_LT, kind="metal")

def grass_bits(n, x0, x1, y0, y1, r):
    """Tufts and little flowers on the lawns (sway with the leaf shader)."""
    for _ in range(n):
        x, y = r.uniform(x0, x1), r.uniform(y0, y1)
        paved = (abs(x) < 4.2 and y < -9.0) or (-36.6 < y < -33.1) or (abs(x) < 9.0 and y > -9.6)
        if not free(x, y, 0.3) or paved or math.hypot(x - 17, y + 27) < 6.2 or math.hypot(x + 1.5, y + 41.5) < 7.5:
            continue
        for k in range(3):
            B.box((0.06, 0.06, r.uniform(0.18, 0.34)), (x + r.uniform(-0.12, 0.12), y + r.uniform(-0.12, 0.12), G + 0.1),
                  jit((0.24, 0.5, 0.15), 0.15, r), rot=(r.uniform(-0.3, 0.3), r.uniform(-0.3, 0.3), 0), kind="leaf")
        if r.random() < 0.3:
            B.box((0.1, 0.1, 0.06), (x, y, G + 0.3), jit(r.choice(BLOOMS), 0.08, r), kind="leaf")

def theme_rizal_park():
    """Rizal Park at golden hour: the board set into a paved terrace with white balustrades, urns,
    lamps and benches; a promenade with flower beds and hedges to the Rizal Monument with its
    honour guards, the Philippine flag on its pole, a fountain, lawns with acacias and palms,
    strollers, and Manila's skyline in the haze."""
    r = random.Random(21)
    def gcol(x, y):
        return mix((0.27, 0.5, 0.16), (0.33, 0.55, 0.19), (math.sin(x * 0.21) + math.cos(y * 0.17)) * 0.25 + 0.5)
    ground(gcol, var=0.04, extent=110)
    # terrace: pavers round the board, brick border band, curbs
    under_board = lambda cx, cy: abs(cx) < 4.5 and abs(cy) < 4.0
    pavers(-8, -9, 8, 11, r, skip=under_board)
    for (x0, y0, x1, y1) in ((-5.6, -5.1, 5.6, -5.1), (-5.6, 5.1, 5.6, 5.1), (-5.6, -5.1, -5.6, 5.1), (5.6, -5.1, 5.6, 5.1)):
        band(x0, y0, x1, y1, 0.01, BRICK, r)
    for sx in (-1, 1):
        B.box((0.4, 20.0, 0.14), (sx * 8.2, 1.0, G + 0.07), (0.78, 0.76, 0.7))
        balustrade(sx * 8.6, 9.0, sx * 8.6, -9.0, r)
        for y in (-9.0, 0.6):
            urn(sx * 8.6, y, G + 1.5, r, BLOOMS[0] if y < 0 else BLOOMS[2])
        luneta_lamp(sx * 8.6, -5.4, z=G + 1.5, s=0.9)
        luneta_lamp(sx * 8.6, 5.4, z=G + 1.5, s=0.9)
        park_bench(sx * 7.4, -1.8, D(90) * sx)
        park_bench(sx * 7.4, 3.2, D(90) * sx)
        # far edge of the terrace: balustrade returns, with the opening onto the promenade
        balustrade(sx * 8.6, -9.0, sx * 3.4, -9.0, r)
        urn(sx * 3.4, -9.0, G + 1.5, r, BLOOMS[1])
    # promenade towards the monument
    pavers(-3.4, -48, 3.4, -9.0, r, size=1.13)
    for sx in (-1, 1):
        band(sx * 3.7, -9.4, sx * 3.7, -46, 0.012, BRICK, r)
        x_in, x_out = (4.2, 6.6) if sx > 0 else (-6.6, -4.2)
        flower_bed(x_in, -19.5, x_out, -10.5, r, [BLOOMS[2], BLOOMS[1], BLOOMS[0]])
        hedge(sx * 4.6, -21.5, sx * 4.6, -32.5, r, flowers=BLOOMS[:3])
        hedge(sx * 9.0, -10.0, sx * 26.0, -10.0, r, h=0.65, flowers=[BLOOMS[0], BLOOMS[3]])
        for k in range(3):
            luneta_lamp(sx * 3.9, -13.0 - k * 8.0, double=k != 1)
    # cross walk in front of the monument with benches
    pavers(-34, -36, 34, -33.7, r, size=1.13, skip=lambda cx, cy: abs(cx) < 3.4)
    for sx in (-1, 1):
        for k in range(4):
            park_bench(sx * (9.0 + k * 5.0), -32.9, D(180))
        for k in range(2):
            luneta_lamp(sx * (11.5 + k * 10.0), -33.0)
    ph_flag_pole(4.4, -24.0, h=6.2, fw=3.0, fh=1.55)
    rizal_monument(-1.5, -41.5, s=0.9)
    for sx in (-1, 1):
        flower_bed(sx * 7.0 - 1.3, -41.0, sx * 7.0 + 1.3, -38.4, r, [BLOOMS[2], BLOOMS[3]])
    fountain(17.0, -27.0, r)
    # trees and greenery
    for (x, y, s_) in ((-13.5, -7.0, 1.55), (-19.0, -15.0, 1.45), (-26.0, -8.0, 1.6), (-12.0, -30.0, 1.35), (-24.0, -30.0, 1.5),
                       (-34.0, -18.0, 1.5), (14.0, -7.5, 1.55), (27.0, -14.0, 1.5), (30.0, -30.0, 1.45), (-8.5, -58.0, 1.4),
                       (9.0, -58.0, 1.4), (-18.0, -55.0, 1.5), (20.0, -54.0, 1.5)):
        acacia(x, y, s_, r=r)
    for (x, y, sc) in ((-11.2, 4.0, 1.4), (-11.5, -1.0, 1.1), (11.4, 3.5, 1.4), (11.2, -2.0, 1.1), (-15.5, -21.0, 1.2),
                       (10.0, -17.0, 1.15), (24.0, -20.0, 1.2), (-8.5, -40.5, 1.1), (8.0, -42.0, 1.15)):
        palm(x, y, lean=r.uniform(0.15, 0.35), ang=(D(180) if x < 0 else 0) + r.uniform(-0.4, 0.4), r=r, s=sc)
    scatter(lambda x, y, rr: tree(x, y, rr.uniform(1.4, 1.9), r=rr), 30, 40, 70, 77, view=10)
    for k in range(22):
        x = r.choice([-1, 1]) * r.uniform(9.5, 28); y = r.uniform(-36, -11)
        if free(x, y, 0.5) and math.hypot(x - 17, y + 27) > 7:
            bush(x, y, 1.1, flowers=r.choice([BLOOMS[0], BLOOMS[1], BLOOMS[2], None]), r=r)
    shirts = [(0.95, 0.95, 0.9), (0.85, 0.3, 0.3), (0.3, 0.45, 0.8), (0.95, 0.8, 0.3), (0.4, 0.7, 0.5)]
    for k in range(26):
        x = r.uniform(-28, 28); y = r.uniform(-44, -11)
        if not free(x, y, 0.5) or math.hypot(x - 4.6, y + 22) < 2.6 or math.hypot(x - 17, y + 27) < 6.2:
            continue
        if abs(x) > 3.2 and abs(y + 34.8) > 1.0 and r.random() < 0.5:
            continue  # keep most strollers on the walks
        person(x, y, r.uniform(0, TAU), shirt=jit(r.choice(shirts), 0.1, r), s=0.72)
    skyline(r)
    # life in the park: vendors, a kalesa, pigeons, the Kilometre Zero marker, lawn detail
    sorbetes_cart(-6.2, -24.5, D(90))
    sorbetes_cart(12.5, -34.8, D(180))
    balloon_vendor(2.2, -30.5, r)
    balloon_vendor(-14.0, -35.2, r)
    kalesa(-20.0, -34.8, D(-90))
    km_zero(-2.4, -21.8)
    for (fx, fy, n) in ((0.8, -15.0, 7), (-1.2, -26.0, 6)):  # small flocks pecking on the promenade
        for k in range(n):
            pigeon(fx + r.uniform(-1.0, 1.0), fy + r.uniform(-0.8, 0.8), r.uniform(0, TAU), r)
    grass_bits(260, -40, 40, -48, -9.6, r)
    grass_bits(80, -30, -9.2, -9.6, 12, r)
    grass_bits(80, 9.2, 30, -9.6, 12, r)
    for (x, y, z, s_) in ((-32, -85, 16, 2.0), (-6, -96, 20, 1.6), (26, -88, 15, 2.2), (50, -78, 18, 1.6), (-54, -74, 13, 1.5)):
        lowpoly_cloud(x, y, z, s_, r)
    return dict(sky="#97c0dc", fog="#f3d3a6", sun="#ffcc85", fill=0.6, skyLight="#ffe8c8", hideTable=True, mirror=True,
                board=dict(light="#ebe3d1", dark="#a8956f", line="#fbf8f0", corner="#d9a93a"))

THEMES["rizal_park"] = theme_rizal_park

for t in (THEMES if THEME == "all" else [THEME]):
    build(t)

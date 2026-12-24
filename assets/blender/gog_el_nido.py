"""El Nido (Palawan) backdrop for the Game of the Generals board.

Usage:
  blender --background --factory-startup --python gog_el_nido.py -- el_nido <out_dir> [render] [pieces_dir]
  (or with the bpy module: python gog_el_nido.py -- el_nido <out_dir>)
Then bake the soft shadows: python gog_bake_ao.py -- <out_dir>/el_nido.glb client/public/themes/el_nido.glb

Built from Joseph's reference (2026-12-24): a sheltered cove at golden hour between two limestone
cliffs, karst islands in the haze, bangka boats at anchor, a ragged stone landing round the board
and sand beyond it, low walls with lamps, a nipa hut and jungle at the foot of the cliffs.

Reuses the builder, props and export code of gog_themes.py (same folder). Laid out as seen from
the player's seat (screen right = +x, far side = -y) and mirrored on export. The stones and the
sand are drawn by the game over the plain ground (FLOORS and PAVED in client/src/scene/themes.ts).
"""
import os, sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_src = open(os.path.join(_HERE, "gog_themes.py"), encoding="utf-8").read()
_src = _src[: _src.index("\nfor t in (THEMES if")]
exec(compile(_src, os.path.join(_HERE, "gog_themes.py"), "exec"), globals())

EN_SAND = (0.9, 0.8, 0.63)
EN_WET = (0.56, 0.48, 0.37)
EN_LIME = (0.3, 0.335, 0.375)
EN_LIME_LT = (0.48, 0.52, 0.56)
EN_LIME_DK = (0.085, 0.1, 0.12)
EN_RUST = (0.36, 0.31, 0.26)
EN_GREENS = [(0.15, 0.33, 0.09), (0.21, 0.4, 0.11), (0.12, 0.27, 0.08), (0.28, 0.43, 0.13)]
EN_BAMBOO = (0.72, 0.58, 0.36)
EN_IRON = (0.07, 0.07, 0.07)


def en_shore(x):
    """Waterline (y) across the cove: near the landing in the middle, curving away to the cliffs."""
    a = abs(x)
    return max(-44.0, -10.9 + 0.35 * math.sin(x * 0.42) - 0.32 * max(0.0, a - 9.0) ** 1.55)


def en_vquad(pts, cols, kind="matte"):
    """Quad with a colour per corner, for smooth blends across the shallows and the wet sand."""
    f = B.bm.faces.new([B.bm.verts.new(p) for p in pts])
    f.material_index = KINDS.index(kind)
    f.smooth = False
    for lp, c in zip(f.loops, cols):
        lp[B.col] = (*c, 1.0)


def en_strips(offsets, colors, z, kind, x0=-60.0, x1=60.0, step=1.5):
    """Bands that follow the waterline; offsets are distances seaward of it, nearest first."""
    n = int(round((x1 - x0) / step))
    for i in range(n):
        xa, xb = x0 + i * step, x0 + (i + 1) * step
        ya, yb = en_shore(xa), en_shore(xb)
        for k in range(len(offsets) - 1):
            o0, o1 = offsets[k], offsets[k + 1]
            en_vquad([(xa, ya - o1, z), (xb, yb - o1, z), (xb, yb - o0, z), (xa, ya - o0, z)],
                     [colors[k + 1], colors[k + 1], colors[k], colors[k]], kind)


def en_ground():
    step = 2.0
    for i in range(int(130 / step)):
        xa, xb = -65 + i * step, -65 + (i + 1) * step
        ya, yb = en_shore(xa) - 0.6, en_shore(xb) - 0.6
        n = 14
        for k in range(n):
            t0, t1 = k / n, (k + 1) / n
            B.quad([(xa, ya + (40 - ya) * t0, G), (xb, yb + (40 - yb) * t0, G),
                    (xb, yb + (40 - yb) * t1, G), (xa, ya + (40 - ya) * t1, G)], EN_SAND)
    en_strips([-2.2, -1.1, 0.4], [EN_SAND, mix(EN_SAND, EN_WET, 0.55), EN_WET], G + 0.012, "matte")


def en_sea():
    """Clear pale shallows over sand, turquoise, then deep teal out between the islands."""
    offs = [0.0, 0.7, 2.0, 4.0, 7.0, 11.0, 17.0, 27.0, 45.0, 190.0]
    cols = [(0.62, 0.8, 0.7), (0.42, 0.76, 0.7), (0.2, 0.66, 0.64), (0.09, 0.55, 0.57), (0.05, 0.45, 0.5),
            (0.05, 0.37, 0.44), (0.06, 0.32, 0.4), (0.09, 0.31, 0.38), (0.16, 0.34, 0.39), (0.3, 0.42, 0.44)]
    en_strips(offs, cols, G + 0.035, "water")


def en_foam(off, amp, freq, phase, w, color, z):
    x = -26.0
    while x < 26.0:
        def y(v):
            return en_shore(v) - off + amp * math.sin(v * freq + phase) + amp * 0.5 * math.sin(v * freq * 2.7 + phase)
        def width(v):
            return w * (0.55 + 0.45 * math.sin(v * 1.3 + phase * 2))
        B.quad([(x, y(x), G + z), (x + 0.6, y(x + 0.6), G + z), (x + 0.6, y(x + 0.6) + width(x + 0.6), G + z),
                (x, y(x) + width(x), G + z)], color)
        x += 0.6


def en_tuft(x, y, z, s, r, n=3):
    """Clump of leafy lumps clinging to rock."""
    for k in range(n):
        rad = r.uniform(0.45, 0.8) * s
        B.blob(rad, (x + r.uniform(-0.6, 0.6) * s, y + r.uniform(-0.5, 0.5) * s, z + r.uniform(-0.1, 0.35) * s),
               jit(r.choice(EN_GREENS), 0.1, r), scale=(1.2, 1.05, 0.85), subdiv=1, kind="leaf", seed=r.randint(0, 1 << 30),
               rot_z=r.uniform(0, TAU))


def en_karst(cx, cy, rx, ry, h, r, segs=26, levels=11, notch=0.0, green=1.0, tuft=1.0, haze=0.0, lean=0.0):
    """Limestone tower: sheer fluted walls split by deep vertical cracks, broken ledges with plants
    and a green crown. `notch` undercuts the foot where the sea has worn it; `haze` greys it out."""
    air = (0.62, 0.6, 0.54)
    flute = [1.0 + r.uniform(-0.1, 0.1) for _ in range(segs)]
    for k in range(0, segs, 3):  # cracks run the whole height
        flute[(k + r.randint(0, 1)) % segs] -= r.uniform(0.1, 0.22)
    tone = [r.uniform(0.8, 1.14) for _ in range(segs)]
    # each column of rock is broken into blocks that stand proud or sit back
    block = []
    for _ in range(segs):
        col, v = [], r.uniform(-0.05, 0.05)
        for j in range(levels + 1):
            if r.random() < 0.38:
                v = r.uniform(-0.075, 0.075)
            col.append(v)
        block.append(col)
    rings, shrink = [], []
    step_at = {r.randint(3, levels - 3), r.randint(3, levels - 2)}
    cur = 1.06
    for j in range(levels + 1):
        t = j / levels
        if j in step_at:
            cur -= r.uniform(0.07, 0.13)  # a ledge
        prof = cur * (1 - 0.1 * t) * (1.0 if t < 0.82 else math.sqrt(max(0.04, 1 - ((t - 0.82) / 0.2) ** 2)))
        if notch and j == 0:
            prof *= 1 - notch
        shrink.append(prof)
        ring = []
        for i in range(segs):
            a = i * TAU / segs
            q = prof * (flute[i] + block[i][j] + r.uniform(-0.02, 0.02))
            zz = G - 0.3 + h * (t if j < 2 else t + r.uniform(-0.03, 0.03))
            ring.append((cx + rx * q * math.cos(a) + lean * h * t, cy + ry * q * math.sin(a), zz))
        rings.append(ring)
    bm = B.bm
    vs = [[bm.verts.new(p) for p in ring] for ring in rings]
    for j in range(levels):
        for i in range(segs):
            i2 = (i + 1) % segs
            f = bm.faces.new((vs[j][i], vs[j][i2], vs[j + 1][i2], vs[j + 1][i]))
            f.normal_update()
            t = (j + 0.5) / levels
            groove = min(flute[i], flute[i2])
            c = mix(EN_LIME_DK, EN_LIME, (groove - 0.72) / 0.2)
            c = mix(c, EN_LIME_LT, (groove - 0.95) / 0.16)
            proud = 1 + 2.4 * (block[i][j] + block[i2][j + 1]) / 2
            c = tuple(v * tone[i] * proud for v in c)
            if r.random() < 0.1:
                c = mix(c, EN_RUST, 0.5)  # iron stains
            if f.normal.z > 0.45 and t > 0.25 and green:
                c = jit(r.choice(EN_GREENS), 0.1, r)
            if notch and j == 0:
                c = mix(c, (0.13, 0.14, 0.13), 0.65)
            c = mix(jit(c, 0.05, r), air, haze)
            B._paint([f], c, "matte", 0)
    B._paint([bm.faces.new(vs[-1])], mix(EN_GREENS[1], air, haze), "matte", 0)
    if haze > 0.3 or not tuft:
        return
    area = max(rx, ry)
    for k in range(int(10 * tuft * green)):  # crown
        a, d = r.uniform(0, TAU), math.sqrt(r.random()) * 0.72
        en_tuft(cx + rx * d * math.cos(a) + lean * h, cy + ry * d * math.sin(a), G + h * (0.99 - 0.16 * d * d), 0.2 * area + 0.35, r, n=2)
    for k in range(int(17 * tuft)):  # plants on the seaward ledges and in the cracks
        i = r.randrange(segs)
        a = i * TAU / segs
        if math.sin(a) < -0.35:
            continue  # the back is never seen
        j = r.randint(3, levels - 1)
        q = shrink[j] * flute[i]
        en_tuft(cx + rx * q * math.cos(a) + lean * h * j / levels, cy + ry * q * math.sin(a), G + h * j / levels, 0.13 * area + 0.32, r, n=3)


def en_palm(x, y, r, h=None, lean=None, ang=None, s=1.0):
    """Coconut palm: a ringed, curving trunk and a full crown of long fronds that arch and droop."""
    h = h or r.uniform(3.8, 5.2) * s
    lean = r.uniform(0.12, 0.3) if lean is None else lean
    ang = r.uniform(0, TAU) if ang is None else ang
    near = math.hypot(x, y) < 19
    dx, dy = math.cos(ang), math.sin(ang)
    pt = lambda t: V((x + dx * lean * h * t ** 1.8, y + dy * lean * h * t ** 1.8, G - 0.05 + h * t))
    rings = []
    for i in range(9):
        t = i / 8
        c = pt(t)
        rad = (0.17 - 0.07 * t + (0.07 if i == 0 else 0) + (0.012 if i % 2 else 0)) * s
        rings.append([(c.x + rad * math.cos(k * TAU / 7), c.y + rad * math.sin(k * TAU / 7), c.z) for k in range(7)])
    B.loft(rings, lambda f: jit((0.34, 0.25, 0.16), 0.16, r), jitter=0)
    top = pt(1.0)
    for k in range(5):
        a = k * TAU / 5 + 0.3
        B.cone(0.11 * s, 0.08 * s, 0.18 * s, (top.x + 0.17 * s * math.cos(a), top.y + 0.17 * s * math.sin(a), top.z - 0.1 * s),
               (0.33, 0.35, 0.12) if k % 2 else (0.36, 0.25, 0.12), segs=6)
    n, segs = (13, 7) if near else (9, 4)
    for k in range(n):
        a = k * TAU / n + r.uniform(-0.16, 0.16)
        up = r.uniform(0.35, 1.05) if k % 2 else r.uniform(-0.05, 0.4)
        L = r.uniform(1.75, 2.2) * s
        base = jit(r.choice([(0.17, 0.4, 0.09), (0.24, 0.46, 0.11), (0.13, 0.33, 0.08), (0.32, 0.47, 0.13)]), 0.1, r)
        ca, sa = math.cos(a), math.sin(a)
        prev = None
        for i in range(segs + 1):
            u = i / segs
            d = L * (u - 0.17 * u * u)
            z = top.z + 0.06 * s + L * (up * u - (0.55 + 0.45 * up) * u * u)
            w = 0.36 * s * (0.18 + 0.82 * math.sin(math.pi * min(1.0, 0.1 + 0.88 * u)) ** 0.7)
            jag = 1.0 if i % 2 else 0.72  # ragged edge, read as leaflets
            sag = 0.34 * w
            q = lambda o, zz: (top.x + ca * d - sa * o, top.y + sa * d + ca * o, zz)
            cur = (q(-w * jag, z - sag), q(0, z), q(w * jag, z - sag))
            if prev:
                for m in (0, 1):
                    f = [prev[m], cur[m], cur[m + 1], prev[m + 1]]
                    c = mix(base, (0.42, 0.5, 0.16), u * 0.5)
                    c = c if m else tuple(v * 0.84 for v in c)
                    B.quad(f, c, kind="leaf")
            prev = cur


def en_rock(x, y, s, r, wet=False):
    c = jit(EN_LIME if not wet else mix(EN_LIME, EN_LIME_DK, 0.4), 0.08, r)
    B.blob(s, (x, y, G + 0.18 * s), c, scale=(1.25, 1.0, 0.85), subdiv=2 if s > 0.7 else 1, seed=r.randint(0, 1 << 30),
           rough=0.2, under=mix(c, EN_LIME_DK, 0.7), rot_z=r.uniform(0, TAU))


def en_bangka(x, y, a, r, trim=(0.1, 0.38, 0.62), s=1.0):
    """Island-hopping bangka: a slim curved hull with a raised prow, varnished deck and benches,
    a canvas awning on posts, and bamboo outriggers lashed to bowed arms."""
    p = lambda dx, dy, z: at(x, y, a, dx * s, dy * s, G + z * s)
    white, wood, dark = (0.93, 0.92, 0.87), (0.5, 0.31, 0.16), (0.3, 0.18, 0.1)
    ys = [-2.7, -2.2, -1.4, -0.5, 0.5, 1.4, 2.2, 2.8]
    wid = [0.05, 0.24, 0.42, 0.5, 0.5, 0.42, 0.25, 0.05]
    top = [0.92, 0.72, 0.56, 0.5, 0.5, 0.55, 0.72, 1.0]
    def ring(k, f, z):
        return ys[k], wid[k] * f, z
    n = len(ys)
    for sg in (-1, 1):  # hull sides in three painted strakes
        for (f0, z0, f1, z1, c) in ((0.45, 0.0, 0.85, 0.4, (0.62, 0.2, 0.13)), (0.85, 0.4, 0.95, 0.72, white), (0.95, 0.72, 1.04, 1.0, trim)):
            for k in range(n - 1):
                q = [p(sg * wid[k] * f0, ys[k], top[k] * z0), p(sg * wid[k + 1] * f0, ys[k + 1], top[k + 1] * z0),
                     p(sg * wid[k + 1] * f1, ys[k + 1], top[k + 1] * z1), p(sg * wid[k] * f1, ys[k], top[k] * z1)]
                B.quad(q if sg > 0 else q[::-1], c, kind="gloss", jitter=0.02)
    for k in range(n - 1):  # deck, just below the gunwale
        B.quad([p(-wid[k], ys[k], top[k] * 0.86), p(wid[k], ys[k], top[k] * 0.86), p(wid[k + 1], ys[k + 1], top[k + 1] * 0.86),
                p(-wid[k + 1], ys[k + 1], top[k + 1] * 0.86)], jit(wood, 0.08, r))
    for k in range(4):
        B.box((0.86 * s, 0.16 * s, 0.07 * s), p(0, -1.1 + k * 0.62, 0.6), dark, rot=(0, 0, a))
    for sg in (-1, 1):  # awning posts, outrigger arms (bowed) and floats
        for dy in (-1.1, 0.0, 1.1):
            B.box((0.05 * s, 0.05 * s, 0.85 * s), p(sg * 0.42, dy, 0.9), wood, rot=(0, 0, a))
        for dy in (-1.6, -0.55, 0.55, 1.6):
            pts = [V(p(0, dy, 0.6)), V(p(sg * 0.9, dy, 0.68)), V(p(sg * 1.6, dy, 0.48)), V(p(sg * 1.95, dy, 0.1))]
            for u, v in zip(pts, pts[1:]):
                d = v - u
                B.cone(0.04 * s, 0.035 * s, d.length * 1.05, (u + v) / 2, EN_BAMBOO, segs=5,
                       rot=tuple(d.to_track_quat("Z", "Y").to_euler()))
        B.cone(0.065 * s, 0.065 * s, 4.7 * s, p(sg * 1.95, 0, 0.1), EN_BAMBOO, segs=6, rot=(D(90), 0, a))
        B.cone(0.035 * s, 0.035 * s, 3.6 * s, p(sg * 1.25, 0, 0.62), EN_BAMBOO, segs=5, rot=(D(90), 0, a))
    canvas = (0.9, 0.87, 0.78)
    for sg in (-1, 1):
        B.box((0.62 * s, 2.7 * s, 0.05 * s), p(sg * 0.29, 0, 1.38), canvas, rot=(0, sg * D(14), a))
    B.box((0.1 * s, 2.74 * s, 0.05 * s), p(0, 0, 1.46), wood, rot=(0, 0, a))
    # soft shadow and a few light ripples around the hull
    B.cone(1.0 * s, 1.0 * s, 0.01, p(0, 0, 0.055), (0.04, 0.32, 0.36), segs=14, rot=(0, 0, a), scale=(0.7, 2.7, 1), kind="water", jitter=0)


def en_wall(x0, y0, x1, y1, h, r, thick=0.42):
    """Low wall of squared grey blocks with a capping course."""
    L = math.hypot(x1 - x0, y1 - y0)
    a = math.atan2(y1 - y0, x1 - x0)
    rows = max(1, round(h / 0.24))
    rh = h / rows
    for row in range(rows):
        pos = 0.0
        first = True
        while pos < L - 0.02:
            w = min(L - pos, r.uniform(0.38, 0.62) * (0.55 if first and row % 2 else 1))
            first = False
            t = (pos + w / 2) / L
            c = jit(mix((0.42, 0.405, 0.375), (0.56, 0.54, 0.49), r.random()), 0.05, r)
            B.box((w - 0.035, thick + r.uniform(-0.03, 0.03), rh - 0.03), (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, G + rh * (row + 0.5)),
                  c, rot=(0, 0, a), jitter=0.02)
            pos += w
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    B.box((L - 0.05, thick * 0.86, h - 0.03), (mx, my, G + h / 2 - 0.015), (0.24, 0.23, 0.21), rot=(0, 0, a), jitter=0)
    n = max(1, round(L / 0.8))
    for k in range(n):
        t = (k + 0.5) / n
        B.box((L / n - 0.03, thick + 0.12, 0.1), (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, G + h + 0.05),
              jit((0.58, 0.56, 0.51), 0.05, r), rot=(0, 0, a))


def en_lamp(x, y, z0=0.0, h=2.0):
    z = G + z0
    B.cone(0.17, 0.12, 0.28, (x, y, z + 0.14), EN_IRON, segs=8, kind="metal")
    B.cone(0.05, 0.04, h, (x, y, z + h / 2), EN_IRON, segs=6, kind="metal")
    B.cone(0.09, 0.09, 0.07, (x, y, z + h * 0.72), EN_IRON, segs=8, kind="metal")
    B.box((0.3, 0.3, 0.05), (x, y, z + h), EN_IRON, kind="metal")
    B.cone(0.1, 0.15, 0.34, (x, y, z + h + 0.2), (1.0, 0.82, 0.48), segs=6, kind="glow", jitter=0)
    for k in range(4):
        t = k * TAU / 4 + TAU / 8
        B.box((0.03, 0.03, 0.38), (x + 0.15 * math.cos(t), y + 0.15 * math.sin(t), z + h + 0.2), EN_IRON, kind="metal")
    B.cone(0.24, 0.03, 0.2, (x, y, z + h + 0.48), EN_IRON, segs=6, kind="metal")
    B.box((0.05, 0.05, 0.1), (x, y, z + h + 0.61), EN_IRON, kind="metal")


def en_flag(x, y, h=4.6):
    """Philippine flag on a wooden pole, flying to the right."""
    B.cone(0.055, 0.04, h, (x, y, G + h / 2), (0.55, 0.42, 0.28), segs=6)
    B.cone(0.07, 0.07, 0.1, (x, y, G + h + 0.05), (0.85, 0.68, 0.22), segs=6, kind="metal")
    W, H, top, n = 1.5, 0.8, G + h - 0.12, 6
    def q(u, v, d=0.0):
        return (x + 0.05 + u, y + 0.09 * math.sin(u * 4.2) * min(1, u) + d, top - v - 0.05 * u * u)
    blue, red, white, gold = (0.03, 0.16, 0.55), (0.76, 0.06, 0.1), (0.95, 0.95, 0.92), (0.98, 0.76, 0.1)
    for i in range(n):
        u0, u1 = W * i / n, W * (i + 1) / n
        for v0, v1, c in ((0, H / 2, blue), (H / 2, H, red)):
            B.quad([q(u0, v1), q(u1, v1), q(u1, v0), q(u0, v0)], c, kind="cloth")
            B.quad([q(u0, v0, -0.01), q(u1, v0, -0.01), q(u1, v1, -0.01), q(u0, v1, -0.01)], c, kind="cloth")
    # +y faces the player: the triangle and sun sit just proud of the cloth on both sides
    for d, sg in ((0.02, 1), (-0.03, -1)):
        steps = 3
        for i in range(steps):
            u0, u1 = 0.66 * i / steps, 0.66 * (i + 1) / steps
            m0, m1 = H / 2 * u0 / 0.66, H / 2 * u1 / 0.66
            pts = [q(u0, H - m0, d), q(u0, m0, d), q(u1, m1, d), q(u1, H - m1, d)]
            B.quad(pts if sg > 0 else pts[::-1], white, kind="cloth")
        B.cone(0.1, 0.1, 0.012, q(0.22, H / 2, d * 1.6), gold, segs=8, rot=(D(90), 0, 0), kind="cloth", jitter=0)


def en_hut(x, y, a, s, r):
    """Nipa hut on stilts: split-bamboo walls, a deep shaggy thatched roof, a ladder and a porch."""
    p = lambda dx, dy, z: at(x, y, a, dx * s, dy * s, G + z * s)
    post, wall, dk, thatch = (0.42, 0.28, 0.15), (0.66, 0.5, 0.28), (0.4, 0.28, 0.15), (0.62, 0.45, 0.22)
    W, Dp, fl, wh = 2.1, 1.7, 0.7, 1.05
    for dx in (-1, 0, 1):
        for dy in (-1, 1):
            B.cone(0.08 * s, 0.07 * s, (fl + wh) * s, p(dx * W * 0.47, dy * Dp * 0.47, (fl + wh) / 2), post, segs=6)
    B.box(((W + 0.3) * s, (Dp + 0.3) * s, 0.09 * s), p(0, 0, fl), post, rot=(0, 0, a))
    B.box((W * s, Dp * s, wh * s), p(0, 0, fl + wh / 2), dk, rot=(0, 0, a), jitter=0)
    n = 15
    for k in range(n):  # split-bamboo slats all round, with a doorway and window left open in front
        u = -W / 2 + W * (k + 0.5) / n
        c = lambda: jit(wall, 0.1, r)
        B.box((W / n * 0.86 * s, 0.05 * s, wh * s), p(u, -Dp / 2, fl + wh / 2), c(), rot=(0, 0, a))
        if -0.9 < u < -0.28:
            continue
        if 0.2 < u < 0.82:
            B.box((W / n * 0.86 * s, 0.05 * s, 0.4 * s), p(u, Dp / 2, fl + 0.2), c(), rot=(0, 0, a))
            B.box((W / n * 0.86 * s, 0.05 * s, 0.16 * s), p(u, Dp / 2, fl + wh - 0.08), c(), rot=(0, 0, a))
            continue
        B.box((W / n * 0.86 * s, 0.05 * s, wh * s), p(u, Dp / 2, fl + wh / 2), c(), rot=(0, 0, a))
    for k in range(12):
        v = -Dp / 2 + Dp * (k + 0.5) / 12
        for sg in (-1, 1):
            B.box((0.05 * s, Dp / 12 * 0.86 * s, wh * s), p(sg * W / 2, v, fl + wh / 2), jit(wall, 0.1, r), rot=(0, 0, a))
    B.box((0.56 * s, 0.03 * s, 0.86 * s), p(-0.59, Dp / 2 + 0.01, fl + 0.45), (0.07, 0.05, 0.035), rot=(0, 0, a), jitter=0)
    B.box((0.58 * s, 0.03 * s, 0.46 * s), p(0.51, Dp / 2 + 0.01, fl + 0.63), (0.09, 0.065, 0.04), rot=(0, 0, a), jitter=0)
    # hip roof in five overlapping courses of ragged thatch
    z0, tiers = fl + wh - 0.12, 5
    ex, ey, rise = W / 2 + 0.5, Dp / 2 + 0.5, 1.25
    ridge = 0.62
    for t in range(tiers):
        f0, f1 = t / tiers, (t + 1) / tiers + 0.06
        c = jit(mix(thatch, (0.74, 0.56, 0.3), t / tiers * 0.6), 0.05, r)
        def co(f, ox, oy, lift=0.0):
            return p(ox * (ex + (ridge - ex) * f), oy * ey * (1 - f), z0 + rise * f + lift)
        for (o0, o1) in (((-1, 1), (1, 1)), ((1, -1), (-1, -1)), ((1, 1), (1, -1)), ((-1, -1), (-1, 1))):
            m = 9
            for k in range(m):  # each course is cut into strands of uneven length
                u0, u1 = k / m, (k + 1) / m
                drop = r.uniform(0.0, 0.07)
                A = lambda f, u, l: V(co(f, *o0, l)).lerp(V(co(f, *o1, l)), u)
                B.quad([A(max(f0 - drop, -0.12), u0, 0.05), A(max(f0 - drop, -0.12), u1, 0.05), A(min(f1, 1), u1, 0.0), A(min(f1, 1), u0, 0.0)],
                       jit(c, 0.12, r))
    B.box((1.35 * s, 0.24 * s, 0.14 * s), p(0, 0, z0 + rise + 0.03), (0.5, 0.36, 0.18), rot=(0, 0, a))
    B.quad([p(-ex, -ey, z0 + 0.03), p(-ex, ey, z0 + 0.03), p(ex, ey, z0 + 0.03), p(ex, -ey, z0 + 0.03)], (0.2, 0.14, 0.08))
    for k in range(4):  # ladder up to the door
        B.box((0.55 * s, 0.13 * s, 0.05 * s), p(-0.59, Dp / 2 + 0.68 - k * 0.15, 0.14 + k * 0.17), jit(post, 0.06, r), rot=(0, 0, a))
    for dx in (-0.88, -0.3):
        B.box((0.06 * s, 0.98 * s, 0.07 * s), p(dx, Dp / 2 + 0.42, 0.38), post, rot=(D(-48), 0, a))


def en_fern(x, y, s, r):
    """Broad tropical leaves arching out of the sand."""
    for k in range(8):
        t = k * TAU / 8 + r.uniform(-0.25, 0.25)
        L = r.uniform(0.7, 1.05) * s
        c = jit(r.choice([(0.2, 0.42, 0.1), (0.28, 0.5, 0.13), (0.16, 0.36, 0.09)]), 0.1, r)
        prev = None
        for i in range(5):
            u = i / 4
            d, z = L * u, G + 0.05 + L * (1.25 * u - 0.95 * u * u)
            w = 0.2 * s * math.sin(math.pi * min(0.97, 0.12 + 0.86 * u))
            cur = (at(x, y, t, d, -w, z), at(x, y, t, d, 0, z - 0.04 * s), at(x, y, t, d, w, z))
            if prev:
                for m in (0, 1):
                    q = [prev[m], cur[m], cur[m + 1], prev[m + 1]]
                    cc = c if m else tuple(v * 0.86 for v in c)
                    B.quad(q, cc, kind="leaf")
            prev = cur


def theme_el_nido():
    r = random.Random(241)
    en_ground()
    en_sea()
    en_foam(-0.12, 0.12, 0.7, 0.4, 0.2, (0.97, 0.97, 0.94), 0.045)
    en_foam(0.75, 0.16, 0.55, 1.9, 0.1, (0.86, 0.95, 0.92), 0.048)

    # ---- the two great cliffs that frame the cove, each a cluster of towers
    for (x, y, rx, ry, h) in ((-29, -37, 8, 7, 25), (-21.4, -34, 3.7, 3.8, 17), (-33, -24, 8, 7, 22), (-25.6, -26, 4.0, 3.4, 11),
                              (-18.3, -34.5, 1.7, 1.9, 6.6),
                              (29.5, -38, 8, 7, 26), (22, -35, 3.7, 3.8, 15.5), (33.5, -24, 8, 7, 22), (26, -27, 3.9, 3.4, 12),
                              (18.8, -36, 1.8, 1.9, 5.4)):
        en_karst(x, y, rx, ry, h, r, segs=34 if rx > 6 else 26, levels=15 if h > 15 else 11, tuft=1.5)
    # ---- islands: two standing clear in the bay, the rest dissolving into the haze
    en_karst(-11.8, -45, 3.1, 2.8, 7.4, r, segs=30, levels=12, notch=0.14, tuft=1.5, haze=0.08)
    en_karst(-8.6, -44.4, 1.3, 1.3, 4.0, r, notch=0.14, tuft=1.0, haze=0.08)
    en_karst(15.6, -60, 4.4, 3.8, 7.6, r, segs=30, levels=12, notch=0.1, tuft=1.6, haze=0.2)
    en_karst(10.8, -59.4, 2.5, 2.3, 4.6, r, notch=0.1, tuft=1.3, haze=0.2)
    for (x, y, rx, h, hz) in ((-22, -92, 8, 11, 0.4), (-9.5, -100, 5.5, 7, 0.45), (-3, -112, 5, 4.6, 0.52), (6.5, -98, 5.5, 8, 0.45),
                              (13, -108, 7, 6.4, 0.5), (30, -100, 10, 13, 0.42), (-36, -108, 10, 12, 0.5), (0.8, -82, 1.5, 1.8, 0.36)):
        en_karst(x, y, rx, rx * 0.6, h, r, segs=20, levels=8, notch=0.06, haze=hz)
    for (x, y, s) in ((-12.0, -30.5, 1.1), (-10.6, -31.4, 0.55), (13.2, -29.5, 1.5), (11.6, -30.6, 0.7), (-14.6, -24.5, 1.0), (15.4, -24.0, 1.2),
                      (3.8, -44, 0.7), (-3.5, -58, 0.9)):
        en_rock(x, y, s, r, wet=True)

    # ---- boats at anchor
    en_bangka(-6.0, -15.0, D(66), r, trim=(0.08, 0.36, 0.6), s=1.08)
    en_bangka(6.4, -15.4, D(-62), r, trim=(0.1, 0.42, 0.5), s=1.08)
    en_bangka(-14.2, -20.5, D(80), r, trim=(0.12, 0.3, 0.62))
    en_bangka(14.4, -21.5, D(-78), r, trim=(0.7, 0.2, 0.12))
    en_bangka(3.0, -36, D(50), r, trim=(0.75, 0.5, 0.1), s=0.9)

    # ---- the landing: low walls with a gap to the water, lamps, the flag
    en_wall(-5.7, -8.5, -1.9, -8.5, 0.72, r)
    en_wall(1.9, -8.5, 5.7, -8.5, 0.72, r)
    en_wall(-10.6, -8.9, -8.9, -8.5, 0.6, r)
    en_wall(9.6, -8.6, 10.9, -8.9, 0.6, r)
    en_wall(-10.9, -4.4, -10.9, 0.6, 0.6, r)
    for (x, y) in ((-1.5, -8.6), (6.15, -8.6), (-9.9, -9.9), (10.4, -9.9)):
        en_lamp(x, y)
    en_flag(-4.2, -9.1)
    # fiesta bunting strung between the lamps and the palms at the sides
    m_bunting((-9.9, -9.9, G + 1.95), (-13.6, -7.6, G + 1.9), 0.3, r, n=10)
    m_bunting((10.4, -9.9, G + 1.95), (13.4, -8.4, G + 1.9), 0.3, r, n=9)
    en_hut(12.0, -3.9, D(26), 1.12, r)
    B.box((0.55, 0.55, 0.5), (13.0, -1.5, G + 0.25), (0.45, 0.3, 0.17), rot=(0, 0, 0.3))
    B.box((0.58, 0.58, 0.06), (13.0, -1.5, G + 0.44), (0.32, 0.2, 0.1), rot=(0, 0, 0.3))

    # ---- palms, jungle at the foot of the cliffs, plants and stones on the sand
    for (x, y, h, lean, ang, s) in ((-12.6, -4.8, 5.0, 0.12, 200, 1.35), (-14.0, -8.2, 4.6, 0.2, 160, 1.2), (-17.0, -12.5, 5.0, 0.2, 60, 1.2),
                                    (-15.6, -16.0, 4.6, 0.25, 40, 1.05), (-20.5, -17.5, 5.4, 0.15, 90, 1.2),
                                    (14.9, -5.4, 5.2, 0.14, 330, 1.4), (13.6, -9.4, 4.7, 0.2, 20, 1.2), (17.0, -11.0, 5.2, 0.2, 150, 1.25),
                                    (16.0, -16.8, 4.8, 0.25, 130, 1.05), (20.5, -16.5, 5.6, 0.15, 100, 1.2), (18.0, -20.5, 4.6, 0.2, 140, 1.0)):
        en_palm(x, y, r, h=h, lean=lean, ang=D(ang), s=s)
    for k in range(64):  # jungle
        sg = -1 if k % 2 else 1
        x = sg * r.uniform(15.5, 31)
        y = r.uniform(-24, -9)
        if y < en_shore(x) + 1.6 or abs(x) < 15.5 + max(0, (-y - 16)) * 0.35:
            continue
        en_tuft(x, y, G + r.uniform(0.3, 0.9), r.uniform(1.0, 1.7), r, n=3)
        if k % 4 == 0:
            tree(x + sg * 1.5, y - 0.5, r.uniform(1.4, 2.0), r=r)
        elif k % 4 == 1:
            en_palm(x, y, r, s=r.uniform(1.0, 1.3))
    # inland, seen when looking around: a palm grove behind the beach and jungle hills beyond it
    for k in range(34):
        a = D(r.uniform(-18, 198))
        d = r.uniform(19, 33)
        x, y = d * math.cos(a), 2 + d * math.sin(a)
        if in_corridor(x, y, 2.5):  # the game clears what stands behind the player
            continue
        en_tuft(x, y, G + 0.5, r.uniform(1.1, 2.0), r, n=2)
        if k % 2:
            en_palm(x + 1, y + 1, r, s=r.uniform(1.0, 1.35))
        elif k % 4 == 0:
            tree(x - 1, y + 1.5, r.uniform(1.6, 2.2), r=r)
    for (x, y, rx, ry, h, hz) in ((-46, -4, 9, 14, 17, 0.12), (-44, 22, 10, 12, 13, 0.15), (46, -2, 9, 14, 18, 0.12), (45, 24, 11, 12, 12, 0.15),
                                  (-20, 48, 15, 9, 12, 0.2), (14, 50, 17, 9, 15, 0.2)):
        en_karst(x, y, rx, ry, h, r, segs=24, levels=9, haze=hz, tuft=0.8)
    for sg in (-1, 1):  # a green bank right under the rock
        for k in range(16):
            x = sg * (17.6 + k * 0.95)
            en_tuft(x, -27.5 + 0.35 * k + r.uniform(-1, 1), G + 0.5, r.uniform(1.3, 2.0), r, n=3)
    for (x, y, s) in ((-11.9, -3.4, 1.0), (-13.4, -6.4, 1.2), (-11.6, -9.9, 0.9), (-12.2, 1.6, 1.1), (-10.4, 3.4, 1.0), (-8.9, 5.2, 1.0),
                      (14.4, -2.6, 1.0), (12.6, -7.4, 1.1), (11.9, -9.7, 0.9), (12.4, 0.6, 1.1), (10.6, 3.6, 1.0), (9.0, 5.4, 1.0)):
        en_fern(x, y, s, r)
    for k in range(26):
        sg = r.choice((-1, 1))
        x, y = sg * r.uniform(9.4, 15), r.uniform(-9.5, 5)
        if math.hypot(x - 12.0, y + 3.9) < 2.6 or abs(x + 10.9) < 0.6:
            continue
        en_rock(x, y, r.uniform(0.1, 0.26), r)
    for (x, y, s) in ((-15.2, -11.6, 0.8), (-13.0, -12.6, 0.45), (14.8, -12.6, 0.7), (-11.3, 2.7, 0.45), (11.4, 2.4, 0.4)):
        en_rock(x, y, s, r)
    for k in range(34):
        x, y = r.uniform(-15, 15), r.uniform(-10.2, -9.0)
        (starfish if k % 7 == 0 else shell)(x, y, r.uniform(0, TAU), r)
    for (x, y, z, a, s_) in ((-3, -30, 6.0, 0.5, 0.9), (-1.6, -32, 6.6, 0.7, 0.8), (7, -38, 7.4, -0.4, 0.9)):
        gull(x, y, G + z, a, s_)
    return dict(sky="#e9cf9c", fog="#ecd6a8", sun="#ffd79a", hideTable=True, mirror=True,
                sunAt=[3.0, -46.0],  # low over the mouth of the cove, so shadows fall towards the player
                board=dict(light="#ece2cb", dark="#b8a27c", line="#fbf6ea", corner="#b5553a"))


THEMES["el_nido"] = theme_el_nido

for t in (THEMES if THEME == "all" else [THEME]):
    build(t)

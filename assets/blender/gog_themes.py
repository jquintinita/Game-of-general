"""Blocky Philippine-landmark backdrops for the Game of the Generals board.

Usage:
  blender --background --factory-startup --python gog_themes.py -- <theme|all> <out_dir> [render] [pieces_dir]

Each theme is one static GLB (<theme>.glb) centred on the board. Units match the game:
1 board square = 1 unit, board spans x in [-4.95, 4.95], z in [-4.45, 4.45] (three.js axes),
ground sits at y = GROUND. Nothing is placed inside the clear zone around the table.
A <theme>.json next to it gives sky/fog colours and a sun tint for the game to use.
"""
import bpy, bmesh, math, sys, os, json, random
from mathutils import Vector as V

argv = sys.argv[sys.argv.index("--") + 1:]
THEME = argv[0] if argv else "mayon"
OUT = argv[1] if len(argv) > 1 else os.getcwd()
DO_RENDER = len(argv) > 2 and argv[2] == "render"
PIECES = argv[3] if len(argv) > 3 else None
D = math.radians
GROUND = -0.3

# Blender is Z-up, -Y forward. glTF export maps Blender (x, y, z) -> three.js (x, z, -y),
# so Blender -Y (far side of the board for player 0's camera) becomes three.js -Z.

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)

MATS = {}
def m(name, rgb, rough=0.85, metal=0.0, emit=0.0):
    key = (name, rgb)
    if key in MATS:
        return MATS[key]
    mt = bpy.data.materials.new(name)
    mt.use_nodes = True
    b = mt.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    MATS[key] = mt
    return mt

def _fin(o, mat):
    o.data.materials.append(mat)
    for p in o.data.polygons:
        p.use_smooth = False
    return o

def box(mat, size, loc, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.scale = size
    return _fin(o, mat)

def cyl(mat, r, h, loc, segs=8, r2=None, rot=(0, 0, 0)):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=segs, radius=r, depth=h, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=segs, radius1=r, radius2=r2, depth=h, location=loc, rotation=rot)
    return _fin(bpy.context.object, mat)

def blob(mat, r, loc, scale=(1, 1, 1), segs=7, rings=4):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=r, location=loc)
    o = bpy.context.object; o.scale = scale
    return _fin(o, mat)

def in_clear(x, y, pad=0.0):
    return abs(x) < 7.2 + pad and abs(y) < 6.6 + pad

def ground(color, size=140):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, GROUND - 0.01))
    _fin(bpy.context.object, m("Ground", color, rough=1))

# ---------------------------------------------------------------- props
def palm(x, y, h=None, lean=None, s=1.0):
    rnd = random.random
    h = h or (3.2 + rnd() * 1.6) * s
    lean = lean if lean is not None else (rnd() - 0.5) * 0.5
    ang = rnd() * math.tau
    trunk = m("Palm Trunk", (0.32, 0.22, 0.12))
    leaf = m("Palm Leaf", (0.12, 0.42, 0.1))
    leaf2 = m("Palm Leaf Dark", (0.07, 0.3, 0.07))
    n = 6
    top = V((x, y, GROUND))
    for i in range(n):
        t = (i + 0.5) / n
        off = V((math.cos(ang), math.sin(ang), 0)) * lean * h * t * t
        p = V((x, y, GROUND + h * t)) + off
        box(trunk, (0.28 * s, 0.28 * s, h / n * 1.05), p, rot=(0, 0, ang + i * 0.3))
        top = p + V((0, 0, h / n / 2))
    for k in range(7):
        a = k * math.tau / 7 + rnd() * 0.3
        d = V((math.cos(a), math.sin(a), 0))
        c = top + d * 0.75 * s + V((0, 0, -0.15 * s))
        box(leaf if k % 2 else leaf2, (1.6 * s, 0.38 * s, 0.07 * s), c, rot=(0, D(18), a))
    for k in range(3):
        a = k * math.tau / 3
        blob(m("Coconut", (0.25, 0.17, 0.06)), 0.12 * s, top + V((math.cos(a) * 0.15, math.sin(a) * 0.15, -0.22)))

def tree(x, y, s=1.0, color=(0.1, 0.36, 0.1)):
    box(m("Trunk", (0.3, 0.2, 0.1)), (0.3 * s, 0.3 * s, 1.2 * s), (x, y, GROUND + 0.6 * s))
    box(m("Leaves", color), (1.4 * s, 1.4 * s, 1.0 * s), (x, y, GROUND + 1.6 * s))
    box(m("Leaves", color), (0.9 * s, 0.9 * s, 0.6 * s), (x, y, GROUND + 2.35 * s))

def acacia(x, y, s=1.0):
    box(m("Trunk", (0.3, 0.2, 0.1)), (0.35 * s, 0.35 * s, 2.0 * s), (x, y, GROUND + 1.0 * s))
    for i, (dx, dy) in enumerate(((0, 0), (0.9, 0.3), (-0.8, 0.4), (0.2, -0.9), (-0.4, -0.6))):
        box(m("Acacia", (0.13, 0.33, 0.1) if i % 2 else (0.09, 0.27, 0.07)), (2.0 * s, 2.0 * s, 0.7 * s),
            (x + dx * s, y + dy * s, GROUND + 2.3 * s + (i % 2) * 0.25 * s + i * 0.031))

def kubo(x, y, rot=0.0, s=1.0, tall_roof=False):
    """Bahay kubo / Ifugao hut: stilts, woven walls, thatched roof."""
    bamboo = m("Bamboo", (0.55, 0.42, 0.2))
    wall = m("Sawali Wall", (0.62, 0.5, 0.28))
    thatch = m("Nipa Thatch", (0.42, 0.3, 0.12))
    for dx in (-0.8, 0.8):
        for dy in (-0.7, 0.7):
            box(bamboo, (0.14 * s, 0.14 * s, 1.0 * s), _r(x, y, dx * s, dy * s, rot, GROUND + 0.5 * s), rot=(0, 0, rot))
    box(bamboo, (1.9 * s, 1.7 * s, 0.1 * s), _r(x, y, 0, 0, rot, GROUND + 1.0 * s), rot=(0, 0, rot))
    if not tall_roof:
        box(wall, (1.7 * s, 1.5 * s, 1.0 * s), _r(x, y, 0, 0, rot, GROUND + 1.55 * s), rot=(0, 0, rot))
        box(m("Window", (0.08, 0.05, 0.03)), (0.4 * s, 0.05 * s, 0.35 * s), _r(x, y, 0.3 * s, -0.76 * s, rot, GROUND + 1.6 * s), rot=(0, 0, rot))
        box(m("Door", (0.25, 0.15, 0.07)), (0.35 * s, 0.05 * s, 0.7 * s), _r(x, y, -0.4 * s, -0.76 * s, rot, GROUND + 1.4 * s), rot=(0, 0, rot))
        cyl(thatch, 1.55 * s, 1.1 * s, _r(x, y, 0, 0, rot, GROUND + 2.6 * s), segs=4, r2=0.05, rot=(0, 0, rot + D(45)))
        # ladder
        for k in range(4):
            box(bamboo, (0.4 * s, 0.06 * s, 0.05 * s), _r(x, y, -0.4 * s, -1.15 * s, rot, GROUND + 0.25 * s * k + 0.1), rot=(0, 0, rot))
    else:
        box(wall, (1.4 * s, 1.3 * s, 0.8 * s), _r(x, y, 0, 0, rot, GROUND + 1.45 * s), rot=(0, 0, rot))
        cyl(thatch, 1.5 * s, 2.2 * s, _r(x, y, 0, 0, rot, GROUND + 2.75 * s), segs=4, r2=0.05, rot=(0, 0, rot + D(45)))

def _r(x, y, dx, dy, rot, z):
    c, s_ = math.cos(rot), math.sin(rot)
    return (x + dx * c - dy * s_, y + dx * s_ + dy * c, z)

def cloud(x, y, z, s=1.0):
    w = m("Cloud", (0.95, 0.96, 0.98), rough=1)
    for dx, dz, sz in ((0, 0, 1.0), (1.3, -0.2, 0.75), (-1.2, -0.25, 0.8), (0.5, 0.45, 0.7)):
        box(w, (2.4 * sz * s, 1.6 * sz * s, 1.0 * sz * s), (x + dx * s, y, z + dz * s))

def rice_paddy(x, y, w, d, rot=0.0):
    box(m("Paddy Water", (0.25, 0.45, 0.5), rough=0.15), (w, d, 0.04), (x, y, GROUND + 0.01), rot=(0, 0, rot))
    rows = int(d / 0.5)
    for i in range(rows):
        yy = -d / 2 + (i + 0.5) * d / rows
        box(m("Rice Shoots", (0.3, 0.6, 0.12)), (w * 0.94, 0.16, 0.18), _r(x, y, 0, yy, rot, GROUND + 0.09), rot=(0, 0, rot))
    for sgn in (-1, 1):
        box(m("Dike", (0.32, 0.25, 0.14)), (w + 0.3, 0.25, 0.14), _r(x, y, 0, sgn * (d / 2 + 0.1), rot, GROUND + 0.07), rot=(0, 0, rot))

def scatter(fn, n, rmin, rmax, seed, arc=None, pad=1.0):
    rnd = random.Random(seed)
    placed = 0
    tries = 0
    while placed < n and tries < n * 30:
        tries += 1
        a = rnd.uniform(*(arc or (0, math.tau)))
        r = rnd.uniform(rmin, rmax)
        x, y = r * math.cos(a), r * math.sin(a)
        if in_clear(x, y, pad):
            continue
        fn(x, y, rnd)
        placed += 1

# ---------------------------------------------------------------- themes
def theme_mayon():
    random.seed(1)
    ground((0.28, 0.52, 0.18))
    # Mayon Volcano: a near-perfect stepped cone, far side of the board
    cx, cy = 0, -52
    tiers = 30
    for i in range(tiers):
        t = i / tiers
        r = 22 * (1 - t) ** 1.7 + 0.9
        h = 1.0
        col = (0.2, 0.42, 0.14) if t < 0.22 else (0.3, 0.36, 0.2) if t < 0.4 else (0.44, 0.4, 0.36) if t < 0.75 else (0.55, 0.53, 0.5)
        cyl(m(f"Mayon {i // 4}", col), r, h, (cx, cy, GROUND + h / 2 + i * h), segs=12)
    # crater glow + smoke plume
    cyl(m("Lava Glow", (1.0, 0.35, 0.05), emit=3), 1.0, 0.3, (cx, cy, GROUND + tiers * 1.0 + 0.05), segs=8)
    for k in range(7):
        s = 1.4 + k * 0.6
        box(m("Smoke", (0.85, 0.85, 0.85), rough=1), (s * 1.6, s, s * 1.1),
            (cx + 1.2 * k ** 1.2, cy + 0.6 * k, GROUND + tiers * 1.0 + 1.8 + k * 1.6))
    # lava gullies
    for a in (-0.3, 0.25):
        for i in range(6):
            r = 1.8 + i * 1.6
            z = GROUND + tiers * 1.0 - i * 1.6
            box(m("Gully", (0.2, 0.17, 0.15)), (0.6, 1.2, 0.3),
                (cx + r * math.sin(a), cy + r * math.cos(a) + 0.5, z), rot=(D(-35), 0, -a))
    # rice paddies around the table
    for i, (x, y, rot) in enumerate(((-13, -11, 0.1), (13, -11, -0.1), (-15, 2, 0.05), (15, 3, 0), (-12, 13, 0), (12, 13, 0.05), (0, -14, 0))):
        rice_paddy(x, y, 7, 5, rot)
    # Cagsawa-style ruined belfry
    stone = m("Old Stone", (0.5, 0.44, 0.36))
    bx, by = 10, -20
    box(stone, (2.4, 2.4, 6.5), (bx, by, GROUND + 3.25))
    box(stone, (1.8, 1.8, 2.2), (bx, by, GROUND + 7.6))
    box(m("Arch Shadow", (0.12, 0.1, 0.09)), (0.8, 0.1, 1.4), (bx, by - 1.2, GROUND + 7.4))
    box(m("Arch Shadow", (0.12, 0.1, 0.09)), (0.9, 0.1, 1.6), (bx, by - 1.2, GROUND + 4.2))
    for dx in (-3.5, 3.6):
        box(stone, (2.6, 0.8, 1.6 + random.random()), (bx + dx, by + 1.5, GROUND + 0.9))
    scatter(lambda x, y, r: palm(x, y), 26, 9, 32, 11)
    scatter(lambda x, y, r: kubo(x, y, r.uniform(0, 6.28)), 5, 11, 22, 12)
    for c in ((-25, -40, 30), (20, -35, 34), (-8, -30, 38), (30, 10, 25), (-30, 15, 26)):
        cloud(*c, s=1.8)
    return dict(sky="#9fd3f0", fog="#b9dff2", sun="#fff3dd", hideTable=True)

def theme_chocolate():
    random.seed(2)
    ground((0.36, 0.55, 0.2))
    brown = [m("Choco Hill A", (0.42, 0.26, 0.12)), m("Choco Hill B", (0.48, 0.32, 0.15)),
             m("Choco Hill C", (0.38, 0.3, 0.14))]
    green = m("Hill Base", (0.24, 0.45, 0.14))
    rnd = random.Random(5)
    hills = []
    tries = 0
    while len(hills) < 46 and tries < 3000:
        tries += 1
        a = rnd.uniform(0, math.tau)
        r = rnd.uniform(11, 48)
        x, y = r * math.cos(a), r * math.sin(a)
        s = rnd.uniform(2.6, 4.2) * (1 + r / 60)
        if in_clear(x, y, s):
            continue
        if any((x - hx) ** 2 + (y - hy) ** 2 < (s + hs) ** 2 * 0.8 for hx, hy, hs in hills):
            continue
        hills.append((x, y, s))
    for x, y, s in hills:
        # rounded, stepped "kiss" hill: 3 stacked tiers + cap
        cyl(green, s * 1.05, s * 0.35, (x, y, GROUND + s * 0.17), segs=9)
        cyl(rnd.choice(brown), s * 0.95, s * 0.55, (x, y, GROUND + s * 0.6), segs=9, r2=s * 0.7)
        cyl(rnd.choice(brown), s * 0.7, s * 0.4, (x, y, GROUND + s * 1.05), segs=9, r2=s * 0.35)
        blob(rnd.choice(brown), s * 0.38, (x, y, GROUND + s * 1.2), scale=(1, 1, 0.6), segs=8, rings=4)
    # viewing deck on a hill behind the board
    x, y, s = 0, -20, 4.6
    cyl(green, s * 1.05, s * 0.35, (x, y, GROUND + s * 0.17), segs=9)
    cyl(brown[1], s * 0.95, s * 0.9, (x, y, GROUND + s * 0.8), segs=9, r2=s * 0.45)
    white = m("Deck White", (0.9, 0.9, 0.86))
    box(white, (3.6, 3.6, 0.3), (x, y, GROUND + s * 1.3))
    for dx in (-1.5, 1.5):
        for dy in (-1.5, 1.5):
            box(white, (0.2, 0.2, 1.6), (x + dx, y + dy, GROUND + s * 1.3 + 0.8))
    cyl(m("Deck Roof", (0.6, 0.15, 0.1)), 2.9, 1.1, (x, y, GROUND + s * 1.3 + 2.1), segs=4, r2=0.1, rot=(0, 0, D(45)))
    # stairs down the hill
    for k in range(10):
        box(white, (1.0, 0.5, 0.15), (x, y + 2.3 + k * 0.45, GROUND + s * 1.25 - k * 0.55))
    scatter(lambda x, y, r: palm(x, y, s=0.9), 18, 8, 26, 21)
    scatter(lambda x, y, r: tree(x, y, r.uniform(0.8, 1.3)), 16, 8, 26, 22)
    for c in ((-22, -40, 26), (18, -38, 30), (32, 6, 24), (-34, 10, 24)):
        cloud(*c, s=1.7)
    return dict(sky="#a8d8ee", fog="#c4e3ef", sun="#fff1d6", hideTable=True)

def theme_banaue():
    random.seed(3)
    ground((0.24, 0.42, 0.16))
    rnd = random.Random(7)
    terrace = [m("Terrace A", (0.3, 0.56, 0.14)), m("Terrace B", (0.36, 0.6, 0.16)), m("Terrace C", (0.26, 0.5, 0.12))]
    wall = m("Terrace Wall", (0.2, 0.3, 0.1))
    water = m("Terrace Water", (0.35, 0.55, 0.6), rough=0.15)

    def terraced_hill(cx, cy, r0, steps, h, seed):
        rr = random.Random(seed)
        for i in range(steps):
            t = i / steps
            r = r0 * (1 - t) + 1.2
            cyl(wall, r, h, (cx, cy, GROUND + h / 2 + i * h), segs=14, rot=(0, 0, rr.uniform(0, 1)))
            cyl(rr.choice(terrace), r - 0.35, 0.06, (cx, cy, GROUND + (i + 1) * h + 0.02), segs=14)
            if i % 3 == 1:
                cyl(water, r - 0.5, 0.07, (cx, cy, GROUND + (i + 1) * h + 0.03), segs=14)
    # amphitheatre of terraces wrapping the far side
    for cx, cy, r0, st in ((-20, -30, 16, 16), (8, -36, 19, 19), (30, -22, 14, 14), (-34, -8, 12, 12),
                           (34, 6, 12, 12), (-30, 22, 11, 10), (28, 26, 11, 10)):
        terraced_hill(cx, cy, r0, st, 1.05, int(cx * 7 + cy))
    # blue mountain range behind
    for i in range(9):
        a = D(200 + i * 18)
        r = 70
        h = rnd.uniform(18, 30)
        cyl(m("Far Mountain", (0.28, 0.4, 0.45)), rnd.uniform(14, 20), h, (r * math.cos(a), r * math.sin(a), GROUND + h / 2),
            segs=6, r2=2, rot=(0, 0, rnd.uniform(0, 1)))
    # Ifugao huts on stilts
    for x, y in ((-11, -12), (12, -13), (-14, 9), (14, 10), (0, -17)):
        kubo(x, y, rnd.uniform(0, 6.28), s=1.1, tall_roof=True)
    # low paddies near the table
    for x, y in ((-11, -3), (11, -2), (-10, 12), (10, 13)):
        rice_paddy(x, y, 5, 4, rnd.uniform(-0.2, 0.2))
    scatter(lambda x, y, r: tree(x, y, r.uniform(0.9, 1.5), (0.08, 0.3, 0.1)), 24, 9, 30, 31)
    # mist
    for c in ((-18, -26, 14), (14, -30, 17), (30, -14, 12), (-32, 0, 11)):
        cloud(*c, s=2.2)
    return dict(sky="#b6d6e2", fog="#cfe0e4", sun="#fff6e8", hideTable=True)

def theme_intramuros():
    random.seed(4)
    ground((0.45, 0.41, 0.34))
    stone = m("Adobe Stone", (0.48, 0.4, 0.3))
    stone_dk = m("Adobe Dark", (0.36, 0.3, 0.22))
    moss = m("Moss", (0.2, 0.32, 0.12))
    grass = m("Lawn", (0.26, 0.48, 0.16))
    # lawn square around the table
    box(grass, (30, 26, 0.04), (0, 0, GROUND + 0.01))
    box(m("Path", (0.6, 0.55, 0.46)), (3, 26, 0.05), (0, 0, GROUND + 0.02))
    # city walls: a square ring with crenellations and corner bastions
    R = 18
    H = 4.0
    for side in range(4):
        rot = side * math.pi / 2
        for k in range(-8, 9):
            if side == 0 and abs(k) <= 1:
                continue        # gate gap on the far side
            p = _r(0, 0, k * 2.25, -R, rot, GROUND + H / 2)
            box(stone if k % 2 else stone_dk, (2.3, 2.6, H), p, rot=(0, 0, rot))
            box(stone, (1.0, 2.6, 0.8), _r(0, 0, k * 2.25 - 0.55, -R, rot, GROUND + H + 0.4), rot=(0, 0, rot))
            if k % 3 == 0:
                box(moss, (2.3, 0.1, 0.9), _r(0, 0, k * 2.25, -R - 1.31, rot, GROUND + 0.45), rot=(0, 0, rot))
    for sx in (-1, 1):
        for sy in (-1, 1):
            cyl(stone_dk, 3.2, H + 1, (sx * R, sy * R, GROUND + (H + 1) / 2), segs=5, rot=(0, 0, D(45 * sx * sy)))
            cyl(stone, 3.3, 0.5, (sx * R, sy * R, GROUND + H + 1.25), segs=5, rot=(0, 0, D(45 * sx * sy)))
    # Fort Santiago-style gate on the far wall
    gx, gy = 0, -R
    box(stone, (8, 3.4, 7), (gx, gy, GROUND + 3.5))
    box(m("Gate Dark", (0.08, 0.06, 0.05)), (2.4, 3.6, 3.6), (gx, gy, GROUND + 1.8))
    box(stone_dk, (3.2, 3.6, 0.6), (gx, gy, GROUND + 3.9))
    box(stone, (5, 3.0, 2.2), (gx, gy, GROUND + 8.1))
    for dx in (-3.2, -1.6, 0, 1.6, 3.2):
        box(stone, (0.8, 3.4, 0.8), (gx + dx, gy, GROUND + 7.4))
    cyl(m("Gate Seal", (0.75, 0.62, 0.2), metal=0.6, rough=0.4), 0.8, 0.2, (gx, gy - 1.75, GROUND + 5.6), segs=8, rot=(D(90), 0, 0))
    # cathedral beyond the walls: nave, dome, bell tower
    cx, cy = -6, -32
    church = m("Church Stone", (0.7, 0.64, 0.52))
    box(church, (10, 22, 9), (cx, cy, GROUND + 4.5))
    box(church, (12, 3, 13), (cx, cy + 11.5, GROUND + 6.5))       # facade
    box(m("Rose Window", (0.2, 0.25, 0.45), emit=0.4), (2.2, 0.3, 2.2), (cx, cy + 13.05, GROUND + 9))
    box(m("Gate Dark", (0.08, 0.06, 0.05)), (2.6, 0.3, 4), (cx, cy + 13.05, GROUND + 2))
    cyl(church, 4.2, 3, (cx, cy - 4, GROUND + 10.5), segs=8)
    blob(m("Dome", (0.35, 0.42, 0.38), rough=0.5), 4.3, (cx, cy - 4, GROUND + 12), scale=(1, 1, 0.85), segs=8, rings=5)
    cyl(church, 0.5, 2.5, (cx, cy - 4, GROUND + 16.6), segs=6)
    tx = cx + 8
    box(church, (4, 4, 16), (tx, cy + 6, GROUND + 8))
    box(church, (3.2, 3.2, 4), (tx, cy + 6, GROUND + 18))
    cyl(m("Dome", (0.35, 0.42, 0.38), rough=0.5), 2.2, 2.5, (tx, cy + 6, GROUND + 21.2), segs=8, r2=0.3)
    # gas lamps along the lawn
    for x in (-9, 9):
        for y in (-9, -2, 5, 11):
            box(m("Lamp Post", (0.06, 0.06, 0.06)), (0.15, 0.15, 3), (x, y, GROUND + 1.5))
            box(m("Lamp Glow", (1.0, 0.85, 0.5), emit=2), (0.45, 0.45, 0.5), (x, y, GROUND + 3.2))
    scatter(lambda x, y, r: acacia(x, y, r.uniform(1.0, 1.5)), 12, 9.5, 15, 41, pad=1.5)
    scatter(lambda x, y, r: acacia(x, y, r.uniform(1.2, 1.7)), 16, 24, 40, 42)
    for c in ((-25, -45, 30), (22, -40, 34), (35, 5, 26)):
        cloud(*c, s=1.8)
    return dict(sky="#9ccbe6", fog="#bcd9e8", sun="#ffefcf", hideTable=True)

def theme_boracay():
    random.seed(5)
    sand = (0.93, 0.88, 0.76)
    ground(sand)
    # sea: turquoise shallows to deep blue on the far side
    for i, (y0, col) in enumerate(((-8, (0.35, 0.82, 0.8)), (-16, (0.15, 0.62, 0.72)), (-30, (0.06, 0.38, 0.6)))):
        box(m(f"Sea {i}", col, rough=0.08), (220, 120, 0.05 + i * 0.01), (0, y0 - 60, GROUND + 0.02 + i * 0.01))
    # gentle wave lines
    rnd = random.Random(9)
    for k in range(40):
        x = rnd.uniform(-60, 60); y = rnd.uniform(-9, -50)
        box(m("Wave", (0.9, 0.97, 0.98), rough=0.4), (rnd.uniform(1.5, 4), 0.18, 0.05), (x, y, GROUND + 0.07))
    box(m("Foam", (0.97, 0.99, 1.0)), (220, 0.5, 0.06), (0, -8.2, GROUND + 0.06))
    # Willy's Rock-style islet
    rock = m("Rock", (0.32, 0.3, 0.28))
    for (dx, dy, s) in ((0, 0, 2.6), (1.4, 0.6, 1.8), (-1.3, 0.4, 1.6), (0.3, -0.9, 1.4)):
        blob(rock, s, (-14 + dx, -22 + dy, GROUND + s * 0.5), scale=(1, 1, 1.2), segs=6, rings=4)
    for k in range(3):
        box(m("Rock Grass", (0.2, 0.4, 0.12)), (1.0, 1.0, 0.6), (-14 + k * 0.5 - 0.5, -22, GROUND + 3.9 + k * 0.1))
    # paraw sailboats
    def paraw(x, y, rot, sail):
        hull = m("Hull", (0.85, 0.85, 0.8))
        box(hull, (0.8, 4.2, 0.5), (x, y, GROUND + 0.3), rot=(0, 0, rot))
        for sgn in (-1, 1):
            box(m("Outrigger", (0.3, 0.2, 0.1)), (0.16, 3.6, 0.16), _r(x, y, sgn * 1.8, 0, rot, GROUND + 0.2), rot=(0, 0, rot))
            box(m("Outrigger", (0.3, 0.2, 0.1)), (3.6, 0.12, 0.12), _r(x, y, 0, sgn * 1.0, rot, GROUND + 0.45), rot=(0, 0, rot))
        box(m("Mast", (0.3, 0.2, 0.1)), (0.1, 0.1, 4.2), (x, y, GROUND + 2.4))
        bm = bmesh.new()
        pts = [V((0, 0.1, 0.6)), V((0, 2.0, 1.0)), V((0, 0.0, 4.4))]
        vs = [bm.verts.new(_r(x, y, p.x, p.y, rot, GROUND + p.z)) for p in pts]
        bm.faces.new(vs)
        me = bpy.data.meshes.new("sail"); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new("sail", me); bpy.context.collection.objects.link(o)
        o.modifiers.new("s", "SOLIDIFY").thickness = 0.05
        _fin(o, m(f"Sail {sail}", sail))
    paraw(-4, -15, 0.3, (0.9, 0.3, 0.15))
    paraw(8, -19, -0.2, (0.95, 0.75, 0.15))
    paraw(22, -28, 0.5, (0.15, 0.55, 0.8))
    paraw(-26, -30, -0.4, (0.85, 0.15, 0.4))
    # beach umbrellas and loungers near the table
    for (x, y, col) in ((-10, -5, (0.9, 0.2, 0.15)), (10, -4, (0.1, 0.5, 0.85)), (-11, 6, (0.95, 0.75, 0.1)), (11, 7, (0.2, 0.7, 0.35))):
        box(m("Pole", (0.85, 0.85, 0.85)), (0.1, 0.1, 2.6), (x, y, GROUND + 1.3))
        cyl(m(f"Umbrella {col}", col), 1.5, 0.6, (x, y, GROUND + 2.6), segs=8, r2=0.1)
        box(m("Lounger", (0.95, 0.95, 0.92)), (0.8, 1.9, 0.2), (x + 1.2, y + 0.4, GROUND + 0.3))
    # palms lining the shore and inland
    scatter(lambda x, y, r: palm(x, y, lean=r.uniform(0.2, 0.6)), 30, 9, 30, 51, arc=(D(-20), D(200)))
    scatter(lambda x, y, r: palm(x, y, lean=r.uniform(0.1, 0.5)), 6, 9, 14, 52, arc=(D(200), D(340)))
    for c in ((-30, -60, 18), (25, -55, 22), (0, -70, 26)):
        cloud(*c, s=2.0)
    return dict(sky="#ffc59a", fog="#ffd7b5", sun="#ffd3a0", hideTable=True)

THEMES = dict(mayon=theme_mayon, chocolate_hills=theme_chocolate, banaue=theme_banaue,
              intramuros=theme_intramuros, boracay=theme_boracay)

def join_all(name):
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = o.data.name = name
    return o

def add_preview_stand_ins():
    """Board + a few pieces, only for the preview render (not exported)."""
    board = bpy.data.materials.new("Board"); board.use_nodes = True
    board.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.36, 0.2, 0.1, 1)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -0.1))
    b = bpy.context.object; b.scale = (9.9, 8.9, 0.36); b.data.materials.append(board)
    for i in range(9):
        for j in range(8):
            col = (0.5, 0.55, 0.25, 1) if (i + j) % 2 else (0.82, 0.76, 0.55, 1)
            mt = bpy.data.materials.new(f"sq{i}{j}"); mt.use_nodes = True
            mt.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = col
            bpy.ops.mesh.primitive_cube_add(size=1, location=(i - 4, j - 3.5, 0.08))
            s = bpy.context.object; s.scale = (0.98, 0.98, 0.02); s.data.materials.append(mt)
    if PIECES and os.path.isdir(PIECES):
        keys = ["general5", "colonel", "captain", "sergeant", "private", "spy", "flag", "major", "lt1"]
        for i, k in enumerate(keys):
            before = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=os.path.join(PIECES, f"{k}.glb"))
            for o in set(bpy.data.objects) - before:
                if o.parent is None:
                    o.scale = (0.56, 0.56, 0.56)
                    o.location = (i - 4, 2.5 - (i % 2), 0.09)
                    o.rotation_euler = (0, 0, math.pi)
                    if o.animation_data:
                        o.animation_data.action = None
                        for t in o.animation_data.nla_tracks:
                            t.mute = True

def render_preview(meta, path):
    scene = bpy.context.scene
    add_preview_stand_ins()
    def hexrgb(h):
        h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    sky = hexrgb(meta["sky"])
    w = bpy.data.worlds.new("w"); w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (*[c ** 2.2 for c in sky], 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
    scene.world = w
    bpy.ops.object.light_add(type="SUN", location=(0, 0, 20))
    sun = bpy.context.object; sun.data.energy = 3.2; sun.rotation_euler = (D(50), D(10), D(-30))
    sun.data.color = hexrgb(meta["sun"])
    sun.data.angle = D(3)
    scene.view_settings.view_transform = "Standard"
    scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"
    scene.cycles.samples = 24; scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1280, 800
    # views: the game's fixed player-0 camera (fov 42 vertical, 47 deg elevation, ~13 units out)
    # and a lower, wider "navigate" view that shows the landmark
    tgt = bpy.data.objects.new("tgt", None); bpy.context.collection.objects.link(tgt)
    for tag, dist, elev, aim in (("game", 13.0, 47, (0, 0.0, 0)), ("wide", 30.0, 16, (0, -10.0, 5.0))):
        bpy.ops.object.camera_add(location=(0, math.cos(D(elev)) * dist, math.sin(D(elev)) * dist))
        cam = bpy.context.object; scene.camera = cam
        cam.data.sensor_fit = "VERTICAL"; cam.data.angle = D(42); cam.data.clip_end = 400
        tgt.location = aim
        cam.constraints.new("TRACK_TO").target = tgt
        out = path.replace(".png", f"_{tag}.png")
        scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        print("RENDERED", out)

def build(name):
    reset()
    MATS.clear()
    meta = THEMES[name]()
    obj = join_all(name)
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    os.makedirs(OUT, exist_ok=True)
    glb = os.path.join(OUT, f"{name}.glb")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True, export_yup=True)
    meta.update(id=name, ground=GROUND, clearZone=[7.2, 6.6], tris=tris)
    with open(os.path.join(OUT, f"{name}.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print("EXPORTED", name, os.path.getsize(glb), "TRIS", tris)
    if DO_RENDER:
        render_preview(meta, os.path.join(OUT, f"{name}_preview.png"))

for t in (THEMES if THEME == "all" else [THEME]):
    build(t)

"""Army camp kit for the landmark boards: barracks, a truck, tents, sandbags, crates, fuel drums, a watchtower,
a campfire, ammo boxes with a rifle rack, a field gun, tank traps and a camp flag.

Usage:
  python -c "import sys; sys.argv=['x','--','<out_dir>']; exec(open('assets/blender/gog_camp.py').read())"
  (or: blender --background --factory-startup --python gog_camp.py -- <out_dir>)

Writes <out_dir>/camp.glb with one node per prop, each built around its own origin with its
ground at z = 0 and its front toward -Y (+Z in the game). The game places copies of them around
the board on each map (client/src/scene/Camp.tsx). Built with gog_themes.py's vertex-colour builder
and its material kinds, so flags flutter, metal shines and the fire flickers like the scenery.
"""
import math
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.join(os.getcwd(), "assets", "blender")
_src = open(os.path.join(_HERE, "gog_themes.py"), encoding="utf-8").read()
_src = _src[: _src.index("\nfor t in (THEMES if")]
_argv = sys.argv
sys.argv = [_argv[0], "--", "none", "/tmp"]  # gog_themes.py reads its own arguments
exec(compile(_src, os.path.join(_HERE, "gog_themes.py"), "exec"), globals())
sys.argv = _argv
OUT_DIR = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "."

D = math.radians
OLIVE = (0.3, 0.33, 0.16)
OLIVE_DK = (0.2, 0.23, 0.1)
CANVAS = (0.46, 0.45, 0.3)
CANVAS_DK = (0.32, 0.31, 0.2)
WOOD = (0.42, 0.28, 0.15)
WOOD_DK = (0.28, 0.18, 0.09)
PLANK = (0.5, 0.36, 0.2)
TIN = (0.55, 0.57, 0.58)
SAND = (0.66, 0.58, 0.4)
SAND_DK = (0.55, 0.47, 0.31)
STONE = (0.45, 0.43, 0.4)
BLACK = (0.06, 0.06, 0.06)
DARK = (0.1, 0.09, 0.08)
YELLOW = (0.85, 0.66, 0.12)
RED = (0.62, 0.12, 0.08)
GLASS_LT = (0.75, 0.85, 0.9)


def cyl(r, h, loc, color, segs=10, rot=(0, 0, 0), kind="matte", jitter=0.03):
    B.cone(r, r, h, loc, color, segs=segs, rot=rot, kind=kind, jitter=jitter)


def rod(a, b, r, color, segs=6, kind="matte"):
    """A thin cylinder from point a to point b."""
    from mathutils import Vector
    a, b = Vector(a), Vector(b)
    d = b - a
    q = d.to_track_quat("Z", "Y").to_euler()
    B.cone(r, r, d.length, tuple((a + b) / 2), color, segs=segs, rot=tuple(q), kind=kind, jitter=0.02)


def sandbag(x, y, z, a, color=None):
    c = color or jit(SAND, 0.1)
    B.box((0.34, 0.2, 0.12), (x, y, z + 0.06), c, rot=(0, 0, a), jitter=0.06)
    B.box((0.3, 0.17, 0.03), (x, y, z + 0.125), mix(c, (1, 1, 1), 0.08), rot=(0, 0, a), jitter=0.04)


def sandbag_arc(cx, cy, r, a0, a1, rows=3, z0=0.0):
    for row in range(rows):
        n = max(2, int(abs(a1 - a0) * r / 0.33))
        off = 0.5 if row % 2 else 0.0
        for i in range(n):
            t = (i + off) / n
            if t > 1:
                continue
            a = a0 + (a1 - a0) * t
            sandbag(cx + r * math.cos(a), cy + r * math.sin(a), z0 + row * 0.13, a + math.pi / 2)


def sandbag_line(x0, x1, y, rows=3, z0=0.0):
    n = int((x1 - x0) / 0.33)
    for row in range(rows):
        off = 0.165 if row % 2 else 0.0
        for i in range(n):
            x = x0 + off + i * 0.33
            if x > x1:
                continue
            sandbag(x, y, z0 + row * 0.13, 0)


# ------------------------------------------------------------------ props
def barracks():
    """Quonset hut: plank deck, low olive walls, a curved corrugated-tin roof, door, windows, steps."""
    L, W = 3.4, 1.7
    B.box((L + 0.2, W + 0.3, 0.14), (0, 0, 0.07), WOOD_DK)
    B.box((L, W, 0.5), (0, 0, 0.39), OLIVE)
    # curved roof: tin strips round a half cylinder along X
    R, zc, n = W / 2 + 0.04, 0.64, 10
    for i in range(n):
        a = math.pi * (i + 0.5) / n
        y, z = -R * math.cos(a), zc + R * math.sin(a)
        seg = math.pi * R / n + 0.02
        B.box((L + 0.12, seg, 0.04), (0, y, z), jit(TIN, 0.05), rot=(math.pi / 2 - a, 0, 0), kind="metal", jitter=0.03)
    for k in range(-5, 6):  # corrugation ribs
        x = k * L / 11
        for i in range(n):
            a = math.pi * (i + 0.5) / n
            B.box((0.025, math.pi * R / n + 0.02, 0.05), (x, -(R + 0.01) * math.cos(a), zc + (R + 0.01) * math.sin(a)),
                  mix(TIN, BLACK, 0.2), rot=(math.pi / 2 - a, 0, 0), kind="metal", jitter=0.02)
    # stepped end walls (blocky half discs) with a vent
    for sx in (-1, 1):
        x = sx * (L / 2 - 0.02)
        rows = 12
        for j in range(rows):
            z = zc + (j + 0.5) * R / rows
            half = math.sqrt(max(0.0, R * R - (z - zc) ** 2))
            B.box((0.08, 2 * half, R / rows + 0.01), (x, 0, z), jit(OLIVE_DK, 0.05))
        B.box((0.1, 0.36, 0.14), (x + sx * 0.01, 0, zc + 0.45), DARK)
    # front: door with a little porch roof, windows, steps, sign
    fy = -W / 2 - 0.02
    B.box((0.5, 0.06, 0.72), (0, fy, 0.5), WOOD_DK)
    B.box((0.42, 0.07, 0.64), (0, fy - 0.01, 0.48), WOOD)
    B.box((0.05, 0.08, 0.05), (0.14, fy - 0.04, 0.5), YELLOW, kind="metal")
    B.box((0.8, 0.5, 0.05), (0, fy - 0.22, 0.92), jit(TIN, 0.04), rot=(D(12), 0, 0), kind="metal")
    for sx in (-1, 1):
        rod((sx * 0.36, fy - 0.42, 0.14), (sx * 0.36, fy - 0.42, 0.88), 0.03, WOOD)
    B.box((0.7, 0.3, 0.08), (0, fy - 0.2, 0.1), PLANK)
    B.box((0.7, 0.26, 0.07), (0, fy - 0.42, 0.04), PLANK)
    for wx in (-1.15, -0.65, 0.65, 1.15):
        B.box((0.34, 0.05, 0.26), (wx, fy, 0.5), WOOD_DK)
        B.box((0.28, 0.06, 0.2), (wx, fy - 0.005, 0.5), GLASS_LT, kind="glass")
    B.box((0.7, 0.04, 0.18), (0, fy - 0.03, 1.05), WOOD_DK)
    B.box((0.62, 0.05, 0.12), (0, fy - 0.035, 1.05), (0.85, 0.82, 0.7))
    B.box((0.2, 0.06, 0.05), (0, fy - 0.06, 1.05), RED)
    # a few sandbags by the door and a bench
    for i, x in enumerate((-0.75, -0.45, 0.45, 0.75)):
        sandbag(x, fy - 0.32, 0.14 + (0.13 if i in (1, 2) else 0), 0)
    B.box((0.8, 0.2, 0.05), (1.05, fy - 0.35, 0.32), PLANK)
    for dx in (0.7, 1.4):
        B.box((0.06, 0.16, 0.26), (dx, fy - 0.35, 0.17), WOOD_DK)


def tent():
    """Pup tent: A-frame canvas with an open front flap, poles, guy ropes and pegs."""
    L, H, W = 1.7, 0.8, 1.2
    slope = math.atan2(H, W / 2)
    side = math.hypot(H, W / 2)
    for s in (-1, 1):
        B.box((L, side, 0.035), (0, s * W / 4, H / 2), jit(CANVAS, 0.05), rot=(-s * slope, 0, 0), jitter=0.05)
        # seam stripes
        B.box((L + 0.01, 0.04, 0.04), (0, s * W / 4 * 0.5, H * 0.75), CANVAS_DK, rot=(-s * slope, 0, 0))
    B.box((L + 0.06, 0.06, 0.06), (0, 0, H), CANVAS_DK)
    # back wall and front: a dark opening with one flap tied back
    for x, open_ in ((L / 2, False), (-L / 2, True)):
        if open_:
            B.tri([(x, -W / 2, 0.01), (x, 0.0, H - 0.02), (x, 0.0, 0.01)], DARK)
            B.tri([(x, 0.0, 0.01), (x, 0.0, H - 0.02), (x, W / 2, 0.01)], DARK)
            B.tri([(x - 0.01, 0.0, H - 0.02), (x - 0.25, -W / 2 - 0.1, 0.02), (x - 0.01, -0.12, 0.02)], CANVAS)
        else:
            B.tri([(x, -W / 2, 0.01), (x, W / 2, 0.01), (x, 0.0, H)], CANVAS_DK)
    for x in (-L / 2 - 0.02, L / 2 + 0.02):
        rod((x, 0, 0), (x, 0, H + 0.12), 0.025, WOOD)
        for s in (-1, 1):
            rod((x, 0, H + 0.08), (x + (0.35 if x > 0 else -0.35), 0, 0.02), 0.008, (0.8, 0.78, 0.68))
    for x in (-0.6, 0.0, 0.6):
        for s in (-1, 1):
            B.box((0.05, 0.05, 0.12), (x, s * (W / 2 + 0.1), 0.05), WOOD_DK)
    # bedroll peeking out of the door
    cyl(0.1, 0.5, (-L / 2 + 0.15, 0.25, 0.1), OLIVE_DK, rot=(D(90), 0, 0))


def command_tent():
    """Big square command tent: canvas walls, pyramid roof, open door with a map table inside and a flag."""
    S, Hw = 2.0, 0.85
    for s in (-1, 1):
        B.box((S, 0.05, Hw), (0, s * S / 2, Hw / 2), jit(CANVAS, 0.04)) if s > 0 else None
        B.box((0.05, S, Hw), (s * S / 2, 0, Hw / 2), jit(CANVAS, 0.04))
    # front wall with a wide door opening
    for sx in (-1, 1):
        B.box((0.62, 0.05, Hw), (sx * 0.69, -S / 2, Hw / 2), jit(CANVAS, 0.04))
    B.box((0.76, 0.05, 0.22), (0, -S / 2, Hw - 0.11), CANVAS)
    B.box((0.76, 0.04, Hw - 0.22), (0, -S / 2 + 0.3, (Hw - 0.22) / 2), DARK)
    B.box((0.3, 0.6, 0.05), (-0.42, -S / 2 - 0.25, 0.62), CANVAS_DK, rot=(D(35), 0, 0))
    B.box((0.3, 0.6, 0.05), (0.42, -S / 2 - 0.25, 0.62), CANVAS_DK, rot=(D(35), 0, 0))
    B.cone(S * 0.78, 0.06, 0.75, (0, 0, Hw + 0.37), jit(CANVAS_DK, 0.03), segs=4, rot=(0, 0, D(45)))
    B.box((S + 0.1, S + 0.1, 0.06), (0, 0, Hw + 0.02), CANVAS_DK)
    # map table seen through the door
    B.box((0.6, 0.4, 0.05), (0, -0.4, 0.42), WOOD)
    B.box((0.5, 0.3, 0.01), (0, -0.4, 0.45), (0.8, 0.75, 0.55))
    # flag on the peak
    rod((0, 0, Hw + 0.6), (0, 0, Hw + 1.5), 0.025, WOOD_DK)
    B.box((0.55, 0.02, 0.32), (0.29, 0, Hw + 1.32), OLIVE_DK, kind="cloth")
    B.box((0.16, 0.025, 0.16), (0.29, 0, Hw + 1.32), YELLOW, kind="cloth", rot=(0, D(45), 0))
    # guy ropes and pegs
    for sx in (-1, 1):
        for sy in (-1, 1):
            rod((sx * S / 2, sy * S / 2, Hw), (sx * (S / 2 + 0.4), sy * (S / 2 + 0.4), 0.02), 0.008, (0.8, 0.78, 0.68))
            B.box((0.05, 0.05, 0.1), (sx * (S / 2 + 0.4), sy * (S / 2 + 0.4), 0.05), WOOD_DK)


def sandbags():
    """Curved sandbag wall with a gap, like a firing position."""
    sandbag_arc(0, 0.9, 1.25, D(200), D(340), rows=4)


def sandbags_line():
    sandbag_line(-1.0, 1.0, 0, rows=3)


def crates():
    """Stack of supply crates with dark slats and stencils."""
    for (x, y, z, s, a) in ((0, 0, 0, 0.5, 0), (0.52, 0.05, 0, 0.46, D(8)), (0.22, 0.02, 0.5, 0.44, D(-6)), (-0.42, -0.15, 0, 0.36, D(20))):
        c = jit(WOOD, 0.08)
        B.box((s, s, s), (x, y, z + s / 2), c, rot=(0, 0, a))
        for dz in (0.08, s - 0.08):
            B.box((s + 0.02, s + 0.02, 0.05), (x, y, z + dz), WOOD_DK, rot=(0, 0, a))
        B.box((s * 0.5, 0.01, s * 0.18), (x - math.sin(a) * 0.0, y - s / 2 - 0.006, z + s * 0.55), (0.12, 0.12, 0.1), rot=(0, 0, a))


def drums():
    """Fuel drums: two standing, one on its side."""
    for (x, y, c) in ((0, 0, OLIVE), (0.36, 0.1, (0.25, 0.32, 0.45)), (0.12, 0.38, RED)):
        cyl(0.17, 0.5, (x, y, 0.25), jit(c, 0.05), segs=12, kind="gloss")
        for z in (0.12, 0.38):
            cyl(0.178, 0.025, (x, y, z), mix(c, BLACK, 0.35), segs=12, kind="gloss")
        cyl(0.04, 0.02, (x + 0.07, y, 0.505), BLACK, segs=6)
    cyl(0.17, 0.5, (-0.38, 0.05, 0.17), jit(OLIVE_DK, 0.05), segs=12, rot=(0, D(90), D(20)), kind="gloss")


def watchtower():
    """Wooden watchtower: braced legs, ladder, sandbagged platform, tin roof and a searchlight."""
    s, Hp, Hr = 0.6, 2.1, 3.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            rod((sx * (s + 0.1), sy * (s + 0.1), 0), (sx * s, sy * s, Hr), 0.06, WOOD_DK, segs=4)
    for z0, z1 in ((0.2, 1.0), (1.0, 1.9)):
        for sx in (-1, 1):
            rod((sx * s, -s, z0), (sx * s, s, z1), 0.03, WOOD, segs=4)
            rod((-s, sx * s, z0), (s, sx * s, z1), 0.03, WOOD, segs=4)
    B.box((2 * s + 0.4, 2 * s + 0.4, 0.1), (0, 0, Hp), PLANK)
    for row in range(2):
        z = Hp + 0.05 + row * 0.13
        for i in range(-3, 4):
            off = 0.09 if row % 2 else 0
            sandbag(i * 0.2 + off, -(s + 0.15), z, 0)
            sandbag(i * 0.2 + off, (s + 0.15), z, 0)
            sandbag(-(s + 0.15), i * 0.2 + off, z, math.pi / 2)
            sandbag((s + 0.15), i * 0.2 + off, z, math.pi / 2)
    B.cone(1.25, 0.05, 0.55, (0, 0, Hr + 0.25), jit(TIN, 0.04), segs=4, rot=(0, 0, D(45)), kind="metal")
    # ladder up the front
    for sx in (-1, 1):
        rod((sx * 0.16, -s - 0.35, 0), (sx * 0.16, -s - 0.08, Hp), 0.025, WOOD, segs=4)
    for k in range(1, 9):
        t = k / 9
        B.box((0.34, 0.04, 0.03), (0, -s - 0.35 + 0.27 * t, Hp * t), WOOD)
    # searchlight
    cyl(0.12, 0.22, (0.35, -0.35, Hp + 0.5), (0.2, 0.22, 0.2), segs=10, rot=(D(80), 0, D(-30)), kind="metal")
    cyl(0.1, 0.02, (0.4, -0.45, Hp + 0.52), (1.0, 0.95, 0.75), segs=10, rot=(D(80), 0, D(-30)), kind="glow")
    rod((0.35, -0.35, Hp + 0.05), (0.35, -0.35, Hp + 0.42), 0.03, BLACK)


def campfire():
    """Campfire: stone ring, crossed logs, flames, log seats and a kettle on a tripod."""
    for i in range(9):
        a = i * 2 * math.pi / 9
        B.box((0.16, 0.12, 0.1), (0.32 * math.cos(a), 0.32 * math.sin(a), 0.05), jit(STONE, 0.12), rot=(0, 0, a))
    for a in (0, D(60), D(120)):
        rod((-0.22 * math.cos(a), -0.22 * math.sin(a), 0.05), (0.22 * math.cos(a), 0.22 * math.sin(a), 0.12), 0.045, WOOD_DK, segs=5)
    for (dx, dy, h, r, c) in ((0, 0, 0.42, 0.13, (1.0, 0.45, 0.08)), (0.06, 0.04, 0.3, 0.09, (1.0, 0.75, 0.2)),
                              (-0.07, -0.03, 0.26, 0.08, (1.0, 0.6, 0.12)), (0.0, -0.02, 0.18, 0.06, (1.0, 0.9, 0.5))):
        B.cone(r, 0.0, h, (dx, dy, 0.1 + h / 2), c, segs=5, kind="flame", jitter=0)
    for a in (D(30), D(150), D(270)):
        cyl(0.11, 0.62, (0.85 * math.cos(a), 0.85 * math.sin(a), 0.11), jit(WOOD, 0.08), segs=7, rot=(D(90), 0, a))
    for a in (D(90), D(210), D(330)):
        rod((0, 0, 0.85), (0.38 * math.cos(a), 0.38 * math.sin(a), 0.0), 0.02, WOOD_DK, segs=4)
    cyl(0.1, 0.14, (0, 0, 0.62), (0.15, 0.15, 0.15), segs=8, kind="metal")


def ammo():
    """Ammo boxes and a rifle rack."""
    for i, (x, y, z) in enumerate(((0, 0, 0), (0.42, 0, 0), (0.2, 0.02, 0.22), (-0.38, 0.1, 0))):
        B.box((0.38, 0.22, 0.22), (x, y, z + 0.11), jit(OLIVE_DK, 0.06))
        B.box((0.39, 0.225, 0.04), (x, y, z + 0.14), YELLOW)
        B.box((0.1, 0.05, 0.03), (x, y, z + 0.235), BLACK)
    # rack: two A-frames and a rail, three rifles leaning
    for x in (0.7, 1.4):
        rod((x, 0.0, 0.0), (x, 0.12, 0.62), 0.025, WOOD_DK, segs=4)
        rod((x, 0.28, 0.0), (x, 0.12, 0.62), 0.025, WOOD_DK, segs=4)
    rod((0.65, 0.12, 0.58), (1.45, 0.12, 0.58), 0.025, WOOD, segs=4)
    for x in (0.85, 1.05, 1.25):
        rod((x, -0.12, 0.0), (x + 0.02, 0.1, 0.72), 0.022, WOOD, segs=4)
        rod((x + 0.01, -0.02, 0.32), (x + 0.025, 0.11, 0.8), 0.014, BLACK, segs=4, kind="metal")


def field_gun():
    """Light field gun: spoked wheels, split trail, shield and a raised barrel."""
    for sx in (-1, 1):
        cyl(0.3, 0.08, (sx * 0.42, 0, 0.3), jit(DARK, 0.03), segs=14, rot=(0, D(90), 0))
        cyl(0.24, 0.09, (sx * 0.42, 0, 0.3), OLIVE_DK, segs=14, rot=(0, D(90), 0))
        cyl(0.07, 0.12, (sx * 0.42, 0, 0.3), BLACK, segs=8, rot=(0, D(90), 0))
        rod((sx * 0.12, 0.05, 0.3), (sx * 0.45, 1.25, 0.04), 0.05, OLIVE, segs=5)
    rod((-0.46, 0, 0.3), (0.46, 0, 0.3), 0.05, OLIVE_DK, segs=6)
    B.box((0.9, 0.06, 0.55), (0, -0.12, 0.6), jit(OLIVE, 0.04), rot=(D(-8), 0, 0))
    B.box((0.3, 0.4, 0.22), (0, 0.05, 0.48), OLIVE_DK)
    rod((0, 0.2, 0.5), (0, -1.25, 0.95), 0.06, (0.22, 0.24, 0.16), segs=8, kind="metal")
    rod((0, -1.2, 0.935), (0, -1.32, 0.97), 0.075, BLACK, segs=8, kind="metal")
    for i in range(3):
        cyl(0.05, 0.28, (0.6 + i * 0.12, -0.3, 0.14), (0.75, 0.55, 0.2), segs=6, kind="metal")


def hedgehogs():
    """Two steel anti-tank hedgehogs."""
    for (x, y, a) in ((0, 0, 0), (0.9, 0.25, D(35))):
        for (rx, ry, rz) in ((D(55), 0, 0), (D(-55), 0, D(90)), (0, D(55), D(45))):
            from mathutils import Euler, Vector
            d = Euler((rx, ry, rz + a)).to_matrix() @ Vector((0, 0, 0.45))
            rod((x - d.x, y - d.y, 0.3 - d.z * 0.6), (x + d.x, y + d.y, 0.3 + d.z * 0.6), 0.04, (0.3, 0.27, 0.24), segs=4, kind="metal")


def camp_flag():
    """Tall camp flagpole: olive banner with a gold star, on a sandbagged base."""
    sandbag_arc(0, 0, 0.32, 0, 2 * math.pi, rows=2)
    rod((0, 0, 0), (0, 0, 3.2), 0.035, (0.7, 0.7, 0.7), segs=6, kind="metal")
    B.box((0.08, 0.08, 0.08), (0, 0, 3.24), YELLOW, kind="metal")
    B.box((1.0, 0.02, 0.6), (0.52, 0, 2.86), OLIVE_DK, kind="cloth")
    B.box((0.98, 0.025, 0.08), (0.52, 0, 2.6), (0.85, 0.82, 0.7), kind="cloth")
    B.box((0.22, 0.03, 0.22), (0.45, 0, 2.9), YELLOW, kind="cloth", rot=(0, D(45), 0))


def truck():
    """Army cargo truck: canvas-covered bed on hoops, cab, bonnet, lamps, ten wheels."""
    body, dk, canvas = (0.27, 0.3, 0.14), (0.17, 0.19, 0.09), (0.36, 0.36, 0.2)
    B.box((0.7, 3.3, 0.14), (0, 0, 0.46), BLACK)
    # cargo bed with slatted sides
    B.box((1.4, 1.9, 0.1), (0, 0.72, 0.62), dk)
    for sx in (-1, 1):
        for k in range(3):
            B.box((0.05, 1.9, 0.12), (sx * 0.7, 0.72, 0.74 + k * 0.15), jit(body, 0.05))
        for k in range(5):
            B.box((0.07, 0.07, 0.5), (sx * 0.71, -0.15 + k * 0.435, 0.85), dk)
    B.box((1.4, 0.06, 0.42), (0, 1.68, 0.86), jit(body, 0.04))  # tailgate
    for sx in (-0.5, 0.5):
        B.box((0.16, 0.05, 0.1), (sx, 1.72, 0.52), RED, kind="gloss")
    # canvas: a rounded tilt in facets, with the hoops showing through
    n, zc, hw, rise = 8, 1.1, 0.74, 0.62
    arch = lambda k: (-hw * math.cos(math.pi * k / n) * (1 if k in (0, n) else 1.02), zc + rise * math.sin(math.pi * k / n) ** 0.72)
    for k in range(n):
        (xa, za), (xb, zb) = arch(k), arch(k + 1)
        for j in range(4):
            y0, y1 = -0.25 + j * 0.485, -0.25 + (j + 1) * 0.485
            B.quad([(xa, y0, za), (xb, y0, zb), (xb, y1, zb), (xa, y1, za)][::-1], jit(canvas, 0.06))
        for j in range(5):
            y = -0.25 + j * 0.485
            dx, dz = xb - xa, zb - za
            B.box((math.hypot(dx, dz) + 0.02, 0.05, 0.03), ((xa + xb) / 2, y, (za + zb) / 2), mix(canvas, dk, 0.5), rot=(0, -math.atan2(dz, dx), 0))
    ends = [arch(k) for k in range(n + 1)]
    for y, flip in ((1.69, True), (-0.25, False)):
        for k in range(n):
            t = [(0, y, zc), (ends[k][0], y, ends[k][1]), (ends[k + 1][0], y, ends[k + 1][1])]
            B.tri(t[::-1] if flip else t, mix(canvas, dk, 0.25))
    for sx in (-1, 1):
        B.box((0.05, 1.94, 0.12), (sx * 0.73, 0.72, 1.08), mix(canvas, dk, 0.3))
    B.box((0.3, 0.02, 0.22), (0, 1.71, 1.36), DARK)  # rear window flap
    # cab
    B.box((1.3, 0.75, 0.5), (0, -0.68, 0.8), jit(body, 0.03))
    B.box((1.2, 0.68, 0.46), (0, -0.66, 1.26), body)
    B.box((1.3, 0.8, 0.07), (0, -0.66, 1.52), jit(dk, 0.03))
    B.box((1.02, 0.04, 0.3), (0, -1.01, 1.29), GLASS_LT, kind="gloss")
    B.box((0.05, 0.06, 0.32), (0, -1.02, 1.29), dk)
    for sx in (-1, 1):
        B.box((0.04, 0.44, 0.3), (sx * 0.6, -0.66, 1.29), GLASS_LT, kind="gloss")
        B.box((0.02, 0.6, 0.02), (sx * 0.655, -0.68, 0.98), dk)
        B.box((0.05, 0.1, 0.03), (sx * 0.66, -0.48, 0.88), BLACK)
        B.box((0.16, 0.05, 0.16), (sx * 0.76, -1.05, 1.24), BLACK)
        B.box((0.3, 0.62, 0.05), (sx * 0.55, -1.42, 0.72), jit(body, 0.03))  # wings
        B.box((0.24, 0.36, 0.05), (sx * 0.62, -0.72, 0.4), dk)  # step
        cyl(0.09, 0.06, (sx * 0.5, -1.7, 0.78), (0.95, 0.9, 0.7), segs=10, rot=(D(90), 0, 0), kind="gloss")
    B.box((0.74, 0.72, 0.42), (0, -1.36, 0.82), jit(body, 0.03))  # bonnet
    B.box((0.64, 0.7, 0.06), (0, -1.36, 1.05), jit(body, 0.03))
    for k in range(6):
        B.box((0.05, 0.03, 0.32), (-0.25 + k * 0.1, -1.73, 0.8), BLACK)
    B.box((1.35, 0.1, 0.14), (0, -1.84, 0.48), dk)
    for sx in (-1, 1):  # white stars on the doors
        B.cone(0.13, 0.13, 0.02, (sx * 0.66, -0.7, 0.8), (0.85, 0.85, 0.78), segs=5, rot=(D(90), 0, D(90)))
    for (y, w) in ((-1.36, 0.2), (0.72, 0.32), (1.4, 0.32)):
        for sx in (-1, 1):
            cyl(0.32, w, (sx * 0.62, y, 0.32), jit(DARK, 0.04), segs=14, rot=(0, D(90), 0))
            cyl(0.17, w + 0.03, (sx * 0.62, y, 0.32), dk, segs=10, rot=(0, D(90), 0))
            cyl(0.06, w + 0.06, (sx * 0.62, y, 0.32), BLACK, segs=6, rot=(0, D(90), 0))


PROPS = dict(barracks=barracks, tent=tent, command_tent=command_tent, sandbags=sandbags, sandbags_line=sandbags_line,
             crates=crates, drums=drums, watchtower=watchtower, campfire=campfire, ammo=ammo, field_gun=field_gun,
             hedgehogs=hedgehogs, camp_flag=camp_flag, truck=truck)

bpy.ops.wm.read_factory_settings(use_empty=True)
objs = []
for name, fn in PROPS.items():
    B = Builder()
    fn()
    ob = B.finish(name)
    objs.append(ob)
    print("PROP", name, sum(len(p.vertices) - 2 for p in ob.data.polygons), "tris")
os.makedirs(OUT_DIR, exist_ok=True)
glb = os.path.join(OUT_DIR, "camp.glb")
bpy.ops.object.select_all(action="DESELECT")
for ob in objs:
    ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True, export_yup=True,
                          export_vertex_color="ACTIVE")
print("EXPORTED", glb, os.path.getsize(glb))

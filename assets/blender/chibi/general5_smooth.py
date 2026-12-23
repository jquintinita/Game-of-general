"""Builds the smooth version of the chibi 5-Star General.

Usage: python general5_smooth.py OUT_DIR [--base] [--look] [--shots]

--base   the same man without the uniform: T-shirt, plaid shorts, socks
--look   quick preview of the main picture only, without baking textures
--shots  only take the pictures, from the finished GLB

Model space while building: Z up, the figure faces -Y, 1 unit is 100 pixels
of the reference picture. Large forms are coarse cages that are subdivided
and relaxed, which keeps broad planes but rounds every edge.
"""
import math
import os
import random
import sys

import bpy  # first: it makes bmesh and mathutils importable
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.abspath(sys.argv[1])
BASE = "--base" in sys.argv
LOOK = "--look" in sys.argv
SHOTS = "--shots" in sys.argv
NAME = "General5_Smooth_Base" if BASE else "General5_Smooth"
SCALE = 1.8 / 10.4
TEX = 4096
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))

# name: (sRGB hex, roughness, metallic, edge wear, cloth weave)
MATS = {
    "skin": ("F0B08E", 0.66, 0, 0, 0),
    "hair": ("241E1D", 0.7, 0, 0.15, 0),
    "brow": ("17120F", 0.75, 0, 0, 0),
    "ink": ("0A0808", 0.9, 0, 0, 0),
    "mouth": ("6E3527", 0.80, 0, 0, 0),
    "olive": ("42423A", 0.72, 0, 0.35, 1),
    "tunic": ("44443B", 0.80, 0, 0.30, 1),
    "lapel": ("494940", 0.80, 0, 0.30, 1),
    "trouser": ("39372F", 0.85, 0, 0.25, 1),
    "band": ("1B1B20", 0.70, 0, 0.15, 1),
    "visor": ("181922", 0.3, 0, 0.35, 0),
    "webbing": ("565741", 0.78, 0, 0.45, 1),
    "shirt": ("E2DEDA", 0.80, 0, 0, 1),
    "tie": ("1B1A1D", 0.65, 0, 0.1, 1),
    "gold": ("E8BE74", 0.42, 0.62, 0.25, 0),
    "golddk": ("A67C40", 0.5, 0.55, 0.10, 0),
    "silver": ("C4C6CC", 0.32, 0.85, 0.1, 0),
    "glove": ("333134", 0.48, 0, 0.45, 0),
    "boot": ("333034", 0.36, 0, 0.45, 0),
    "sole": ("131215", 0.65, 0, 0.35, 0),
    "lace": ("2E2C30", 0.70, 0, 0, 0),
    "pad": ("56574F", 0.42, 0, 0.55, 0),
    "tee": ("C8C3BF", 0.85, 0, 0, 1), "seam": ("9F9A96", 0.85, 0, 0, 1),
    "plaid": ("6C6F55", 0.85, 0, 0, 1), "sock": ("C8C4C1", 0.88, 0, 0, 1),
    "sockdk": ("A29E9C", 0.88, 0, 0, 1),
    "red": ("A8232C", 0.7, 0, 0, 1), "blue": ("2B4A94", 0.7, 0, 0, 1),
    "green": ("2E7A45", 0.7, 0, 0, 1), "white": ("EDE8DA", 0.7, 0, 0, 1),
    "yellow": ("E0B040", 0.7, 0, 0, 1), "orange": ("CE6A2E", 0.7, 0, 0, 1),
}
MAT_ID = {k: i for i, k in enumerate(MATS)}
BEVEL_SAMPLES, AO_SAMPLES = 6, 12
BAKE_SAMPLES = dict(basecolor=5, orm=3, normal=5)
CAMO = {}          # material: [(colour, noise scale, cut)], blotches painted over the base colour
CREASE = [(.17, .06, .008, 1)]   # colour in the creases of gold parts

V, F, FM, FG, VC = [], [], [], [], []  # verts, faces, material, group, vertex colour
GROUP = ["body"]
MOOD = "stern"       # or "smile" or "grin"
PLANE = .36  # how strongly the planes of a form are painted


def emit(vs, fs, mat, cols=None):
    base = len(V)
    V.extend(vs)
    VC.extend(cols or [(1, 1, 1)] * len(vs))
    for i, f in enumerate(fs):
        F.append([base + j for j in f])
        FM.append(MAT_ID[mat(i) if callable(mat) else mat])
        FG.append(GROUP[0])


def orient(vs, fs):
    bm = bmesh.new()
    bv = [bm.verts.new(v) for v in vs]
    bf = [bm.faces.new([bv[i] for i in f]) for f in fs]
    bmesh.ops.recalc_face_normals(bm, faces=bf)
    bm.verts.index_update()
    out = [[v.index for v in f.verts] for f in bf]
    bm.free()
    return out


# ------------------------------------------------------------------ surfaces
class Surf:
    """A mesh that ornaments can be placed on."""

    def __init__(self, vs, fs):
        self.vs, self.fs = vs, fs
        self.tree = BVHTree.FromPolygons(vs, fs)
        self.vn = [Vector() for _ in vs]
        for f in fs:
            a, b, c = (vs[i] for i in f[:3])
            n = (b - a).cross(c - a)
            for i in f:
                self.vn[i] += n
        for n in self.vn:
            n.normalize()

    def hit(self, o, d):
        d = Vector(d).normalized()
        p, n, i, _ = self.tree.ray_cast(Vector(o), d)
        if p is None:
            # Just off the edge: use the nearest point.
            t = max(0, -Vector(o).dot(d))
            p, n, i, _ = self.tree.find_nearest(Vector(o) + d * t)
        # smooth normal
        f = self.fs[i]
        w = [1 / ((self.vs[k] - p).length + 1e-4) for k in f]
        m = sum((self.vn[k] * q for k, q in zip(f, w)), Vector()).normalized()
        return p, (-m if m.dot(d) > 0 else m)

    def front(self, x, z):
        return self.hit((x, -8, z), Y)

    def cyl(self, deg, z, c=(0, 0)):
        a = math.radians(deg)
        s, k = math.sin(a), math.cos(a)
        return self.hit((c[0] + 8 * s, c[1] - 8 * k, z), (-s, k, 0))


def merge(*ss):
    vs, fs = [], []
    for s in ss:
        b = len(vs)
        vs += s.vs
        fs += [[b + i for i in f] for f in s.fs]
    return Surf(vs, fs)


def crease(p, fold):
    """Height of a rounded cloth fold at p. fold is (points, width, height): a
    ridge along the points, with a shallow valley on both sides, fading at its ends."""
    pts, w, h = fold
    best, at = 9e9, 0
    n = len(pts) - 1
    for i in range(n):
        a, d = pts[i], pts[i + 1] - pts[i]
        t = max(0, min(1, (p - a).dot(d) / d.length_squared))
        q = (p - a - d * t).length_squared
        if q < best:
            best, at = q, (i + t) / n
    u = best / (w * w)
    if u > 6:
        return 0
    return 1.35 * h * (1 - 1.1 * u) * math.exp(-u) * (1 - abs(2 * at - 1) ** 2.5)


def wrap_folds(path, radii, specs, s, up=Y):
    """Folds round a limb. A spec is (place along the path 0..1, from angle, to angle,
    slope along the path, width, height); 0 degrees faces front, 90 the outer side."""
    out = []
    n = len(path) - 1
    for u, a0, a1, slope, w, h in specs:
        pts = []
        for i in range(7):
            t = i / 6
            k = max(0, min(n - 1e-6, (u + slope * (t - .5)) * n))
            j, f = int(k), k - int(k)
            c, r = path[j].lerp(path[j + 1], f), radii[j] * (1 - f) + radii[j + 1] * f
            d = (path[j + 1] - path[j]).normalized()
            fw = Vector((0, -1, 0)) if abs(d.y) < .6 else Vector((0, 0, 1))
            fw = (fw - d * fw.dot(d)).normalized()
            o = d.cross(fw).normalized()
            if o.x * s < 0:
                o = -o
            a = math.radians(a0 + (a1 - a0) * t)
            pts.append(c + (fw * math.cos(a) + o * math.sin(a)) * r * .97)
        out.append((pts, w, h))
    return out


SLEEVE = [(.60, -110, 35, .10, .085, .060), (.70, -120, 60, -.06, .085, .065), (.80, -100, 30, -.14, .08, .050),
          (.66, 120, 215, .10, .085, .055), (.77, 100, 210, -.08, .08, .050), (.40, -80, 0, .16, .09, .045)]
BLOUSED = [(.52, -100, 20, .08, .085, .050), (.60, -60, 90, -.06, .085, .055), (.52, 120, 230, .06, .085, .055),
           (.70, -95, -10, .07, .08, .050), (.74, 15, 110, -.06, .08, .055), (.72, 140, 235, .05, .08, .050), (.30, -80, 10, .14, .10, .045)]
STRAIGHT = [(.90, -80, 60, .03, .075, .045), (.80, -40, 100, -.05, .08, .045), (.72, -100, -10, .05, .08, .040),
            (.84, 130, 240, .04, .08, .045), (.52, 120, 230, .06, .09, .045), (.18, -85, 5, .14, .10, .045)]


def leg_folds(x, s, specs, z0=2.75, z1=.55):
    path = [Vector((x + .02 * s, 0, z0 + (z1 - z0) * i / 6)) for i in range(7)]
    return wrap_folds(path, [.80, .78, .76, .74, .72, .72, .70], specs, s)


def soft(vs, fs, mat, levels=2, it=4, tint=None, colour=None, factor=.5, show=True, folds=()):
    """Subdivide a cage and relax it. tint(face index) colours the planes,
    colour(point) multiplies a smooth gradient on top. folds are cloth folds,
    see crease()."""
    bm = bmesh.new()
    bv = [bm.verts.new(v) for v in vs]
    src = bm.faces.layers.int.new("src")
    for i, f in enumerate(fs):
        bm.faces.new([bv[j] for j in f])[src] = i
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    tone = {f[src]: 1 + PLANE * (f.normal.dot(Vector((-.25, -.62, .74))) - .35) for f in bm.faces}
    big = [f for f in bm.faces if len(f.verts) > 4]
    if big:
        bmesh.ops.poke(bm, faces=big)
    for _ in range(levels):
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    inner = [v for v in bm.verts if not v.is_boundary]
    for _ in range(it):
        bmesh.ops.smooth_vert(bm, verts=inner, factor=factor, use_axis_x=True,
                              use_axis_y=True, use_axis_z=True)
    if folds:
        bm.normal_update()
        for v, k in [(v, sum(crease(v.co, f) for f in folds)) for v in bm.verts]:
            v.co += v.normal * k
    bm.verts.index_update()
    ov = [v.co.copy() for v in bm.verts]
    of = [[v.index for v in f.verts] for f in bm.faces]
    ids = [f[src] for f in bm.faces]
    cols = []
    for v in bm.verts:
        c = Vector((1, 1, 1))
        if tint:
            t = [Vector(tint(f[src])) * tone[f[src]] for f in v.link_faces]
            c = sum(t, Vector()) / len(t)
        if colour:
            k = colour(v.co)
            c = Vector((c.x * k[0], c.y * k[1], c.z * k[2]))
        cols.append(tuple(c))
    bm.free()
    if show:
        emit(ov, of, (lambda i: mat(ids[i])) if callable(mat) else mat, cols)
    return Surf(ov, of)


def cage(rings, cap0=True, cap1=True, jitter=0.0, seed=0, tri=False):
    rnd = random.Random(seed)
    n = len(rings[0])
    vs = []
    for r, q in enumerate(rings):
        for v in q:
            j = jitter if 0 < r < len(rings) - 1 else 0
            vs.append(v + Vector([rnd.uniform(-j, j) for _ in range(3)]))
    fs = []
    for r in range(len(rings) - 1):
        for i in range(n):
            a, b = r * n + i, r * n + (i + 1) % n
            if not tri:
                fs.append((a, b, b + n, a + n))
            elif (i + r) % 2:
                fs += [(a, b, b + n), (a, b + n, a + n)]
            else:
                fs += [(a, b, a + n), (b, b + n, a + n)]
    if cap0:
        fs.append(tuple(reversed(range(n))))
    if cap1:
        fs.append(tuple((len(rings) - 1) * n + i for i in range(n)))
    return vs, fs


def hard(vs, fs, mat, cols=None):
    fs = orient(vs, fs)
    emit(list(vs), fs, mat, cols)
    return Surf(list(vs), fs)


def blocky(cx, cy, z, rx, ry, fx=0.5, sx=0.86, sy=0.84):
    half = [(fx, -1), (sx, -sy), (1, -0.38), (1, 0.38), (sx, sy), (0.42, 1)]
    pts = half + [(-x, y) for x, y in reversed(half)]
    return [Vector((cx + x * rx, cy + y * ry, z)) for x, y in pts]


def ellipse(cx, cy, z, rx, ry, n, p=2.0):
    out = []
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n - math.pi / 2
        c, s = math.cos(a), math.sin(a)
        out.append(Vector((cx + rx * math.copysign(abs(c) ** (2 / p), c),
                           cy + ry * math.copysign(abs(s) ** (2 / p), s), z)))
    return out


# --------------------------------------------------------------------- lines
def resample(pts, step, closed=False):
    if closed:
        pts = pts + [pts[0]]
    acc = [0.0]
    for a, b in zip(pts, pts[1:]):
        acc.append(acc[-1] + (b - a).length)
    n = max(2, round(acc[-1] / step))
    out, k = [], 0
    for i in range(n if closed else n + 1):
        t = acc[-1] * i / n
        while k < len(pts) - 2 and acc[k + 1] < t:
            k += 1
        out.append(pts[k].lerp(pts[k + 1], (t - acc[k]) / max(1e-9, acc[k + 1] - acc[k])))
    return out


def spline(pts, step):
    P = [2 * pts[0] - pts[1]] + pts + [2 * pts[-1] - pts[-2]]
    dense = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]
        for k in range(16):
            t = k / 16
            dense.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                                + (3 * b - a - 3 * c + d) * t ** 3))
    return resample(dense + [pts[-1]], step)


def pipe(path, r, mat, n=8, closed=False, normals=None, flat=1.0, cap=True):
    """Round cord along a path. With normals, `flat` squashes it on to the surface."""
    rings, m = [], len(path)
    ref = None
    for k, p in enumerate(path):
        a = path[(k - 1) % m] if closed or k else path[0]
        b = path[(k + 1) % m] if closed or k < m - 1 else path[-1]
        t = (b - a).normalized()
        if normals:
            u = normals[k]
        else:
            u = ref or (Z if abs(t.z) < .8 else Y)
        u = (u - t * u.dot(t)).normalized()
        ref = u
        s = t.cross(u)
        q = r(k / (m - 1)) if callable(r) else r
        rings.append([p + s * math.cos(w) * q + u * math.sin(w) * q * flat
                      for w in (2 * math.pi * i / n for i in range(n))])
    if closed:
        vs = [v for q in rings for v in q]
        fs = [(r_ * n + i, r_ * n + (i + 1) % n, ((r_ + 1) % m) * n + (i + 1) % n, ((r_ + 1) % m) * n + i)
              for r_ in range(m) for i in range(n)]
    else:
        vs, fs = cage(rings, cap, cap)
    return hard(vs, fs, mat)


def on(mapper, pts, step, lift=0.0, closed=False):
    """Trace a 2D outline over a surface. Returns points and normals."""
    path, nor = [], []
    for q in resample([Vector((a, b, 0)) for a, b in pts], step, closed):
        p, n = mapper(q.x, q.y)
        path.append(p + n * lift)
        nor.append(n)
    return path, nor


def piping(mapper, pts, r, mat="gold", step=.07, lift=0.0, closed=False, flat=1.0, n=8):
    path, nor = on(mapper, pts, step, lift, closed)
    return pipe(path, r, mat, n, closed, nor, flat)


def plait(path, nor, width, thick, period, r, mat="gold", closed=False, n=6):
    """Three-strand braid that follows a path."""
    m = len(path)
    L = [0.0]
    for a, b in zip(path, path[1:]):
        L.append(L[-1] + (b - a).length)
    total = L[-1] + ((path[0] - path[-1]).length if closed else 0)
    turns = max(1, round(total / period))
    for s in range(3):
        ph = s * 2 * math.pi / 3
        pts = []
        for k, p in enumerate(path):
            a = path[(k - 1) % m] if closed or k else path[0]
            b = path[(k + 1) % m] if closed or k < m - 1 else path[-1]
            t = (b - a).normalized()
            u = (nor[k] - t * nor[k].dot(t)).normalized()
            side = t.cross(u)
            w = 2 * math.pi * turns * L[k] / total + ph
            pts.append(p + side * math.sin(w) * width / 2 + u * math.sin(2 * w) * thick / 2)
        pipe(pts, r, mat, n, closed)


# ----------------------------------------------------------------- ornaments
def frame(n, up=Z):
    u = (up - n * up.dot(n)).normalized()
    return u.cross(n), u


def star(p, n, r, mat="gold", h=None, lift=0.0, up=Z, rot=0.0):
    """Five-point star with ridges, on a short skirt."""
    rt, u = frame(n, up)
    h = h or r * .34
    base = p + n * lift
    top, low = [], []
    for i in range(10):
        a = math.pi / 2 + rot + i * math.pi / 5
        q = r if i % 2 == 0 else r * .46
        d = rt * q * math.cos(a) + u * q * math.sin(a)
        top.append(base + d + n * h * .30)
        low.append(base + d * 1.04 - n * .03)
    vs = top + low + [base + n * h]
    fs = [(i, (i + 1) % 10, 20) for i in range(10)]
    fs += [(10 + i, 10 + (i + 1) % 10, (i + 1) % 10, i) for i in range(10)]
    hard(vs, fs, mat)


def dome(p, n, r, h, mat, rim=True, seg=16, squash=1.0, up=Z):
    rt, u = frame(n, up)
    prof = [(1.0, -.03), (1.0, h * .35), (.93, h * .5)]
    prof += [(.80, h * .45), (.74, h * .62)] if rim else []
    prof += [(.55, h * .88), (.28, h)]
    rings = [[p + (rt * math.cos(a) + u * math.sin(a) * squash) * r * k + n * z
              for a in (2 * math.pi * i / seg for i in range(seg))] for k, z in prof]
    vs, fs = cage(rings, False, True)
    hard(vs, fs, mat)


def leaf(mapper, a, b, rot, ln, w, mat="gold", oak=True, h=.034, lift=.0, st=13):
    """Leaf bent over a surface: (a, b) is its base, rot its direction."""
    c, s = math.cos(rot), math.sin(rot)
    rows = []
    for i in range(st + 1):
        t = i / st
        if oak:
            half = w / 2 * math.sin(math.pi * min(1, .10 + t * .90)) ** .55 * (1 + .20 * math.cos(2 * math.pi * 3 * t + 2.6))
            half *= .62 + .5 * t if t < .75 else 1
        else:
            half = w / 2 * math.sin(math.pi * (.04 + .955 * t) ** .85) ** .9
        half = max(half, w * .035)
        row = []
        for k, z in ((-1.02, -.035), (-1, .30), (-.5, .85), (0, .62), (.5, .85), (1, .30), (1.02, -.035)):
            x, y = t * ln - ln * .5, half * k
            p, n = mapper(a + x * c - y * s, b + x * s + y * c)
            row.append(p + n * (lift + (z * h if z > 0 else z)))
        rows.append(row)
    vs = [v for q in rows for v in q]
    m = 7
    fs = [(r * m + i, r * m + i + 1, (r + 1) * m + i + 1, (r + 1) * m + i)
          for r in range(st) for i in range(m - 1)]
    fs += [tuple(range(m)), tuple(reversed(range(st * m, st * m + m)))]
    hard(vs, fs, mat)


def block(c, ax, ay, az, size, mat, taper=1.0, bevel=.05, seg=3):
    """Box with rounded edges; the ay side faces out."""
    bm = bmesh.new()
    vs = []
    for sy, k in ((-1, 1.0), (1, taper)):
        for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            vs.append(bm.verts.new(c + ax * sx * size[0] / 2 * k + ay * sy * size[1] / 2
                                   + az * sz * size[2] / 2 * k))
    for f in [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        bm.faces.new([vs[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=seg, profile=.5, affect="EDGES")
    bm.verts.index_update()
    out = [v.co.copy() for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    emit(*out, mat)
    return Surf(*out)


def across(d):
    u = Vector((-d.y, d.x, 0)).normalized()
    lead = u.y if abs(d.x) > 0.5 else u.x
    return u if lead > 0 else -u


def patch(surf, poly, h, mat, d=(0, -1, 0), seat=-.02, show=True):
    """Cut a convex outline out of a surface and raise it by h."""
    d = Vector(d)
    u = across(d)
    to3 = lambda q: u * q[0] + Vector((0, 0, q[1]))
    lo = [min(q[k] for q in poly) - .02 for k in (0, 1)]
    hi = [max(q[k] for q in poly) + .02 for k in (0, 1)]
    bm = bmesh.new()
    made = {}
    for f in surf.fs:
        pts = [surf.vs[i] for i in f]
        a, b = [p.dot(u) for p in pts], [p.z for p in pts]
        if max(a) < lo[0] or min(a) > hi[0] or max(b) < lo[1] or min(b) > hi[1]:
            continue
        n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
        if n.normalized().dot(d) < .10:
            continue
        bm.faces.new([made.setdefault(i, None) or made.__setitem__(i, bm.verts.new(surf.vs[i])) or made[i]
                      for i in f])
    ctr = sum((to3(q) for q in poly), Vector()) / len(poly)
    for i, q in enumerate(poly):
        a, b = to3(q), to3(poly[(i + 1) % len(poly)])
        pn = (b - a).cross(d).normalized()
        if pn.dot(ctr - a) > 0:
            pn = -pn
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                               plane_co=a, plane_no=pn, clear_outer=True, dist=1e-4)
    bm.verts.index_update()
    n = len(bm.verts)
    top = [v.co + d * h for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    vs = list(top)
    # a small chamfer softens the raised edge
    ins = [v.co + d * seat for v in bm.verts]
    fs = list(faces)
    vs += ins
    for e in bm.edges:
        if len(e.link_faces) == 1:
            i, j = e.verts[0].index, e.verts[1].index
            q = [i, j, n + j, n + i]
            nn = (vs[j] - vs[i]).cross(vs[n + j] - vs[i])
            mid = (e.verts[0].co + e.verts[1].co) / 2
            fs.append(q if nn.dot(mid - e.link_faces[0].calc_center_median()) > 0 else q[::-1])
    bm.free()
    if show and fs:
        emit(vs, fs, mat)
    return Surf(top, faces)


def mir(poly, s):
    return [(x * s, z) for x, z in poly]


# ---------------------------------------------------------------------- head
def skin_colour(p):
    """Warm cheeks and a soft beard shadow."""
    beard = min(1, max(0, (7.02 - p.z) / .55)) * min(1, max(0, (.45 - p.y) / .7))
    if p.z > 6.55:
        beard *= min(1, .35 + abs(p.x) * .9)
    k = Vector((1, 1, 1)).lerp(Vector((.80, .86, .93)), beard * .85)
    blush = math.exp(-((abs(p.x) - .85) / .45) ** 2 - ((p.z - 6.98) / .30) ** 2) * max(0, -p.y)
    k = Vector((k.x * (1 + .02 * blush), k.y * (1 - .13 * blush), k.z * (1 - .14 * blush)))
    return k


def head():
    spec = [  # z, rx, ry, cy, front flat, corner x, corner y
        (5.80, .62, .56, -.16, .62, .86, .82),
        (5.93, .92, .84, -.12, .52, .86, .84),
        (6.28, 1.18, 1.08, -.07, .56, .86, .82),
        (6.78, 1.31, 1.17, -.03, .66, .90, .74),
        (7.22, 1.36, 1.20, .0, .46, .88, .80),
        (7.72, 1.36, 1.19, .0, .60, .90, .78),
        (8.30, 1.33, 1.19, .0, .52, .87, .83),
    ]
    spec += [(8.80, 1.10, .99, .02, .5, .86, .84), (9.0, .6, .55, .05, .5, .86, .84)] if BASE else [
        (8.75, 1.25, 1.12, .0, .5, .86, .84)]
    rings = [blocky(0, cy, z, rx, ry, fx, sx, sy) for z, rx, ry, cy, fx, sx, sy in spec]
    vs = [v for r in rings for v in r]
    fs = []
    n = 12
    for r in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            a, b, c, d = r * n + i, r * n + j, (r + 1) * n + j, (r + 1) * n + i
            if i in (2, 5, 8, 11) or vs[a].y > .5:
                fs.append((a, b, c, d))
            elif (r % 2 == 0) != (i >= 6):
                fs += [(a, b, c), (a, c, d)]
            else:
                fs += [(a, b, d), (b, c, d)]
    fs += [tuple(reversed(range(n))), tuple((len(rings) - 1) * n + i for i in range(n))]

    def tint(i):
        c = sum((vs[k] for k in fs[i]), Vector()) / len(fs[i])
        rnd = random.Random(int(abs(c.x) * 100) * 7919 + int(c.z * 100) * 31 + int(c.y * 100 + 500))
        j = 1 + rnd.uniform(-.10, .07)
        return (j, j * rnd.uniform(.985, 1.01), j * rnd.uniform(.97, 1.01))

    t = soft(vs, fs, "skin", 3, 1, tint, skin_colour)
    y = lambda x, z: t.front(x, z)[0].y

    # nose: broad planes, darker underneath
    rows = [(7.68, .13, .10, .05), (7.50, .15, .20, .16), (7.02, .235, .355, .34), (6.86, .21, .36, .27),
            (6.80, .15, .27, .06)]
    cagev = []
    for z, a, b, dep in rows:
        yy = y(0, z)
        cagev.append([Vector((-b, y(b, z) + .06, z)), Vector((-b * .98, yy - dep * .45, z)), Vector((-a, yy - dep, z)),
                      Vector((a, yy - dep, z)), Vector((b * .98, yy - dep * .45, z)), Vector((b, y(b, z) + .06, z))])
    cv, cf = cage(cagev)

    def nose_c(p):
        u = min(1, max(0, (6.99 - p.z) / .07))
        w = min(1, max(0, (7.6 - p.z) / .4))
        return (1 - .16 * u, 1 - .06 * w - .28 * u, 1 - .08 * w - .24 * u)
    soft(cv, cf, "skin", 3, 1, None, nose_c)

    for s in (-1, 1):
        p, q = t.front(s * .50, 7.46)
        dome(p, q, .104, .035, "ink", False, 20, 1.12)
        br = [(.17, 7.66), (.15, 7.79), (.24, 7.86), (.90, 7.99), (.99, 7.86), (.95, 7.79)]
        if MOOD != "stern":
            br = [(.19, 7.82), (.17, 7.93), (.26, 8.00), (.88, 7.99), (.97, 7.87), (.93, 7.80)]
        patch(t, mir(br, s), .10, "brow")
    # mouth: a thin line that turns down at the ends
    m = [(-.42, 6.505), (-.33, 6.555), (-.15, 6.575), (.15, 6.575), (.33, 6.555), (.42, 6.505)]
    if MOOD != "stern":
        m = [(-.46, 6.67), (-.36, 6.58), (-.18, 6.525), (.18, 6.525), (.36, 6.58), (.46, 6.67)]
    if MOOD == "grin":
        patch(t, [(-.40, 6.66), (.40, 6.66), (.32, 6.52), (.16, 6.455), (-.16, 6.455), (-.32, 6.52)], .012, "white")
        piping(t.front, [(-.42, 6.665), (.42, 6.665)], .018, "mouth", .04, .012)
        m = [(-.48, 6.70), (-.40, 6.66), (-.32, 6.52), (-.16, 6.455), (.16, 6.455), (.32, 6.52), (.40, 6.66), (.48, 6.70)]
    piping(t.front, m, .021, "mouth", .04, .004)
    path, nor = on(t.front, [(-.17, 6.385), (.17, 6.385)], .03, -.012)
    pts = pipe(path, lambda k: .030 * math.sin(math.pi * (.12 + .76 * k)), "skin", 8, False, nor, .8)
    VC[-len(pts.vs):] = [(.72, .60, .58)] * len(pts.vs)

    ears()
    hair(t)
    return t


def ears():
    for s in (-1, 1):
        o = [(-.13, -.44), (.10, -.38), (.24, -.10), (.27, .22), (.14, .42), (-.08, .44), (-.21, .28), (-.19, -.12)]
        c = Vector((s * 1.26, .06, 7.22))

        def ring(k, x, dy=0, dz=0):
            # splayed: the back edge stands further out than the front edge
            return [c + Vector((s * (x + (a + .2) * .42), a * k + dy, b * k + dz)) for a, b in o]
        cv, cf = cage([ring(.72, -.05), ring(.98, .10, .02), ring(1.06, .22, .02), ring(.92, .28, .01),
                       ring(.66, .25, .0, .02), ring(.46, .12, .0, .02)])

        def col(i, n=8):
            r = i // n
            return (.80, .60, .54) if r >= 4 else (.93, .82, .78) if r == 3 else (1, .95, .93)
        soft(cv, cf, "skin", 2, 2, col)


def hair(t):
    """Chunky short hair. Under the cap only the sides and back are kept."""
    half = [(0, 8.38), (15, 8.56), (31, 8.40), (45, 8.34), (52, 7.30), (60, 7.12), (69, 7.16), (76, 7.72),
            (97, 7.76), (105, 6.72), (124, 6.42), (150, 6.36)]
    cols = half + [(180, 6.32)] + [(-a, z) for a, z in reversed(half[1:])]
    rnd = random.Random(23)
    rings = [[] for _ in range(8)]
    for i, (a, z0) in enumerate(cols):
        s, c = math.sin(math.radians(a)), math.cos(math.radians(a))
        d = Vector((s, -c, 0))
        j = lambda q: rnd.uniform(-q, q)
        f = max(0, c)
        at = lambda z, k: t.cyl(a, z)[0] + d * k
        rings[0].append(at(z0 + .04, -.05))
        rings[1].append(at(z0, .07 + .05 * f))
        if not BASE:
            z1 = max(z0 + .1, 8.0)
            rings[2].append(at((z0 + z1) / 2 + j(.05), .11 + j(.03)))
            rings[3].append(at(z1, .07))
            rings[4].append(at(z1 + .35, .05))
            continue
        z1 = z0 + max(.07, (8.05 - z0) * .5)
        rings[6].append(at(z1 + j(.05), .15 + .05 * f + j(.03)))
        lump = .11 if i % 2 else -.04
        rings[2].append(at(max(z0 + .16, 8.05 + j(.12) + .35 * f), .13 + .15 * f + j(.04)))
        rings[3].append(at(max(z0 + .3, 8.60 + j(.10)), .24 + .10 * f + lump + j(.03)))
        r = 1.13 + j(.07) + lump
        rings[4].append(Vector((s * r * 1.10, -c * r + .02, 8.98 + .20 * f + j(.07) + lump)))
        r = .74 + j(.06)
        rings[5].append(Vector((s * r * 1.1, -c * r + .02, 9.27 + .12 * f + j(.05))))
        r = .30
        rings[7].append(Vector((s * r, -c * r + .05, 9.36 + .05 * f)))
    if BASE:
        rings.insert(2, rings.pop(6))
    rings = [r for r in rings if r]
    cv, cf = cage(rings, False, BASE, tri=True)
    soft(cv, cf, "hair", 3, 1, lambda i: (lambda k: (k * 1.05, k, k * .96))(random.Random(i).uniform(.80, 1.40)),
         factor=.4)


# ----------------------------------------------------------------------- cap
def cap():
    N = 32

    def ring(z, r, front=None, lift=0.0, sag=0.0, ry=.97):
        out = []
        for i in range(N):
            a = 2 * math.pi * i / N
            s, c = math.sin(a), math.cos(a)
            f = max(0, c) ** 1.5
            q = r + ((front if front is not None else r) - r) * f
            out.append(Vector((q * s, -q * c * ry, z + lift * c - sag * s * s)))
        return out

    vs, fs = cage([ring(7.95, 1.52), ring(8.0, 1.58), ring(8.5, 1.60), ring(9.02, 1.62)], False, False)
    band = hard(vs, fs, "band")
    prof = [(8.98, 1.60, 1.60, .0), (9.04, 1.66, 1.65, .0), (9.20, 1.84, 1.74, .02), (9.42, 2.09, 1.84, .05),
            (9.58, 2.19, 1.90, .08), (9.68, 2.20, 1.90, .10), (9.80, 2.12, 1.84, .13), (9.98, 1.80, 1.65, .15),
            (10.14, 1.42, 1.32, .14), (10.24, .90, .85, .10), (10.28, .35, .33, .03)]
    crown = soft(*cage([ring(z, r, f, l, .16 * max(0, min(1, (z - 9.04) / .4))) for z, r, f, l in prof], False, True), "olive", 1, 1,
                 lambda i: (lambda k: (k, k, k))(random.Random(i // 3).uniform(.86, 1.12)))
    # seam round the widest edge, and the gold line at the foot of the crown
    cyl = lambda sf: (lambda a, z: sf.cyl(a, z))
    piping(cyl(crown), [(a, 9.63 + .09 * math.cos(math.radians(a)) - .16 * math.sin(math.radians(a)) ** 2) for a in range(0, 360, 6)],
           .022, "olive", 6, .0, True)
    edge = ring(9.03, 1.655)
    pipe(edge, .034, "gold", 10, True)

    # visor: a thick glossy peak
    K, rows = 25, []
    for i in range(K):
        a = math.radians(-74 + 148 * i / (K - 1))
        s, c = math.sin(a), math.cos(a)
        e = max(0, (c - math.cos(math.radians(74))) / (1 - math.cos(math.radians(74)))) ** .62
        P = lambda k, dz: Vector(((1.56 + .16 * k * e) * s, -(1.52 + .70 * k * e) * c, 8.32 - (.43 * max(0, k) ** 1.25) * (.35 + .65 * e) + dz))
        rows.append([P(-.15, .02), P(.2, 0), P(.45, 0), P(.7, 0), P(.92, .0), P(1.0, -.03), P(1.0, -.075), P(.9, -.10), P(0, -.11)])
    m = len(rows[0])
    vv = [v for r in rows for v in r]
    vf = [(r * m + i, r * m + i + 1, (r + 1) * m + i + 1, (r + 1) * m + i) for r in range(K - 1) for i in range(m - 1)]
    vf += [tuple(range(m)), tuple(reversed(range((K - 1) * m, K * m)))]
    vis = hard(vv, vf, "visor")

    # chin strap: two cords over a flat gold band, keepers and end buttons
    zc = lambda a: 8.42 + .045 * math.cos(math.radians(a))
    arc = [(a, zc(a)) for a in range(-88, 89, 4)]
    path, nor = on(cyl(band), arc, 4, .02)
    pipe(path, .10, "golddk", 8, False, nor, .35)
    for dz, r in ((.066, .036), (-.066, .036)):
        path, nor = on(cyl(band), [(a, z + dz) for a, z in arc], 4, .045)
        pipe(path, r, "gold", 8)
    path, nor = on(cyl(band), arc, 1.2, .05)
    plait(path, nor, .045, .02, .16, .016)
    for s in (-1, 1):
        p, q = band.cyl(s * 40, zc(40))
        r, u = frame(q)
        block(p + q * .05, r, q, u, (.13, .13, .27), "gold", .92, .025, 2)
        p, q = band.cyl(s * 86, zc(86))
        dome(p, q, .15, .15, "gold")

    # oak-leaf sprays on the band and the visor
    R = 1.60
    bm_ = lambda a, b: band.cyl(math.degrees(a / R), b)

    def vm(a, b):  # visor: a along the arc, b outwards from the band
        w = a / 1.8
        k0 = math.cos(math.radians(74))
        rr = 1.52 + b * max(.2, (math.cos(w) - k0) / (1 - k0)) ** .62
        return vis.hit((rr * 1.02 * math.sin(w), -(rr) * math.cos(w), 12), (0, 0, -1))

    for s in (-1, 1):
        for i in range(4):
            a = s * (.32 + i * .30)
            z = 8.735 + .02 * math.cos(a)
            for k in (-1, 1):
                leaf(bm_, a + s * .06, z + k * .085, (0 if s > 0 else math.pi) + s * k * .55, .36, .165)
        leaf(bm_, s * 1.55, 8.735, 0 if s > 0 else math.pi, .34, .19)
        piping(bm_, [(s * .20, 8.735), (s * 1.45, 8.735)], .018, "gold", .06, .012)
        for i in range(4):
            a = s * (.28 + i * .25)
            sh = i / 3
            mid = .29 - .06 * sh
            for k in (-1, 1):
                leaf(vm, a + s * .05, mid + k * .070 * (1 - .25 * sh), (0 if s > 0 else math.pi) + s * k * .55, .24, .12)
        leaf(vm, s * 1.32, .26, 0 if s > 0 else math.pi, .28, .15)
        piping(vm, [(s * .18, .29), (s * 1.25, .25)], .016, "gold", .06, .012)

    # crest: laurel wreath round five stars
    cz = 9.55
    cm = lambda a, b: crown.front(a, cz + b)
    for i in range(5):
        a = math.pi / 2 + i * 2 * math.pi / 5
        p, q = cm(.25 * math.cos(a), .25 * math.sin(a) + .01)
        star(p, q, .165, lift=.02, h=.085)
    for s in (-1, 1):
        arcp = [(.47 * math.cos(w), .47 * math.sin(w)) for w in
                (-math.pi / 2 + s * (.02 + i * .26) for i in range(11))]
        piping(cm, arcp, .020, "gold", .05, .015)
        for i in range(8):
            w = -math.pi / 2 + s * (.30 + i * .315)
            for k in (-1, 1):
                r = .47 + k * .052
                leaf(cm, r * math.cos(w), r * math.sin(w), w + s * (math.pi / 2 - k * .50), .20, .095, oak=False, h=.05, st=8)
        w = -math.pi / 2 + s * 2.86
        leaf(cm, .48 * math.cos(w), .48 * math.sin(w), w + s * math.pi / 2, .2, .10, oak=False, h=.05, st=8)
        piping(cm, [(s * -.02, -.47), (s * .13, -.56)], .024, "gold", .04, .015)


# --------------------------------------------------------------------- torso
TORSO = [(2.38, 1.66, 1.20, .0, .50), (2.72, 1.58, 1.14, .0, .54), (3.10, 1.50, 1.08, .0, .56), (3.66, 1.50, 1.08, .0, .60),
         (4.15, 1.56, 1.13, -.02, .60), (4.70, 1.60, 1.16, -.03, .64), (5.25, 1.54, 1.04, .0, .64),
         (5.66, 1.34, .88, .02, .60), (5.94, .98, .70, .05, .55), (6.02, .60, .50, .06, .55)]


def torso_ring(z, k, n=None):
    for a, b in zip(TORSO, TORSO[1:]):
        if a[0] <= z <= b[0]:
            t = (z - a[0]) / (b[0] - a[0])
            _, rx, ry, cy, fx = [p + (q - p) * t for p, q in zip(a, b)]
            return blocky(0, cy, z, rx + k, ry + k, fx)
    raise ValueError(z)


def shade(seed, a=.86, b=1.13):
    return lambda i: (lambda k: (k, k, k))(random.Random(seed * 1000 + i).uniform(a, b))


def torso():
    cv, cf = cage([blocky(0, cy, z, rx, ry, fx) for z, rx, ry, cy, fx in TORSO], jitter=.034, seed=2, tri=True)
    t = soft(cv, cf, "tunic", 3, 2, shade(1))
    fr = t.front

    soft(*cage([ellipse(0, -.05, 5.7, .80, .72, 14), ellipse(0, -.06, 5.98, .80, .74, 14),
                ellipse(0, -.06, 6.05, .72, .66, 14)], False, False), "shirt", 1, 1)
    patch(t, [(-.86, 5.98), (.86, 5.98), (.0, 4.60)], .015, "shirt")
    # tie: knot and a folded blade
    path = [Vector((0, fr(0, z)[0].y - lift, z)) for z, lift in ((5.66, .10), (5.5, .12), (5.2, .10), (4.9, .08), (4.62, .05))]
    tr = lambda w, p, dep: [p + Vector((-w, .03, 0)), p + Vector((-w * .9, -dep * .4, 0)), p + Vector((0, -dep, 0)),
                            p + Vector((w * .9, -dep * .4, 0)), p + Vector((w, .03, 0)), p + Vector((0, .06, 0))]
    soft(*cage([tr(w, p, .07) for w, p in zip((.10, .13, .19, .22, .20), path)]), "tie", 2, 2)
    kn = [Vector((0, fr(0, z)[0].y - .10, z)) for z in (5.86, 5.78, 5.60, 5.50)]
    soft(*cage([tr(w, p, d) for w, p, d in zip((.15, .19, .15, .10), kn, (.08, .15, .13, .08))]), "tie", 2, 2)

    lapels = []
    for s in (-1, 1):
        patch(t, mir([(.08, 5.80), (.20, 5.98), (.84, 6.0), (.70, 5.62), (.40, 5.36)], s), .085, "shirt")
        lap = [(-.03, 4.36), (.90, 5.16), (.62, 5.40), (.44, 5.42), (.0, 4.60)]
        col = [(.43, 5.41), (1.02, 5.34), (1.20, 5.66), (.98, 5.95), (.80, 5.98)]
        a = patch(t, mir(lap, s), .115 if s < 0 else .125, "lapel")
        b = patch(t, mir(col, s), .135, "lapel")
        lapels.append((a, b))
        piping(a.front, mir([(-.01, 4.38), (.88, 5.16), (.64, 5.38)], s), .024, lift=.004)
        piping(b.front, mir([(.62, 5.40), (1.0, 5.355), (1.18, 5.66), (1.0, 5.90)], s), .024, lift=.004)
        p, q = b.front(s * .84, 5.58)
        star(p, q, .125, lift=.012)
        p, q = a.front(s * .57, 5.12)
        star(p, q, .070, lift=.012)

    # front edge, hem and buttons
    zs = [(-.07, 4.40), (-.07, 2.84), (-.20, 2.42)]
    piping(fr, zs, .025, lift=.02)
    piping(fr, [(-.07, 2.84), (.10, 2.42)], .025, lift=.02)
    patch(t, [(-.07, 2.83), (.09, 2.36), (-.19, 2.36)], .01, "trouser")
    hem = resample(torso_ring(2.42, .0), .12, True)
    pipe([t.hit(Vector((p.x * 4, p.y * 4, p.z)), Vector((-p.x, -p.y, 0)))[0] for p in hem], .030, "gold", 8, True)
    for z in (4.18, 3.92, 3.68):
        p, q = fr(.10, z)
        dome(p, q, .092, .085, "gold")

    medals(t)
    belt(t)
    return t


def pocket(t, s):
    body = [(.52, 4.36), (1.22, 4.36), (1.22, 3.74), (1.14, 3.68), (.60, 3.68), (.52, 3.74)]
    pk = patch(t, mir(body, s), .055, "tunic")
    fl = patch(t, mir([(.49, 4.44), (1.25, 4.44), (1.25, 4.22), (.87, 4.08), (.49, 4.22)], s), .10, "lapel")
    p, q = fl.front(s * .87, 4.24)
    dome(p, q, .065, .06, "gold", seg=12)
    return pk


def medals(t):
    fr = t.front
    pk = pocket(t, 1)
    pocket(t, -1)
    p, q = pk.front(.87, 3.90)
    dome(p, q, .15, .05, "golddk", False, 24)
    r, u = frame(q)
    for i in range(14):
        a = 2 * math.pi * i / 14
        mp = lambda x, y: (p + r * x + u * y + q * .03, q)
        leaf(mp, .145 * math.cos(a), .145 * math.sin(a), a + 2.1, .085, .045, oak=False, h=.03, st=5)
    dome(p + q * .03, q, .092, .03, "green", False, 18)
    star(p, q, .085, lift=.06, h=.03)

    rows = [[("red", "white", "red", "red"), ("green", "yellow", "green", "green"), ("blue", "white", "red", "blue"), ("orange", "white", "orange", "red")],
            [("blue", "blue", "yellow", "blue"), ("red", "yellow", "red", "red"), ("green", "white", "green", "green"), ("red", "white", "blue", "red")],
            [("green", "green", "white", "green"), ("red", "red", "white", "red"), ("blue", "yellow", "blue", "blue"), ("red", "green", "yellow", "red")]]
    x0, w, zz, hh = .60, .168, 4.53, .118
    patch(t, [(x0 - .02, zz - .02), (x0 + 4 * w + .02, zz - .02), (x0 + 4 * w + .02, zz + 3 * hh + .01),
              (x0 - .02, zz + 3 * hh + .01)], .045, "ink")
    for j, row in enumerate(rows):
        for i, bar in enumerate(row):
            a0, z0 = x0 + i * w + .006, zz + j * hh + .004
            sw = (w - .012) / 4
            for k, c in enumerate(bar):
                patch(t, [(a0 + k * sw, z0), (a0 + (k + 1) * sw, z0), (a0 + (k + 1) * sw, z0 + hh - .014),
                          (a0 + k * sw, z0 + hh - .014)], .068, c, seat=.03)
    # infantry badge
    p, q = fr(1.0, 5.02)
    r, u = frame(q)
    block(p + q * .035, r, q, u, (.46, .05, .055), "silver", .95, .012, 2)
    dome(p + q * .02, q, .085, .055, "silver", False, 16, .7)
    # name plate and shield badge
    patch(t, [(-1.18, 4.70), (-.70, 4.70), (-.70, 4.56), (-1.18, 4.56)], .055, "ink")
    piping(fr, [(-1.18, 4.70), (-.70, 4.70), (-.70, 4.56), (-1.18, 4.56)], .016, step=.05, lift=.055, closed=True)
    sh = lambda k: [(-.94 + x * k, 4.95 + z * k) for x, z in ((0, -.18), (.12, -.05), (.12, .13), (0, .17), (-.12, .13), (-.12, -.05))]
    patch(t, sh(1), .05, "red")
    piping(fr, sh(1), .020, step=.04, lift=.05, closed=True)
    patch(t, [(-1.03, 5.0), (-.85, 5.0), (-.85, 5.06), (-1.03, 5.06)], .062, "white", seat=.03)
    patch(t, [(-.965, 4.80), (-.915, 4.80), (-.915, 5.0), (-.965, 5.0)], .062, "yellow", seat=.03)


def belt(t):
    loop = lambda z, k: [t.cyl(a, z)[0] + Vector((math.sin(math.radians(a)), -math.cos(math.radians(a)), 0)) * k
                         for a in range(0, 360, 6)]
    vs, fs = cage([loop(3.12, .02), loop(3.12, .075), loop(3.16, .095), loop(3.58, .095), loop(3.62, .075), loop(3.62, .02)], False, False)
    tb = hard(vs, fs, "webbing")
    for z in (3.15, 3.59):
        pipe(loop(z, .085), .022, "gold", 8, True)
    for x in (-.62, .62):
        p, q = tb.front(x, 3.37)
        r, u = frame(q)
        block(p + q * .02, r, q, u, (.15, .10, .60), "webbing", .95, .03, 2)
    p, q = tb.front(-.02, 3.37)
    r, u = frame(q)
    bk = block(p + q * .05, r, q, u, (.66, .16, .58), "gold", .93, .04, 3)
    c = p + q * .13
    pipe([c + r * x + u * z for x, z in ((-.26, -.22), (.26, -.22), (.26, .22), (-.26, .22))], .018, "gold", 6, True)
    for i in range(5):
        a = math.pi / 2 + i * 2 * math.pi / 5
        star(c + r * .135 * math.cos(a) + u * (.135 * math.sin(a) - .01), q, .088, lift=.0, h=.045)
    for deg in (44, 73):
        a = math.radians(deg)
        p, _ = tb.cyl(deg, 3.3)
        q = Vector((math.sin(a), -math.cos(a), 0))
        r, u = frame(q)
        block(p + q * .13 - u * .06, r, q, u, (.52, .36, .80), "webbing", .92, .045, 3)
        c = p + q * .17 + u * .17
        block(c, r, q, u, (.57, .38, .42), "webbing", .95, .045, 3)
        dome(c + q * .185 - u * .07, q, .062, .05, "gold", seg=12)
        block(p + q * .31 - u * .22, r, q, u, (.10, .06, .34), "webbing", .9, .02, 2)
    # holster and pistol grip on the right hip
    a = math.radians(-64)
    p, _ = tb.cyl(-64, 3.3)
    q = Vector((math.sin(a), -math.cos(a), 0))
    r, u = frame(q)
    u2 = (u + r * .10).normalized()
    block(p + q * .22 - u * .30, r, q, u2, (.46, .30, 1.10), "webbing", .86, .08, 3)
    block(p + q * .23 + u * .30, r, q, u2, (.30, .20, .40), "ink", .85, .05, 3)
    block(p + q * .33 + u * .12, r, q, u2, (.50, .12, .14), "webbing", .9, .03, 2)
    dome(p + q * .39 + u * .12, q, .05, .04, "gold", seg=10)


# ---------------------------------------------------------------------- arms
def rings_along(path, radii, n, up=Y, phase=.5):
    out = []
    for k, p in enumerate(path):
        t = (path[min(k + 1, len(path) - 1)] - path[max(k - 1, 0)]).normalized()
        s = t.cross(up).normalized()
        u = s.cross(t)
        q = radii[k]
        rx, ry = q if isinstance(q, tuple) else (q, q)
        out.append([p + s * math.cos(a) * rx + u * math.sin(a) * ry
                    for a in (2 * math.pi * (i + phase) / n for i in range(n))])
    return out


def axis_map(sf, path):
    """Map (angle in radians, distance back from the end) on to a sleeve."""
    end, d = path[-1], (path[-1] - path[-2]).normalized()
    s = d.cross(Y).normalized()
    u = s.cross(d)

    def m(a, k):
        o = end - d * k
        r = s * math.cos(a) + u * math.sin(a)
        return sf.hit(o + r * 3, -r)
    return m, d


def arm(s):
    V3 = lambda x, y, z: Vector((x * s, y, z))
    path = [V3(.86, .02, 5.34), V3(1.30, .02, 5.30), V3(1.62, .0, 4.98), V3(1.80, -.01, 4.62), V3(1.95, -.05, 4.24),
            V3(2.08, -.10, 3.84), V3(2.18, -.16, 3.42)]
    rad = [.40, .57, .62, .62, .60, .60, .64]
    cv, cf = cage(rings_along(path, rad, 9), jitter=.055, seed=11 + s, tri=True)
    sl = soft(cv, cf, "tunic", 3, 3, shade(3 + s, .93, 1.06), folds=wrap_folds(path, rad, SLEEVE, s))
    m, d = axis_map(sl, path)
    full = [(2 * math.pi * i / 40) for i in range(40)]
    for k, r in ((.47, .032), (.36, .020), (.05, .022)):
        pipe([m(a, k)[0] + m(a, k)[1] * .006 for a in full], r, "gold", 8, True)
    pn = [m(2 * math.pi * i / 150, .205) for i in range(150)]
    pipe([p for p, _ in pn[::3]], .135, "golddk", 8, True, [n for _, n in pn[::3]], .16)
    plait([p + n * .012 for p, n in pn], [n for _, n in pn], .16, .012, .30, .030, closed=True)
    e = path[-1]
    cv, cf = cage(rings_along([e - d * .06, e + d * .07, e + d * .11, e + d * .10], [.56, .56, .53, .45], 24), False, False)
    hard(cv, cf, "shirt")

    side = Vector((s * .82, -.57, 0))
    cu = across(side)
    cy, cz = path[2].lerp(path[3], .3).dot(cu), 4.86
    sm = lambda a, b: sl.hit(cu * a + Z * b + side * 6, -side)
    sh = lambda k: [(cy + a * k, cz + b * k) for a, b in
                    ((0, -.36), (.15, -.28), (.25, -.12), (.26, .23), (0, .32), (-.26, .23), (-.25, -.12), (-.15, -.28))]
    pt = patch(sl, sh(1), .04, "band", side)
    pm = lambda a, b: pt.hit(cu * a + Z * b + side * 6, -side)
    piping(sm, sh(1), .026, step=.04, lift=.035, closed=True)
    for i in range(5):
        a = math.pi / 2 + i * 2 * math.pi / 5
        p, q = pm(cy + .12 * math.cos(a), cz + .01 + .13 * math.sin(a))
        star(p, q, .078, lift=.006, h=.04)
    c2 = path[4].dot(cu)
    for k in range(3 if s > 0 else 0):
        z = 4.36 - .075 * k
        piping(sm, [(c2 - .14, z + .08), (c2, z), (c2 + .14, z + .08)], .022, step=.04, lift=.004)

    epaulette(s)
    hand(s, e + d * .05, d, "glove")
    return sl


def epaulette(s):
    a, b = Vector((s * .80, -.10, 6.02)), Vector((s * 1.90, -.12, 5.66))
    ax = (b - a).normalized()
    ay = (Vector((0, math.cos(.42), math.sin(.42))))
    ay = (ay - ax * ay.dot(ax)).normalized()
    up = ax.cross(ay)
    up = up if up.z > 0 else -up
    c, ln = (a + b) / 2, (b - a).length
    out = [(-ln / 2 - .02, .0), (-ln / 2 + .03, -.14), (-ln / 2 + .18, -.30), (ln / 2 - .05, -.355), (ln / 2, -.31),
           (ln / 2, .31), (ln / 2 - .05, .355), (-ln / 2 + .18, .30), (-ln / 2 + .03, .14)]
    ring = lambda k, z: [c + ax * x * k + ay * y * k + up * z for x, y in out]
    vs, fs = cage([ring(.97, -.10), ring(1, -.07), ring(1, .0), ring(.97, .03)], True, True)
    hard(vs, fs, "tunic")
    pipe(resample(ring(.965, .035), .08, True), .028, "gold", 8, True)
    st = [(-.20, -.12), (-.20, .13), (.05, .0), (.31, -.15), (.31, .15)]
    for x, y in st:
        star(c + ax * x + ay * y, up, .138, lift=.03, h=.05, up=ax)
    dome(c - ax * .43 + up * .03, up, .070, .06, "gold", seg=12, up=ax)


def hand(s, wrist, d, mat, forearm=()):
    g = 1.24
    d = (d + Vector((0, -.05, -.25))).normalized()
    fwd = Vector((0, -1, 0))
    fwd = (fwd - d * fwd.dot(d)).normalized()  # towards the thumb
    out = d.cross(fwd).normalized()
    if out.x * s < 0:
        out = -out                             # back of the hand
    P = lambda f, o, l: wrist + (fwd * f + out * o + d * l) * g

    def slab(l, f0, f1, o, c=.10):
        return [P(f0 + c, -o, l), P(f1 - c, -o, l), P(f1, -o + c, l), P(f1, o - c, l),
                P(f1 - c, o, l), P(f0 + c, o, l), P(f0, o - c, l), P(f0, -o + c, l)]
    if forearm:
        # bare arm: forearm and palm are one piece, so there is no seam
        start = []
        for p, q in forearm:
            k = q * .42
            start.append([p + fwd * a + out * b for a, b in
                          ((-q + k * 1.3, -q), (q - k * 1.3, -q), (q, -q + k * 1.3), (q, q - k * 1.3),
                           (q - k * 1.3, q), (-q + k * 1.3, q), (-q, q - k * 1.3), (-q, -q + k * 1.3))])
        start.append(slab(.08, -.30, .30, .245))
    else:
        start = [slab(-.12, -.34, .34, .30), slab(.10, -.33, .33, .27)]
    cv, cf = cage(start + [slab(.34, -.40, .39, .27),
                   slab(.62, -.44, .43, .26), slab(.84, -.42, .40, .22)])
    tint = None if mat == "glove" else shade(9, .91, 1.05)
    pal = soft(cv, cf, mat, 2, 3, tint)
    if mat == "glove":
        # padded back and a cuff edge
        b = [(-.20, -.18), (.20, -.18), (.25, -.06), (.25, .16), (.17, .24), (-.17, .24), (-.25, .16), (-.25, -.06)]
        rg = lambda k, o: [P(x * k, o, .42 + y * k) for x, y in b]
        soft(*cage([rg(1.02, .20), rg(1.0, .285), rg(.82, .325)], False, True), mat, 2, 1)
        pipe([wrist + (fwd * math.cos(a) * .355 + out * math.sin(a) * .315) * g + d * .13
              for a in (2 * math.pi * i / 24 for i in range(24))], .035, mat, 8, True)
    for i in range(4):
        f = -.315 + i * .205
        k = [.92, 1.06, 1.10, 1.0][i]
        pth = [P(f, .02, .70), P(f, .025, .90), P(f, -.02, .86 + .17 * k), P(f, -.12, .90 + .28 * k),
               P(f, -.24, .90 + .37 * k), P(f, -.29, .90 + .41 * k)]
        r = [q * g for q in (.115, .122, .118, .112, .100, .065)]
        soft(*cage(rings_along(pth, r, 7, fwd)), mat, 2, 2, tint)
    pth = [P(.22, -.03, .26), P(.41, -.11, .42), P(.53, -.17, .58), P(.55, -.22, .80), P(.53, -.25, .92)]
    r = [q * g for q in (.17, .165, .145, .125, .075)]
    soft(*cage(rings_along(pth, r, 7, out)), mat, 2, 2, tint)


def aiguillette(sf):
    def cord(pts, w, r):
        path, nor = [], []
        for x, z, lift in pts:
            p, n = sf.front(x, z)
            path.append(p + Vector((0, -lift, 0)))
        path = spline(path, .022)
        nor = [Vector((-.25, -1, .15)).normalized()] * len(path)
        plait(path, nor, w, w * .62, .27, r)

    cord([(-1.34, 5.62, .10), (-1.47, 5.15, .13), (-1.42, 4.55, .14), (-1.20, 4.00, .14),
          (-.90, 3.86, .14), (-.52, 4.10, .15), (-.20, 4.52, .19)], .105, .042)
    cord([(-1.20, 5.66, .10), (-1.28, 5.2, .13), (-1.20, 4.66, .15), (-1.00, 4.28, .15),
          (-.72, 4.24, .16), (-.42, 4.42, .18), (-.18, 4.58, .22)], .095, .039)
    p, q = sf.front(-.19, 4.54)
    p = p + Vector((0, -.17, 0))
    dome(p, q, .11, .10, "gold")
    for dx, ln, sw in ((-.07, .52, .02), (.05, .40, -.03)):
        path = spline([p + Vector((dx * .3, .02, -.02)), p + Vector((dx, .0, -.2)), p + Vector((dx + sw, .03, -ln))], .02)
        plait(path, [Vector((0, -1, 0))] * len(path), .045, .03, .13, .024)
        e = path[-1]
        prof = [(0, .035), (-.03, .062), (-.07, .062), (-.09, .045), (-.12, .058), (-.26, .05), (-.36, .022), (-.40, .008)]
        rg = [[e + Vector((math.cos(a) * r, math.sin(a) * r, z)) for a in (2 * math.pi * i / 12 for i in range(12))]
              for z, r in prof]
        hard(*cage(rg), "gold")


# ---------------------------------------------------------------------- legs
def leg(s):
    x = .78 * s
    E = lambda z, rx, ry, cx=0, cy=0, n=10: ellipse(x + cx * s, cy, z, rx, ry, n, 2.6)
    cv, cf = cage([E(2.75, .74, .95, -.02), E(2.35, .75, .92, -.01), E(1.95, .73, .84, .0), E(1.60, .69, .77, .02, -.02),
                   E(1.28, .72, .76, .04, .0), E(1.05, .73, .75, .05, .0), E(.88, .62, .64, .05, .02), E(.80, .50, .52, .05, .02)],
                  jitter=.05, seed=31 + s, tri=True)
    t = soft(cv, cf, "trouser", 3, 3, shade(7 + s, .92, 1.08), folds=leg_folds(x, s, BLOUSED))
    side = lambda a, b: t.hit((s * 5, a, b), (-s, 0, 0))
    for y in (-.20, -.06):
        piping(side, [(y, 2.42), (y, 1.02)], .020, step=.07, lift=.004)

    # knee pad on a strap, with rivets
    st = [t.cyl(a, 1.62, (x, 0))[0] for a in range(0, 360, 9)]
    nr = [t.cyl(a, 1.62, (x, 0))[1] for a in range(0, 360, 9)]
    pipe(st, .10, "band", 8, True, nr, .30)
    c = Vector((x + .02 * s, t.front(x, 1.62)[0].y + .02, 1.62))
    o = ellipse(0, 0, 0, .42, .46, 20, 2.9)
    ring = lambda k, y: [c + Vector((v.x * k, y + .10 * (v.x * k / .4) ** 2, v.y * k)) for v in o]
    hard(*cage([ring(.98, .08), ring(1.04, .0), ring(1.05, -.07), ring(1.0, -.115), ring(.93, -.115), ring(.90, -.135),
                ring(.80, -.20), ring(.60, -.255), ring(.30, -.28)], False, True), "pad")
    for a, b in ((-.27, .29), (.27, .29), (-.27, -.29), (.27, -.29)):
        p = c + Vector((a, -.165 + .10 * (a / .4) ** 2, b))
        dome(p, Vector((a * .5, -1, b * .5)).normalized(), .050, .04, "pad", False, 10)
    boot(s, x)


def foot(s, x, turn=.10):
    """Outline function for boots and socks: (z, half width, toe y, heel y)."""
    rot = Matrix.Rotation(turn * s, 3, "Z")
    base = Vector((x + .06 * s, 0, 0))

    def B(z, rx, fr, bk, n=18, p=2.5):
        cy, ry = (fr + bk) / 2, (bk - fr) / 2
        out = []
        for v in ellipse(0, 0, 0, 1, 1, n, p):
            w = rx * (1 - .10 * max(0, v.y)) * v.x
            out.append(base + rot @ Vector((w, cy + v.y * ry, z)))
        return out
    return B, rot, base


def boot(s, x):
    B, rot, base = foot(s, x)
    hard(*cage([B(.0, .53, -1.18, .55), B(.015, .56, -1.21, .58), B(.12, .565, -1.215, .585), B(.135, .55, -1.20, .57),
                B(.135, .40, -1.0, .4)], True, False), "sole")
    pipe(resample(B(.155, .545, -1.19, .565), .08, True), .030, "sole", 8, True)
    t = soft(*cage([B(.13, .52, -1.16, .54), B(.28, .545, -1.19, .56), B(.44, .53, -1.12, .55), B(.58, .49, -.93, .53),
                    B(.70, .46, -.70, .52), B(.84, .455, -.58, .52), B(1.0, .47, -.55, .53), B(1.12, .49, -.55, .54)], False, False),
             "boot", 1, 2)
    fr = lambda a, b: t.hit(base + rot @ Vector((a, -4, b)), rot @ Y)
    top = lambda a, b: t.hit(base + rot @ Vector((a, b, 4)), -Z)
    # toe-cap seam, tongue edge, eyelets and crossed laces
    piping(top, [(q * .50, -.80 - .10 * (1 - (q) ** 2)) for q in (-1, -.8, -.6, -.4, -.2, 0, .2, .4, .6, .8, 1)],
           .016, "boot", .05, .004)
    zs = [.66, .77, .88, .99]
    for k in (-1, 1):
        piping(fr, [(k * .26, .60), (k * .24, 1.06)], .020, "boot", .05, .006)
        for z in zs:
            p, q = fr(k * .18, z)
            dome(p, q, .026, .02, "pad", False, 8)
    for a, b in zip(zs, zs[1:]):
        for k in (-1, 1):
            piping(fr, [(-k * .18, a), (0, (a + b) / 2 - .01), (k * .18, b)], .021, "lace", .04, .022 + .012 * k)
    piping(fr, [(-.18, zs[0]), (.18, zs[0])], .021, "lace", .04, .02)
    pipe([t.cyl(a, 1.04, (base.x, 0))[0] for a in range(0, 360, 12)], .034, "boot", 8, True)


# ----------------------------------------------------------- without uniform
def base_body():
    shirt = [(2.72, 1.66, 1.18, .0, .52), (3.05, 1.61, 1.16, .0, .60), (3.45, 1.56, 1.12, .0, .44), (3.95, 1.57, 1.13, -.02, .62)] + [
        (4.50, 1.60, 1.16, -.03, .46), (5.10, 1.55, 1.05, .0, .62), (5.55, 1.36, .88, .02, .56), (5.84, 1.02, .72, .05, .55),
        (5.94, .62, .5, .06, .55)]
    cv, cf = cage([blocky(0, cy, z, rx, ry, fx) for z, rx, ry, cy, fx in shirt], jitter=.075, seed=4, tri=True)
    t = soft(cv, cf, "tee", 3, 1, shade(2, .80, 1.08))
    hems(t, 2.80)
    pipe([t.cyl(a, 2.735)[0] for a in range(0, 360, 6)], .035, "tee", 8, True)
    # round neck
    neck = [(-.74, 5.84), (-.66, 5.66), (-.46, 5.50), (-.20, 5.42), (.20, 5.42), (.46, 5.50), (.66, 5.66), (.74, 5.84)]
    sk = patch(t, neck, .012, "skin", seat=0)
    VC[-len(sk.vs) * 2:] = [(.93, .84, .80)] * (len(sk.vs) * 2)
    piping(t.front, neck, .050, "tee", .05, .012, flat=.7)
    piping(t.front, [(a * 1.12, 5.84 - (5.84 - b) * 1.17) for a, b in neck], .012, "seam", .05, .002)
    cv, cf = cage([ellipse(0, -.04, 5.5, .74, .66, 14), ellipse(0, -.05, 6.3, .70, .64, 14)], False, False)
    soft(cv, cf, "skin", 2, 1, None, lambda p: (.92, .80, .74))
    pipe(ellipse(0, .10, 5.88, .84, .62, 30), .07, "tee", 8, True)

    for s in (-1, 1):
        V3 = lambda x, y, z: Vector((x * s, y, z))
        path = [V3(.80, .02, 5.30), V3(1.26, .02, 5.22), V3(1.58, .0, 4.90), V3(1.76, -.01, 4.56), V3(1.90, -.03, 4.20)]
        cv, cf = cage(rings_along(path, [.36, .55, .61, .63, .67], 9), jitter=.045, seed=5 + s, tri=True)
        sl = soft(cv, cf, "tee", 3, 2, shade(12 + s, .86, 1.07))
        m, d = axis_map(sl, path)
        full = [2 * math.pi * i / 36 for i in range(36)]
        pipe([m(a, .13)[0] for a in full], .012, "seam", 6, True)
        pipe([m(a, .03)[0] for a in full], .034, "tee", 8, True)
        p2 = [V3(1.66, .0, 4.80), V3(1.88, -.03, 4.35), V3(2.02, -.07, 3.95), V3(2.11, -.12, 3.62), V3(2.19, -.16, 3.30), V3(2.21, -.17, 3.22)]
        hand(s, p2[-2], (p2[-1] - p2[-3]).normalized(), "skin",
             list(zip(p2[:4], (.44, .485, .505, .47))))

        x = .78
        L = lambda z, rx, ry, cx=0, cy=0, n=10: ellipse((x + cx) * s, cy, z, rx, ry, n, 2.6)
        cv, cf = cage([L(2.90, .74, .98), L(2.55, .78, 1.0), L(2.20, .80, 1.0, .02), L(1.86, .82, .98, .03), L(1.88, .74, .90, .03)],
                      cap1=False, jitter=.035, seed=25 + s, tri=True)
        sh = soft(cv, cf, "plaid", 2, 3, shade(20 + s, .93, 1.06))
        pipe([sh.cyl(a, 1.92, (x * s, 0))[0] for a in range(0, 360, 9)], .020, "plaid", 8, True)
        cv, cf = cage([L(2.15, .60, .64, .03), L(1.72, .58, .62, .04), L(1.44, .56, .58, .05), L(1.18, .51, .53, .06), L(.95, .48, .50, .06)],
                      jitter=.025, seed=40 + s, tri=True)
        soft(cv, cf, "skin", 3, 2, shade(33 + s, .90, 1.05))

        B, rot, bs = foot(s, x * s)
        n = 18
        cv, cf = cage([B(.0, .46, -1.04, .48), B(.03, .52, -1.12, .54), B(.18, .545, -1.15, .56), B(.38, .53, -1.08, .55),
                       B(.55, .50, -.88, .53), B(.70, .475, -.70, .52), B(.86, .47, -.58, .52), B(1.02, .49, -.55, .53)], True, False)

        def smat(i):
            r, k = i // n, i % n
            return "sockdk" if i >= 7 * n or r == 0 or (r < 3 and k in (15, 16, 17, 0, 1, 2)) else "sock"
        sk = soft(cv, cf, smat, 1, 1, shade(50 + s, .92, 1.04))
        rib = lambda z, k: [Vector((bs.x + v.x * (k + (.022 if i % 2 else 0)), v.y * (k + (.022 if i % 2 else 0)) - .01, z))
                            for i, v in enumerate(ellipse(0, 0, 0, 1, 1.04, 56, 2.4))]
        hard(*cage([rib(.94, .50), rib(.95, .54), rib(1.16, .555), rib(1.18, .53), rib(1.17, .47)], False, False), "sock")
    pel = soft(*cage([blocky(0, 0, 2.20, .85, .80), blocky(0, 0, 2.45, 1.25, .98), blocky(0, 0, 2.95, 1.50, 1.04)]), "plaid", 2, 3)
    piping(pel.front, [(.02, 2.75), (.0, 2.42), (-.03, 2.26)], .022, "plaid", .05, .006)


def hems(t, z):
    pipe([t.cyl(a, z)[0] for a in range(0, 360, 6)], .012, "seam", 6, True)


def uniform():
    GROUP[0] = "head"
    mark = len(V)
    cap()
    for v in V[mark:]:
        v.z = (v.z - 8.0) * 1.03 + 8.30
    GROUP[0] = "body"
    body = torso()
    arms = [arm(s) for s in (-1, 1)]
    aiguillette(merge(body, *arms))
    for s in (-1, 1):
        leg(s)
    soft(*cage([blocky(0, 0, 2.05, .85, .75), blocky(0, 0, 2.35, 1.25, .95), blocky(0, 0, 2.75, 1.45, 1.02)]), "trouser", 2, 3)


def build():
    GROUP[0] = "head"
    head()
    for v in V:  # the face is a little taller than the cages above
        v.z = 5.80 + (v.z - 5.80) * 1.15
    GROUP[0] = "body"
    base_body() if BASE else uniform()

    me = bpy.data.meshes.new(NAME)
    me.from_pydata([v * SCALE for v in V], [], F)
    me.validate()
    col = me.color_attributes.new("tint", "FLOAT_COLOR", "POINT")
    col.data.foreach_set("color", [c for t in VC for c in (*t, 1)])
    me.polygons.foreach_set("material_index", FM)
    part = me.attributes.new("part", "INT", "FACE")
    part.data.foreach_set("value", [int(g == "head") for g in FG])
    ob = bpy.data.objects.new(NAME, me)
    bpy.context.collection.objects.link(ob)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(34))
    print("TRIS", NAME, len(me.polygons))
    return ob


# ------------------------------------------------------------------ material
def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]


def materials(ob):
    """One node material per surface kind. Returns what baking needs."""
    slots = []
    for name, (hexc, rough, metal, wear, weave) in MATS.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        N, L = nt.nodes.new, nt.links.new

        def math_(op, a, b=None, clamp=False):
            n = N("ShaderNodeMath")
            n.operation, n.use_clamp = op, clamp
            for i, q in enumerate((a, b)):
                if q is None:
                    continue
                if isinstance(q, (int, float)):
                    n.inputs[i].default_value = q
                else:
                    L(q, n.inputs[i])
            return n.outputs[0]

        def mix(f, a, b, mode="MIX"):
            n = N("ShaderNodeMix")
            n.data_type, n.blend_type = "RGBA", mode
            for s, q in ((n.inputs[0], f), (n.inputs[6], a), (n.inputs[7], b)):
                if hasattr(q, "node"):
                    L(q, s)
                else:
                    s.default_value = q
            return n.outputs[2]

        def grey(v):
            n = N("ShaderNodeCombineColor")
            for i in range(3):
                L(v, n.inputs[i])
            return n.outputs[0]

        def noise_(scale, detail=3):
            n = N("ShaderNodeTexNoise")
            n.inputs["Scale"].default_value = scale
            n.inputs["Detail"].default_value = detail
            L(co_, n.inputs["Vector"])
            return n.outputs[0]

        tc = N("ShaderNodeTexCoord")
        co_ = tc.outputs["Object"]
        geo, bev, dot = N("ShaderNodeNewGeometry"), N("ShaderNodeBevel"), N("ShaderNodeVectorMath")
        bev.samples = BEVEL_SAMPLES
        bev.inputs["Radius"].default_value = .005
        dot.operation = "DOT_PRODUCT"
        L(geo.outputs["Normal"], dot.inputs[0])
        L(bev.outputs[0], dot.inputs[1])
        ao = N("ShaderNodeAmbientOcclusion")
        ao.samples = AO_SAMPLES
        ao.inputs["Distance"].default_value = .075
        aof = ao.outputs["AO"]
        soft_n, fine = noise_(14, 2), noise_(60, 3)
        tint = N("ShaderNodeVertexColor")
        tint.layer_name = "tint"
        base = (*lin(hexc), 1)
        for col, scale, cut in CAMO.get(name, ()):
            f = math_("MULTIPLY", math_("SUBTRACT", noise_(scale, 1.2), cut), 45, True)
            base = mix(f, base, (*lin(col), 1))
        c = mix(1.0, base, tint.outputs[0], "MULTIPLY")
        if name == "plaid":
            pos = N("ShaderNodeSeparateXYZ")
            L(co_, pos.inputs[0])
            for axis in (math_("ADD", pos.outputs[0], pos.outputs[1]), pos.outputs[2]):
                for shift, width, col in ((0.0, .34, (.10, .11, .075, 1)), (.50, .13, (.22, .29, .35, 1)),
                                          (.70, .05, (.34, .42, .44, 1))):
                    f = math_("FRACT", math_("ADD", math_("MULTIPLY", axis, 1 / .092), 20 + shift))
                    c = mix(math_("MULTIPLY", math_("LESS_THAN", f, width), .48), c, col)
        c = mix(1.0, c, grey(math_("ADD", math_("MULTIPLY", soft_n, .22), .89)), "MULTIPLY")
        if wear:
            edge = math_("MULTIPLY", math_("SUBTRACT", 1.0, dot.outputs["Value"]), 8, True)
            brk = math_("MULTIPLY", math_("SUBTRACT", fine, .42), 4, True)
            opn = math_("MULTIPLY", math_("SUBTRACT", aof, .55), 3, True)
            light = tuple(min(1, x * 1.7 + .07) for x in lin(hexc)) + (1,)
            c = mix(math_("MULTIPLY", math_("MULTIPLY", math_("MULTIPLY", edge, brk), opn), wear), c, light)
        if name == "skin":
            # shade in creases stays warm, as on real skin
            c = mix(math_("MULTIPLY", math_("SUBTRACT", 1.0, aof), .75), c, (.42, .13, .07, 1))
        elif name in ("gold", "golddk"):
            c = mix(math_("MULTIPLY", math_("SUBTRACT", 1.0, aof), 1.0, True), c, CREASE[0])
        else:
            c = mix(1.0, c, grey(math_("ADD", math_("MULTIPLY", aof, .50), .50)), "MULTIPLY")
        rg = math_("ADD", math_("MULTIPLY", fine, .16), rough - .08)
        nrm = bev.outputs[0]
        if weave or name in ("glove", "boot", "skin"):
            bump = N("ShaderNodeBump")
            k = {"skin": .05, "glove": .16, "boot": .06}.get(name, .16)
            bump.inputs["Strength"].default_value = k
            bump.inputs["Distance"].default_value = .004
            L(noise_(230 if weave else 120, 2), bump.inputs["Height"])
            L(nrm, bump.inputs["Normal"])
            nrm = bump.outputs[0]
        orm = N("ShaderNodeCombineColor")
        L(aof, orm.inputs[0])
        L(rg, orm.inputs[1])
        orm.inputs[2].default_value = metal
        pb, em, out, tex = (N(k) for k in ("ShaderNodeBsdfPrincipled", "ShaderNodeEmission",
                                           "ShaderNodeOutputMaterial", "ShaderNodeTexImage"))
        L(c, pb.inputs["Base Color"])
        L(rg, pb.inputs["Roughness"])
        pb.inputs["Metallic"].default_value = metal
        L(nrm, pb.inputs["Normal"])
        L(pb.outputs[0], out.inputs[0])
        nt.nodes.active = tex
        slots.append(dict(nt=nt, em=em, pb=pb, out=out, tex=tex, basecolor=c, orm=orm.outputs[0]))
        ob.data.materials.append(m)
    return slots


def bake(ob, slots):
    sc = bpy.context.scene
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.0006, area_weight=.3)
    bpy.ops.object.mode_set(mode="OBJECT")
    sc.render.engine = "CYCLES"
    sc.render.bake.margin = 4
    imgs = {}
    for name, samples in BAKE_SAMPLES.items():
        im = bpy.data.images.new(f"{NAME}_{name}", TEX, TEX)
        if name != "basecolor":
            im.colorspace_settings.name = "Non-Color"
        imgs[name] = im
        sc.cycles.samples = samples
        for s in slots:
            s["tex"].image = im
            if name == "normal":
                s["nt"].links.new(s["pb"].outputs[0], s["out"].inputs[0])
            else:
                s["nt"].links.new(s[name], s["em"].inputs[0])
                s["nt"].links.new(s["em"].outputs[0], s["out"].inputs[0])
        bpy.ops.object.bake(type="NORMAL" if name == "normal" else "EMIT")
        im.filepath_raw = os.path.join(OUT, f"{NAME}_{name}.png")
        im.file_format = "PNG"
        im.save()
        im.pack()
        print("BAKED", name, flush=True)

    m = bpy.data.materials.new("General5")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    T = {k: nt.nodes.new("ShaderNodeTexImage") for k in imgs}
    for k, im in imgs.items():
        T[k].image = im
    sp, nm = nt.nodes.new("ShaderNodeSeparateColor"), nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(T["basecolor"].outputs[0], b.inputs["Base Color"])
    nt.links.new(T["orm"].outputs[0], sp.inputs[0])
    nt.links.new(sp.outputs[1], b.inputs["Roughness"])
    nt.links.new(sp.outputs[2], b.inputs["Metallic"])
    nt.links.new(T["normal"].outputs[0], nm.inputs["Color"])
    nt.links.new(nm.outputs[0], b.inputs["Normal"])
    ob.data.materials.clear()
    ob.data.materials.append(m)
    ob.data.polygons.foreach_set("material_index", [0] * len(ob.data.polygons))


def split(ob):
    """Head and body become two objects, so that the head can turn."""
    me = ob.data
    ids = [d.value for d in me.attributes["part"].data]
    bpy.ops.object.select_all(action="DESELECT")
    parts = []
    for v, nm in ((1, "Head"), (0, "Body")):
        o = ob.copy()
        o.data = me.copy()
        o.name = f"{NAME}_{nm}"
        bpy.context.collection.objects.link(o)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if ids[f.index] != v], context="FACES")
        bm.to_mesh(o.data)
        bm.free()
        o.data.attributes.remove(o.data.attributes["part"])
        parts.append(o)
    bpy.data.objects.remove(ob)
    return parts


# -------------------------------------------------------------------- studio
def studio(parts):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    only = bpy.data.collections.new("Rim receivers")
    for o in parts:
        only.objects.link(o)

    def matte(name, col, rough):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Roughness"].default_value = rough
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 3
        n.inputs["Detail"].default_value = 6
        r = nt.nodes.new("ShaderNodeValToRGB")
        r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = .35, .7
        r.color_ramp.elements[0].color = (*[c * .80 for c in col], 1)
        r.color_ramp.elements[1].color = (*[c * 1.1 for c in col], 1)
        nt.links.new(n.outputs[0], r.inputs[0])
        nt.links.new(r.outputs[0], b.inputs["Base Color"])
        return m

    n = 24
    prof = [(-7, -.09), (2.6, -.09)] + [(2.6 + 1.6 * math.sin(a), 1.51 - 1.6 * math.cos(a))
                                        for a in [math.pi / 2 * i / n for i in range(1, n + 1)]] + [(4.2, 8)]
    me = bpy.data.meshes.new("Backdrop")
    me.from_pydata([(x, y, z) for y, z in prof for x in (-14, 14)], [],
                   [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(matte("Backdrop", (.105, .10, .105), .85))
    sc.collection.objects.link(bpy.data.objects.new("Backdrop", me))
    # round stone floor, pale so that the dark boots read clearly
    vs, fs = cage([[Vector((r * math.cos(a), r * math.sin(a), z)) for a in (2 * math.pi * i / 96 for i in range(96))]
                   for r, z in ((1.75, -.09), (1.75, -.02), (1.73, .0))])
    fm = bpy.data.meshes.new("Floor")
    fm.from_pydata(vs, [], orient(vs, fs))
    fm.materials.append(matte("Floor", (.46, .45, .53), .80))
    sc.collection.objects.link(bpy.data.objects.new("Floor", fm))

    def area(name, loc, size, power, color, target=(0, 0, 1.05)):
        d = bpy.data.lights.new(name, "AREA")
        d.size, d.energy, d.color = size, power, color
        o = bpy.data.objects.new(name, d)
        o.location = loc
        o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)
        if name.startswith("Rim"):
            o.light_linking.receiver_collection = only

    area("Key", (-1.5, -2.9, 2.9), 1.5, 120, (1, .95, .88))
    area("Fill", (2.8, -2.4, 1.6), 2.4, 42, (.80, .82, 1))
    area("Rim warm", (1.9, 1.8, 2.4), 1.1, 34, (1, .78, .60))
    area("Rim cool", (-2.2, 1.5, 2.0), 1.1, 45, (.80, .80, 1))
    area("Backdrop glow", (0, 1.6, 3.6), 1.6, 55, (.96, .95, 1), (0, 4.2, 1.4))
    w = bpy.data.worlds.new("World")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.36, .34, .42, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = .45
    sc.world = w
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.view_settings.view_transform = "Khronos PBR Neutral"
    sc.view_settings.exposure = .22
    sc.cycles.use_denoising = True
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = .03
    sc.cycles.max_bounces = 5
    sc.cycles.device = "CPU"
    return cam


def aim(cam, yaw, target, dist, h, lens):
    a = math.radians(yaw)
    cam.location = (dist * math.sin(a), -dist * math.cos(a), h)
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = 36


def shoot(parts, name, res, samples, spin=0, turn=0):
    sc = bpy.context.scene
    for o in parts:
        o.rotation_mode = "XYZ"
        o.rotation_euler = (0, 0, math.radians(spin + (turn if "Head" in o.name else 0)))
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.cycles.samples = samples
    sc.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)
    print("SHOT", name, flush=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    glb = os.path.join(OUT, NAME + ".glb")
    if SHOTS:
        bpy.ops.import_scene.gltf(filepath=glb)
        parts = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    else:
        ob = build()
        slots = materials(ob)
        if not LOOK:
            bake(ob, slots)
        parts = split(ob)
        if not LOOK:
            for o in parts:
                o.select_set(True)
            bpy.ops.export_scene.gltf(filepath=glb, use_selection=True, export_format="GLB",
                                      export_image_format="JPEG", export_image_quality=92)
    cam = studio(parts)
    hero = (24, (.02, 0, .915), 2.75, .95, 44)
    aim(cam, *hero)
    if LOOK:
        shoot(parts, "look.png", (800, 1238), 16, 0, 13)
        aim(cam, 0, (0, 0, .9), 4.6, 1.0, 74)
        shoot(parts, "look_back.png", (300, 440), 12, 180)
        shoot(parts, "look_side.png", (300, 440), 12, -90)
        return
    shoot(parts, "hero.png", (1600, 2476), 48, 0, 13)
    aim(cam, 16, (0, 0, 1.36 if not BASE else 1.25), 2.6, 1.15, 78)
    shoot(parts, "closeup.png", (1600, 1600), 40, 0, 6)
    aim(cam, 0, (0, 0, .9), 4.6, 1.0, 74)
    for nm, sp in (("front", 0), ("left", -90), ("back", 180), ("right", 90)):
        shoot(parts, f"view_{nm}.png", (900, 1200), 24, sp)
    for o in parts:
        o.rotation_euler = (0, 0, 0)
    aim(cam, *hero)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = 1600, 2476
    sc.render.filepath = "//hero.png"
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, NAME + ".blend"), compress=True)


if __name__ == "__main__":
    main()

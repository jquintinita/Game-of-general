"""Building blocks of the low-poly soldiers: the body from the wireframe sheet, clothes, gear, materials and studio.

Points are written like in lowpoly_body.py: (u, z, d) in pixels of the sheet. Used by gog_lowpoly.py, which fills in MATS.
"""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lowpoly_body as C  # noqa: E402

S, at = C.S, C.at

# name: (sRGB colour, roughness, metal, worn edges, cloth weave, edge softness in m)
MATS = {
    "skin": ("EFAE8B", .60, 0, 0, 0, .012), "lip": ("CF7F68", .50, 0, 0, 0, .006), "lid": ("D08E70", .60, 0, 0, 0, .004),
    "eyewhite": ("F3EEE8", .25, 0, 0, 0, .003), "iris": ("1C110C", .28, 0, 0, 0, .004), "mouth": ("4A1D16", .8, 0, 0, 0, .002),
    "teeth": ("F1ECE2", .35, 0, 0, 0, .003), "lining": ("26271C", .9, 0, 0, 0, .004), "button": ("6B3A20", .4, 0, .2, 0, .003),
    "gunwood": ("1D1D21", .55, 0, .45, 0, .006), "black": ("1E1E22", .4, 0, .3, 0, .003),
}
CAMO = {}                   # material: [(colour, noise scale, cut)], blotches over the base colour
CREASE = [(.17, .06, .008, 1)]
SMOOTH = {"helmet", "iris", "visor", "lens"}        # round things; everything else keeps its planes


# ------------------------------------------------------------------ parts

class P(C.Part):
    """A part whose faces carry material names. band marks rows between two hem lines, where stitches go."""

    def __init__(self, name, mirror=False, wire=True):
        super().__init__(name, mirror, wire)
        self.band = {}
        self.share, self.rest = {}, 1.0     # how much of a point follows the arm, where the sleeve grows out of the coat

    def hem(self, mat, a, b, closed=False):
        """The rows a and b (names of points) are the two lines of a hem: remember the way along it."""
        a, b = self.names(a), self.names(b)
        steps = [(self.v[i] - self.v[j]).length for i, j in zip(b, b[1:] + b[:1])]
        whole = sum(steps) if closed else 0
        for k, (i, j) in enumerate(zip(a, b)):
            self.band[mat, i], self.band[mat, j] = (0, sum(steps[:k]), whole), (1, sum(steps[:k]), whole)

    def paint(self, rule):
        """rule(ids, u, z, d) gives the material of a face from its middle, or None to drop the face."""
        out = []
        for ids, _ in self.f:
            c = sum((self.v[i] for i in ids), Vector()) / len(ids)
            m = rule(set(ids), c.x / S, 1340 - c.z / S, 1840 - c.y / S)
            if m:
                out.append((ids, m))
        self.f = out
        return self

    def tree(self, keep=lambda ids: True):
        v = list(self.v)
        f = [list(ids) for ids, _ in self.f if keep(set(ids))]
        if self.mirror:
            n = len(v)
            v += [Vector((-p.x, p.y, p.z)) for p in v]
            f += [[i + n for i in reversed(ids)] for ids in f]
        return BVHTree.FromPolygons(v, f)

    def raw(self, points):
        """Points in metres."""
        self.v += [Vector(p) for p in points]
        return list(range(len(self.v) - len(points), len(self.v)))

    def slab(self, bottom, top, mat, closed_bottom=False):
        """A flat piece: outline below, outline above, sides and top."""
        a, b = self.raw(bottom), self.raw(top)
        self.bridge(a, b, mat=mat)
        self.f.append((b, mat)) if len(b) < 5 else self.cap(b, mat)
        if closed_bottom:
            self.f.append((a[::-1], mat)) if len(a) < 5 else self.cap(a[::-1], mat)

    def ribbon(self, path, width, h, mat, closed=False, sink=.004):
        """A strap: path = [(point, normal)], in metres."""
        rings, n = [], len(path)
        for i, (p, nor) in enumerate(path):
            q0 = path[(i - 1) % n if closed else max(0, i - 1)][0]
            q1 = path[(i + 1) % n if closed else min(n - 1, i + 1)][0]
            t = (q1 - q0).normalized()
            nor = (nor - t * nor.dot(t)).normalized()
            s = t.cross(nor) * width / 2
            rings.append(self.raw([p - s - nor * sink, p - s + nor * h, p + s + nor * h, p + s - nor * sink]))
        for a, b in zip(rings, rings[1:] + ([rings[0]] if closed else [])):
            self.bridge(a, b, mat=mat)
        if not closed:
            self.f += [(rings[0], mat), (rings[-1][::-1], mat)]

    def box(self, c, x, y, z, size, mat, taper=1.0):
        """Box round the point c; the end towards z is scaled by taper."""
        sx, sy, sz = (k / 2 for k in size)
        ring = lambda k, h: [c + x * a * sx * k + y * b * sy * k + z * h for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        self.slab(ring(1, -sz), ring(taper, sz), mat, True)

    def disc(self, c, n, r, h, mat, seg=8):
        x = n.orthogonal().normalized()
        y = n.cross(x)
        ring = lambda k, e: [c + (x * math.cos(2 * math.pi * i / seg) + y * math.sin(2 * math.pi * i / seg)) * r * k + n * e for i in range(seg)]
        self.slab(ring(1, -.004), ring(.8, h), mat)

    def tube(self, rings, mat, caps=(True, True)):
        ids = [self.raw(r) for r in rings]
        for a, b in zip(ids, ids[1:]):
            self.bridge(a, b, mat=mat)
        for ring, on in ((ids[0], caps[0]), (ids[-1], caps[1])):
            if on:
                self.cap(ring, mat)
        return ids


C.Part = P
PARTS = []                  # (mesh, the bone group it belongs to)
GHOST = "~"                 # material of faces that only lead the curve of an open edge and are left out after it
LEVELS = [1]                # how often a round part is divided

# Parts that become round: how much their points are evened out first, how closely the surface then follows them,
# the angle from which an edge stays visible, and how hard that edge is. All other parts keep their planes.
ROUND = {
    "Head": (.30, .75, 75, .35), "Ears": (.10, .8, 180, 0), "Eyebrows": (0, .7, 180, 0), "Eyes": (0, 1, 180, 0), "Hair": (.45, .8, 70, .3),
    "TShirt": (.40, .65, 80, .5), "Sleeve": (.12, .8, 85, .5), "Cuff": (0, .9, 80, .5), "Shorts": (.35, .7, 80, .5), "Arms": (.22, .8, 180, 0),
    "Fist": (.10, .8, 180, 0), "Glove": (0, .9, 80, .4), "Boots": (.30, .8, 100, .2), "Sole": (0, .9, 60, .7), "Helmet": (.05, .9, 70, .5),
    "Collar": (0, .8, 60, .5), "Stand": (0, .9, 60, .5), "Turned up": (.1, .9, 60, .4), "Cargo": (0, .9, 60, .65), "Pack": (0, .9, 60, .65),
    "Pads": (0, .9, 60, .5), "Straps": (0, .9, 60, 1), "Chinstrap": (0, .9, 60, 1), "Cross": (0, .9, 60, 1), "Headset": (0, .9, 60, .6),
}
# edges between two materials that stay crisp
CRISP = {frozenset(k): c for k, c in ((("lid", "eyewhite"), .7), (("skin", "lid"), .15), (("lip", "mouth"), .6), (("lip", "teeth"), .6), (("skin", "lip"), .1))}


def rounded(bm, name):
    """The part divided into round forms, and pulled back until it passes near its own points, so that it keeps its size."""
    even, close, angle, hard = ROUND[name]
    names = list(MATS)
    crease, ghost = bm.edges.layers.float.new("crease_edge"), bm.faces.layers.int["ghost"]
    bm.normal_update()
    for e in bm.edges:
        if len(e.link_faces) != 2:
            continue
        a, b = e.link_faces
        c = CRISP.get(frozenset((names[a.material_index], names[b.material_index])), 0)
        if a.normal.angle(b.normal, 0) > math.radians(angle):
            c = max(c, hard)
        e[crease] = c
    if name == "Hair":                                      # the two small leaves at the crown
        top = max(v.co.y for v in bm.verts)
        for v in bm.verts:
            if len(v.link_edges) == 3 and v.co.y > top * .6 and all(len(f.verts) == 3 for f in v.link_faces):
                for e in {e for f in v.link_faces for e in f.edges}:
                    e[crease] = .6
    # even out the small bumps of the points, but leave eyes, lips, hems and open edges
    keep = {v for e in bm.edges if e[crease] > 0 or len(e.link_faces) != 2 or e.link_faces[0][ghost] != e.link_faces[1][ghost] for v in e.verts}
    new = {v: v.co.lerp(sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges), even) for v in bm.verts if v not in keep}
    old = {v: v.co.copy() for v in new}
    for v, p in new.items():
        v.co = p - v.normal * (p - old[v]).dot(v.normal) * .5       # half of the shrinking comes back
    me = bpy.data.meshes.new("cage")
    bm.to_mesh(me)
    ob = bpy.data.objects.new("cage", me)
    bpy.context.collection.objects.link(ob)
    mod = ob.modifiers.new("Round", "SUBSURF")
    mod.levels = mod.render_levels = LEVELS[0]
    want = [v.co.copy() for v in me.vertices]
    for turn in range(4):
        out = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        if turn == 3:
            break
        for v, w, q in zip(me.vertices, want, [out.vertices[i].co.copy() for i in range(len(want))]):
            v.co += (w - q) * close * .6
        me.update()
    bm.clear()
    bm.from_mesh(out)
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)


def add(part, bone, flip=False, turn=True):
    """Mirrors, welds and turns the faces outwards. flip puts the part on his right.
    Returns the mesh, so that ornaments can be placed on it."""
    bm = bmesh.new()
    lay, way = bm.loops.layers.float.new("band"), bm.loops.layers.float.new("way")
    share, ghost = bm.verts.layers.float.new("share"), bm.faces.layers.int.new("ghost")
    names = list(MATS)
    sides = [1, -1] if part.mirror else [-1 if flip else 1]
    for s in sides:
        vs = [bm.verts.new((p.x * s, p.y, p.z)) for p in part.v]
        for i, v in enumerate(vs):
            v[share] = part.share.get(i, part.rest)
        for ids, mat in part.f:
            loop = list(ids) if s > 0 else list(reversed(ids))
            try:
                f = bm.faces.new([vs[i] for i in loop])
            except ValueError:
                continue
            f[ghost] = 1 if mat == GHOST else 2 if part.name == "soft" else 0
            f.material_index = 0 if mat == GHOST else names.index(mat)
            hem = [part.band.get((mat, i), (0, 0, 0)) for i in loop]
            far = max(h[1] for h in hem)
            for l, (k, w, whole) in zip(f.loops, hem):
                l[lay], l[way] = k, w + (whole if far - w > whole / 2 else 0)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    if part.mirror:
        bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if abs(v.co.x) < 1e-4], dist=1e-5)
    if turn:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if part.name in ROUND:
        rounded(bm, part.name)
        ghost = bm.faces.layers.int["ghost"]
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[ghost] == 1], context="FACES")
    bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges)
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
    PARTS.append((bm, bone))
    return bm


def radial(tree, deg, z, c=(0, 1842)):
    """Outside surface at a height, seen from the axis: 0 = front, 90 = his left."""
    a = math.radians(deg)
    n = Vector((math.sin(a), -math.cos(a), 0))
    o = at(c[0], z, c[1]) + n * 2
    p, nor, *_ = tree.ray_cast(o, -n)
    return (p, nor) if p else (o - n * 1.9, n)


def front(tree, u, z):
    p, nor, *_ = tree.ray_cast(Vector((u * S, -3, (1340 - z) * S)), Vector((0, 1, 0)))
    return p, nor


def pad(m, tree, poly, h, mat, flat=.6):
    """A flat piece on the front of the body, poly in (u, z)."""
    pts = [front(tree, u, z)[0] for u, z in poly]
    up = Vector((0, -1, 0))
    mid = sum(pts, Vector()) / len(pts)
    m.slab([p + up * -.004 for p in pts], [p + up * h * S + (mid - p) * .03 for p in pts], mat)


AROUND = (-25, 8, 42, 66, 95, 135, 180, 225, 265, 302)      # the ten points round a sleeve: 0 = outside, 90 = front


def sleeve_ring(c, t, rx, ry, tilt=0):
    """Ten points round the arm at c (u, z, d); t = where the arm goes, as (u, down, forward)."""
    t = Vector((t[0], -t[2], -t[1])).normalized()
    x = Vector((1, 0, 0))
    x = (x - t * x.dot(t)).normalized()
    y = t.cross(x)
    o = at(*c)
    return [o + x * rx * S * math.cos(math.radians(a)) + y * ry * S * math.sin(math.radians(a)) + t * -tilt * S * -math.cos(math.radians(a)) for a in AROUND]


def rifle(u, d):
    m = P("Rifle")
    X, Y, Z_ = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))

    def prism(poly, half, mat):
        """poly in (u from the barrel, z), pushed out to both sides."""
        m.slab([at(u + a, z, d - half) for a, z in poly], [at(u + a, z, d + half) for a, z in poly], mat, True)

    def rod(z0, z1, r0, r1, mat, seg=8):
        ring = lambda z, r: [at(u + r * math.cos(a), z, d + r * math.sin(a)) for a in (2 * math.pi * (i + .5) / seg for i in range(seg))]
        m.tube([ring(z0, r0), ring(z1, r1)], mat)
    prism([(-14, 1340), (34, 1336), (20, 1180), (-10, 1180)], 11, "gunwood")
    prism([(-16, 1346 - 6), (37, 1335), (38, 1327), (-16, 1331)], 13, "gun")
    prism([(-15, 1182), (18, 1182), (20, 1000), (-15, 1000)], 12, "gun")
    prism([(18, 1160), (56, 1186), (62, 1164), (20, 1128)], 9, "gunwood")
    prism([(18, 1088), (72, 1082), (76, 1048), (18, 1044)], 8, "gun")
    prism([(18, 1126), (34, 1122), (34, 1096), (18, 1092), (18, 1097), (29, 1100), (29, 1118), (18, 1121)], 3, "black")
    prism([(-15, 1130), (-34, 1118), (-34, 1026), (-15, 1010), (-15, 1022), (-26, 1032), (-26, 1112), (-15, 1118)], 5, "gun")
    rod(1002, 976, 20, 20, "gun")
    rod(976, 950, 17, 16, "gunwood")
    rod(950, 800, 16, 15, "gunwood")
    rod(806, 792, 18, 16, "gun")
    rod(792, 596, 7, 6.5, "gun", 6)
    rod(596, 548, 10, 9, "black")
    prism([(5, 772), (5, 742), (-24, 736), (-27, 743), (-9, 772)], 3.5, "gun")
    prism([(5, 772), (14, 768), (14, 744), (5, 742)], 5, "gun")
    return m


BLOUSED = ((119, 91, 1843, 100, 1136), (122, 84, 1838, 93, 1168), (125, 85, 1830, 92, 1196), (128, 90, 1822, 95, 1218), (129, 74, 1818, 80, 1238), (129, 58, 1818, 62, 1236))
STRAIGHT = ((119, 88, 1842, 96, 1140), (123, 83, 1840, 90, 1185), (127, 80, 1836, 87, 1226), (130, 81, 1832, 90, 1268), (130, 70, 1830, 78, 1262))


def trousers(bloused=True, cargo=True):
    m = C.shorts()
    gone = set(m.names(" ".join(f"f{i}" for i in range(13)))) | set(range(len(m.v) - 13, len(m.v)))
    e = m.names(" ".join(f"e{i}" for i in range(13)))
    m.f = [f for f in m.f if not set(f[0]) & gone]
    for row, k in (("a", .93), ("b", .955)):                # tucked in under the coat
        for i in m.names(" ".join(f"{row}{q}" for q in range(10))):
            p, y = m.v[i], (1840 - 1842) * S
            m.v[i] = Vector((p.x * k, -y + (p.y + y) * k, p.z))
    turn = [math.atan2((1840 - m.v[i].y / S) - 1842, m.v[i].x / S - 112) for i in e]
    last = e
    for cu, ru, cd, rd, z in BLOUSED if bloused else STRAIGHT:
        ring = m.ring([(max(4, cu + ru * math.cos(a)), z + 5 * math.sin(a), cd + rd * math.sin(a)) for a in turn])
        m.bridge(last, ring)
        last = ring
    bm = add(m.paint(lambda *a: "trouser"), "legs")
    if not cargo:
        return bm
    m = P("Cargo", mirror=True)
    x, y, z = Vector((1, 0, -.10)).normalized(), Vector((0, -1, 0)), Vector((.10, 0, 1)).normalized()
    m.box(at(205, 1104, 1836), y, z, x, (84 * S, 74 * S, 22 * S), "trouser", .94)
    m.box(at(205, 1074, 1836), y, z, x, (92 * S, 26 * S, 32 * S), "trouser", .94)
    m.disc(at(222, 1080, 1836), x, 5 * S, 4 * S, "button")
    add(m, "legs")
    return bm


def boots(shoes=False):
    """shoes: the shaft is narrower, because the trouser leg goes over it."""
    b = C.boots()
    low = [(p.x / S, 1840 - p.y / S) for p in b.v if 1340 - p.z / S > 1288]
    from mathutils.geometry import convex_hull_2d
    hull = [low[i] for i in convex_hull_2d([Vector(p) for p in low])]
    c = (sum(p[0] for p in hull) / len(hull), sum(p[1] for p in hull) / len(hull))
    # sixteen points round the hull
    pts = []
    for k in range(16):
        a = 2 * math.pi * k / 16
        w = Vector((math.cos(a), math.sin(a)))
        best = 0
        for p, q in zip(hull, hull[1:] + hull[:1]):
            px, py, qx, qy = p[0] - c[0], p[1] - c[1], q[0] - p[0], q[1] - p[1]
            den = w.x * qy - w.y * qx
            if abs(den) > 1e-9:
                t, s = (px * qy - py * qx) / den, (px * w.y - py * w.x) / den
                if t > 0 and -1e-6 <= s <= 1 + 1e-6:
                    best = max(best, t)
        pts.append((c[0] + w.x * best, c[1] + w.y * best))
    for p in b.v:                                           # the leather tucks in behind the sole
        if 1340 - p.z / S > 1314:
            p.x, p.y = p.x + (c[0] * S - p.x) * .10, p.y + ((1840 - c[1]) * S - p.y) * .07
        elif shoes and 1340 - p.z / S < 1268:
            p.x, p.y = p.x + (129 * S - p.x) * .24, p.y + (22 * S - p.y) * .24
    add(b.paint(lambda *a: "boot"), "foot")
    m = P("Sole", mirror=True)
    ring = lambda k, z: [at(c[0] + (u - c[0]) * k, z, c[1] + (d - c[1]) * k) for u, d in pts]
    m.tube([ring(.93, 1313), ring(1.045, 1316), ring(1.045, 1340), ring(.9, 1340)], "sole")
    # laces
    for k, (u, z, d, tip) in enumerate(((128, 1247, 1887, .1), (127, 1258, 1886, .1), (128, 1270, 1886, .5), (131, 1279, 1897, 1.1), (137, 1287, 1912, 1.15))):
        n = Vector((0, -math.cos(tip), math.sin(tip)))
        for s in (1, -1):
            x = Vector((math.cos(.28 * s), 0, 0)) + n.cross(Vector((1, 0, 0))) * math.sin(.28 * s)
            m.box(at(u, z, d), x, n.cross(x), n, (46 * S, 5 * S, 7 * S), "lace")
    add(m, "foot")


def helmet():
    m = P("Helmet")
    seg = 20
    prof = (   # half width, front, back, height at the front, side and back
        (207, 2050, 1640, 296, 312, 342, "lining"), (217, 2070, 1628, 331, 351, 388, "lining"), (228, 2084, 1618, 336, 356, 394, "helmet"),
        (226, 2081, 1620, 328, 348, 385, "helmet"), (215, 2064, 1631, 314, 333, 367, "helmet"), (210, 2055, 1637, 274, 288, 315, "helmet"),
        (203, 2042, 1645, 226, 237, 256, "helmet"), (181, 2010, 1668, 168, 175, 188, "helmet"), (140, 1960, 1712, 124, 128, 135, "helmet"),
        (78, 1900, 1768, 98, 99, 102, "helmet"))
    rings = []

    def ring(rx, f, b, zf, zs, zb, grow=0):
        out = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            x, y = math.sin(a), math.cos(a)
            z = zs + (zf - zs) * max(0, y) ** 1.5 + (zb - zs) * max(0, -y) ** 1.5
            out.append(at((rx + grow) * x, z, (f + b) / 2 + ((f - b) / 2 + grow) * y))
        return out
    for *p, mat in prof:
        rings.append(m.raw(ring(*p)))
        if len(rings) > 1:
            m.bridge(rings[-2], rings[-1], mat=mat)
    top = m.ring([(0, 90, 1834)])[0]
    for i in range(seg):
        m.face(rings[-1][i], rings[-1][(i + 1) % seg], top, mat="helmet")
    band = [m.raw(r) for r in (ring(210, 2055, 1637, 292, 308, 338, -4), ring(210, 2055, 1637, 292, 308, 338, 6),
                               ring(209, 2053, 1638, 270, 285, 312, 6), ring(209, 2053, 1638, 270, 285, 312, -5))]
    for a, b in zip(band, band[1:]):
        m.bridge(a, b, mat="leather" if S_BAND[0] else "webbing")
    return add(m, "head")


S_BAND = [False]            # leather band on the helmet


def chinstrap(face):
    m = P("Chinstrap", mirror=True)
    path = []
    for i in range(11):
        a = math.radians(-14 + 104 * i / 10)
        d = 1893 + 34 * (i / 10) ** 1.4
        n = Vector((math.cos(a), 0, -math.sin(a)))
        c = at(0, 420, d)
        p, nor, *_ = face.ray_cast(c + n * 1.5, -n)
        if i == 0:
            p = p + n * .012
        path.append((p, n))
    m.ribbon(path, 13 * S, 4 * S, "leather")
    p, n = path[3]
    t = (path[4][0] - path[2][0]).normalized()
    m.box(p + n * .004, t, n.cross(t), n, (16 * S, 20 * S, 12 * S), "gold")
    add(m, "head")


def straps(body):
    X = Vector((1, 0, 0))
    m = P("Straps", mirror=True)
    path = []
    for i in range(15):
        a = math.radians(-38 + 252 * i / 14)
        u = 112 + 16 * math.sin(math.radians(180 * i / 14))
        n = Vector((0, -math.cos(a), math.sin(a)))
        o = at(u, 800, 1838)
        p, nor, *_ = body.ray_cast(o + n * 2, -n)
        path.append((p, n))
    m.ribbon(path, 25 * S, 6 * S, "webbing", sink=.008)
    p, n = path[3]
    t = (path[4][0] - path[2][0]).normalized()
    m.box(p + n * 5 * S, X, t, n, (32 * S, 18 * S, 11 * S), "black")
    add(m, "torso")


def pack():
    """Pack with bedroll."""
    X, Z_ = Vector((1, 0, 0)), Vector((0, 0, 1))
    m = P("Pack")
    back = Vector((0, 1, 0))
    m.box(at(0, 772, 1656), X, Z_, back, (190 * S, 176 * S, 96 * S), "webbing", .92)
    m.box(at(0, 708, 1652), X, Z_, back, (202 * S, 62 * S, 112 * S), "webbing", .93)
    m.box(at(0, 806, 1604), X, Z_, back, (132 * S, 84 * S, 36 * S), "webbing", .90)
    m.box(at(0, 780, 1600), X, Z_, back, (140 * S, 30 * S, 42 * S), "webbing", .92)
    for s in (1, -1):
        m.box(at(s * 106, 806, 1664), Vector((0, -1, 0)), Z_, X * s, (66 * S, 82 * S, 36 * S), "webbing", .90)
        m.box(at(s * 106, 776, 1664), Vector((0, -1, 0)), Z_, X * s, (72 * S, 28 * S, 42 * S), "webbing", .92)
        m.box(at(s * 44, 744, 1597), X, Z_, back, (13 * S, 84 * S, 8 * S), "leather")
        m.box(at(s * 44, 772, 1577), X, Z_, back, (13 * S, 44 * S, 8 * S), "leather")
        m.box(at(s * 44, 775, 1573), X, Z_, back, (22 * S, 17 * S, 9 * S), "gold")
    roll = lambda r, u: [at(u, 646 + r * math.sin(a), 1650 + r * math.cos(a)) for a in (2 * math.pi * i / 12 for i in range(12))]
    m.tube([roll(18, -128), roll(18, -122), roll(35, -128), roll(38, -120), roll(38, 120), roll(35, 128), roll(18, 122), roll(18, 128)], "tunic")
    for u in (-66, 66):
        m.tube([roll(37, u - 7), roll(41, u - 7), roll(41, u + 7), roll(37, u + 7)], "leather", (False, False))
    add(m, "torso")


def blush(p):
    """Skin gets redder on the nose, cheeks and ears, and a little grey where the beard grows."""
    u, z, d = abs(p.x) / S, 1340 - p.z / S, 1840 - p.y / S
    near = lambda cu, cz, cd, r: math.exp(-((u - cu) ** 2 + (z - cz) ** 2 + (d - cd) ** 2) / r ** 2)
    red = min(1, .75 * near(98, 455, 1968, 42) + .8 * near(0, 462, 2050, 34) + .55 * near(205, 425, 1790, 60) + .35 * near(120, 1185, 1890, 55)
              + .45 * near(270, 1130, 1880, 60))
    beard = .8 * max(0, min(1, (z - 492) / 50)) * max(0, min(1, (d - 1868) / 60)) if z < 622 and u < 150 else 0
    c = Vector((1, 1, 1)).lerp(Vector((1.0, .74, .68)), red)
    return Vector((c.x * (1 - .17 * beard), c.y * (1 - .13 * beard), c.z * (1 - .07 * beard)))


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]


SAMPLES = (6, 10)          # rounded edges, soft shadow


def materials(ob, names):
    slots = []
    for name in names:
        hexc, rough, metal, wear, weave, soft = MATS[name]
        m = bpy.data.materials.new(name)
        m.use_backface_culling = False
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        N, L = nt.nodes.new, nt.links.new

        def calc(op, a, b=None, clamp=False):
            n = N("ShaderNodeMath")
            n.operation, n.use_clamp = op, clamp
            for i, q in enumerate((a, b)):
                if hasattr(q, "node"):
                    L(q, n.inputs[i])
                elif q is not None:
                    n.inputs[i].default_value = q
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

        def noise(scale, detail=3):
            n = N("ShaderNodeTexNoise")
            n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
            L(co, n.inputs["Vector"])
            return n.outputs[0]
        co = N("ShaderNodeTexCoord").outputs["Object"]
        pos = N("ShaderNodeSeparateXYZ")
        L(co, pos.inputs[0])
        x, y, z = pos.outputs
        geo, bev, dot, ao = N("ShaderNodeNewGeometry"), N("ShaderNodeBevel"), N("ShaderNodeVectorMath"), N("ShaderNodeAmbientOcclusion")
        bev.samples, ao.samples = SAMPLES
        bev.inputs["Radius"].default_value = soft
        ao.inputs["Distance"].default_value = .11
        dot.operation = "DOT_PRODUCT"
        L(geo.outputs["Normal"], dot.inputs[0])
        L(bev.outputs[0], dot.inputs[1])
        aof, fine = ao.outputs["AO"], noise(60)
        tint = N("ShaderNodeVertexColor")
        tint.layer_name = "tint"
        c = (*lin(hexc), 1)
        height = noise(260 if weave else 120, 2)            # the relief: weave of the cloth, grain of the rest
        if name in ("plaid", "plaidhem"):
            for axis in (calc("ADD", x, y), z):
                for shift, width, col in ((0.0, .34, (.10, .11, .075, 1)), (.50, .13, (.22, .29, .35, 1)), (.70, .05, (.34, .42, .44, 1))):
                    f = calc("FRACT", calc("ADD", calc("MULTIPLY", axis, 1 / .085), 20 + shift))
                    c = mix(calc("MULTIPLY", calc("LESS_THAN", f, width), .48), c, col)
        for col, scale, cut in CAMO.get(name, ()):
            f = calc("MULTIPLY", calc("SUBTRACT", noise(scale * .9, 1.2), cut), 45, True)
            c = mix(f, c, (*lin(col), 1))
        if name in ("hair", "mustache"):                                  # strands run down and forward
            wave = N("ShaderNodeTexNoise")
            st = N("ShaderNodeVectorMath")
            st.operation = "MULTIPLY"
            st.inputs[1].default_value = (90, 14, 14)
            L(co, st.inputs[0])
            L(st.outputs[0], wave.inputs["Vector"])
            wave.inputs["Scale"].default_value = 1
            c = mix(calc("MULTIPLY", calc("SUBTRACT", wave.outputs[0], .40), 2.6, True), c, tuple(min(1, k * 2.0 + .008) for k in lin(hexc)) + (1,))
            height = wave.outputs[0]
        if name == "sockrib":
            a = calc("ARCTAN2", calc("SUBTRACT", calc("ABSOLUTE", x), 129 * S), calc("ADD", y, -22 * S))
            rib = calc("ADD", calc("MULTIPLY", calc("SINE", calc("MULTIPLY", a, 34)), .5), .5)
            c = mix(calc("MULTIPLY", rib, .5), c, (*lin("9A958F"), 1))
            height = calc("SUBTRACT", 1.0, rib)
        c = mix(1.0, c, tint.outputs[0], "MULTIPLY")
        if weave:                                           # stitches between two hem lines
            at_, way = N("ShaderNodeAttribute"), N("ShaderNodeAttribute")
            at_.attribute_name, way.attribute_name = "band", "way"
            line = calc("LESS_THAN", calc("ABSOLUTE", calc("SUBTRACT", at_.outputs["Fac"], .42)), .075)
            dash = calc("LESS_THAN", calc("FRACT", calc("MULTIPLY", way.outputs["Fac"], 58)), .64)
            dark = tuple(k * .42 for k in lin(hexc)) + (1,)
            c = mix(calc("MULTIPLY", calc("MULTIPLY", line, dash), .85), c, dark)
        c = mix(1.0, c, grey(calc("ADD", calc("MULTIPLY", noise(14, 2), .26), .87)), "MULTIPLY")
        if wear:
            edge = calc("MULTIPLY", calc("SUBTRACT", 1.0, dot.outputs["Value"]), 9, True)
            brk = calc("MULTIPLY", calc("SUBTRACT", fine, .42), 4, True)
            opn = calc("MULTIPLY", calc("SUBTRACT", aof, .55), 3, True)
            light = tuple(min(1, k * 1.7 + .05) for k in lin(hexc)) + (1,)
            c = mix(calc("MULTIPLY", calc("MULTIPLY", calc("MULTIPLY", edge, brk), opn), wear), c, light)
        shut = calc("SUBTRACT", 1.0, aof)
        if name in ("skin", "lip", "lid"):                  # creases stay warm on skin
            c = mix(calc("MULTIPLY", shut, .70), c, (.42, .13, .07, 1))
        elif name in ("gold", "rankgold", "golddk", "silver"):
            c = mix(shut, c, (.03, .035, .045, 1) if name == "silver" else CREASE[0])
        elif name not in ("eyewhite", "iris", "teeth"):
            c = mix(1.0, c, grey(calc("ADD", calc("MULTIPLY", aof, .55), .45)), "MULTIPLY")
        rg = calc("ADD", calc("MULTIPLY", fine, .16), rough - .08)
        bump = N("ShaderNodeBump")
        bump.inputs["Strength"].default_value = {"skin": .05, "hair": .30, "sockrib": .8, "iris": 0, "eyewhite": 0}.get(name, .22 if weave else .06)
        bump.inputs["Distance"].default_value = .004
        L(height, bump.inputs["Height"])
        if name in SMOOTH:                                  # the rounded direction, kept on the flat mesh
            nrm = N("ShaderNodeAttribute")
            nrm.attribute_name = "nrm"
            L(nrm.outputs["Vector"], bump.inputs["Normal"])
        else:
            L(bev.outputs[0], bump.inputs["Normal"])
        orm = N("ShaderNodeCombineColor")
        L(aof, orm.inputs[0])
        L(rg, orm.inputs[1])
        orm.inputs[2].default_value = metal
        pb, em, out, tex = (N(k) for k in ("ShaderNodeBsdfPrincipled", "ShaderNodeEmission", "ShaderNodeOutputMaterial", "ShaderNodeTexImage"))
        L(c, pb.inputs["Base Color"])
        L(rg, pb.inputs["Roughness"])
        pb.inputs["Metallic"].default_value = metal
        L(bump.outputs[0], pb.inputs["Normal"])
        L(pb.outputs[0], out.inputs[0])
        nt.nodes.active = tex
        slots.append(dict(nt=nt, em=em, pb=pb, out=out, tex=tex, basecolor=c, orm=orm.outputs[0]))
        ob.data.materials.append(m)
    return slots


def studio(*obs):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    only = bpy.data.collections.new("Rim receivers")
    for ob in obs:
        only.objects.link(ob)

    def matte(name, col, rough):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Roughness"].default_value = rough
        b.inputs["Base Color"].default_value = (*col, 1)
        return m
    n = 24
    prof = [(-7, -.09), (2.6, -.09)] + [(2.6 + 1.6 * math.sin(a), 1.51 - 1.6 * math.cos(a)) for a in [math.pi / 2 * i / n for i in range(1, n + 1)]] + [(4.2, 8)]
    me = bpy.data.meshes.new("Backdrop")
    me.from_pydata([(x, y, z) for y, z in prof for x in (-14, 14)], [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(matte("Backdrop", (.105, .10, .105), .85))
    sc.collection.objects.link(bpy.data.objects.new("Backdrop", me))
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.75, depth=.09, location=(0, 0, -.045))
    bpy.context.object.name = "Floor"
    bpy.context.object.data.materials.append(matte("Floor", (.46, .45, .53), .8))

    def area(name, loc, size, power, color, target=(0, 0, .85)):
        d = bpy.data.lights.new(name, "AREA")
        d.size, d.energy, d.color = size, power, color
        o = bpy.data.objects.new(name, d)
        o.location = loc
        o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)
        if name.startswith("Rim"):
            o.light_linking.receiver_collection = only
    area("Key", (-1.5, -2.9, 2.8), 1.5, 120, (1, .95, .88))
    area("Fill", (2.8, -2.4, 1.5), 2.4, 42, (.80, .82, 1))
    area("Rim warm", (1.9, 1.8, 2.3), 1.1, 34, (1, .78, .60))
    area("Rim cool", (-2.2, 1.5, 1.9), 1.1, 45, (.80, .80, 1))
    area("Backdrop glow", (0, 1.6, 3.6), 1.6, 55, (.96, .95, 1), (0, 4.2, 1.4))
    w = bpy.data.worlds.new("World")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value, bg.inputs[1].default_value = (.36, .34, .42, 1), .45
    sc.world = w
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.view_settings.view_transform = "Khronos PBR Neutral"
    sc.view_settings.exposure = .22
    sc.cycles.use_denoising, sc.cycles.use_adaptive_sampling, sc.cycles.adaptive_threshold = True, True, .03
    sc.cycles.max_bounces = 5
    sc.render.use_persistent_data = True
    return cam


def shoot(ob, cam, path, res, samples, spin=0, target=(0, 0, .80), dist=4.4, h=1.0, lens=78, yaw=0):
    sc = bpy.context.scene
    a = math.radians(yaw)
    cam.location = (dist * math.sin(a), -dist * math.cos(a), h)
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens, cam.data.sensor_fit, cam.data.sensor_height = lens, "VERTICAL", 36
    ob.rotation_euler = (0, 0, math.radians(spin))
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.cycles.samples = samples
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("SHOT", path, flush=True)

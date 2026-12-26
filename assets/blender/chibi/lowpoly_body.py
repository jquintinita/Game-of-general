"""Low-poly chibi man: 1.56 m tall, feet on Z = 0, facing -Y, flat-shaded, quad-dominant.

Every point was read off the "Character Topology & Wireframe Specification" sheet, in the pixels of that picture:
    u  distance from the middle line of the front view (+ is the man's left)
    z  height in the front view, counted downwards as in the picture (147 = top of the hair, 1340 = floor)
    d  position in the side view (larger is further to the front; 1840 = the origin)

Blender: open this file in the Text Editor and press Run Script. It replaces the current scene.
Command line: blender -b -P chibi_lowpoly.py -- OUT_DIR    (saves chibi_lowpoly.blend and .glb)
"""
import math
import os
import sys

import bpy
import bmesh     # after bpy: outside Blender, bpy provides it
from mathutils import Vector

WIRE = 0.0034       # thickness of the black topology lines, in metres


S = 1.56 / (1340 - 147)     # metres per pixel of the sheet


def V(*p):
    return Vector(p)


def at(u, z, d):
    """A point of the sheet in metres."""
    return Vector((u * S, (1840 - d) * S, (1340 - z) * S))


# ------------------------------------------------------------------ scene and materials

def clear_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for col in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for block in list(col):
            if block.users == 0:
                col.remove(block)


def make_material(name, color, roughness):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    mat.diffuse_color = (*color, 1)     # colour in the solid viewport
    return mat


# ------------------------------------------------------------------ mesh builder

class Part:
    """Collects vertices and faces, then becomes one flat-shaded object."""

    def __init__(self, name, mirror=False, wire=True):
        self.name, self.mirror, self.wire = name, mirror, wire
        self.v, self.f = [], []         # f: (vertex indices, material slot)
        self.id = {}                    # named points

    def ring(self, points):
        """Adds sheet points (u, z, d) and returns their numbers."""
        self.v += [at(*p) for p in points]
        return list(range(len(self.v) - len(points), len(self.v)))

    def points(self, **named):
        for name, p in named.items():
            self.id[name] = self.ring([p])[0]

    def row(self, prefix, u, z, d, first=0):
        """Named points prefix0, prefix1, ... from lists of u, z and d."""
        self.points(**{f"{prefix}{i + first}": p for i, p in enumerate(zip(u, z, d))})

    def names(self, text):
        return [self.id[n] for n in text.split()]

    def faces(self, text, mat=0):
        """One face per comma: "a b c d, e f g"."""
        for f in text.split(","):
            if f.strip():
                self.face(*self.names(f), mat=mat)

    def strip(self, a, b, mat=0):
        """Quads between two rows of named points."""
        self.bridge(self.names(a), self.names(b), closed=False, mat=mat)

    def face(self, *ids, mat=0):
        self.f.append((ids, mat))

    def bridge(self, a, b, closed=True, mat=0, tri=0):
        """Quads between two rings. tri=1 splits them in alternating directions, for a faceted look."""
        n = len(a)
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            if tri and i % 2:
                self.face(a[i], a[j], b[i], mat=mat)
                self.face(a[j], b[j], b[i], mat=mat)
            elif tri:
                self.face(a[i], a[j], b[j], mat=mat)
                self.face(a[i], b[j], b[i], mat=mat)
            else:
                self.face(a[i], a[j], b[j], b[i], mat=mat)

    def cap(self, ring, mat=0):
        """Closes a ring with a strip of quads."""
        i, j = 0, len(ring) - 1
        while j - i > 2:
            self.face(ring[i], ring[i + 1], ring[j - 1], ring[j], mat=mat)
            i, j = i + 1, j - 1
        if j - i == 2:
            self.face(ring[i], ring[i + 1], ring[j], mat=mat)

    def build(self, mats):
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in self.v]
        for ids, mat in self.f:
            bm.faces.new([vs[i] for i in ids]).material_index = mat
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(self.name)
        bm.to_mesh(mesh)
        bm.free()
        ob = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(ob)
        for m in mats:
            mesh.materials.append(m)
        if self.mirror:
            m = ob.modifiers.new("Mirror", "MIRROR")
            m.use_axis = (True, False, False)
            m.use_clip = m.use_mirror_merge = True
            m.merge_threshold = 1e-4
        if self.wire:
            w = ob.modifiers.new("WireOverlay", "WIREFRAME")
            w.thickness, w.offset = WIRE, 0
            w.use_replace, w.use_even_offset, w.use_boundary = False, False, True
            w.material_offset = 1
        return ob


# ------------------------------------------------------------------ head

def head():
    m = Part("Head", mirror=True)
    # middle line and forehead
    m.points(
        f00=(0, 262, 1998), f01=(58, 250, 1984), f02=(114, 246, 1950), f03=(142, 277, 1907),
        f10=(0, 285, 2007), f11=(58, 276, 1995), f12=(114, 283, 1962), f13=(143, 299, 1922),
        f20=(0, 322, 2016), f2s=(28, 322, 2013), f21=(58, 319, 2002), f22=(112, 329, 1972), f23=(140, 351, 1937),
        b0=(0, 364, 2016), b1=(10, 361, 2015),
        # temple and cheek, back to the hair and the ear
        p2=(140, 393, 1937), p3=(139, 433, 1937), h1=(146, 288, 1904), h2=(156, 350, 1905), h3=(159, 393, 1880),
        h4=(160, 433, 1881), h1b=(158, 285, 1880), h2b=(163, 350, 1875), h3b=(165, 393, 1850), h4b=(168, 436, 1848),
        c=(114, 460, 1963), g=(108, 514, 1961), dd=(151, 480, 1905), e=(167, 474, 1840), y1=(47, 439, 1994), hh=(79, 487, 1985),
        # nose: middle, edge of the ridge, wing
        n0=(0, 385, 2017), n0e=(17, 385, 2013), n1=(0, 417, 2036), n1e=(18, 417, 2033), n1o=(33, 420, 2004),
        n2=(0, 446, 2046), n2e=(18, 446, 2043), n2o=(41, 447, 2006), n3=(0, 463, 2051), n3e=(18, 463, 2048), n3o=(42, 468, 2001),
        n4=(0, 480, 2040), n4e=(18, 474, 2034), n5=(0, 484, 2018), n5e=(22, 479, 2012),
        # chin and jaw
        k0=(0, 571, 2012), k1=(50, 568, 1995), j=(103, 545, 1957), q=(141, 548, 1899), r=(149, 546, 1861),
        l0=(0, 603, 2001), l1=(53, 599, 1983), l2=(94, 585, 1951), s=(118, 575, 1889),
        t0=(0, 617, 1970), t1=(52, 613, 1960), t2=(88, 603, 1908),
        # below and behind the ear
        v1=(160, 478, 1783), v2=(165, 482, 1816), k_1=(168, 380, 1845), k_2=(170, 385, 1778), k_3=(164, 440, 1760),
        u0=(0, 525, 1754), u1=(50, 520, 1762), u2=(116, 512, 1776), u3=(148, 514, 1819))
    m.row("w", (0, 45, 85, 104, 101, 64, 0), (545, 547, 548, 552, 580, 606, 617), (1746, 1757, 1783, 1826, 1860, 1893, 1912))
    m.row("x", (0, 45, 88, 102, 93, 52, 0), (580, 580, 585, 600, 620, 636, 641), (1744, 1755, 1782, 1820, 1856, 1888, 1905))
    m.row("y_", (0, 47, 90, 104, 95, 54, 0), (615, 615, 618, 630, 650, 664, 670), (1742, 1753, 1780, 1820, 1858, 1890, 1908))
    m.strip("f00 f01 f02 f03", "f10 f11 f12 f13")
    m.faces("f10 f11 f21 f2s f20, f11 f12 f22 f21, f12 f13 f23 f22, f03 h1 f13, f13 h1 h2 f23, f23 h2 h3 p2, p2 h3 h4 p3,"
            "h1 h1b h2b h2, h2 h2b h3b h3, h3 h3b h4b h4, f20 f2s b1 b0")

    # eye: three loops around the lids, then the white
    loops = []
    for ring in (
        [(122, 394, 1951), (110, 413, 1958), (101, 425, 1968), (62, 424, 1989), (38, 415, 1997), (22, 392, 2005), (23, 377, 2009), (50, 371, 2006), (85, 364, 1992), (113, 369, 1964)],
        [(111, 393, 1958), (104, 405, 1963), (94, 413, 1969), (61, 412, 1987), (43, 407, 1994), (29, 392, 1999), (32, 381, 2000), (54, 374, 1998), (86, 372, 1984), (105, 380, 1966)],
        [(103, 392, 1961), (97, 400, 1965), (87, 405, 1971), (60, 406, 1986), (45, 403, 1991), (35, 392, 1994), (41, 383, 1995), (58, 378, 1993), (84, 379, 1980), (97, 384, 1968)],
        [(100, 392, 1957), (95, 399, 1961), (86, 403, 1967), (60, 404, 1981), (46, 401, 1985), (38, 392, 1988), (43, 384, 1989), (58, 380, 1987), (83, 381, 1975), (95, 385, 1963)]):
        loops.append(m.ring(ring))
        if len(loops) > 1:
            m.bridge(loops[-2], loops[-1])
    i = loops[-1]
    for a, b, c, d in ((0, 1, 9, 9), (1, 2, 8, 9), (2, 3, 7, 8), (3, 4, 6, 7), (4, 5, 6, 6)):
        m.face(*dict.fromkeys((i[a], i[b], i[c], i[d])))
    for k, v in enumerate(loops[0]):
        m.id[f"e{k}"] = v
    m.faces("f23 p2 e0 e9, p2 p3 e1 e0, p3 c e2 e1, f22 f23 e9 e8, f21 f22 e8 e7, f2s f21 e7 e6, f2s e6 b1,"
            "b0 b1 n0e n0, b1 e6 e5 n0e, e2 c y1 e3, e3 y1 n1o e4, e4 n1o e5, y1 n3o n2o n1o, y1 c hh n3o, c g hh")
    # nose
    m.faces("n0 n0e n1e n1, n0e e5 n1o n1e, n1 n1e n2e n2, n1e n1o n2o n2e, n2 n2e n3e n3, n2e n2o n3o n3e,"
            "n3 n3e n4e n4, n3e n3o n4e, n4 n4e n5e n5, n4e n3o n5e")
    # mouth: loops that follow the lips
    rings = (
        [(0, 496, 2015), (22, 495, 2013), (59, 507, 2002), (75, 518, 1993), (74, 539, 1990), (23, 543, 2009), (0, 543, 2011)],
        [(0, 510, 2019), (22, 508, 2017), (48, 513, 2006), (55, 519, 1999), (49, 527, 2003), (22, 530, 2015), (0, 530, 2017)],
        [(0, 516.5, 2009), (22, 515, 2008), (46, 518, 2000), (52, 519.5, 1996), (46, 520.3, 2001), (22, 518, 2013), (0, 518.5, 2015)],
        [(0, 517, 1996), (22, 516, 1995), (44, 518.5, 1990), (47, 519.5, 1988), (44, 520, 1990), (22, 517.5, 1995), (0, 518, 1996)])
    loops = []
    for ring in rings:
        loops.append(m.ring(ring))
        if len(loops) > 1:
            m.bridge(loops[-2], loops[-1], closed=False, mat=2 if len(loops) == 4 else 0)
    i = loops[-1]
    m.face(i[0], i[1], i[5], i[6], mat=2)
    m.face(i[1], i[2], i[4], i[5], mat=2)
    m.face(i[2], i[3], i[4], mat=2)
    for k, v in enumerate(loops[0]):
        m.id[f"m{k}"] = v
    m.points(mx=(86, 518, 1983))
    m.faces("n5 n5e m1 m0, n5e n3o m2 m1, n3o hh m2, hh mx m3 m2, hh g mx, mx m4 m3, g j m4 mx, m4 j k1 m5, m5 k1 k0 m6")
    # cheek, jaw and the underside of the chin
    m.faces("p3 dd g c, p3 h4 dd, h4 h4b e dd, dd q j g, dd e r q, k0 k1 l1 l0, k1 j l2 l1, j q l2, q s l2, q r s,"
            "l0 l1 t1 t0, l1 l2 t2 t1, l2 s t2, r w4 s, w4 w5 t2 s, w5 t1 t2, w5 w6 t0 t1")
    # behind the ear, and the neck down into the shirt
    m.faces("k_1 k_2 k_3 v1, k_1 v1 v2 e, k_1 e h4b h3b, v2 e r u3, v1 v2 u3 u2, u3 r w3, r w4 w3, u0 u1 w1 w0, u1 u2 w2 w1, u2 u3 w3 w2")
    m.strip("w0 w1 w2 w3 w4 w5 w6", "x0 x1 x2 x3 x4 x5 x6")
    m.strip("x0 x1 x2 x3 x4 x5 x6", "y_0 y_1 y_2 y_3 y_4 y_5 y_6")
    return m


def eyes():
    m = Part("Eyes", mirror=True, wire=False)
    rings = []
    for r, lift in ((13.6, -7), (13.2, 1.5), (9, 4)):
        # the disc follows the white, which turns back towards the temple
        rings.append(m.ring([(58 + r * math.cos(k * math.pi / 5), 391.5 + r * 1.02 * math.sin(k * math.pi / 5),
                              1988 + lift - .42 * r * math.cos(k * math.pi / 5)) for k in range(10)]))
    m.bridge(rings[0], rings[1])
    m.bridge(rings[1], rings[2])
    m.cap(rings[2])
    return m


def brows():
    m = Part("Eyebrows", mirror=True)
    m.points(it=(26, 355, 2025), ib=(35, 376, 2021), pk=(100, 339, 1992), pb=(99, 364, 1994), tip=(122, 367, 1963),
             itb=(21, 355, 2009), ibb=(29, 378, 2005), pkb=(98, 341, 1968), pbb=(100, 370, 1974), tb=(114, 371, 1956))
    m.faces("it pk ib, pk pb ib, pk tip pb, ib pb pbb ibb, it ib ibb itb, it itb pkb pk, pk pkb tip, pb tip tb pbb,"
            "itb ibb pbb pkb, pkb pbb tb tip")
    return m


def ears():
    m = Part("Ears", mirror=True)
    outer = [(169, 392, 1845), (176, 373, 1833), (188, 369, 1808), (203, 374, 1783), (211, 390, 1768), (212, 418, 1765),
             (206, 446, 1775), (191, 471, 1796), (178, 483, 1817), (168, 475, 1838), (168, 432, 1846)]
    hole = [(178, 402, 1834), (182, 392, 1826), (192, 384, 1807), (203, 390, 1791), (207, 404, 1785), (206, 427, 1787),
            (201, 443, 1794), (190, 455, 1807), (182, 459, 1819), (177, 451, 1829), (181, 425, 1822)]
    mid = [((a[0] + b[0]) / 2 + 5, a[1] * .52 + b[1] * .48, a[2] * .52 + b[2] * .48 + 3) for a, b in zip(outer, hole)]
    root = [(156, 424 + (z - 424) * .74, 1810 + (d - 1810) * .74) for u, z, d in outer]
    deep = [(u - 17, 422 + (z - 422) * .82, 1808 + (d - 1808) * .80) for u, z, d in hole]
    rings = [m.ring(r) for r in (root, outer, mid, hole, deep)]
    for a, b in zip(rings, rings[1:]):
        m.bridge(a, b)
    m.cap(rings[-1])
    return m


# ------------------------------------------------------------------ hair

def hair():
    """Whole, not mirrored: the locks at the front differ from side to side."""
    m = Part("Hair")
    # sides and back, the same on both sides: names end in L (his right, left in the picture) or R
    side = dict(
        p1=(72, 174, 1778), p2=(80, 166, 1853), q1=(128, 205, 1782), q2=(136, 200, 1846), e2=(116, 233, 1717),
        b3=(58, 244, 1686), b4=(55, 311, 1667), b5=(55, 386, 1667), b6=(55, 464, 1692), b7=(50, 527, 1733),
        e4=(130, 305, 1692), e5=(134, 379, 1690), e6=(130, 453, 1713), e7=(106, 512, 1757),
        r1=(163, 259, 1767), r2=(177, 251, 1832), s1=(162, 260, 1906), m1=(176, 356, 1733), m2=(187, 334, 1804), s2=(171, 292, 1888),
        s3=(160, 347, 1906), n1=(171, 433, 1748), n1b=(158, 477, 1783), n2=(181, 378, 1772), n3=(178, 382, 1840),
        sb1=(167, 368, 1879), sb2=(167, 435, 1880), sb3=(174, 435, 1848),
        i1=(147, 283, 1915), i2=(148, 289, 1907), i3=(153, 349, 1905), i4=(157, 371, 1877), i5=(157, 434, 1878), i6=(163, 434, 1850),
        jb=(46, 534, 1764), je=(96, 521, 1784), jn=(146, 490, 1800), t1=(146, 440, 1775), t2=(152, 388, 1792), t3=(156, 385, 1845))
    for tag, sign in (("L", -1), ("R", 1)):
        m.points(**{k + tag: (sign * u, z, d) for k, (u, z, d) in side.items()})
    m.points(top=(14, 147, 1857), c1=(0, 163, 1778), c2=(0, 205, 1720), c3=(0, 248, 1675), c4=(0, 314, 1655), c5=(0, 391, 1655),
             c6=(0, 469, 1685), c7=(0, 533, 1727), c8=(0, 540, 1746))
    half = ("top c1 p1 p2, c1 c2 e2 p1, p1 e2 q1, p1 q1 q2 p2, q1 e2 r1, q1 r1 r2 q2, c2 c3 b3 e2, e2 b3 b4 e4, b3 c3 c4 b4,"
            "e2 e4 r1, r1 e4 m1, r1 m1 m2, r1 m2 r2, r2 m2 s2, r2 s2 s1, q2 r2 s1, q2 s1 q3, m2 s3 s2, m2 n3 sb1 s3, n3 sb3 sb1, sb3 sb2 sb1,"
            "m2 m1 n2, m2 n2 n3, m1 e4 e5, e4 b4 b5 e5, b4 c4 c5 b5, m1 e5 n1, m1 n1 n2, e5 e6 n1, e5 b5 b6 e6, b5 c5 c6 b6,"
            "n1 e6 e7 n1b, e6 b6 b7 e7, b6 c6 c7 b7, p2 q2 p3, q2 q3 p3,"
            # the thickness of the hair, seen at its edge
            "s1 s2 i2 i1, s2 s3 i3 i2, s3 sb1 i4 i3, sb1 sb2 i5 i4, sb2 sb3 i6 i5, n1b e7 je jn, n1 n1b jn t1, n2 n1 t1 t2, n3 n2 t2 t3, e7 b7 jb je, b7 c7 c8 jb")
    x = lambda px: px - 476
    m.points(
        # his right: the big lock and the tuft on top
        p3L=(x(370), 178, 1928), q3L=(x(326), 209, 1920), h1=(x(381), 158, 1951), h1b=(x(377), 189, 1949), h2=(x(339), 201, 1983),
        ha=(x(360), 216, 1993), h3=(x(353), 243, 1957), h4=(x(409), 240, 2001), h5=(x(405), 199, 2009), h6b=(x(471), 257, 2023),
        h6=(x(478), 214, 2030), h7=(x(484), 189, 2013), h8=(x(490), 160, 1968), h10=(x(423), 174, 1980), h11=(x(442), 156, 1937),
        j2=(x(359), 256, 1947), j3=(x(416), 257, 1984), j4=(x(475), 271, 2003),
        # his left: the notch and the long sweep
        r_1=(x(540), 234, 2017), r_1b=(x(553), 249, 2004), r_2=(x(596), 241, 1981), g1=(x(556), 201, 2001), g2=(x(569), 178, 1966),
        p3R=(x(574), 169, 1928), q3R=(x(612), 216, 1932), k1=(x(532), 255, 1993), k2=(x(535), 265, 1990), k3=(x(591), 253, 1960))
    for tag in "LR":
        shared = ("top", "c1", "c2", "c3", "c4", "c5", "c6", "c7", "c8")
        m.faces(",".join(" ".join(n if n in shared else n + tag for n in f.split()) for f in half.split(",")))
    m.faces("h2 h3 ha, ha h3 h4, h2 ha h5, ha h4 h5, h5 h4 h6b, h5 h6b h6, h5 h6 h7, h5 h7 h10, h10 h7 h8, h10 h8 h11, h11 h8 top,"
            "h1 h10 h11, h1 h1b h10, h1b h2 h5 h10, h1 p3L h1b, top p2L p3L h1, top h1 h11, p3L q3L h2 h1b, q3L h3 h2, q3L s1L h3,"
            "h6 h6b r_1, h6 r_1 g1, h7 h6 g1, h7 g1 g2, h8 h7 g2, h8 g2 p3R, top h8 p3R, r_1 r_1b g1, g1 r_1b r_2, g1 r_2 q3R, g1 q3R g2,"
            "g2 q3R p3R, q3R r_2 s1R, top p3R p2R,"
            "s1L h3 j2 i1L, h3 h4 j3 j2, h4 h6b j4 j3, h6b r_1 k1 j4, r_1 r_1b k2 k1, r_1b r_2 k3 k2, r_2 s1R i1R k3")
    # cowlick: two small leaves
    for tip, mid, base in (((2, 168, 1717), ((-9, 197, 1703), (8, 196, 1705), (1, 199, 1718)), ((-4, 213, 1708), (5, 213, 1709), (0, 208, 1717))),
                           ((-3, 222, 1669), ((-9, 211, 1692), (7, 211, 1692), (0, 223, 1694)), ((-4, 214, 1706), (4, 214, 1706), (0, 224, 1702)))):
        a, b, t = m.ring(base), m.ring(mid), m.ring([tip])
        m.bridge(a, b)
        for i in range(3):
            m.face(b[i], b[(i + 1) % 3], t[0])
    return m


# ------------------------------------------------------------------ clothes

def shirt():
    m = Part("TShirt", mirror=True)
    m.points(
        # collar: rim, seam, then the chest
        k0=(0, 659, 1912), k1=(42, 653, 1905), k2=(74, 641, 1888), k3=(98, 615, 1855), k4=(103, 599, 1816), k5=(92, 592, 1772), k6=(50, 590, 1743), k7=(0, 589, 1738),
        s0=(0, 678, 1932), s1=(49, 669, 1925), s2=(85, 656, 1903), s3=(110, 634, 1868), s4=(115, 609, 1816), s5=(103, 602, 1766), s6=(57, 605, 1734), s7=(0, 607, 1726),
        q0=(0, 710, 1951), q1=(59, 694, 1941), q2=(100, 676, 1920), e1=(121, 643, 1884), f1=(126, 609, 1835), e2=(168, 660, 1880),
        f2=(174, 629, 1851), x1=(165, 703, 1905), f5=(138, 622, 1766),
        w0=(0, 741, 1970), w1=(75, 738, 1961), w2=(124, 729, 1941), v0=(0, 781, 1982), v1=(79, 792, 1975), v2=(128, 790, 1955), y3=(167, 752, 1917),
        l0=(0, 823, 1987), l1=(75, 825, 1979), l2=(127, 819, 1955), l3=(170, 806, 1912),
        m0=(0, 883, 1992), m1=(67, 880, 1985), n2=(128, 914, 1960), m3=(175, 898, 1908), m4=(188, 892, 1843), m5=(168, 892, 1745), m6=(82, 892, 1713), m7=(0, 892, 1706),
        nn0=(0, 927, 1996), nn1=(60, 928, 1989),
        # back
        g7=(0, 640, 1712), g6=(62, 640, 1717), g5=(142, 648, 1736), h7=(0, 690, 1695), h6=(76, 690, 1701), h5=(164, 700, 1716),
        i7=(0, 747, 1691), i6=(80, 745, 1698), i5=(166, 748, 1720), j7=(0, 817, 1702), j6=(80, 814, 1709), j5=(166, 808, 1735))
    # armhole, mid sleeve and the two hem lines, starting at the top of the shoulder and going round by the front
    m.row("a", (212, 216, 212, 205, 190, 180, 183, 181, 194, 205), (641, 640, 652, 676, 713, 757, 800, 768, 708, 664),
          (1763, 1812, 1853, 1873, 1889, 1890, 1848, 1741, 1725, 1735))
    m.row("b", (254, 257, 250, 238, 211, 193, 189, 192, 215, 238), (692, 690, 698, 709, 727, 768, 806, 778, 738, 708),
          (1762, 1812, 1852, 1870, 1885, 1886, 1846, 1742, 1724, 1731))
    m.row("c", (293, 295, 286, 270, 240, 202, 184, 196, 236, 272), (758, 756, 763, 774, 793, 812, 820, 814, 794, 773),
          (1757, 1808, 1853, 1870, 1880, 1876, 1842, 1746, 1722, 1727))
    m.row("d", (304, 306, 297, 280, 248, 209, 190, 203, 244, 282), (773, 771, 778, 790, 809, 829, 836, 831, 810, 789),
          (1757, 1808, 1854, 1872, 1882, 1878, 1842, 1744, 1720, 1726))
    m.row("ho", (0, 65, 143, 184, 198, 178, 86, 0), (986, 984, 973, 964, 959, 957, 956, 955), (1994, 1984, 1951, 1903, 1843, 1740, 1703, 1696))
    m.row("hb", (0, 67, 147, 187, 201, 181, 88, 0), (1005, 1001, 993, 981, 975, 975, 974, 973), (1995, 1985, 1951, 1902, 1843, 1738, 1700, 1692))
    ks, ss = " ".join(f"k{i}" for i in range(8)), " ".join(f"s{i}" for i in range(8))
    m.strip(ks, ss)
    rim = m.ring([(m.v[i].x / S * .90, 1340 - m.v[i].z / S + 9, 1825 + (1840 - m.v[i].y / S - 1825) * .90) for i in m.names(ks)])
    m.bridge(m.names(ks), rim, closed=False)
    m.faces("s0 s1 q1 q0, s1 s2 q2 q1, s2 s3 e1 q2, s3 s4 f1 e1, e1 f1 f2 e2, q2 e1 e2 x1, e2 f2 a2 a3, x1 e2 a3 a4,"
            "q0 q1 w1 w0, q1 q2 w2 w1, q2 x1 w2, w0 w1 v1 v0, w1 w2 v2 v1, w2 x1 y3 v2, x1 a4 a5 y3,"
            "v0 v1 l1 l0, v1 v2 l2 l1, v2 y3 l3 l2, y3 a5 a6 l3, s4 s5 f5 f1, f1 f5 a0 a1, f1 a1 a2 f2,"
            "s5 s6 g6 g5, s5 g5 f5, s6 s7 g7 g6, f5 g5 a9 a0, g5 g6 h6 h5, g6 g7 h7 h6, g5 h5 a8 a9, h5 h6 i6 i5, h6 h7 i7 i6, h5 i5 a7 a8,"
            "i5 i6 j6 j5, i6 i7 j7 j6, i5 j5 a6 a7,"
            "l0 l1 m1 m0, l1 l2 n2 m1, l2 l3 m3 n2, l3 a6 m4 m3, a6 j5 m5 m4, j5 j6 m6 m5, j6 j7 m7 m6,"
            "m0 m1 nn1 nn0, m1 n2 nn1, nn0 nn1 ho1 ho0, nn1 n2 ho2 ho1, n2 m3 ho3 ho2, m3 m4 ho4 ho3, m4 m5 ho5 ho4, m5 m6 ho6 ho5, m6 m7 ho7 ho6")
    hem = " ".join(f"hb{i}" for i in range(8))
    m.strip(" ".join(f"ho{i}" for i in range(8)), hem)
    inner = m.ring([(m.v[i].x / S * .93, 1340 - m.v[i].z / S - 12, 1842 + (1840 - m.v[i].y / S - 1842) * .93) for i in m.names(hem)])
    m.bridge(m.names(hem), inner, closed=False)
    loops = [m.names(" ".join(f"{k}{i}" for i in range(10))) for k in "abcd"]
    loops.append(m.ring([(247 + (m.v[i].x / S - 247) * .84 - 4, 803 + (1340 - m.v[i].z / S - 803) * .84 - 8,
                          1800 + (1840 - m.v[i].y / S - 1800) * .84) for i in loops[-1]]))
    for a, b in zip(loops, loops[1:]):
        m.bridge(a, b)
    m.cap(loops[-1])                                        # the arm comes out through this
    return m


def shorts():
    m = Part("Shorts", mirror=True)
    m.row("a", (0, 62, 104, 150, 178, 188, 180, 130, 68, 0), (965, 965, 965, 962, 960, 958, 956, 955, 955, 955),
          (1978, 1975, 1965, 1935, 1890, 1840, 1785, 1728, 1708, 1703))
    m.row("b", (0, 63, 106, 154, 182, 192, 184, 133, 69, 0), (1039, 1034, 1027, 1020, 1011, 1007, 1005, 1004, 1004, 1004),
          (1974, 1972, 1963, 1935, 1892, 1840, 1785, 1728, 1711, 1707))
    m.row("c", (0, 65, 109, 157, 186, 195, 187, 136, 70, 0), (1065, 1059, 1050, 1038, 1029, 1025, 1026, 1030, 1031, 1031),
          (1967, 1968, 1961, 1936, 1894, 1840, 1785, 1731, 1713, 1710))
    # leg openings: 0 to 9 from the inner front round the outside to the inner back, then the crotch
    legs = (
        ((29, 69, 114, 164, 192, 200, 192, 140, 72, 28, 0, 0, 0), (1090, 1094, 1086, 1077, 1068, 1064, 1066, 1070, 1072, 1084, 1092, 1096, 1095),
         (1948, 1951, 1946, 1925, 1890, 1840, 1788, 1745, 1734, 1737, 1746, 1842, 1938)),
        ((39, 72, 119, 167, 196, 205, 197, 144, 76, 38, 15, 12, 15), (1116, 1116, 1112, 1103, 1093, 1089, 1091, 1097, 1099, 1100, 1105, 1111, 1111),
         (1943, 1947, 1943, 1922, 1888, 1840, 1788, 1746, 1734, 1737, 1760, 1842, 1924)),
        ((42, 76, 120, 171, 199, 208, 200, 147, 78, 40, 18, 15, 18), (1134, 1134, 1129, 1120, 1109, 1104, 1107, 1115, 1118, 1119, 1123, 1127, 1129),
         (1942, 1946, 1942, 1922, 1888, 1840, 1788, 1745, 1733, 1736, 1762, 1842, 1922)))
    loops = []
    for i, leg in enumerate(legs):
        m.row("def"[i], *leg)
        loops.append(m.names(" ".join(f"{'def'[i]}{k}" for k in range(13))))
    loops.append(m.ring([(112 + (u - 112) * .90, z - 14, 1842 + (d - 1842) * .90) for u, z, d in zip(*legs[2])]))
    row = lambda k: " ".join(f"{k}{i}" for i in range(10))
    m.strip(row("a"), row("b"))
    m.strip(row("b"), row("c"))
    m.strip(" ".join(f"c{i}" for i in range(1, 9)), " ".join(f"d{i}" for i in range(1, 9)))
    m.faces("c0 c1 d1 d0, c0 d0 d12, c9 d9 d8 c8, c9 d10 d9")
    for a, b in zip(loops, loops[1:]):
        m.bridge(a, b)
    m.cap(loops[-1])
    return m


def fly():
    """The flap on the front of the shorts."""
    m = Part("Fly")
    front, back = (m.ring([(u, z, d) for u, z, d in ((1, 990, a), (17, 990, a), (28, 990, a), (28, 1052, a - 3), (18, 1064, a - 6), (1, 1066, a - 8))])
                   for a in (1983, 1972))
    m.face(front[0], front[1], front[4], front[5])
    m.face(front[1], front[2], front[3], front[4])
    m.bridge(front, back)
    return m


# ------------------------------------------------------------------ limbs

def legs():
    m = Part("Legs", mirror=True)
    rings = []
    #   middle, half width, back, front, height at the outside, front and inside
    for u, ru, back, front, zo, zf, zi in ((108, 76, 1762, 1921, 1100, 1108, 1110), (119, 68, 1767, 1912, 1137, 1150, 1157),
                                           (123, 66, 1765, 1908, 1163, 1172, 1174), (124, 66, 1757, 1893, 1183, 1195, 1192),
                                           (129, 60, 1757, 1880, 1226, 1240, 1232)):
        c, r = (back + front) / 2, (front - back) / 2
        pts = []
        for k in range(10):
            a = math.radians(36 * k + 18)
            x, y = math.sin(a), math.cos(a)                 # x: outside, y: front
            z = (zo + zi) / 2 + (zo - zi) / 2 * x + (zf - (zo + zi) / 2) * max(0, y)
            pts.append((u + ru * x * 1.05, z, c + r * y * 1.05))
        rings.append(m.ring(pts))
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        m.bridge(a, b, tri=i == 2)                          # the crossed edges at the knee
    return m


def boots():
    """Rings that start level at the cuff and tip forward until they stand upright at the toes."""
    m = Part("Boots", mirror=True)
    rings = []
    #    middle, half width, top of the ring (d, z), bottom (d, z), turned out
    for u, w, dt, zt, db, zb, turn in (
            (129, 50, 1862, 1244, 1772, 1234, 0), (129, 63, 1884, 1236, 1751, 1222, 0), (129, 64, 1885, 1240, 1750, 1226, 0),
            (128, 62, 1883, 1253, 1752, 1246, 0), (126, 60, 1878, 1267, 1752, 1272, 2), (127, 57, 1890, 1277, 1746, 1312, 6),
            (134, 54, 1905, 1285, 1768, 1341, 12), (147, 54, 1926, 1293, 1855, 1341, 16), (161, 56, 1946, 1303, 1928, 1341, 17),
            (169, 48, 1960, 1311, 1954, 1340, 18)):
        t = math.radians(turn)
        c = ((dt + db) / 2, (zt + zb) / 2)
        pts = []
        for k in range(12):
            a = math.radians(30 * k + 15)
            x, y = math.sin(a), math.cos(a)                 # x: outside, y: from the bottom (-1) to the top (1)
            p = 2.7
            n = (abs(x) ** p + abs(y) ** p) ** (-1 / p)
            x, y = x * n, y * n
            d, z = c[0] + (dt - c[0]) * y, min(1340, c[1] + (zt - c[1]) * y)
            pts.append((u + w * x * math.cos(t), z, d - w * x * math.sin(t)))
        rings.append(m.ring(pts))
    for a, b in zip(rings, rings[1:]):
        m.bridge(a, b)
    # toe: a grid of three by three
    e = rings[-1]
    p = lambda i: (m.v[i].x / S, 1340 - m.v[i].z / S, 1840 - m.v[i].y / S)
    mix = lambda a, b, t: tuple(x + (y - x) * t for x, y in zip(p(a), p(b)))
    inner = []
    for a, b in ((e[9], e[2]), (e[8], e[3])):
        inner += [(u, z, d + 5) for u, z, d in (mix(a, b, .33), mix(a, b, .67))]
    i = m.ring(inner)
    for f in ((e[10], e[11], i[0], e[9]), (e[11], e[0], i[1], i[0]), (e[0], e[1], e[2], i[1]), (e[9], i[0], i[2], e[8]), (i[0], i[1], i[3], i[2]),
              (i[1], e[2], e[3], i[3]), (e[8], i[2], e[6], e[7]), (i[2], i[3], e[5], e[6]), (i[3], e[3], e[4], e[5])):
        m.face(*f)
    return m


def arms():
    """Arm, palm, four fingers and thumb in one mesh. The palm faces the thigh, the thumb points forward."""
    m = Part("Arms", mirror=True)
    rings = []
    #    middle  z    half width  d    half depth  drop towards the body, towards the front
    for u, z, ru, d, rd, zi, zf in ((224, 775, 45, 1793, 59, 24, 0), (246, 815, 49, 1794, 64, 22, 0), (259, 842, 50, 1790, 64, 18, 0),
                                    (273, 881, 52, 1803, 63, 20, -4), (300, 958, 42, 1827, 52, 7, -10)):
        pts = []
        for a in (-72, -36, 0, 36, 72, 108, 144, 180, 216, 252):
            x, y = math.cos(math.radians(a)), math.sin(math.radians(a))
            pts.append((u + ru * x, z - zi * x + zf * y, d + rd * y))
        rings.append(m.ring(pts))
    # hand: five points over the back from the little finger to the index finger, then five under the palm
    hand = (
        ((334, 347, 350, 349, 338), (1001, 993, 986, 979, 968), (1779, 1805, 1831, 1857, 1882), (290, 278, 272, 268, 272), 3),
        ((338, 350, 353, 353, 347), (1037, 1037, 1034, 1028, 1011), (1783, 1809, 1837, 1865, 1901), (304, 294, 290, 290, 300), 2),
        ((339, 347, 350, 350, 346), (1068, 1070, 1070, 1061, 1048), (1786, 1813, 1844, 1877, 1908), (311, 312, 314, 315, 314), 4))
    for ub, zb, db, up, drop in hand:
        rings.append(m.ring(list(zip(ub, zb, db)) + [(u, z + drop, d) for u, z, d in reversed(list(zip(up, zb, db)))]))
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        for k in range(10):
            if i == 5 and k == 4:                           # the thumb grows from the front edge of the palm
                thumb = [a[4], a[5], b[5], b[4]]
            else:
                m.face(a[k], a[(k + 1) % 10], b[(k + 1) % 10], b[k])
    # fingers: d of both edges at the joint and the tip, z of the back at the joint and the tip
    knuckles = rings[-1]
    fingers = (((1791, 1816), 1096, (1799, 1820), 1118), ((1820, 1849), 1107, (1828, 1850), 1132),
               ((1855, 1884), 1107, (1862, 1886), 1139), ((1889, 1917), 1096, (1900, 1920), 1131))
    for i, (dj, zj, dt, zt) in enumerate(fingers):
        root = [knuckles[i], knuckles[i + 1], knuckles[8 - i], knuckles[9 - i]]
        lift, curl = -6 if i == 3 else 0, (20, 13, 6, 0)[i]    # the little finger curls the most
        start = [(343, m_z, d) for m_z, d in ((1340 - m.v[root[0]].z / S + 9, dj[0] - 3), (1340 - m.v[root[1]].z / S + 9, dj[1] - 4))]
        a = m.ring(start + [(313, start[1][1] + 1, start[1][2]), (313, start[0][1] + 1, start[0][2])])
        j = m.ring([(326, zj, dj[0]), (326, zj + lift, dj[1]), (300, zj + lift - 16, dj[1] - 1), (300, zj - 16, dj[0] + 1)])
        u, z = 275 - curl, zt - 9 - curl * .3                   # middle of the tip
        x, y = 313 - u, z - (zj - 8)
        x, y = 11 * y / math.hypot(x, y), 11 * x / math.hypot(x, y)     # half the thickness, square to the finger
        t = m.ring([(u + x, z + y, dt[0]), (u + x, z + y + lift, dt[1]), (u - x, z - y + lift, dt[1] - 2), (u - x, z - y, dt[0] + 2)])
        m.bridge(root, a)
        m.bridge(a, j)
        m.bridge(j, t)
        m.cap(t)
    for ring in ([(318, 984, 1905), (262, 986, 1905), (270, 1012, 1893), (311, 1012, 1896)],
                 [(284, 1009, 1926), (245, 1000, 1922), (248, 1018, 1902), (281, 1025, 1905)],
                 [(271, 1035, 1934), (239, 1027, 1930), (243, 1036, 1911), (268, 1044, 1914)],
                 [(258, 1060, 1934), (234, 1051, 1932), (238, 1053, 1917), (256, 1063, 1919)]):
        ring = m.ring(ring)
        m.bridge(thumb, ring)
        thumb = ring
    m.cap(thumb)
    return m


# ------------------------------------------------------------------ put together

def triangles(obs):
    """Triangles of the figure itself, with mirrored halves and without the wire overlay."""
    waves = [(o, md) for o in obs for md in o.modifiers if md.type == "WIREFRAME"]
    for _, md in waves:
        md.show_viewport = False
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    stats = {}
    for o in obs:
        me = o.evaluated_get(dg).to_mesh()
        sizes = [len(p.vertices) for p in me.polygons]
        zs = [v.co.z for v in me.vertices]
        stats[o.name] = dict(verts=len(me.vertices), edges=len(me.edges), faces=len(sizes), quads=sizes.count(4),
                             tris=sum(n - 2 for n in sizes), low=min(zs), high=max(zs))
    for _, md in waves:
        md.show_viewport = True
    bpy.context.view_layer.update()
    return stats


def build():
    clay = make_material("Clay_Mat", (.50, .50, .50), .8)
    wire = make_material("Wire_Mat", (.004, .004, .004), 1)
    dark = make_material("Dark_Mat", (.012, .012, .012), .35)
    obs = [p.build((clay, wire, dark)) for p in (head(), ears(), brows(), hair(), shirt(), shorts(), fly(), arms(), legs(), boots())]
    obs.append(eyes().build((dark, wire)))
    root = bpy.data.objects.new("Chibi_LowPoly", None)
    bpy.context.collection.objects.link(root)
    for o in obs:
        o.parent = root
    return root, obs


def setup_scene():
    scene = bpy.context.scene
    sun = bpy.data.objects.new("Key", bpy.data.lights.new("Key", "SUN"))
    sun.data.energy, sun.data.angle = 2.5, .3
    sun.rotation_euler = (math.radians(50), 0, math.radians(-34))
    cam = bpy.data.objects.new("Front", bpy.data.cameras.new("Front"))
    cam.location, cam.rotation_euler = (0, -5.2, .80), (math.radians(90), 0, 0)
    cam.data.lens = 85
    cam.data.sensor_fit, cam.data.sensor_height = "VERTICAL", 36
    for o in (sun, cam):
        scene.collection.objects.link(o)
    scene.camera = cam
    scene.cursor.location = (0, 0, 0)


def main():
    clear_scene()
    root, obs = build()
    setup_scene()
    stats = triangles(obs)
    for name, s in stats.items():
        print(f"{name:10} {s['tris']:5} tris  {s['quads']:4} quads of {s['faces']} faces")
    print("TOTAL", sum(s["tris"] for s in stats.values()), "tris, height", round(max(s["high"] for s in stats.values()), 3),
          "lowest", round(min(s["low"] for s in stats.values()), 4))
    if "--" in sys.argv:
        out = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
        os.makedirs(out, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "chibi_lowpoly.blend"))
        for o in obs:                                       # the 3D file holds the figure without the lines
            for md in o.modifiers:
                if md.type == "WIREFRAME":
                    md.show_viewport = md.show_render = False
        bpy.ops.export_scene.gltf(filepath=os.path.join(out, "chibi_lowpoly.glb"), export_format="GLB", export_apply=True,
                                  export_cameras=False, export_lights=False)
    return root, obs, stats


if __name__ == "__main__":
    main()

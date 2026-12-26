"""Every Game of the Generals piece: the man of the wireframe sheet in the uniform of his rank, with rounded forms.

Usage: python gog_lowpoly.py RANK BRANCH OUT_DIR [--look | --draft] [--poses]

RANK is a key of RANKS in gog_smooth.py, or commander; BRANCH is army, navy, marines or airforce. Writes
BRANCH_RANK.glb: one light mesh with baked pictures, a skeleton and the moves the game plays, then renders the
piece from both sides and its cut-out. --look only previews the shapes and colours, --poses adds pictures of
the moves, --draft bakes small and fast, --again takes the pictures (--pictures) or the moves (--poses) of a finished file.

The ranks and all small ornaments come from gog_smooth.py. Its functions draw in units of the smooth figure; FRAME
places them on this one. What is big becomes part of the light mesh, the rest is baked on to it.
"""
import math
import os
import sys

RANK, BRANCH, OUT = sys.argv[1], sys.argv[2], os.path.abspath(sys.argv[3])
FLAGS = set(sys.argv[4:])
LOOK, POSES = "--look" in FLAGS, "--poses" in FLAGS
sys.argv = ["gog_smooth.py", RANK, BRANCH, OUT, "--look"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
import bmesh  # noqa: E402
import numpy as np  # noqa: E402
import gog_smooth as Q  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

G = Q.G
cut_patch, round_pipe, round_block, smooth_soft, round_hard, full_cage = G.patch, G.pipe, G.block, G.soft, G.hard, G.cage
sys.argv = ["gog_game.py", RANK, BRANCH, OUT]
import gog_game as A  # noqa: E402
import lowpoly_body as C  # noqa: E402
import lowpoly_parts as L  # noqa: E402

S, at, P, add = L.S, L.at, L.P, L.add
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
get, NAME, HELD, COAT = Q.get, f"{BRANCH}_{RANK}", Q.HELD, Q.COAT
FIVE, COMMANDER = RANK == "general5", RANK == "commander"
BIG = 1.12                  # the game's figures are a little taller than the sheet's
U = BIG / G.SCALE           # metres of the sheet to the units of the skeleton and the moves
TEX = 2048

# ------------------------------------------------------------------ colours
PAINTED = {                 # the Private that was approved in this style
    "army_private": dict(tunic="55603C", lapel="5E6943", trouser="4E583A", webbing="6B663F", helmet="4F5E38", hair="7A5230", brow="4E321D"),
}
CLOTH = ("olive", "tunic", "lapel", "trouser", "band", "webbing", "shirt", "helmet", "leather", "boot", "pad", "stripe")


def lifted(h, k=.93):
    """Dark cloth reads better on flat planes when it is a little lighter."""
    return "".join("%02X" % round(255 * (int(h[i:i + 2], 16) / 255) ** k) for i in (0, 2, 4))


def colours():
    soft = {"tunic": .012, "trouser": .013, "olive": .014, "band": .008, "boot": .012, "glove": .010, "hair": .010, "helmet": .012}
    own = dict(L.MATS)
    for k, (h, rough, metal, wear, weave) in G.MATS.items():
        if k in own and not (k == "skin" and RANK == "flag"):
            continue
        own[k] = (lifted(h) if k in CLOTH else h, rough, metal, wear, weave, soft.get(k, .005))
    if RANK == "flag":
        own["skin"] = ("BE8156",) + own["skin"][1:]
        own["lip"], own["lid"] = ("93543C",) + own["lip"][1:], ("9C603E",) + own["lid"][1:]
    own["under"] = own["shirt"][:3] + (0, 1, .006)
    for k, h in PAINTED.get(NAME, {}).items():
        own[k] = (h,) + own[k][1:]
    L.MATS.clear()
    L.MATS.update(own)
    L.CAMO.update(G.CAMO)
    L.CREASE[0] = G.CREASE[0]


# ------------------------------------------------------------------ frames
def frame(k, x=0.0, y=0.0, z=0.0):
    return Matrix.Translation((x, y, z)) @ Matrix.Scale(k, 4)


BODY = frame(.1486, 0, -.0026, .0458)       # shoulders, chest, belt and hips of the smooth figure
FACE = frame(.180, 0, -.004, -.1013)        # eyes, mouth and chin
HAT = frame(.172, 0, -.004, -.034)          # headgear
FRAME, WHERE = [BODY], ["torso"]
ORN = []                                    # ornaments: (points, faces, material, bone group)
PROP = [None]                               # collects what a commander holds
HANDFUL, MAPS = {}, []


class Chest(G.Surf):
    """The coat. Above the edge of its neck a ray from the front would meet the inside of the back."""

    def front(self, x, z):
        p, n = super().front(x, z)
        low = z
        while p.y > 0 and z - low < 1:
            low -= .04
            p, n = super().front(x, low)
        return Vector((p.x, p.y + (z - low) * .4, z)) if low < z else p, n


class within:
    """with within(frame, bone): everything drawn goes there."""

    def __init__(self, f, bone=None):
        self.new = f, bone or WHERE[0]

    def __enter__(self):
        self.old = FRAME[0], WHERE[0]
        FRAME[0], WHERE[0] = self.new

    def __exit__(self, *a):
        FRAME[0], WHERE[0] = self.old


def surf(bm, f=None, kind=G.Surf):
    """The mesh of a part as a surface for ornaments, in the units of a frame."""
    back = (f or FRAME[0]).inverted()
    bm.verts.index_update()
    vs = [back @ v.co for v in bm.verts]
    return kind(vs, [[v.index for v in q.verts] for q in bm.faces])


# ------------------------------------------------------------------ drawing functions of the smooth figure, made light
BAKED, BOTH, LIGHT = A.BAKED, A.BOTH, A.LIGHT
keep = A.keep
INSTEAD = {}                # material: surface that takes the place of the next smooth form
SKIP = set()
SOFTLY = [False]            # a form without any edge is being drawn


def emit(vs, fs, mat, cols=None):
    m = FRAME[0]
    pts = [m @ Vector(v) for v in vs]
    if PROP[0] is not None:
        HANDFUL.setdefault(PROP[0], []).append((pts, [list(f) for f in fs], mat))
        return
    k = keep[0]
    if k is None:
        k = BAKED if mat in A.FLAT or spread(vs) < .22 else BOTH
    if k == BAKED:
        ORN.append((pts, [list(f) for f in fs], mat, WHERE[0]))
        return
    part = P("soft" if SOFTLY[0] else "light")
    part.v = pts
    part.f = [(list(f), mat) for f in fs]
    add(part, WHERE[0], turn=False)


def spread(vs):
    """The middle one of the three sizes of a form."""
    return sorted(max(v[i] for v in vs) - min(v[i] for v in vs) for i in range(3))[1]


def outline(ring, tol):
    """The points that carry the shape of a closed ring."""
    n = len(ring)
    a = max(range(n), key=lambda i: (ring[i] - ring[0]).length)

    def split(i, j):
        if j - i < 2:
            return []
        p, q = ring[i % n], ring[j % n]
        d = (q - p).normalized()
        far = max(range(i + 1, j), key=lambda k: ((ring[k % n] - p) - d * (ring[k % n] - p).dot(d)).length)
        r = ring[far % n] - p
        if (r - d * r.dot(d)).length < tol:
            return []
        return split(i, far) + [far] + split(far, j)
    return sorted({k % n for k in [0, a] + split(0, a) + split(a, n)})


def cage(rings, *a, **k):
    if keep[0] != BAKED and PROP[0] is None and spread([v for r in rings for v in r]) >= .22:
        if len(rings) > 14 and len(rings[0]) <= 12:
            m = 9 if len(rings) < 40 else 14
            rings = [rings[round(i * (len(rings) - 1) / m)] for i in range(m + 1)]
        if len(rings[0]) > 36:
            big = max(rings, key=lambda r: sum((v - r[0]).length for v in r))
            size = max((v - big[0]).length for v in big) / 2
            ids = outline(big, .004 * size)
            rings = [[r[i] for i in ids] for r in rings]
    return full_cage(rings, *a, **k)


def soft(vs, fs, mat, levels=2, it=4, tint=None, colour=None, factor=.5, show=True, folds=()):
    if mat in INSTEAD:
        return INSTEAD.pop(mat)
    if mat in SKIP:
        return G.Surf(list(vs), [list(f) for f in fs])
    if keep[0] == BAKED or spread(vs) < .22:
        return smooth_soft(vs, fs, mat, min(2, levels), it, tint, colour, factor, show, folds)
    old, keep[0], SOFTLY[0] = keep[0], LIGHT if keep[0] is None else keep[0], True
    try:
        return smooth_soft(vs, fs, mat, min(1, levels) if len(fs) < 220 else 0, min(2, it), tint, colour, factor, show, folds)
    finally:
        keep[0], SOFTLY[0] = old, False


def hard(vs, fs, mat, cols=None):
    if mat == "visor" and len(vs) % 9 == 0:             # the peak: fewer rows
        n = len(vs) // 9
        rows = [vs[r * 9 + i] for r in range(n) for i in (0, 2, 4, 5, 6, 8)]
        k = len(rows) // 6
        fs = [(r * 6 + i, r * 6 + i + 1, (r + 1) * 6 + i + 1, (r + 1) * 6 + i) for r in range(k - 1) for i in range(5)]
        vs, fs = rows, fs + [tuple(range(6)), tuple(reversed(range((k - 1) * 6, k * 6)))]
    return round_hard(vs, fs, mat, cols)


def pipe(path, r, mat, n=8, closed=False, normals=None, flat=1.0, cap=True):
    old = keep[0]
    k = old if old is not None else A.pipe_rule(path, r, mat, n, closed, normals, flat)
    q = r if not callable(r) else r(.5)
    keep[0] = k
    try:
        if k != BAKED and not callable(r) and len(path) > 3:
            path = list(path)
            size = max((p - path[0]).length for p in path)
            if closed:
                path = [path[i] for i in outline(path, .008 * size)]
            else:
                n_ = len(path)
                path = [path[i] for i in sorted({0, n_ - 1} | set(outline(path, .006 * size)))]
            normals = None if normals is None else [normals[0]] * len(path)
            n = 8 if q > .2 else 5
        return round_pipe(path, r, mat, n, closed, normals, flat, cap)
    finally:
        keep[0] = old


def block(c, ax, ay, az, size, mat, taper=1.0, bevel=.05, seg=3):
    if PROP[0] is None and (keep[0] == BAKED or sorted(size)[1] < .24):
        old, keep[0] = keep[0], BAKED
        try:
            return round_block(c, ax, ay, az, size, mat, taper, bevel, seg)
        finally:
            keep[0] = old
    old, keep[0] = keep[0], LIGHT if keep[0] is None else keep[0]
    try:
        return round_block(c, ax, ay, az, size, mat, taper, max(bevel, .12 * min(size)), 2)
    finally:
        keep[0] = old


def patch(sf, poly, h, mat, d=(0, -1, 0), seat=-.02, show=True):
    area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))) / 2
    old = keep[0]
    keep[0] = old if old is not None else LIGHT if h >= .05 and area >= .17 else BAKED
    try:
        return cut_patch(sf, poly, h, mat, d, seat, show)
    finally:
        keep[0] = old


G.emit = emit
for name, fn in dict(soft=soft, hard=hard, pipe=pipe, block=block, patch=patch, cage=cage).items():
    A.patched(name, fn)


# ------------------------------------------------------------------ head
BARE_EDGE = 303             # hair above this line is under the hat


def head():
    m = C.head()
    e, k = m.id["e0"], m.id["m0"]
    mood = G.MOOD
    if mood != "stern":     # the corners of the mouth go up; a grin shows the teeth
        for i in range(k, k + 28):
            u, row = abs(m.v[i].x) / S, (i - k) // 7
            up = (13 if mood == "grin" else 9) * (min(1, u / 60) ** 2) - 3
            m.v[i].z += up * S
            if mood == "grin" and row and (i - k) % 7 in (4, 5, 6):
                m.v[i].z -= (15 if row > 1 else 11) * S * (1 - (min(50, u) / 52) ** 2)

    def rule(ids, u, z, d):
        lo, hi = min(ids), max(ids)
        if e + 30 <= lo and hi < e + 40:
            return "eyewhite"
        if e + 20 <= lo and hi < e + 40:
            return "lid"
        if k + 14 <= lo and hi < k + 28:
            return "teeth" if mood == "grin" and lo >= k + 21 else "mouth"
        if k + 7 <= lo and hi < k + 21:
            return "lip"
        return "skin"
    face = add(m.paint(rule), "head")
    add(C.ears().paint(lambda *a: "skin"), "head")
    add(C.brows().paint(lambda *a: "brow"), "head")
    if not get("glasses"):
        add(C.eyes().paint(lambda *a: "iris"), "head")
    h = C.hair()
    top = {i for i, p in enumerate(h.v) if 1340 - p.z / S < BARE_EDGE}
    add(h.paint(lambda ids, u, z, d: None if ids <= top else "hair"), "head")
    return face


def headgear(face):
    line = G.piping, Q.piping
    if FIVE or C_["cap"] == "peaked":                       # the crown stays clean, without its seam
        G.piping, Q.piping = ((lambda f, *a, **k: None if "olive" in a else f(*a, **k)).__get__(f) for f in line)
    with within(HAT, "head"):
        if FIVE:
            G.cap()
        elif C_["cap"] == "helmet":
            L.S_BAND[0] = RANK == "sergeant"
            h = surf(L.helmet())
            if get("crest") == "chevrons":
                fm = lambda a, b: h.front(a, 8.98 + b)
                for i in range(3):
                    z = .06 + i * .13
                    Q.piping(fm, [(-.26, z - .16), (0, z), (.26, z - .16)], .038, "gold", .04, .012)
                Q.piping(fm, [(-.26, -.14), (-.18, -.27), (0, -.32), (.18, -.27), (.26, -.14)], .038, "gold", .04, .012)
        else:
            {"peaked": Q.peaked_cap, "garrison": Q.garrison_cap, "fedora": Q.fedora, "sailor": Q.sailor_hat, "beret": Q.beret}[C_["cap"]]()
    G.piping, Q.piping = line
    if get("chinstrap"):
        L.chinstrap(BVHTree.FromBMesh(face))
    if get("radio"):
        headset()
    with within(FACE, "head"):
        t = surf(face)
        if get("beard"):
            Q.beard(t)
        if get("scar"):
            with within(FACE @ Matrix.Translation((-.17, 0, -.02)), "head"):
                Q.scar(surf(face))
        if get("mustache"):
            Q.mustache(t, C_["mustache"])
        if get("glasses"):
            with within(FACE @ Matrix.Translation((0, -.05, -.09)), "head"):
                sunglasses(surf(face))


def sunglasses(t):
    """Dark glasses with rounded frames."""
    old, keep[0] = keep[0], LIGHT
    for s in (-1, 1):
        p, _ = t.front(s * .50, 7.45)
        n = Vector((s * .16, -1, 0)).normalized()
        r, u = G.frame(n)

        def ring(a, b, out):
            pts = []
            for i in range(20):
                x, z = math.cos(2 * math.pi * i / 20), math.sin(2 * math.pi * i / 20)
                x, z = (math.copysign(abs(k) ** .55, k) for k in (x, z))
                pts.append(p + r * x * a * (1 + .05 * z) + u * z * b + n * out)
            return pts
        round_hard(*full_cage([ring(.33, .20, .05), ring(.38, .25, .07), ring(.38, .25, .15), ring(.35, .22, .18), ring(.31, .18, .18), ring(.30, .17, .15)],
                              True, False), "gunstock")
        round_hard(*full_cage([ring(.31, .18, .15), ring(.20, .12, .175), ring(.08, .05, .185)], False, True), "lens")
        path = [p + n * .12 + r * s * .35 + u * .12]
        for a in range(48, 82, 8):
            q, m = t.cyl(s * a, 7.56)
            path.append(q + m * .07)
        round_pipe(G.spline(path, .08), .045, "gunstock", 8)
    p, n = t.front(0, 7.56)
    round_pipe([p + n * .10 + X * a + Z * (.03 - a * a) for a in (-.2, -.1, 0, .1, .2)], .05, "gunstock", 8)
    keep[0] = old


def headset():
    """Headphones over the garrison cap."""
    m = P("Headset")
    c = at(0, 330, 1806)
    path = []
    for i in range(13):
        a = math.pi * i / 12
        n = Vector((math.cos(a), 0, math.sin(a)))
        path.append((Vector((math.cos(a) * 236 * S, c.y, at(0, 330 - 216 * math.sin(a), 0).z)), n))
    m.ribbon(path, 26 * S, 9 * S, "gun")
    for s in (1, -1):
        ring = lambda u, r: [at(s * u, 420 + r * 1.12 * math.sin(a), 1804 + r * math.cos(a)) for a in (2 * math.pi * (i + .5) / 10 for i in range(10))]
        m.tube([ring(200, 50), ring(204, 58), ring(226, 58), ring(230, 48), ring(250, 46), ring(256, 34)], "gunstock")
        m.box(at(s * 240, 352, 1806), Y, Z, X * s, (22 * S, 66 * S, 14 * S), "gun")
    add(m, "head")


# ------------------------------------------------------------------ coat
C_ = Q.C
EDGE = []                   # the lower edge of the coat
SHARE = {"a": .42, "b": .88, "c": 1}    # where the sleeve grows out of the coat: how much each ring follows the arm


def coat():
    """The tunic from the T-shirt of the sheet, with a longer skirt; returns it as a surface."""
    m = C.shirt()
    n = len(m.v)
    ids = lambda text: set(m.names(text))
    row = lambda k, q, first=0: " ".join(f"{k}{i}" for i in range(first, q))
    drop = ids(row("d", 10)) | set(range(n - 10, n))
    sleeve = ids(row("b", 10) + " " + row("c", 10))
    m.rest = 0.0
    m.share = {j: q for k, q in SHARE.items() for j in m.names(row(k, 10))}
    low = {"shirt": 0, "jumper": 14, "trench": 30}.get(COAT, 34)
    for a, dz, k in ((row("ho", 8), low * .75, 1.02), (row("hb", 8), low, 1.035)):
        for j in m.names(a):
            m.v[j].z -= dz * S
            if low:
                m.v[j].x *= k
                m.v[j].y = at(0, 0, 1842).y + (m.v[j].y - at(0, 0, 1842).y) * k
    for i, j in zip(range(n - 18, n - 10), m.names(row("hb", 8))):     # the inside of the hem follows it
        p, y = m.v[j], at(0, 0, 1842).y
        m.v[i] = Vector((p.x * .93, y + (p.y - y) * .93, p.z + 9 * S))
    m.hem("tunic", row("ho", 8), row("hb", 8))
    if COAT == "trench":
        last = m.names(row("hb", 8))
        inner = [i for i in range(n - 18, n - 10)]
        m.f = [f for f in m.f if not set(f[0]) <= set(last) | set(inner)]
        for z, k in ((1092, 1.045), (1150, 1.11), (1164, 1.12), (1160, 1.02)):
            ring = m.raw([Vector((m.v[i].x * k, at(0, 0, 1842).y + (m.v[i].y - at(0, 0, 1842).y) * k, at(0, z, 0).z)) for i in m.names(row("hb", 8))])
            m.bridge(last, ring, closed=False, mat="tunic")
            last = ring
    band = ids(row("k", 8) + " " + row("s", 8))
    vee = [ids(t) for t in ("k0 k1 s1 s0", "k1 k2 s2 s1", "s0 s1 q1 q0")]
    rim = {"dress": "lapel", "jumper": "white", "shirt": "under"}.get(COAT, "shirt")

    def rule(f, u, z, d):
        if f & drop:
            return None
        if f & sleeve:
            return L.GHOST
        if COAT == "shirt":
            return "under" if f in vee else "tunic"
        return rim if f <= band else "tunic"
    start = {k: [m.v[i].copy() for i in m.names(row(k, 10))] for k in "abc"}
    armhole = m.names(row("a", 10))                         # the faces of the coat round the armhole, for the sleeve
    start["coat"] = [[armhole.index(i) if i in armhole else m.v[i].copy() for i in f] for f, _ in m.f
                     if set(f) & set(armhole) and not set(f) & (sleeve | drop)]
    collar = {k: [m.v[i].copy() for i in m.names(row(k, 8))] for k in "ks"}
    if COAT == "trench":
        edge = [m.v[i].lerp(m.v[j], .8) for i, j in zip(m.names(row("hb", 8)), last)]
    else:
        edge = [m.v[i].lerp(m.v[j], .22) for i, j in zip(m.names(row("hb", 8)), m.names(row("ho", 8)))]
    edge += [Vector((-p.x, p.y, p.z)) for p in reversed(edge[1:-1])]
    body = add(m.paint(rule), "torso")
    cloth_ = BVHTree.FromBMesh(body)
    EDGE.clear()
    for a, b in zip(edge, edge[1:] + edge[:1]):             # along the rounded cloth
        for k in (0, .25, .5, .75):
            p = a.lerp(b, k)
            q, n, *_ = cloth_.ray_cast(Vector((p.x, p.y, 0)) * 2 + Z * p.z, -Vector((p.x, p.y, 0)))
            EDGE.append(q + n * .0015 if q else p)
    return body, start, collar


def field_collar(tree, collar, lapel=True):
    """A fold round the neck, and the two open wings of a field shirt."""
    m = P("Collar", mirror=True)
    k, s = collar["k"][2:], collar["s"][2:]
    out = [Vector((p.x, p.y - at(0, 0, 1815).y, 0)).normalized() for p in s]
    rows = [[p + n * .002 for p, n in zip(k, out)], [p + n * .009 + Z * .011 for p, n in zip(k, out)],
            [p + n * .016 - Z * .006 for p, n in zip(s, out)], [p - n * .002 - Z * .004 for p, n in zip(s, out)]]
    ids = [m.raw(r) for r in rows]
    for a, b in zip(ids, ids[1:]):
        m.bridge(a, b, closed=False, mat="lapel")
    if lapel:
        L.pad(m, tree, [(112, 640), (130, 698), (72, 716), (4, 730), (32, 684), (66, 646)], 15, "lapel")
    add(m, "torso")


def field_front(tree):
    """Button strip, buttons and chest pockets of a field shirt."""
    m = P("Front")
    m.ribbon([(p, -Y) for p, _ in (L.front(tree, 0, z) for z in (726, 742, 783, 824, 883, 928, 986, 1002))], 26 * S, 4 * S, "lapel")
    for z in (756, 806, 858, 966):
        p, _ = L.front(tree, 0, z)
        m.disc(p - Y * 5 * S, -Y, 6.5 * S, 4 * S, "button")
    for s in (1, -1):
        L.pad(m, tree, [(s * 34, 792), (s * 92, 790), (s * 92, 862), (s * 34, 864)], 7, "tunic")
        L.pad(m, tree, [(s * 30, 780), (s * 96, 778), (s * 96, 800), (s * 63, 812), (s * 30, 802)], 13, "lapel")
        p, _ = L.front(tree, s * 63, 800)
        m.disc(p - Y * 12 * S, -Y, 5 * S, 4 * S, "button")
    add(m, "torso")


def standing_collar(collar):
    """Closed collar of the dress coat, with a line of trim at its top and foot."""
    m = P("Stand", mirror=True)
    k, s = collar["k"], collar["s"]
    out = [Vector((p.x, p.y - at(0, 0, 1825).y, 0)).normalized() for p in s]
    lift = [.012 if i > 2 else .006 for i in range(8)]
    rows = [[p + n * .006 - Z * .004 for p, n in zip(s, out)], [p + n * .012 + Z * q for p, n, q in zip(k, out, lift)],
            [p + n * .002 + Z * (q + .002) for p, n, q in zip(k, out, lift)], [p - n * .010 for p, n in zip(k, out)]]
    ids = [m.raw(r) for r in rows]
    for a, b in zip(ids, ids[1:]):
        m.bridge(a, b, closed=False, mat="lapel")
    add(m, "torso")
    flip = lambda r: r + [Vector((-p.x, p.y, p.z)) for p in reversed(r[1:-1])]
    with within(Matrix.Identity(4)):
        for r in rows[:2]:
            G.pipe(flip([p + n * .001 for p, n in zip(r, out)]), .0042, Q.TRIM, 6, True, flip(out), .3)


def upturned_collar():
    """Trench-coat collar standing up behind the jaw."""
    m = P("Turned up")
    rows = []
    for i in range(13):
        a = math.radians(50 + 260 * i / 12)
        s, c = math.sin(a), math.cos(a)
        n = Vector((s, -c, 0))
        f = max(0, c)
        lo = at(122 * s, 640 - 12 * c, 1826 + 100 * c)
        hi = at(212 * s, 532 + 46 * f + 10 * abs(s), 1830 + 196 * c)
        mid = lo.lerp(hi, .5) - n * .004
        rows.append(m.raw([lo, mid, hi, hi + n * .014 + Z * .004, mid + n * .016, lo + n * .015]))
    for a, b in zip(rows, rows[1:]):
        m.bridge(a, b, mat="lapel")
    m.f += [(rows[0], "lapel"), (rows[-1][::-1], "lapel")]
    add(m, "torso")


def dressed(t, tree, collar):
    """What is worn on the chest. t is the coat as a surface, tree the same in metres."""
    fr, low = t.front, 2.24
    if FIVE:
        INSTEAD["tunic"] = t
        SKIP.add("shirt")
        G.torso()
        SKIP.clear()
        field_collar(tree, collar, False)
        return
    if COAT == "shirt":
        field_collar(tree, collar)
        field_front(tree)
    elif COAT == "dress":
        standing_collar(collar)
        Q.piping(fr, [(-.02, 5.42), (-.02, low)], .025, Q.TRIM, lift=.01)
        for z in (5.20, 4.84, 4.48, 4.12, 3.78, 2.84) if get("belt") else (5.20, 4.76, 4.32, 3.88, 3.44, 3.0):
            for x in (-.34, .34) if get("double") else (.12,):
                p, q = fr(x, z)
                G.dome(p, q, .085, .08, "gold")
        if not get("cord"):
            for s in (-1, 1):
                Q.pocket(t, s)
                Q.pocket(t, s, .60, 1.36, 2.50, 2.98 if get("belt") else 3.12, pleat=False)
    elif COAT == "jumper":
        SKIP.add("skin")
        Q.jumper(t)
        SKIP.clear()
    else:
        SKIP.add("shirt")
        Q.shirt_and_tie(t)
        SKIP.clear()
        Q.lapels(t, .16 if COAT == "trench" else 0)
        if COAT == "trench":
            Q.piping(fr, [(.42, 4.60), (.44, 1.35)], .026, "lapel", lift=.01)
            for z in (4.16, 2.72, 2.16):
                for x in (-.34, .20):
                    p, q = fr(x, z)
                    G.dome(p, q, .085, .07, "gunstock", True, 16)
            for s in (-1, 1):
                patch(t, Q.mir([(.86, 2.86), (1.04, 2.90), (1.22, 2.24), (1.04, 2.20)], s), .07, "lapel")
            upturned_collar()
        else:
            field_collar(tree, collar, False)
            Q.piping(fr, [(-.07, 4.40), (-.07, 2.84), (-.14, low)], .025 if Q.TRIM == "gold" else .018, Q.TRIM, lift=.014)
            for s in (-1, 1):
                Q.pocket(t, s)
                Q.pocket(t, s, .60, 1.36, 2.50, 2.98 if get("belt") else 3.12, pleat=False)
            Q.jacket_buttons(t)
    if get("rows"):
        Q.ribbons(t, C_["rows"], -1 if get("cord") else 1, 4 if C_["rows"] > 1 else 3, 4.62 if get("cord") else 4.53)
    if get("hang"):
        Q.hanging_medals(t, C_["hang"])
    if get("wings"):
        Q.wings(t, 1.02, 4.53 + .118 * get("rows", 0) + .13)
    if get("chest"):
        Q.ribbons(t, 1, -1, 3, 4.70, 3)
    if get("name"):
        plate = [(-1.15, 4.64), (-.67, 4.64), (-.67, 4.52), (-1.15, 4.52)]
        patch(t, plate, .055, "ink")
        Q.piping(fr, plate, .014, step=.05, lift=.055, closed=True)


def hemline(mat):
    """A line of trim along the lower edge of the coat."""
    if COAT in ("shirt", "trench"):
        return
    old, keep[0] = keep[0], BAKED
    with within(Matrix.Identity(4)):
        round_pipe(EDGE, .0045, mat, 8, True)
    keep[0] = old


def cross_strap(t):
    """Leather strap over one shoulder, down to the belt."""
    m = P("Cross")
    f = FRAME[0]
    path = []
    for back, pts in ((False, [(.85, 3.55), (.50, 3.95), (.10, 4.42), (-.25, 4.85), (-.55, 5.28), (-.82, 5.70)]),
                      (True, [(-.86, 5.75), (-.55, 5.15), (-.20, 4.60), (.20, 4.05), (.48, 3.60)])):
        for x, z in pts:
            p, n = t.hit((x, 8, z), -Y) if back else t.front(x, z)
            path.append((f @ (p + n * (.13 if not back and z > 4.3 else .05)), n))
        if not back:
            path.append((f @ Vector((-.98, .25, 6.16)), Z))
    m.ribbon(path, 30 * S, 6 * S, "leather", sink=.006)
    add(m, "torso")
    p, n = t.front(-.10, 4.62)
    ax = (X * .62 - Z * .78).normalized()
    G.block(p + n * .24, ax, n, n.cross(ax), (.24, .07, .32), "gold", .92, .02, 2)


# ------------------------------------------------------------------ arms
def bar_size():
    return {k: (v[1] - .0) * .1486 / S for k, v in Q.HOLD.items()} | {"rifle": 15, "flag": 9}


GRIP = {}
FORE = (.38, -.03, 1)


def arm(s, start, coat_mesh):
    """Sleeve, cuff, hand and what it holds, on one side."""
    grip = s in HELD
    ring = L.sleeve_ring
    m = P("Sleeve")
    ids = [m.raw(start[k]) for k in "abc"]
    m.share = {i: SHARE[k] for k, q in zip("abc", ids) for i in q}
    near = {}
    for f in start["coat"]:
        m.f.append(([ids[0][p] if isinstance(p, int) else near[tuple(p)] if tuple(p) in near else near.setdefault(tuple(p), m.raw([p])[0]) for p in f], L.GHOST))
    m.share.update({i: 0 for i in near.values()})
    down = (.3, 1, .3)
    roll = COAT == "shirt"                              # field shirts have the cuff turned back
    if grip:
        rows = [ring((263, 850, 1794), (.1, 1, .12), 59, 70, 14), ring((278, 898, 1822), (.3, .75, .8), 60, 68)]
        rows += ([ring((301, 908, 1874), FORE, 57, 57), ring((311, 907, 1898), FORE, 54, 54), ring((311, 907, 1898), FORE, 60, 60),
                  ring((328, 905, 1937), FORE, 53, 53), ring((327, 905, 1934), FORE, 44, 44), ring((320, 906, 1918), FORE, 38, 38)] if roll else
                 [ring((301, 908, 1874), FORE, 58, 58), ring((318, 906, 1912), FORE, 57, 57), ring((317, 906, 1910), FORE, 50, 50)])
        cuff = [((311, 907, 1896), FORE, 48, 49), ((324, 905, 1926), FORE, 48, 49), ((323, 905, 1924), FORE, 40, 41), ((314, 907, 1904), FORE, 37, 38)]
        end, way = (318, 906, 1912), (301, 908, 1874)
    else:
        rows = [ring((264, 852, 1791), (.15, 1, .05), 59, 72, 16), ring((281, 905, 1808), down, 59, 69, 8)]
        rows += ([ring((288, 926, 1815), (.35, 1, .3), 57, 65, 4), ring((288, 926, 1815), (.35, 1, .3), 63, 71, 4),
                  ring((300, 964, 1829), down, 56, 65, 2), ring((299, 960, 1828), down, 47, 56, 2), ring((294, 940, 1822), down, 40, 48, 2)] if roll else
                 [ring((297, 955, 1824), down, 58, 67, 3), ring((305, 982, 1833), down, 58, 67, 2), ring((304, 980, 1832), down, 51, 60, 2)])
        cuff = [((301, 968, 1829), down, 50, 59, 2), ((309, 994, 1837), down, 50, 59, 2), ((308, 992, 1836), down, 43, 52, 2), ((302, 972, 1830), down, 38, 47, 2)]
        end, way = (305, 982, 1833), (297, 955, 1824)
    ids += [m.raw(r) for r in rows]
    for a, b in zip(ids, ids[1:]):
        m.bridge(a, b, mat="tunic")
    if roll:
        a, b = ids[7 if grip else 7], ids[8 if grip else 8]
    sleeve = add(m, "arm", flip=s < 0)
    edge = [v for v in coat_mesh.verts if v.is_boundary and v.co.x * s > 0]
    for v in sleeve.verts:                                  # no gap where it meets the coat
        if v.is_boundary:
            q = min(edge, key=lambda e: (e.co - v.co).length)
            if (q.co - v.co).length < .02:
                v.co = q.co
    if not roll:                                        # the shirt cuff
        c = P("Cuff")
        c.tube([ring(*q) for q in cuff], "tunic" if COAT == "jumper" else "shirt", (False, False))
        add(c, "arm", flip=s < 0)
    skin = "glove" if get("gloves") or FIVE else "skin"
    if grip:
        fist(s, HELD[s], skin)
    else:
        h = C.arms()
        h.mirror = False
        for i in range(30, 50):                             # the wrist fits inside the cuff
            q, c = h.v[i], sum((h.v[k] for k in range(i // 10 * 10, i // 10 * 10 + 10)), Vector()) / 10
            h.v[i] = c + (q - c) * .84
        add(h.paint(lambda f, u, z, d: skin if z > (926 if roll else 950) else None), "hand", flip=s < 0)
        if skin == "glove":
            g = P("Glove")
            g.tube([ring((307, 990, 1836), down, 48, 57, 2), ring((311, 1002, 1840), down, 50, 60, 2), ring((315, 1014, 1845), down, 47, 57, 2),
                    ring((314, 1012, 1844), down, 40, 48, 2)], "glove", (False, False))
            add(g, "hand", flip=s < 0)
    with within(BODY, "arm"):
        inv = BODY.inverted()
        flip = lambda p: inv @ Vector((p.x * s, p.y, p.z))
        e, w = flip(at(*end)), flip(at(*way))
        stripes(surf(sleeve), s, e, (e - w).normalized(), X if grip else Y)
    whole = surf(sleeve, BODY)
    lift = BODY @ Matrix.Translation((0, 0, -.30))
    with within(lift, "arm"):
        sl = surf(sleeve)
        c = Vector((s * 2.08, .30, 0))
        emblem, trim = Q.EMBLEM, C_.get("patch")
        if FIVE:
            Q.EMBLEM = None
            C_.update(patch="stars", stars=5)
        Q.badge(sl, s, [c, c, c, c, c])
        Q.EMBLEM = emblem
        if FIVE:
            C_["patch"] = trim
    with within(BODY @ Matrix.Translation((s * .24, .30, .20)) @ Matrix.Translation((s * .8, -.1, 6.02)) @ Matrix.Scale(.95, 4)
                @ Matrix.Translation((s * -.8, .1, -6.02)), "torso"):
        if FIVE:
            G.epaulette(s)
        elif get("board"):
            Q.shoulder_board(s)
        elif COAT == "trench":
            Q.shoulder_board(s, "strap")
    return whole


def stripes(sl, s, end, d, ref):
    """Rings of trim at the end of the sleeve. end and d are its middle and direction there."""
    sv = d.cross(ref).normalized()
    uv = sv.cross(d)

    def m(a, k):
        r = sv * math.cos(a) + uv * math.sin(a)
        return sl.hit(end - d * k + r * 3, -r)
    full = [2 * math.pi * i / 40 for i in range(40)]

    def hoop(k, r, mat):
        old, keep[0] = keep[0], BAKED
        round_pipe([m(a, k)[0] + m(a, k)[1] * .006 for a in full], r, mat, 8, True)
        keep[0] = old
    n = get("cuffs")
    if FIVE:
        for k, r in ((.50, .032), (.39, .020), (.06, .022)):
            hoop(k, r, "gold")
        pn = [m(2 * math.pi * i / 150, .225) for i in range(150)]
        pipe([p for p, _ in pn[::3]], .135, "golddk", 8, True, [q for _, q in pn[::3]], .16)
        old, keep[0] = keep[0], BAKED
        A.plain_plait([p + q * .012 for p, q in pn], [q for _, q in pn], .16, .012, .30, .030, closed=True)
        keep[0] = old
    elif n:
        for k in ((.27, .15, .39) if s in HELD else (.46, .33, .59))[:n]:
            hoop(k, .038, get("cuffmat", "gold"))
    elif COAT == "jumper":
        for k in (.14, .27):
            hoop(k, .024, "white" if RANK == "sergeant" else "lapel")
    elif COAT == "trench":
        hoop(.42, .045, "lapel")
    elif COAT != "shirt":
        hoop(.38, .018, "lapel")


def fist(s, kind, skin):
    """Closed hand round an upright bar, and the thing itself."""
    f, ru, rd, r = FORE, 334, 1990, bar_size()[kind]
    ring, k = L.sleeve_ring, 1 + (r - 15) / 30
    hand = P("Fist")
    hand.tube([ring((320, 906, 1918), f, 36, 38), ring((336, 904, 1950), f, 33, 40), ring((354 + (r - 15) * .6, 903, 1972), (.2, 0, 1), 22, 44),
               ring((361 + (r - 15), 903, 1996), (0, 0, 1), 15, 40)], skin, (False, True))
    for i in range(4):                                      # fingers, wrapped round it from the outside
        z, q_ = 872 + i * 20.5, 1 - .06 * abs(i - 1.2)
        path = [(ru + a * k, rd + b * k) for a, b in ((31, -8), (31, 13), (13, 28), (-11, 27), (-27, 12), (-25, -5))]
        rings = []
        for j, (u, d) in enumerate(path):
            a, b = path[max(0, j - 1)], path[min(5, j + 1)]
            t = Vector((b[0] - a[0], b[1] - a[1])).normalized()
            q = Vector((t.y, -t.x)) * (9 if j < 5 else 6) * q_
            if q.dot(Vector((u - ru, d - rd))) < 0:
                q = -q
            h = 10.2 if j < 5 else 7
            rings.append([at(u + q.x, z - h * .8, d + q.y), at(u + q.x, z + h * .8, d + q.y), at(u - q.x, z + h, d - q.y), at(u - q.x, z - h, d - q.y)])
        hand.tube(rings, skin)
    tip = [(ru + (u - ru) * k, z, rd + (d - rd) * k, a, b) for u, z, d, a, b in
           ((ru - 14, 866, rd - 30, 9, -5), (ru - 27, 858, rd - 12, 8, -2), (ru - 27, 851, rd + 8, 7, 1))]
    first = (ru + 6, 872, rd - 40 * k)
    hand.tube([[at(first[0] - 9, 863, first[2]), at(first[0] + 9, 861, first[2]), at(first[0] + 9, 881, first[2]), at(first[0] - 9, 881, first[2])]]
              + [[at(u - a, z - 10, d - b), at(u + a, z - 11, d + b), at(u + a, z + 9, d + b), at(u - a, z + 9, d - b)] for u, z, d, a, b in tip], skin)
    add(hand, "hand", flip=s < 0)
    c = at(ru, 903, rd)
    c.x *= s
    GRIP[s] = c
    if kind == "rifle":
        add(L.rifle(ru, rd), "hand", flip=s < 0)
    elif kind == "flag":
        pole = P("Pole")
        rg = lambda r, z: [Vector((c.x + r * math.cos(a), c.y + r * math.sin(a), z)) for a in (2 * math.pi * (i + .5) / 8 for i in range(8))]
        pole.tube([rg(.0125, 0), rg(.0125, POLE)], "gold")
        pole.tube([rg(.012, POLE), rg(.027, POLE + .004), rg(.027, POLE + .012), rg(.012, POLE + .018)], "gold")
        pole.tube([rg(.012, POLE + .016), rg(.026, POLE + .030), rg(.030, POLE + .046), rg(.022, POLE + .064), rg(.008, POLE + .074)], "gold")
        for z in (.06, .5, .94):
            z = POLE - .03 - .43 * (1 - z)
            pole.tube([rg(.012, z), rg(.018, z + .003), rg(.018, z + .011), rg(.012, z + .014)], "gold")
        add(pole, "hand")
    else:
        PROP[0] = s
        with within(BODY):
            Q.hold(kind, BODY.inverted() @ c, s)
        PROP[0] = None


POLE = 2.02                 # height of the flag pole
Q.sheet = lambda fn: MAPS.append((PROP[0], FRAME[0].copy(), fn))


# ------------------------------------------------------------------ legs and gear
def legs():
    bloused = bool(get("bloused")) or FIVE
    t = surf(L.trousers(bloused, bool(get("cargo"))), BODY)
    L.boots(not bloused)
    with within(BODY, "legs"):
        for s in (-1, 1):
            side = lambda a, b: t.hit((s * 5, a, b), (-s, 0, 0))
            low = .95 if bloused else .50
            if get("stripe"):
                path, nor = Q.on(side, [(0, 2.2), (0, low)], .07, .004)
                pipe(path, .085, {"gold": "gold", "white": "white"}.get(C_["stripe"], "stripe"), 8, False, nor, .22)
            elif FIVE:
                for y in (-.12, .06):
                    Q.piping(side, [(y, 2.2), (y, low)], .020, step=.07, lift=.004)
            elif not get("cargo"):
                Q.piping(side, [(0, 2.2), (0, low)], .014, "trouser", .07, .010)
            if not bloused:
                x = s * 122 * S / .1486
                Q.piping(lambda a, z: t.front(x + a, z), [(0, 2.0), (.03 * s, .60)], .014, "trouser", .07, .010)
    if FIVE:                                            # knee pads
        m = P("Pads", mirror=True)
        o = lambda k, d, cu=124, cz=1176: [at(cu + 50 * k * x, cz + 44 * k * z, d - 22 * abs(x) ** 2 * k) for x, z in
                                           ((-.6, -1), (.6, -1), (1, -.6), (1, .6), (.6, 1), (-.6, 1), (-1, .6), (-1, -.6))]
        m.tube([o(1, 1916), o(1.06, 1938), o(.98, 1950), o(.62, 1962)], "pad", (False, True))
        rg = lambda r, z: [at(123 + r * math.cos(a), z, 1836 + (r + 9) * math.sin(a)) for a in (2 * math.pi * i / 12 for i in range(12))]
        m.tube([rg(86, 1166), rg(92, 1166), rg(92, 1186), rg(86, 1186)], "band", (False, False))
        add(m, "legs")


def gear(t, tree, arms):
    if get("belt") and not FIVE:
        Q.belt(t)
    if get("cord"):
        Q.dress_cord(G.merge(t, *arms))
    if get("aiguillette") or FIVE:
        G.aiguillette(G.merge(t, *arms))
    if get("sash"):
        Q.sash(t)
    if get("cross"):
        cross_strap(t)
    if get("pack") or get("radio"):
        L.straps(tree)
        if get("pack"):
            L.pack()
        else:
            with within(BODY @ Matrix.Translation((-.10, .20, .05))):
                Q.radio()
    if get("binoculars"):
        Q.binoculars(t)


def dress():
    colours()
    face = head()
    headgear(face)
    with within(BODY, "torso"):
        body, start, collar = coat()
        t, tree = surf(body, kind=Chest), BVHTree.FromBMesh(body)
        dressed(t, tree, collar)
        hemline("gold" if FIVE else Q.TRIM)
        arms = [arm(s, start, body) for s in (-1, 1)]
        gear(t, tree, arms)
    legs()


# ------------------------------------------------------------------ meshes
SHIFT = {"head": Vector((0, 0, 1.2)), "legs": Vector((0, 0, -.9)), "foot": Vector((0, 0, -1.6))}


def place(bone, x):
    """How far a group is moved away while the pictures are baked, so that none leaves a print on another."""
    if bone in SHIFT:
        return SHIFT[bone]
    if bone == "arm":
        return Vector((math.copysign(.9, x), 0, 0))
    if bone == "hand":
        return Vector((math.copysign(1.7, x), 0, 0))
    return Vector()


def seen(v, f, groups):
    """Leave out the faces that no one can ever see."""
    dirs = [Vector((math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z))
            for z, a in (((i + .5) / 72 * 2 - 1, i * 2.399963) for i in range(72))]
    out = []
    trees = {}
    side = lambda ids, g: g + ("R" if g in ("arm", "hand") and v[ids[0]].x < 0 else "")
    for g in {side(ids, q) for ids, q in zip(f, groups)}:
        trees[g] = BVHTree.FromPolygons(v, [ids for ids, q in zip(f, groups) if side(ids, q) == g])
    for i, (ids, g) in enumerate(zip(f, groups)):
        a, b, c = (v[j] for j in ids)
        nor = (b - a).cross(c - a)
        if nor.length < 1e-9:
            continue
        nor.normalize()
        t = trees[side(ids, g)]
        spots = [a * p + b * q + c * (1 - p - q) for p, q in ((.34, .33), (.8, .1), (.1, .8), (.1, .1), (.45, .45), (.45, .1), (.1, .45))]
        look = [d for d in dirs if d.dot(nor) > .08]
        if g == "hand" or any(t.ray_cast(o + nor * .0008, d, 2)[0] is None for o in spots for d in look):
            out.append(i)
    return out


def directions(v, f, group, softly, edge=62):
    """The direction of every corner. Edges sharper than edge degrees stay visible; coat and sleeve meet without a line."""
    me = bpy.data.meshes.new("Directions")
    spot, at_ = {}, []
    for i, p in enumerate(v):
        at_.append(i)
    for q, g in zip(f, group):                              # the open edges of coat and sleeve lie on each other
        if g in ("torso", "arm"):
            for i in q:
                at_[i] = spot.setdefault(tuple(round(k, 4) for k in v[i]), i)
    me.from_pydata(v, [], [[at_[i] for i in q] if len({at_[i] for i in q}) == 3 else q for q in f])
    me.polygons.foreach_set("use_smooth", [True] * len(f))
    me.set_sharp_from_angle(angle=math.radians(edge))
    if any(softly) and "sharp_edge" in me.attributes:
        inside = {k for p in me.polygons if softly[p.index] for k in p.edge_keys}
        for e in me.edges:
            if e.use_edge_sharp and e.key in inside:
                e.use_edge_sharp = False
    me.update()
    out = [[me.corner_normals[i].vector.copy() for i in p.loop_indices] for p in me.polygons]
    bpy.data.meshes.remove(me)
    return out


def light_mesh():
    """All parts as one mesh. Its directions are taken before the hidden faces go, so that no edge shows where they were."""
    names = list(L.MATS)
    skin = {names.index(k) for k in ("skin", "lip", "lid")}
    v, f, mats, tint, band, way, group, share, softly = [], [], [], [], [], [], [], [], []
    for bm, bone in L.PARTS:
        n = len(v)
        lay, along = bm.loops.layers.float["band"], bm.loops.layers.float["way"]
        bm.verts.index_update()
        v += [q.co.copy() for q in bm.verts]
        arm, kind = bm.verts.layers.float["share"], bm.faces.layers.int["ghost"]
        share += [q[arm] for q in bm.verts]
        for q in bm.faces:
            f.append([x.index + n for x in q.verts])
            mats.append(q.material_index)
            group.append(bone)
            softly.append(q[kind] == 2)
            cs = [L.blush(l.vert.co) if q.material_index in skin else Vector((1, 1, 1)) for l in q.loops]
            tint.append([x for c in cs for x in (*c, 1)])
            band.append([l[lay] for l in q.loops])
            way.append([l[along] for l in q.loops])
    nrm = directions(v, f, group, softly)
    ids = seen(v, f, group)
    print("SEEN", len(ids), "of", len(f), flush=True)
    f, mats, tint, band, way, group, nrm = ([q[i] for i in ids] for q in (f, mats, tint, band, way, group, nrm))
    used = {}
    f = [[used.setdefault(i, len(used)) for i in q] for q in f]
    me = bpy.data.meshes.new("Body")
    me.from_pydata([v[i] for i in used], [], f)
    kinds = sorted(set(mats))
    me.polygons.foreach_set("material_index", [kinds.index(i) for i in mats])
    flat = lambda q: [x for y in q for x in y]
    me.color_attributes.new("tint", "FLOAT_COLOR", "CORNER").data.foreach_set("color", flat(tint))
    me.attributes.new("band", "FLOAT", "CORNER").data.foreach_set("value", flat(band))
    me.attributes.new("way", "FLOAT", "CORNER").data.foreach_set("value", flat(way))
    me.attributes.new("nrm", "FLOAT_VECTOR", "CORNER").data.foreach_set("vector", flat([n for q in nrm for n in q]))
    me.update()
    me.polygons.foreach_set("use_smooth", [True] * len(f))
    me.normals_split_custom_set([n for q in nrm for n in q])
    ob = bpy.data.objects.new("Body", me)
    bpy.context.collection.objects.link(ob)
    owner = {}
    for q, g in zip(f, group):
        for i in q:
            owner[i] = g
    return ob, [names[i] for i in kinds], [owner[i] for i in range(len(me.vertices))], [share[i] for i in used]


def ornaments():
    names = list(L.MATS)
    v, f, mats, owner = [], [], [], []
    for pts, fs, mat, bone in ORN:
        n = len(v)
        v += pts
        f += [[n + i for i in q] for q in fs]
        mats += [names.index(mat)] * len(fs)
        owner += [bone] * len(pts)
    if not v:
        return None, [], []
    me = bpy.data.meshes.new("Ornaments")
    me.from_pydata(v, [], f)
    kinds = sorted(set(mats))
    me.polygons.foreach_set("material_index", [kinds.index(i) for i in mats])
    me.color_attributes.new("tint", "FLOAT_COLOR", "CORNER").data.foreach_set("color", [1.0] * 4 * len(me.loops))
    me.polygons.foreach_set("use_smooth", [True] * len(f))
    me.set_sharp_from_angle(angle=math.radians(40))
    ob = bpy.data.objects.new("Ornaments", me)
    bpy.context.collection.objects.link(ob)
    return ob, [names[i] for i in kinds], owner


def apart(ob, owner, way):
    for v, g in zip(ob.data.vertices, owner):
        v.co += place(g, v.co.x) * way
    ob.data.update()


def doubled(low, size=2048):
    """Faces that share a spot of the picture with another face, as happens when a fold is laid flat."""
    me, uv = low.data, low.data.uv_layers[0].data
    owner, found = np.full((size, size), -1, np.int32), set()
    for p in me.polygons:
        t = np.array([uv[i].uv for i in p.loop_indices]) * size
        lo, hi = np.maximum(np.floor(t.min(0)).astype(int), 0), np.minimum(np.ceil(t.max(0)).astype(int), size)
        if (hi <= lo).any():
            continue
        x, y = np.meshgrid(np.arange(lo[0], hi[0]) + .5, np.arange(lo[1], hi[1]) + .5)
        side = [(b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0]) for a, b in zip(t, np.roll(t, -1, 0))]
        rim = .35 * np.ptp(t, 0).max()
        inside = np.all([q > rim for q in side], 0) | np.all([q < -rim for q in side], 0)
        spot = owner[lo[1]:hi[1], lo[0]:hi[0]]
        if (inside & (spot >= 0)).any():
            found.add(p.index)
        spot[inside] = p.index
    return found


def unwrap(low, owner):
    A.active(low)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(58), island_margin=.002, area_weight=.4)
    bpy.ops.object.mode_set(mode="OBJECT")
    me, uv = low.data, low.data.uv_layers[0].data
    for p in me.polygons:                                   # the face gets more of the picture
        if owner[p.vertices[0]] == "head":
            for i in p.loop_indices:
                uv[i].uv = uv[i].uv * 1.25
    for _ in range(4):
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.pack_islands(rotate=True, margin=.0022)
        bpy.ops.object.mode_set(mode="OBJECT")
        folds = doubled(low)
        print("FOLDS", len(folds), flush=True)
        if not folds:
            break
        uv = me.uv_layers[0].data
        for n, k in enumerate(sorted(folds)):               # each gets a place of its own
            for i in me.polygons[k].loop_indices:
                uv[i].uv = uv[i].uv + Vector((2 + n * 2, 0))


def bake(low, slots, orn, more):
    """First the cloth, skin and metal of the light mesh itself, then the ornaments that lie on it."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.use_denoising = False
    r = sc.render.bake
    r.cage_extrusion, r.max_ray_distance = .024, .034
    ims = {}
    for name, samples in dict(basecolor=2, orm=2, normal=3).items():
        im = ims[name] = bpy.data.images.new(f"{NAME}_{name}", TEX, TEX)
        if name != "basecolor":
            im.colorspace_settings.name = "Non-Color"
        sc.cycles.samples = samples
        for s in slots + more:
            if s in slots:
                s["tex"].image = im
            if name == "normal":
                s["nt"].links.new(s["pb"].outputs[0], s["out"].inputs[0])
            else:
                s["nt"].links.new(s[name], s["em"].inputs[0])
                s["nt"].links.new(s["em"].outputs[0], s["out"].inputs[0])
        kind = "NORMAL" if name == "normal" else "EMIT"
        r.use_selected_to_active, r.use_clear, r.margin = False, True, 5
        A.active(low)
        bpy.ops.object.bake(type=kind)
        if orn:
            r.use_selected_to_active, r.use_clear, r.margin = True, False, 0
            A.active(low, orn)
            bpy.ops.object.bake(type=kind)
        im.pack()
    m = bpy.data.materials.new("Piece")
    m.use_nodes = m.use_backface_culling = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    T = {k: nt.nodes.new("ShaderNodeTexImage") for k in ims}
    for k, im in ims.items():
        T[k].image = im
    sp, nm = nt.nodes.new("ShaderNodeSeparateColor"), nt.nodes.new("ShaderNodeNormalMap")
    link = nt.links.new
    link(T["basecolor"].outputs[0], b.inputs["Base Color"])
    link(T["orm"].outputs[0], sp.inputs[0])
    link(sp.outputs[1], b.inputs["Roughness"])
    link(sp.outputs[2], b.inputs["Metallic"])
    link(T["normal"].outputs[0], nm.inputs["Color"])
    link(nm.outputs[0], b.inputs["Normal"])
    low.data.materials.clear()
    low.data.materials.append(m)
    low.data.polygons.foreach_set("material_index", [0] * len(low.data.polygons))
    for a in ("tint",):
        low.data.color_attributes.remove(low.data.color_attributes[a])
    for a in ("band", "way", "nrm"):
        low.data.attributes.remove(low.data.attributes[a])


# ------------------------------------------------------------------ skeleton
def joints():
    J = {"torso": (at(0, 1050, 1842), at(0, 640, 1830)), "head": (at(0, 628, 1828), at(0, 300, 1842))}
    for s, q in ((-1, "R"), (1, "L")):
        V = lambda u, z, d: Vector((at(u, z, d).x * s, *at(u, z, d).yz))
        if s in HELD:
            a, e, w, h = V(200, 706, 1804), V(270, 872, 1806), V(322, 906, 1922), GRIP[s]
        else:
            a, e, w, h = V(200, 706, 1804), V(270, 872, 1800), V(311, 985, 1836), V(330, 1056, 1852)
        J["arm." + q], J["fore." + q], J["hand." + q] = (a, e), (e, w), (w, h)
        J["leg." + q], J["shin." + q] = (V(114, 1062, 1840), V(122, 1178, 1838)), (V(122, 1178, 1838), V(129, 1294, 1838))
    return {n: (h * U, t * U) for n, (h, t) in J.items()}


def weights(low, owner, share, J):
    smooth = lambda t: (lambda u: u * u * (3 - 2 * u))(max(0, min(1, t)))
    made = {n: low.vertex_groups.new(name=n) for n in J}
    for i, (v, g, k) in enumerate(zip(low.data.vertices, owner, share)):
        p = v.co
        q = ".R" if p.x < 0 else ".L"
        z = 1340 - p.z / S
        half = smooth(p.x / (70 * S) + .5)
        if g == "head":
            w = {"head": 1}
        elif g == "torso":
            t = (.9 if COAT == "trench" else .7) * smooth((z - 985) / (150 if COAT == "trench" else 90))
            k = 0 if k > .43 else k                         # only the coat itself leads into the sleeve
            w = {"torso": (1 - t) * (1 - k), "leg.L": t * half * (1 - k), "leg.R": t * (1 - half) * (1 - k), "arm" + q: k}
        elif g == "arm":
            a, e = J["arm" + q]
            b = J["fore" + q][1]
            ax = ((e - a).normalized() + (b - e).normalized()).normalized()
            t = smooth((p * U - e).dot(ax) / .8 + .5)
            w = {"torso": 1 - k, "arm" + q: k * (1 - t), "fore" + q: k * t}
        elif g == "hand":
            w = {"hand" + q: 1}
        elif g == "legs":
            t = smooth((z - 1178) / 60 + .5)
            top = smooth((1085 - z) / 90)
            w = {"torso": top, "leg.L": (1 - top) * (1 - t) * half, "leg.R": (1 - top) * (1 - t) * (1 - half),
                 "shin.L": (1 - top) * t * half, "shin.R": (1 - top) * t * (1 - half)}
        else:
            w = {"shin" + q: 1}
        for n, k in w.items():
            if k > .002:
                made[n].add([i], k, "REPLACE")


# ------------------------------------------------------------------ things in the hand that come and go
def simple(name, boxes, origin, axes):
    """A few boxes as one flat mesh. A box is (x, y, z, size, material); lengths in metres."""
    vs, fs, mats = [], [], []
    ax, ay, az = axes
    for x, y, z, (sx, sy, sz), mat in boxes:
        c, n = origin + ax * x + ay * y + az * z, len(vs)
        vs += [c + ax * a * sx / 2 + ay * b * sy / 2 + az * e * sz / 2 for e in (-1, 1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        fs += [[n + i for i in q] for q in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))]
        mats += [mat] * 6
    return plain_mesh(name, vs, fs, mats)


def plain_mesh(name, vs, fs, mats, most=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([v * BIG for v in vs], [], fs)
    kinds = sorted(set(mats))
    for k in kinds:
        me.materials.append(A.flat_material(k))
    me.polygons.foreach_set("material_index", [kinds.index(k) for k in mats])
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    A.active(ob)
    n = sum(len(f) - 2 for f in fs)
    if most and n > most:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bm.to_mesh(me)
        bm.free()
        mod = ob.modifiers.new("d", "DECIMATE")
        mod.ratio = most / n
        bpy.ops.object.modifier_apply(modifier="d")
    ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
    ob.data.set_sharp_from_angle(angle=math.radians(40))
    return ob


def props(rig, J):
    if A.FLAG:
        c = GRIP[-1]
        A.anchor(rig, "FlagCloth", Vector((c.x + .015, c.y + .003, POLE - .03)) * U, "hand.R")
        return
    if A.RIFLE:
        return
    if COMMANDER:
        for s, parts in HANDFUL.items():
            vs, fs, mats = [], [], []
            for v, f, mat in parts:
                fs += [[len(vs) + i for i in q] for q in f]
                mats += [mat] * len(f)
                vs += v
            ob = plain_mesh("PropR" if s < 0 else "PropL", vs, fs, mats, 900)
            for k, m, fn in MAPS:
                if k == s:
                    paper(ob, m, fn)
            bpy.context.view_layer.update()
            A.attach(rig, ob, "hand." + ("R" if s < 0 else "L"))
        c = GRIP[-1]
        gun = simple("Pistol", [(0, .066, .078, (.036, .178, .036), "gun"), (0, .03, .053, (.030, .092, .024), "gunstock"),
                                (0, -.003, -.003, (.032, .046, .12), "gunstock"), (0, .156, .079, (.022, .014, .022), "gold")], c, (X, -Y, Z))
        A.attach(rig, gun, "hand.R")
        A.anchor(rig, "Muzzle", (c + Vector((0, -.166, .079))) * U, "hand.R")
        return
    w, h = (q / U for q in J["hand.R"])
    d = (h - w).normalized()
    f = (-Y - d * (-Y).dot(d)).normalized()
    o = d.cross(f)
    c = h + d * .012 + f * -.004
    A.attach(rig, simple("Pistol", [(.080, .034, 0, (.150, .030, .036), "gun"), (.052, .012, 0, (.088, .024, .018), "gunstock"),
                                    (.012, -.012, 0, (.036, .092, .028), "gunstock")], c, (d, f, o)), "hand.R")
    if RANK == "spy":
        A.attach(rig, simple("Knife", [(0, 0, 0, (.076, .026, .030), "gunstock"), (.046, 0, 0, (.014, .058, .030), "silver"),
                                       (.124, 0, 0, (.142, .030, .009), "silver")], c, (d, f, o)), "hand.R")


def paper(ob, frame_, fn):
    """The printed map, on both sides."""
    nu, nv = 6, 3
    vs, uvs, fs = [], [], []
    for sgn in (1, -1):
        o = len(vs)
        for i in range(nu + 1):
            for j in range(nv + 1):
                u, v = i / nu, j / nv
                p = fn(u, v)
                n = (fn(u + .01, v) - p).cross(fn(u, v + .01) - p).normalized()
                vs.append(frame_ @ (p + n * .012 * sgn) * BIG)
                uvs.append((u, v))
        q = [(o + i * (nv + 1) + j, o + (i + 1) * (nv + 1) + j, o + (i + 1) * (nv + 1) + j + 1, o + i * (nv + 1) + j + 1) for i in range(nu) for j in range(nv)]
        fs += q if sgn > 0 else [k[::-1] for k in q]
    me = bpy.data.meshes.new("Sheet")
    me.from_pydata(vs, [], fs)
    uv = me.uv_layers.new(name="UVMap")
    for lp in me.loops:
        uv.data[lp.index].uv = uvs[lp.vertex_index]
    me.materials.append(A.printed_map())
    sheet = bpy.data.objects.new("Sheet", me)
    bpy.context.collection.objects.link(sheet)
    ob.data.uv_layers.new(name="UVMap")
    A.active(ob, sheet)
    bpy.ops.object.join()


# ------------------------------------------------------------------ pictures
def cloth(rig):
    """The flag for the pictures; the game waves its own."""
    c, W, H = bpy.data.objects["FlagCloth"].matrix_world.translation, .87, .5
    nu, nv = 14, 6
    pt = lambda u, v: Vector((c.x + W * u * .96, c.y + .20 * u + .05 * u ** .8 * math.sin(u * 7.2 + v),
                              c.z - H * (1 - v) + .03 * math.sin(u * 5.2 + .6) * u - .05 * u * u))
    vs = [pt(i / nu, j / nv) for i in range(nu + 1) for j in range(nv + 1)]
    fs = [(i * (nv + 1) + j, (i + 1) * (nv + 1) + j, (i + 1) * (nv + 1) + j + 1, i * (nv + 1) + j + 1) for i in range(nu) for j in range(nv)]
    me = bpy.data.meshes.new("Cloth")
    me.from_pydata(vs, [], fs)
    uv = me.uv_layers.new(name="UVMap")
    for lp in me.loops:
        uv.data[lp.index].uv = (lp.vertex_index // (nv + 1) / nu, lp.vertex_index % (nv + 1) / nv)
    from PIL import Image, ImageDraw
    w, h, k = 1024, 592, 3
    im = Image.new("RGB", (w * k, h * k), "#1443a6")
    d = ImageDraw.Draw(im)
    d.rectangle((0, h * k // 2, w * k, h * k), fill="#c4161c")
    tip = h * k * math.sqrt(3) / 2
    d.polygon([(0, 0), (tip, h * k / 2), (0, h * k)], fill="#f7f4ea")

    def star(x, y, n, a, b, t):
        d.polygon([(x + (a if i % 2 == 0 else b) * math.cos(t + i * math.pi / n), y + (a if i % 2 == 0 else b) * math.sin(t + i * math.pi / n)) for i in range(2 * n)], fill="#f2b51d")
    sun = tip / 3 + 8 * k
    star(sun, h * k / 2, 8, 100 * k, 50 * k, 0)
    d.ellipse((sun - 58 * k, h * k / 2 - 58 * k, sun + 58 * k, h * k / 2 + 58 * k), fill="#f2b51d")
    for x, y in ((50 * k, 84 * k), (50 * k, (h - 84) * k), (tip - 84 * k, h * k / 2)):
        star(x, y, 5, 32 * k, 13 * k, 0)
    path = os.path.join(OUT, NAME + "_cloth.png")
    im.resize((w, h), Image.LANCZOS).save(path)
    m = bpy.data.materials.new("Cloth")
    m.use_nodes = True
    t = m.node_tree.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(path)
    t.image.pack()
    os.remove(path)
    m.node_tree.links.new(t.outputs[0], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .85
    me.materials.append(m)
    ob = bpy.data.objects.new("Cloth", me)
    bpy.context.collection.objects.link(ob)
    return ob


def camera(cam, yaw, target, dist, h, lens):
    a = math.radians(yaw)
    cam.location = (dist * math.sin(a), -dist * math.cos(a), h)
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens, cam.data.sensor_fit, cam.data.sensor_height = lens, "VERTICAL", 36


def shot(name, res, samples):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.cycles.samples = samples
    sc.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)


def pictures(rig):
    obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for n in ("Pistol", "Knife"):
        if n in bpy.data.objects:
            bpy.data.objects[n].hide_render = True
    if A.FLAG:
        obs.append(cloth(rig))
    cam = L.studio(*obs)
    sc = bpy.context.scene
    sc.cycles.adaptive_threshold = .06
    tall = A.FLAG
    front = (24, (.12, 0, 1.16), 3.7, 1.1, 45) if tall else (24, (-.12 if BRANCH == "airforce" else .06, 0, .97), 3.35, 1.05, 47) if COMMANDER else (24, (0, 0, .97), 3.05, 1.05, 47)
    camera(cam, *front)
    shot(NAME + "_front.png", (640, 960), 14)
    camera(cam, 204, (-.1 if tall else 0, 0, 1.10 if tall else .97), 3.6 if tall else 3.05, 1.1, 47)
    shot(NAME + "_back.png", (480, 720), 8)
    for name in ("Backdrop", "Floor"):
        bpy.data.objects[name].hide_render = True
    sc.render.film_transparent = True
    if COMMANDER:
        camera(cam, 20, (0, 0, 1.40), 3.2, 1.42, 66)
        shot(NAME + "_thumb.png", (512, 544), 24)
    camera(cam, *front)
    shot(NAME + "_icon.png", (400, 600), 24)
    sc.render.film_transparent = False
    for name in ("Backdrop", "Floor"):
        bpy.data.objects[name].hide_render = False
    return cam


def moves(rig, cam):
    sc = bpy.context.scene
    sc.cycles.adaptive_threshold, sc.cycles.samples = .15, 5
    sc.render.resolution_x, sc.render.resolution_y = 260, 290
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    shots = [("Idle", 1, 24), ("Idle", 25, -40), ("Move", 1, 60), ("Move", 7, 60), ("Attack", 12, 30), ("Attack", 12, 80), ("Punch", 5, 40),
             ("Punch", 21, 40), ("Kick", 8, 60), ("Stab", 1, 40), ("Stab", 6, 60), ("Brawl", 1, 30), ("Salute", 15, 24), ("Death", 30, 50)]
    if COMMANDER:
        shots = [("Idle", 1, 24), ("Idle", 23, -40), ("Salute", 20, 30), ("Victory", 11, 20), ("Defeat", 50, 40), ("Shoot", 9, 40),
                 ("Shoot", 10, 85), ("Hit", 4, 60), ("Look", 32, 20), ("Look", 62, 20), ("Point", 20, 40), ("Nod", 6, 60), ("Shift", 20, 10), ("Idle", 1, 200)]
    from PIL import Image
    tiles = []
    if "Cloth" in bpy.data.objects:
        bpy.data.objects["Cloth"].hide_render = True
    for n, f, a in shots:
        rig.animation_data.action = bpy.data.actions[n]
        sc.frame_set(f)
        for o, when in (("Pistol", ("Attack", "Shoot")), ("Knife", ("Stab",))):
            if o in bpy.data.objects:
                bpy.data.objects[o].hide_render = n not in when
        if "PropR" in bpy.data.objects:
            bpy.data.objects["PropR"].hide_render = n == "Shoot"
        camera(cam, a, (0, 0, .95), 4.4, 1.35, 62)
        sc.render.filepath = os.path.join(OUT, NAME + "_pose.png")
        bpy.ops.render.render(write_still=True)
        tiles.append(Image.open(sc.render.filepath).convert("RGB"))
        tiles[-1].load()
    im = Image.new("RGB", (260 * 7, 290 * 2))
    for i, t in enumerate(tiles):
        im.paste(t, (i % 7 * 260, i // 7 * 290))
    im.save(os.path.join(OUT, NAME + "_poses.jpg"), quality=88)
    os.remove(sc.render.filepath)


# ------------------------------------------------------------------ build
def again():
    """Pictures of a finished file."""
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, NAME + ".glb"))
    rig = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    for o in [o for o in bpy.data.objects if o.name.startswith("Icosphere")]:
        bpy.data.objects.remove(o)
    pose(rig)
    cam = pictures(rig) if "--pictures" in FLAGS else L.studio(*[o for o in bpy.context.scene.objects if o.type == "MESH"])
    if POSES:
        moves(rig, cam)


def pose(rig):
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    rig.animation_data.action = bpy.data.actions["Idle"]
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()


def main():
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if "--again" in FLAGS:
        return again()
    dress()
    low, names, owner, share = light_mesh()
    orn, more, who = ornaments()
    L.SAMPLES = (4, 6)
    print("TRIS", NAME, len(low.data.polygons), "ORNAMENTS", len(orn.data.polygons) if orn else 0, flush=True)
    slots = L.materials(low, names)
    others = L.materials(orn, more) if orn else []
    if LOOK:
        cam = L.studio(low, orn) if orn else L.studio(low)
        bpy.context.scene.cycles.adaptive_threshold = .1
        for i, a in enumerate((24, 180) if "--two" in FLAGS else (24, -35, 90, 180)):
            camera(cam, a, (0, 0, .88), 2.9, .98, 50)
            shot(f"{NAME}_look{i}.png", (420, 630), 6)
        camera(cam, 14, (0, 0, 1.30), 2.6, 1.32, 82)
        shot(f"{NAME}_look4.png", (420, 630), 6)
        return
    unwrap(low, owner)
    apart(low, owner, 1)
    if orn:
        apart(orn, who, 1)
    if "--draft" in FLAGS:                                  # flat colours, to check shapes and moves
        global TEX
        TEX = 512
    bake(low, slots, orn, others)
    apart(low, owner, -1)
    if orn:
        bpy.data.objects.remove(orn)
    J = joints()
    weights(low, owner, share, J)
    for v in low.data.vertices:
        v.co *= BIG
    rig = A.skeleton(J)
    low.parent = rig
    low.modifiers.new("Rig", "ARMATURE").object = rig
    props(rig, J)
    A.GRIP.update({k: v * U for k, v in GRIP.items()})
    A.WIDE = True
    A.animate(rig, J)
    bpy.context.scene.frame_set(1)
    bpy.ops.object.select_all(action="SELECT")
    path = os.path.join(OUT, NAME + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_animations=True, export_animation_mode="ACTIONS", export_normals=True,
                              export_image_format="WEBP", export_image_quality=86, export_yup=True, export_influence_nb=4,
                              export_optimize_animation_size=True)
    print("GAME", NAME, len(low.data.polygons), os.path.getsize(path), flush=True)
    pose(rig)
    cam = L.studio(*[o for o in bpy.context.scene.objects if o.type == "MESH"]) if "--draft" in FLAGS else pictures(rig)
    if POSES:
        moves(rig, cam)


if __name__ == "__main__":
    main()

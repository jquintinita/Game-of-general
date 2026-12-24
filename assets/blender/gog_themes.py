"""Detailed blocky Philippine-landmark backdrops for the Game of the Generals board.

Usage:
  blender --background --factory-startup --python gog_themes.py -- <theme|all> <out_dir> [render] [pieces_dir]

Each theme is one static GLB (<theme>.glb), all geometry in a single mesh with per-face vertex
colours and a handful of materials (matte, water, glow, gloss). Units match the game: 1 board
square = 1 unit, the board spans x in [-4.95, 4.95], y in [-4.45, 4.45] (Blender axes), ground
is at z = GROUND. The landmark side is Blender -Y (glTF +Z); the game turns the scene so it sits
on the far side of the board. Nothing tall is placed in the clear zone around the table or in
the corridor between the board and the camera (Blender +Y).
A <theme>.json next to the GLB gives sky/fog colours and a sun tint for the game.
"""
import bpy, bmesh, math, sys, os, json, random
from mathutils import Vector as V, Matrix, Euler

argv = sys.argv[sys.argv.index("--") + 1:]
THEME = argv[0] if argv else "mayon"
OUT = argv[1] if len(argv) > 1 else os.getcwd()
DO_RENDER = len(argv) > 2 and argv[2] == "render"
PIECES = argv[3] if len(argv) > 3 else None
D = math.radians
TAU = math.tau
GROUND = -0.3
G = GROUND
# Material kinds. The game upgrades each by name ("Theme <kind>"): water ripples, leaf sways,
# cloth flutters, metal shines, glass is see-through, flame flickers, glow is a steady light.
# Append only: a kind's position is its material slot.
KINDS = ["matte", "water", "glow", "gloss", "leaf", "cloth", "metal", "glass", "flame"]

# ------------------------------------------------------------------ mesh builder
class Builder:
    def __init__(self):
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.float_color.new("Col")
        self.rnd = random.Random(0)
        self.n = 0

    def _stagger(self, loc):
        self.n += 1
        return (loc[0], loc[1], loc[2] + (self.n % 13) * 0.0013)

    def _paint(self, faces, color, kind, jitter):
        ki = KINDS.index(kind)
        rnd = self.rnd
        for f in faces:
            f.material_index = ki
            f.smooth = False
            c = color(f) if callable(color) else color
            j = 1.0 + rnd.uniform(-jitter, jitter) if jitter else 1.0
            rgba = (min(1, c[0] * j), min(1, c[1] * j), min(1, c[2] * j), 1.0)
            for lp in f.loops:
                lp[self.col] = rgba

    @staticmethod
    def _faces(verts):
        return list({f for v in verts for f in v.link_faces})

    def box(self, size, loc, color, rot=(0, 0, 0), kind="matte", jitter=0.04, mat=None):
        R = mat.to_4x4() if mat is not None else Euler(rot).to_matrix().to_4x4()
        M = Matrix.Translation(self._stagger(loc)) @ R @ Matrix.Diagonal((size[0], size[1], size[2], 1))
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=M)
        faces = self._faces(r["verts"])
        for f in faces:
            f.normal_update()
        bottom = [f for f in faces if f.normal.z < -0.999] if mat is None and abs(rot[0]) < 1e-6 and abs(rot[1]) < 1e-6 else []
        if bottom:
            bmesh.ops.delete(self.bm, geom=bottom, context="FACES_ONLY")
            faces = [f for f in faces if f.is_valid]
        self._paint(faces, color, kind, jitter)

    def cone(self, r1, r2, h, loc, color, segs=8, rot=(0, 0, 0), kind="matte", jitter=0.04, scale=(1, 1, 1)):
        M = Matrix.Translation(self._stagger(loc)) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal((*scale, 1))
        r = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs,
                                  radius1=r1, radius2=r2, depth=h, matrix=M)
        self._paint(self._faces(r["verts"]), color, kind, jitter)

    def blob(self, radius, loc, color, scale=(1, 1, 1), subdiv=2, kind="matte", seed=0, rough=0.16,
             under=None, flat=0.4, rot_z=0.0, jitter=0.03):
        """Faceted low-poly lump (an icosphere with nudged vertices and a flattened bottom), shaded
        from `under` (faces pointing down) to `color` (faces pointing up), like hand-made low-poly art."""
        rr = random.Random(seed)
        r = bmesh.ops.create_icosphere(self.bm, subdivisions=subdiv, radius=radius, matrix=Matrix.Identity(4))
        verts = r["verts"]
        floor = -flat * radius
        for v in verts:
            v.co *= 1 + rr.uniform(-rough, rough)
            if v.co.z < floor:
                v.co.z = floor + (v.co.z - floor) * 0.25
        M = Matrix.Translation(self._stagger(loc)) @ Euler((0, 0, rot_z)).to_matrix().to_4x4() @ Matrix.Diagonal((*scale, 1))
        bmesh.ops.transform(self.bm, matrix=M, verts=verts)
        faces = self._faces(verts)
        for f in faces:
            f.normal_update()
        under = under or tuple(c * 0.62 for c in color)
        self._paint(faces, lambda f: mix(under, color, 0.5 + 0.5 * f.normal.z), kind, jitter)

    def prism(self, pts, z0, z1, side, top, kind_top="matte", jitter=0.04, kind_side="matte"):
        """Vertical prism from a 2D outline (counter-clockwise)."""
        bm = self.bm
        lo = [bm.verts.new((x, y, z0)) for x, y in pts]
        hi = [bm.verts.new((x, y, z1)) for x, y in pts]
        n = len(pts)
        sides = [bm.faces.new((lo[i], lo[(i + 1) % n], hi[(i + 1) % n], hi[i])) for i in range(n)]
        cap = bm.faces.new(hi)
        self._paint(sides, side, kind_side, jitter)
        self._paint([cap], top, kind_top, jitter * 0.5)

    def loft(self, rings, color, kind="matte", jitter=0.05, cap_top=True):
        """Rings: lists of (x, y, z), same length, bottom to top; quads between them."""
        bm = self.bm
        vs = [[bm.verts.new(p) for p in ring] for ring in rings]
        n = len(rings[0])
        faces = []
        for a, b in zip(vs, vs[1:]):
            for i in range(n):
                faces.append(bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])))
        if cap_top:
            faces.append(bm.faces.new(vs[-1]))
        self._paint(faces, color, kind, jitter)

    def tri(self, pts, color, kind="matte"):
        f = self.bm.faces.new([self.bm.verts.new(p) for p in pts])
        self._paint([f], color, kind, 0)

    def quad(self, pts, color, kind="matte", jitter=0.0):
        f = self.bm.faces.new([self.bm.verts.new(p) for p in pts])
        self._paint([f], color, kind, jitter)

    def finish(self, name):
        me = bpy.data.meshes.new(name)
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        for at_ in list(me.color_attributes):
            if at_.name != "Col":
                me.color_attributes.remove(at_)
        ca = me.color_attributes["Col"]
        me.color_attributes.active_color = ca
        me.color_attributes.render_color_index = me.color_attributes.find("Col")
        print("COLOR ATTRS", [(c.name, c.domain, c.data_type) for c in me.color_attributes])
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        for k in KINDS:
            ob.data.materials.append(make_mat(k))
        return ob

def make_mat(kind):
    mt = bpy.data.materials.get("Theme " + kind)
    if mt:
        return mt
    mt = bpy.data.materials.new("Theme " + kind)
    mt.use_nodes = True
    nt = mt.node_tree
    b = nt.nodes["Principled BSDF"]
    ca = nt.nodes.new("ShaderNodeVertexColor")
    ca.layer_name = "Col"
    nt.links.new(ca.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = {"matte": 0.9, "water": 0.12, "glow": 0.6, "gloss": 0.35, "leaf": 0.85,
                                           "cloth": 0.8, "metal": 0.32, "glass": 0.05, "flame": 0.6}[kind]
    if kind == "metal":
        b.inputs["Metallic"].default_value = 0.85
    if kind == "glass":
        b.inputs["Alpha"].default_value = 0.45
    if kind in ("glow", "flame"):
        nt.links.new(ca.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 1.0 if kind == "glow" else 2.0
    return mt

B = None  # current builder
rnd = random.Random(1)

def jit(c, a=0.08, r=None):
    r = r or rnd
    k = 1 + r.uniform(-a, a)
    return (c[0] * k, c[1] * k, c[2] * k)

def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))

def rot2(dx, dy, a):
    c, s = math.cos(a), math.sin(a)
    return dx * c - dy * s, dx * s + dy * c

def at(x, y, a, dx, dy, z):
    ox, oy = rot2(dx, dy, a)
    return (x + ox, y + oy, z)

CLEAR_X, CLEAR_Y = 7.2, 6.6

def in_clear(x, y, pad=0.0):
    return abs(x) < CLEAR_X + pad and abs(y) < CLEAR_Y + pad

def in_corridor(x, y, pad=0.0):
    return abs(x) < 13 + pad and y > 6.2 - pad

def in_view(x, y, margin=0.0):
    """Inside the fixed themed camera's horizontal view (camera at y = 14.4 looking -Y)."""
    return abs(x) < 0.72 * (14.4 - y) + margin

def free(x, y, pad=0.8):
    return not in_clear(x, y, pad) and not in_corridor(x, y, pad)

# ------------------------------------------------------------------ ground
def ground(base, extent=110, cell=4.0, var=0.06, seed=3):
    r = random.Random(seed)
    n = int(extent * 2 / cell)
    for i in range(n):
        for j in range(n):
            x0 = -extent + i * cell
            y0 = -extent + j * cell
            c = base(x0 + cell / 2, y0 + cell / 2) if callable(base) else base
            c = jit(c, var, r)
            B.quad([(x0, y0, G), (x0 + cell, y0, G), (x0 + cell, y0 + cell, G), (x0, y0 + cell, G)], c)

def grass_tufts(n, rmin, rmax, seed, color=(0.2, 0.45, 0.12)):
    r = random.Random(seed)
    for _ in range(n):
        a = r.uniform(0, TAU); d = r.uniform(rmin, rmax)
        x, y = d * math.cos(a), d * math.sin(a)
        if not free(x, y, 0.3):
            continue
        for k in range(3):
            B.box((0.06, 0.06, r.uniform(0.2, 0.4)), (x + r.uniform(-0.12, 0.12), y + r.uniform(-0.12, 0.12), G + 0.12),
                  jit(color, 0.15, r), rot=(r.uniform(-0.3, 0.3), r.uniform(-0.3, 0.3), 0))

# ------------------------------------------------------------------ props
def _old_palm(x, y, h=None, lean=None, ang=None, s=1.0, r=None):
    r = r or rnd
    h = h or r.uniform(3.6, 5.2) * s
    lean = r.uniform(0.15, 0.45) if lean is None else lean
    ang = r.uniform(0, TAU) if ang is None else ang
    bark = [(0.36, 0.27, 0.17), (0.3, 0.22, 0.14)]
    n = 7
    dirv = V((math.cos(ang), math.sin(ang), 0))
    def pt(t):
        return V((x, y, G)) + dirv * lean * h * t ** 1.7 + V((0, 0, h * t))
    for i in range(n):
        p0, p1 = pt(i / n), pt((i + 1) / n)
        d = p1 - p0
        w = 0.26 * s * (1.12 - 0.25 * i / n)
        q = d.normalized().to_track_quat("Z", "Y").to_matrix()
        B.box((w, w, d.length * 1.08), (p0 + p1) / 2, bark[i % 2], mat=q, jitter=0.05)
    top = pt(1.0)
    B.box((0.3 * s, 0.3 * s, 0.25 * s), top + V((0, 0, 0.05)), (0.3, 0.36, 0.14))
    fronds = 8
    for k in range(fronds):
        a = k * TAU / fronds + r.uniform(-0.15, 0.15)
        el = r.uniform(0.35, 0.65)
        p = top + V((0, 0, 0.08))
        segs = 3
        L = r.uniform(0.62, 0.78) * s
        for sgi in range(segs):
            e = el - sgi * r.uniform(0.42, 0.58)
            dv = V((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
            c = p + dv * L / 2
            q = dv.to_track_quat("Y", "Z").to_matrix()
            w = (0.46 - sgi * 0.1) * s
            green = mix((0.14, 0.42, 0.1), (0.36, 0.5, 0.12), sgi / segs + r.uniform(-0.1, 0.1))
            B.box((w, L, 0.05 * s), c, jit(green, 0.1, r), mat=q, jitter=0.03, kind="leaf")
            p = p + dv * L
    for k in range(4):
        a = k * TAU / 4 + 0.4
        B.box((0.16 * s, 0.16 * s, 0.18 * s), top + V((math.cos(a) * 0.17 * s, math.sin(a) * 0.17 * s, -0.12 * s)),
              (0.3, 0.32, 0.1) if k % 2 else (0.34, 0.24, 0.1))

def _old_tree(x, y, s=1.0, palette=((0.13, 0.36, 0.11), (0.18, 0.43, 0.13), (0.1, 0.3, 0.09)), r=None, trunk_h=1.0):
    r = r or rnd
    th = trunk_h * s
    B.box((0.26 * s, 0.26 * s, th * 1.3), (x, y, G + th * 0.65), (0.32, 0.22, 0.13))
    B.box((0.12 * s, 0.12 * s, 0.6 * s), (x + 0.2 * s, y, G + th * 0.9), (0.32, 0.22, 0.13), rot=(0, 0.6, 0))
    for k in range(r.randint(5, 8)):
        sz = r.uniform(0.7, 1.15) * s
        B.box((sz, sz * r.uniform(0.85, 1.1), sz * 0.75),
              (x + r.uniform(-0.55, 0.55) * s, y + r.uniform(-0.55, 0.55) * s, G + th + 0.45 * s + r.uniform(0, 0.75) * s),
              jit(r.choice(palette), 0.1, r), rot=(0, 0, r.uniform(0, 0.8)), jitter=0.06, kind="leaf")

def _old_bush(x, y, s=1.0, palette=((0.14, 0.38, 0.11), (0.19, 0.44, 0.13)), flowers=None, r=None):
    r = r or rnd
    for k in range(r.randint(2, 4)):
        sz = r.uniform(0.35, 0.6) * s
        B.box((sz, sz, sz * 0.8), (x + r.uniform(-0.3, 0.3) * s, y + r.uniform(-0.3, 0.3) * s, G + sz * 0.4),
              jit(r.choice(palette), 0.1, r), rot=(0, 0, r.uniform(0, 1)), kind="leaf")
    if flowers:
        for k in range(r.randint(3, 6)):
            B.box((0.12, 0.12, 0.12), (x + r.uniform(-0.4, 0.4) * s, y + r.uniform(-0.4, 0.4) * s, G + r.uniform(0.3, 0.55) * s),
                  jit(flowers, 0.1, r), kind="leaf")

def banana(x, y, s=1.0, r=None):
    r = r or rnd
    B.box((0.2 * s, 0.2 * s, 1.3 * s), (x, y, G + 0.65 * s), (0.4, 0.5, 0.2))
    for k in range(6):
        a = k * TAU / 6 + r.uniform(-0.2, 0.2)
        dv = V((math.cos(a) * 0.75, math.sin(a) * 0.75, 0.45)).normalized()
        q = dv.to_track_quat("Y", "Z").to_matrix()
        B.box((0.42 * s, 1.15 * s, 0.04), V((x, y, G + 1.3 * s)) + dv * 0.55 * s, jit((0.3, 0.55, 0.14), 0.12, r), mat=q)

def bamboo(x, y, s=1.0, r=None):
    r = r or rnd
    for k in range(9):
        a = r.uniform(0, TAU); d = r.uniform(0, 0.4) * s
        h = r.uniform(3.0, 4.4) * s
        tilt = r.uniform(0.05, 0.22)
        dv = V((math.cos(a) * tilt, math.sin(a) * tilt, 1)).normalized()
        base = V((x + math.cos(a) * d, y + math.sin(a) * d, G))
        q = dv.to_track_quat("Z", "Y").to_matrix()
        B.box((0.09, 0.09, h), base + dv * h / 2, (0.48, 0.55, 0.22), mat=q, jitter=0.08)
        for j in range(3):
            B.box((0.5 * s, 0.5 * s, 0.25 * s), base + dv * h * (0.65 + j * 0.15), jit((0.25, 0.48, 0.13), 0.1, r))

def nipa_hut(x, y, a=0.0, s=1.0, r=None):
    """Bahay kubo: bamboo stilts, sawali walls, steep nipa hip roof, ladder, awning windows."""
    r = r or rnd
    bamboo_c, wall, wall_dk, thatch = (0.55, 0.45, 0.24), (0.7, 0.58, 0.36), (0.5, 0.4, 0.24), (0.46, 0.36, 0.17)
    W, Dp, fh = 2.0 * s, 1.7 * s, 0.95 * s
    for dx in (-1, 0, 1):
        for dy in (-1, 1):
            B.box((0.13 * s, 0.13 * s, fh), at(x, y, a, dx * W * 0.45, dy * Dp * 0.45, G + fh / 2), bamboo_c, rot=(0, 0, a))
    B.box((W + 0.2 * s, Dp + 0.2 * s, 0.1 * s), at(x, y, a, 0, 0, G + fh), (0.5, 0.4, 0.22), rot=(0, 0, a))
    wh = 1.0 * s
    B.box((W, Dp, wh), at(x, y, a, 0, 0, G + fh + wh / 2), wall, rot=(0, 0, a))
    for k in range(-3, 4):  # sawali weave stripes
        B.box((0.05 * s, Dp + 0.02, wh), at(x, y, a, k * W / 7, 0, G + fh + wh / 2), wall_dk, rot=(0, 0, a), jitter=0.02)
    for dx in (-0.45, 0.45):  # window with awning (tukod)
        B.box((0.55 * s, 0.04, 0.45 * s), at(x, y, a, dx * W, Dp / 2 + 0.01, G + fh + wh * 0.55), (0.08, 0.06, 0.04), rot=(0, 0, a))
        B.box((0.62 * s, 0.05, 0.5 * s), at(x, y, a, dx * W, Dp / 2 + 0.22 * s, G + fh + wh * 0.88), thatch,
              rot=(D(-50), 0, a))
    B.box((0.45 * s, 0.04, 0.75 * s), at(x, y, a, 0, Dp / 2 + 0.01, G + fh + 0.38 * s), (0.22, 0.15, 0.08), rot=(0, 0, a))
    top = G + fh + wh
    B.cone(1.75 * s, 0.25 * s, 1.15 * s, at(x, y, a, 0, 0, top + 0.5 * s), thatch, segs=4, rot=(0, 0, a + D(45)),
           scale=(1.15, 0.95, 1), jitter=0.06)
    B.cone(1.15 * s, 0.05 * s, 0.9 * s, at(x, y, a, 0, 0, top + 1.25 * s), jit(thatch, 0.06), segs=4, rot=(0, 0, a + D(45)),
           scale=(1.15, 0.95, 1))
    for k in range(4):
        B.box((0.5 * s, 0.06, 0.05), at(x, y, a, 0, Dp / 2 + 0.25 * s + k * 0.08 * s, G + 0.15 * s + k * 0.24 * s), bamboo_c, rot=(0, 0, a))
    for dx in (-0.24, 0.24):
        B.box((0.06, 0.06, 1.1 * s), at(x, y, a, dx * s, Dp / 2 + 0.38 * s, G + 0.5 * s), bamboo_c, rot=(D(-18), 0, a))

def carabao(x, y, a=0.0, s=1.0):
    hide, dark = (0.24, 0.23, 0.24), (0.14, 0.13, 0.13)
    B.box((0.55 * s, 1.15 * s, 0.55 * s), at(x, y, a, 0, 0, G + 0.72 * s), hide, rot=(0, 0, a))
    B.box((0.5 * s, 0.5 * s, 0.5 * s), at(x, y, a, 0, -0.35 * s, G + 0.78 * s), jit(hide, 0.05), rot=(0, 0, a))
    for dx in (-0.18, 0.18):
        for dy in (-0.42, 0.42):
            B.box((0.15 * s, 0.15 * s, 0.5 * s), at(x, y, a, dx * s, dy * s, G + 0.25 * s), dark, rot=(0, 0, a))
    B.box((0.34 * s, 0.42 * s, 0.32 * s), at(x, y, a, 0, -0.75 * s, G + 0.72 * s), hide, rot=(D(-20), 0, a))
    B.box((0.24 * s, 0.14 * s, 0.18 * s), at(x, y, a, 0, -0.98 * s, G + 0.62 * s), (0.3, 0.27, 0.27), rot=(0, 0, a))
    for sx in (-1, 1):
        for k in range(3):
            B.box((0.26 * s, 0.09 * s, 0.09 * s),
                  at(x, y, a, sx * (0.25 + k * 0.17) * s, (-0.72 + k * 0.08) * s, G + (0.92 + k * 0.06 - (k == 2) * 0.1) * s),
                  (0.62, 0.58, 0.5), rot=(0, sx * D(15 - k * 25), a + sx * D(k * 25)))
    B.box((0.05 * s, 0.05 * s, 0.45 * s), at(x, y, a, 0, 0.6 * s, G + 0.6 * s), dark, rot=(D(15), 0, a))

def person(x, y, a=0.0, shirt=(0.8, 0.8, 0.75), pants=(0.2, 0.22, 0.35), hat=None, s=0.75):
    skin = (0.62, 0.43, 0.3)
    for dx in (-0.09, 0.09):
        B.box((0.13 * s, 0.13 * s, 0.6 * s), at(x, y, a, dx * s, 0, G + 0.3 * s), pants, rot=(0, 0, a))
    B.box((0.38 * s, 0.22 * s, 0.55 * s), at(x, y, a, 0, 0, G + 0.88 * s), shirt, rot=(0, 0, a))
    for dx in (-0.25, 0.25):
        B.box((0.11 * s, 0.11 * s, 0.5 * s), at(x, y, a, dx * s, 0, G + 0.88 * s), shirt, rot=(0, 0, a))
    B.box((0.26 * s, 0.26 * s, 0.28 * s), at(x, y, a, 0, 0, G + 1.32 * s), skin, rot=(0, 0, a))
    B.box((0.28 * s, 0.28 * s, 0.08 * s), at(x, y, a, 0, 0, G + 1.47 * s), (0.08, 0.06, 0.05), rot=(0, 0, a))
    if hat == "salakot":
        B.cone(0.42 * s, 0.03, 0.22 * s, (x, y, G + 1.58 * s), (0.72, 0.6, 0.34), segs=8)
    elif hat:
        B.box((0.36 * s, 0.36 * s, 0.05 * s), (x, y, G + 1.5 * s), hat, rot=(0, 0, a))

def jeepney(x, y, a=0.0, body=(0.75, 0.12, 0.1), s=1.0):
    chrome, dark, white = (0.78, 0.78, 0.8), (0.07, 0.07, 0.08), (0.95, 0.95, 0.92)
    B.box((1.25 * s, 2.3 * s, 0.95 * s), at(x, y, a, 0, 0.35 * s, G + 0.95 * s), body, rot=(0, 0, a), kind="gloss")
    B.box((1.3 * s, 2.35 * s, 0.1 * s), at(x, y, a, 0, 0.35 * s, G + 1.47 * s), white, rot=(0, 0, a))
    B.box((1.2 * s, 2.25 * s, 0.32 * s), at(x, y, a, 0, 0.35 * s, G + 1.15 * s), dark, rot=(0, 0, a))
    for k in range(5):
        B.box((1.27 * s, 0.08 * s, 0.32 * s), at(x, y, a, 0, (-0.6 + k * 0.48) * s, G + 1.15 * s), body, rot=(0, 0, a))
    for z, c in ((0.72, (0.95, 0.8, 0.1)), (0.6, (0.1, 0.35, 0.75)), (0.5, white)):
        B.box((1.27 * s, 2.32 * s, 0.07 * s), at(x, y, a, 0, 0.35 * s, G + z * s), c, rot=(0, 0, a), kind="gloss")
    B.box((1.15 * s, 1.0 * s, 0.6 * s), at(x, y, a, 0, -1.25 * s, G + 0.68 * s), chrome, rot=(0, 0, a), kind="gloss")
    B.box((1.2 * s, 0.1 * s, 0.55 * s), at(x, y, a, 0, -1.78 * s, G + 0.62 * s), chrome, rot=(0, 0, a), kind="gloss")
    for dx in (-0.42, 0.42):
        B.box((0.2 * s, 0.05, 0.2 * s), at(x, y, a, dx * s, -1.82 * s, G + 0.72 * s), (1.0, 0.97, 0.8), rot=(0, 0, a), kind="glow")
    B.box((1.15 * s, 0.06, 0.4 * s), at(x, y, a, 0, -0.78 * s, G + 1.2 * s), (0.25, 0.35, 0.4), rot=(D(-15), 0, a), kind="water")
    B.box((0.14 * s, 0.3 * s, 0.18 * s), at(x, y, a, 0, -1.55 * s, G + 1.05 * s), chrome, rot=(0, 0, a), kind="gloss")
    for dx in (-0.62, 0.62):
        for dy in (-1.2, 0.95):
            B.cone(0.28 * s, 0.28 * s, 0.22 * s, at(x, y, a, dx * s, dy * s, G + 0.28 * s), dark, segs=10, rot=(0, D(90), a))
    B.box((1.4 * s, 0.4 * s, 0.08 * s), at(x, y, a, 0, -0.35 * s, G + 1.58 * s), (0.85, 0.85, 0.85), rot=(0, 0, a))

def tricycle(x, y, a=0.0, body=(0.15, 0.4, 0.75)):
    dark = (0.06, 0.06, 0.07)
    B.box((0.9, 1.1, 0.9), at(x, y, a, 0.45, 0, G + 0.75), body, rot=(0, 0, a), kind="gloss")
    B.box((0.95, 1.15, 0.08), at(x, y, a, 0.45, 0, G + 1.25), (0.9, 0.9, 0.9), rot=(0, 0, a))
    B.box((0.3, 1.3, 0.5), at(x, y, a, -0.25, 0, G + 0.55), (0.6, 0.1, 0.1), rot=(0, 0, a), kind="gloss")
    for dx, dy in ((0.45, -0.45), (0.45, 0.45), (-0.25, -0.6)):
        B.cone(0.22, 0.22, 0.12, at(x, y, a, dx, dy, G + 0.22), dark, segs=8, rot=(D(90), 0, a))

def road(pts, w=2.6, color=(0.22, 0.22, 0.23), dash=(0.92, 0.88, 0.7)):
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        a = math.atan2(dy, dx)
        B.box((L + 0.02, w, 0.04), ((x0 + x1) / 2, (y0 + y1) / 2, G + 0.02), color, rot=(0, 0, a), jitter=0.02)
        n = int(L / 1.6)
        for k in range(n):
            t = (k + 0.5) / n
            B.box((0.7, 0.1, 0.02), (x0 + dx * t, y0 + dy * t, G + 0.05), dash, rot=(0, 0, a), jitter=0)

def _old_cloud(x, y, z, s=1.0, r=None, color=(0.97, 0.97, 0.99)):
    r = r or rnd
    for k in range(r.randint(5, 8)):
        w = r.uniform(1.2, 2.4) * s
        B.box((w * 1.5, w, w * 0.6), (x + r.uniform(-2, 2) * s, y + r.uniform(-0.8, 0.8) * s, z + r.uniform(-0.25, 0.4) * s),
              jit(color, 0.03, r), jitter=0.02)

def far_ridge(y, x0, x1, h0, h1, color, seed, depth=8.0, step=3.0):
    r = random.Random(seed)
    x = x0
    while x < x1:
        w = r.uniform(step, step * 2.2)
        h = r.uniform(h0, h1)
        B.cone(w, w * 0.25, h, (x, y + r.uniform(-depth / 2, depth / 2), G + h / 2), jit(color, 0.05, r), segs=6,
               rot=(0, 0, r.uniform(0, 1)), scale=(1.4, 0.8, 1))
        x += w * 0.9

def paddy_grid(x0, y0, x1, y1, cell=(3.0, 2.2), seed=5, states=("water", "young", "green", "gold"), skip=None):
    """Rice paddies with dikes. Each plot: flooded mirror, young rows, green rows or golden."""
    r = random.Random(seed)
    dike = (0.38, 0.33, 0.2)
    y = y0
    while y < y1:
        ch = cell[1] * r.uniform(0.8, 1.25)
        x = x0
        while x < x1:
            cw = cell[0] * r.uniform(0.7, 1.4)
            cx, cy = x + cw / 2, y + ch / 2
            if (skip and skip(cx, cy)) or in_clear(cx, cy, 1.0) or not in_view(cx, cy, 12):
                x += cw
                continue
            st = r.choice(states)
            B.box((cw - 0.25, ch - 0.25, 0.04), (cx, cy, G + 0.02), (0.55, 0.72, 0.8) if st == "water" else (0.33, 0.28, 0.17),
                  kind="water" if st == "water" else "matte", jitter=0.03)
            if st != "water":
                col = {"young": (0.42, 0.68, 0.2), "green": (0.22, 0.52, 0.12), "gold": (0.78, 0.66, 0.24)}[st]
                rows = max(2, int((ch - 0.4) / 0.5))
                for k in range(rows):
                    yy = cy - (ch - 0.45) / 2 + k * (ch - 0.45) / max(1, rows - 1)
                    B.box((cw - 0.45, 0.18, 0.2 if st != "young" else 0.12), (cx, yy, G + 0.1), jit(col, 0.08, r), jitter=0.04)
            else:
                for k in range(r.randint(1, 3)):
                    B.box((0.12, 0.12, 0.12), (cx + r.uniform(-cw / 3, cw / 3), cy + r.uniform(-ch / 3, ch / 3), G + 0.06), (0.4, 0.65, 0.2))
            B.box((cw, 0.16, 0.12), (cx, y + 0.03, G + 0.06), dike, jitter=0.05)
            B.box((0.16, ch, 0.12), (x + 0.03, cy, G + 0.06), dike, jitter=0.05)
            x += cw
        y += ch

def scatter(fn, n, rmin, rmax, seed, arc=None, pad=1.0, view=None, cx=0, cy=0):
    r = random.Random(seed)
    placed = tries = 0
    while placed < n and tries < n * 40:
        tries += 1
        a = r.uniform(*(arc or (0, TAU)))
        d = r.uniform(rmin, rmax)
        x, y = cx + d * math.cos(a), cy + d * math.sin(a)
        if not free(x, y, pad):
            continue
        if view is not None and not in_view(x, y, view):
            continue
        fn(x, y, r)
        placed += 1

def lump(x, y, rr, hh, r, color=(0.17, 0.4, 0.12), sx=1.3, segs=16):
    rings = []
    for k in range(6):
        t = k / 5
        q = rr * (1 - t ** 1.6) + 0.4
        rings.append([(x + q * math.cos(i * TAU / segs) * sx, y + q * math.sin(i * TAU / segs), G + hh * t) for i in range(segs)])
    B.loft(rings, lambda f: jit(color, 0.12, r), jitter=0.05)

# ------------------------------------------------------------------ MAYON (Albay)
M_STONE = (0.52, 0.49, 0.44)
M_STONE_LT = (0.64, 0.61, 0.55)
M_STONE_DK = (0.36, 0.34, 0.31)
M_MOSS = (0.3, 0.4, 0.17)
BAMBOO = (0.72, 0.58, 0.3)
BAMBOO_DK = (0.55, 0.42, 0.2)
M_WOOD = (0.42, 0.26, 0.14)

def m_stone(r, base=M_STONE):
    return jit(mix(base, M_STONE_DK if r.random() < 0.5 else M_STONE_LT, r.random() * 0.5), 0.05, r)

def fieldstone_wall(x0, y0, x1, y1, h, thick, r, z=None, moss=0.25):
    """Rough wall of stacked fieldstones in uneven courses, mossy here and there."""
    z = G if z is None else z
    L = math.hypot(x1 - x0, y1 - y0); a = math.atan2(y1 - y0, x1 - x0)
    rows = max(1, round(h / 0.32))
    rh = h / rows
    for row in range(rows):
        t = -0.5 + (r.uniform(0.05, 0.3) if row % 2 else 0)
        pos = 0.0
        while pos < L - 0.05:
            w = min(L - pos, r.uniform(0.38, 0.7))
            cx, cy = x0 + (x1 - x0) * (pos + w / 2) / L, y0 + (y1 - y0) * (pos + w / 2) / L
            c = mix(m_stone(r), M_MOSS, 0.55) if r.random() < moss * (0.3 + row / rows) else m_stone(r)
            B.box((w - 0.04, thick + r.uniform(-0.04, 0.04), rh - 0.03), (cx, cy, z + rh * (row + 0.5)), c, rot=(0, 0, a), jitter=0.03)
            pos += w
    B.box((L, thick * 0.92, h * 0.96), ((x0 + x1) / 2, (y0 + y1) / 2, z + h * 0.48), M_STONE_DK, rot=(0, 0, a), jitter=0)  # mortar core

def m_pillar(x, y, h, w, r, z=None):
    """Square fieldstone post with a dressed capstone."""
    z = G if z is None else z
    rows = max(2, round(h / 0.3))
    for k in range(rows):
        for (dx, dy) in ((-0.25, -0.25), (0.25, -0.25), (-0.25, 0.25), (0.25, 0.25)):
            B.box((w * 0.52, w * 0.52, h / rows - 0.03), (x + dx * w * (1 if k % 2 else 0.95), y + dy * w, z + h / rows * (k + 0.5)),
                  m_stone(r), rot=(0, 0, r.uniform(-0.04, 0.04)), jitter=0.03)
    B.box((w * 0.94, w * 0.94, h), (x, y, z + h / 2), M_STONE_DK, jitter=0)
    B.box((w + 0.18, w + 0.18, 0.16), (x, y, z + h + 0.08), M_STONE_LT)
    B.box((w - 0.05, w - 0.05, 0.1), (x, y, z + h + 0.21), jit(M_STONE, 0.03, r))

def bamboo_pole(p0, p1, rad=0.065, color=BAMBOO):
    d = V(p1) - V(p0)
    q = d.normalized().to_track_quat("Z", "Y").to_matrix()
    mid = (V(p0) + V(p1)) / 2
    B.box((rad * 2, rad * 2, d.length), mid, color, mat=q, jitter=0.06)
    n = max(1, int(d.length / 0.7))
    for k in range(1, n):  # nodes
        B.box((rad * 2.3, rad * 2.3, 0.04), V(p0) + d * (k / n), BAMBOO_DK, mat=q, jitter=0.02)

def bamboo_railing(x0, y0, x1, y1, z, r, h=1.0):
    """Two bamboo rails lashed to short bamboo posts, sitting on a low stone wall."""
    L = math.hypot(x1 - x0, y1 - y0)
    n = max(1, int(L / 0.9))
    for k in range(n + 1):
        t = k / n
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        bamboo_pole((x, y, z), (x, y, z + h), rad=0.06, color=jit(BAMBOO, 0.06, r))
    for hz in (0.45, 0.92):
        bamboo_pole((x0, y0, z + h * hz), (x1, y1, z + h * hz), rad=0.075, color=jit(BAMBOO, 0.05, r))

def m_bench(x, y, a, L=2.6):
    """Plank bench on two chunky legs."""
    for dx in (-0.28, -0.09, 0.09, 0.28):
        B.box((0.17, L, 0.08), at(x, y, a, dx * 1.0, 0, G + 0.5), jit(M_WOOD, 0.06), rot=(0, 0, a), jitter=0.04)
    for dy in (-L / 2 + 0.3, L / 2 - 0.3):
        B.box((0.66, 0.16, 0.46), at(x, y, a, 0, dy, G + 0.23), (0.34, 0.2, 0.1), rot=(0, 0, a))
    B.box((0.08, L - 0.6, 0.08), at(x, y, a, 0, 0, G + 0.2), (0.34, 0.2, 0.1), rot=(0, 0, a))

def heliconia_pot(x, y, r, z=None):
    """Terracotta pot of broad-leafed heliconia with red and orange bracts."""
    z = G if z is None else z
    B.cone(0.38, 0.5, 0.65, (x, y, z + 0.33), (0.62, 0.3, 0.17), segs=10)
    B.cone(0.55, 0.55, 0.1, (x, y, z + 0.66), (0.54, 0.25, 0.14), segs=10)
    for k in range(9):
        a = k * TAU / 9 + r.uniform(-0.2, 0.2)
        el = r.uniform(0.6, 1.1)
        dv = V((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el)))
        q = dv.to_track_quat("Y", "Z").to_matrix()
        L = r.uniform(0.7, 1.1)
        B.box((0.26, L, 0.03), V((x, y, z + 0.7)) + dv * L / 2, jit((0.18, 0.45, 0.13), 0.12, r), mat=q, jitter=0.04, kind="leaf")
    for k in range(6):
        px, py = x + r.uniform(-0.3, 0.3), y + r.uniform(-0.3, 0.3)
        pz = z + r.uniform(1.0, 1.45)
        B.box((0.035, 0.035, pz - z - 0.6), (px, py, (pz + z + 0.6) / 2), (0.22, 0.4, 0.13))
        for j in range(3):
            B.box((0.2, 0.08, 0.1), (px + (0.05 if j % 2 else -0.05), py, pz - j * 0.13),
                  jit(r.choice([(0.88, 0.13, 0.1), (0.95, 0.35, 0.08), (0.85, 0.1, 0.18)]), 0.06, r),
                  rot=(0, D(28 if j % 2 else -28), r.uniform(0, 3)), kind="leaf")

def river(pts, w, r, bank=(0.55, 0.5, 0.36)):
    """Winding stream: sandy banks under clear water, with round joints at the bends."""
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        L = math.hypot(x1 - x0, y1 - y0); a = math.atan2(y1 - y0, x1 - x0)
        B.box((L, w + 0.9, 0.03), ((x0 + x1) / 2, (y0 + y1) / 2, G + 0.015), bank, rot=(0, 0, a), jitter=0.03)
        B.box((L, w, 0.05), ((x0 + x1) / 2, (y0 + y1) / 2, G + 0.035), (0.42, 0.62, 0.66), kind="water", rot=(0, 0, a), jitter=0)
        for k in range(int(L / 2.5)):  # glints
            t = r.random()
            B.box((r.uniform(0.5, 1.2), 0.07, 0.01), (x0 + (x1 - x0) * t + r.uniform(-0.3, 0.3), y0 + (y1 - y0) * t, G + 0.065),
                  (0.75, 0.85, 0.85), kind="water", rot=(0, 0, a), jitter=0)
    for (x, y) in pts[1:-1]:
        B.cone(w / 2 + 0.45, w / 2 + 0.45, 0.03, (x, y, G + 0.015), bank, segs=10)
        B.cone(w / 2, w / 2, 0.05, (x, y, G + 0.036), (0.42, 0.62, 0.66), segs=10, kind="water", jitter=0)

def near_poly(x, y, pts, d):
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        vx, vy = x1 - x0, y1 - y0
        t = max(0, min(1, ((x - x0) * vx + (y - y0) * vy) / (vx * vx + vy * vy)))
        if math.hypot(x - x0 - vx * t, y - y0 - vy * t) < d:
            return True
    return False

def ruin_stone(r):
    return jit(mix((0.47, 0.42, 0.36), (0.6, 0.55, 0.47), r.random()), 0.05, r)

def ruin_wall(x0, y0, x1, y1, profile, thick, r, arches=(), z=None):
    """A broken church wall: columns of coursed stone whose heights follow `profile` (list of
    (t, height)), with arched openings at (t, width, height) and moss along the broken top."""
    z = G if z is None else z
    L = math.hypot(x1 - x0, y1 - y0); a = math.atan2(y1 - y0, x1 - x0)
    step = 0.42
    n = int(L / step)
    def prof(t):
        for (ta, ha), (tb, hb) in zip(profile, profile[1:]):
            if ta <= t <= tb:
                return ha + (hb - ha) * (t - ta) / max(1e-6, tb - ta)
        return profile[-1][1]
    for k in range(n):
        t = (k + 0.5) / n
        h = max(0.3, prof(t) + r.uniform(-0.35, 0.35))
        lo = 0.0
        for (at_, aw, ah) in arches:
            if abs((t - at_) * L) < aw / 2:
                dxa = (t - at_) * L / (aw / 2)
                lo = ah - aw / 2 + (aw / 2) * math.sqrt(max(0, 1 - dxa * dxa))
        cx, cy = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        zz = lo
        rows = 0
        while zz < h - 0.05:
            ch = min(h - zz, r.uniform(0.32, 0.5))
            c = ruin_stone(r)
            if zz + ch > h - 0.5 and r.random() < 0.5:
                c = mix(c, M_MOSS, 0.6)
            B.box((step * 0.98, thick + r.uniform(-0.05, 0.05), ch - 0.02), (cx, cy, z + zz + ch / 2), c, rot=(0, 0, a), jitter=0.02)
            zz += ch
            rows += 1
        if h > lo + 1.2 and r.random() < 0.35:  # a fern or tuft on the broken top
            B.box((0.35, 0.35, 0.25), (cx, cy, z + h + 0.1), jit((0.24, 0.46, 0.15), 0.12, r), rot=(0, 0, r.uniform(0, 1)), kind="leaf")
    for (at_, aw, ah) in arches:  # dark interior seen through each opening
        cx, cy = x0 + (x1 - x0) * at_, y0 + (y1 - y0) * at_
        arch_opening(cx, cy, z, aw * 0.98, ah, a=a, depth=thick * 0.6, color=(0.22, 0.24, 0.16))

def cagsawa_tower(cx, cy, r):
    """The Cagsawa belfry: four tapering stages of weathered stone with arched windows on every
    face, cornices between the stages, and a grassy, mossy crown on the broken top."""
    stages = [(2.6, 2.2), (2.25, 1.7), (1.95, 1.45), (1.6, 1.15)]  # (width, height)
    z = G
    B.box((3.6, 3.6, 0.35), (cx, cy, z + 0.17), M_STONE_DK)
    z += 0.35
    for si, (w, h) in enumerate(stages):
        rows = max(3, round(h / 0.36))
        for k in range(rows):  # coursed ashlar, each course a touch different
            c = ruin_stone(r)
            B.box((w + r.uniform(-0.03, 0.03), w + r.uniform(-0.03, 0.03), h / rows - 0.025), (cx, cy, z + h / rows * (k + 0.5)),
                  c, jitter=0.03)
            if r.random() < 0.5:  # patches of darker stone and moss
                side = r.randint(0, 3); ang = side * math.pi / 2
                ox, oy = rot2(r.uniform(-w / 3, w / 3), w / 2 + 0.01, ang)
                B.box((r.uniform(0.3, 0.7), 0.04, h / rows * 0.8), (cx + ox, cy + oy, z + h / rows * (k + 0.5)),
                      mix(ruin_stone(r), M_MOSS if r.random() < 0.5 else (0.3, 0.28, 0.24), 0.6), rot=(0, 0, ang), jitter=0.04)
        win_w, win_h = (0.75, 1.3) if si == 0 else (0.65 - si * 0.06, 1.15 - si * 0.12)
        for side in range(4):
            ang = side * math.pi / 2
            ox, oy = rot2(0, w / 2 + 0.01, ang)
            arch_opening(cx + ox, cy + oy, z + (h - win_h) / 2, win_w, win_h, a=ang, depth=0.08, color=(0.08, 0.07, 0.06))
            for sgn in (-1, 1):  # jambs
                jx, jy = rot2(sgn * (win_w / 2 + 0.07), w / 2 + 0.03, ang)
                B.box((0.12, 0.06, win_h - win_w / 2), (cx + jx, cy + jy, z + (h - win_h) / 2 + (win_h - win_w / 2) / 2), M_STONE_LT, rot=(0, 0, ang))
        z += h
        B.box((w + 0.28, w + 0.28, 0.18), (cx, cy, z + 0.09), M_STONE_LT, jitter=0.03)  # cornice
        z += 0.18
    # broken, overgrown crown
    for k in range(10):
        sz = r.uniform(0.45, 0.8)
        B.box((sz, sz, sz * 0.7), (cx + r.uniform(-0.7, 0.7), cy + r.uniform(-0.7, 0.7), z + r.uniform(0.1, 0.55)),
              jit(r.choice([(0.27, 0.42, 0.15), (0.34, 0.47, 0.18), (0.22, 0.36, 0.13)]), 0.1, r), rot=(0, 0, r.uniform(0, 1)), kind="leaf")
    B.cone(0.95, 0.25, 1.0, (cx, cy, z + 0.6), (0.3, 0.44, 0.17), segs=8, jitter=0.1)
    B.cone(0.3, 0.05, 0.6, (cx + 0.2, cy, z + 1.35), (0.28, 0.42, 0.16), segs=5)
    for k in range(7):  # vines down the faces
        side = r.randint(0, 3); ang = side * math.pi / 2
        w = stages[0][0]
        ox, oy = rot2(r.uniform(-w / 2.6, w / 2.6), w / 2 + 0.03, ang)
        L = r.uniform(0.8, 2.6)
        B.box((0.16, 0.05, L), (cx + ox, cy + oy, G + 0.35 + L / 2 + r.uniform(0, 1.2)), jit((0.22, 0.38, 0.13), 0.1, r), rot=(0, 0, ang), kind="leaf")
    for (bz, bw) in ((2.2 + 1.7 + 1.45 + 0.35 + 0.54, 0.34), (2.2 + 1.7 + 0.35 + 0.18 + 0.5, 0.3)):  # bronze bells in the upper windows
        B.cone(bw * 0.45, bw, bw * 1.1, (cx, cy, G + bz), (0.55, 0.38, 0.16), segs=10, kind="metal")
        B.box((0.06, 0.06, 0.25), (cx, cy, G + bz + bw * 0.6), (0.1, 0.09, 0.08), kind="metal")

def smoke_plume(x, y, z, r, n=12):
    """Thin white plume rising from the crater and drifting downwind."""
    for k in range(n):
        t = k / (n - 1)
        s = 0.5 + t * 1.6
        px = x + t ** 1.2 * 16.0
        pz = z + 0.4 + t * 2.2
        for j in range(2):
            rr = s * r.uniform(0.7, 1.0)
            B.cone(rr, rr * 0.55, rr * 1.1, (px + r.uniform(-0.4, 0.4) * s, y + r.uniform(-0.5, 0.5), pz + j * 0.4 * s),
                   mix((0.92, 0.9, 0.88), (0.99, 0.97, 0.95), t), segs=6, rot=(0, 0, r.uniform(0, 1)), jitter=0.03)

def mayon_cone(MX, MY, H, R, r):
    """Mayon: a near-perfect concave cone with radial gullies, green skirts, bare grey-brown
    upper slopes, ash streaks and a small summit crater."""
    segs, rings = 48, 30
    gullies = [r.uniform(0, TAU) for _ in range(14)]
    def gully(th):
        g = 0.0
        for gth in gullies:
            d = math.atan2(math.sin(th - gth), math.cos(th - gth))
            g = max(g, math.exp(-(d / 0.04) ** 2))
        return g
    ringpts = []
    for k in range(rings + 1):
        t = k / rings
        z = H * t
        rr = R * (1 - t) ** 1.9 + 1.4 * (1 - t) + 0.8
        ring = []
        for i in range(segs):
            th = i * TAU / segs
            mid = math.sin(math.pi * min(1, t * 1.4)) if t < 0.95 else 0
            rad = rr * (1 - 0.08 * gully(th) * mid) * (1 + 0.01 * math.sin(5 * th + k))
            ring.append((MX + rad * math.cos(th), MY + rad * math.sin(th), G + z))
        ringpts.append(ring)
    def volc_col(f):
        c = f.calc_center_median()
        t = (c.z - G) / H
        th = math.atan2(c.y - MY, c.x - MX)
        lit = 0.5 + 0.5 * math.cos(th - D(60))  # warm low sun from the right
        if t < 0.18:
            base = mix((0.12, 0.32, 0.08), (0.17, 0.37, 0.1), t / 0.18)
        elif t < 0.45:
            base = mix((0.2, 0.38, 0.11), (0.3, 0.3, 0.18), (t - 0.18) / 0.27)
        elif t < 0.78:
            base = mix((0.32, 0.27, 0.24), (0.4, 0.34, 0.32), (t - 0.45) / 0.33)
        else:
            base = mix((0.42, 0.37, 0.35), (0.52, 0.48, 0.46), (t - 0.78) / 0.22)
        g = gully(th)
        if g > 0.25 and 0.1 < t < 0.97:
            base = mix(base, (0.27, 0.24, 0.22) if t > 0.4 else (0.16, 0.32, 0.1), 0.7 * g)
        if 0.4 < t and math.sin(th * 23) > 0.82:
            base = mix(base, (0.7, 0.66, 0.62), 0.3)
        return mix(base, (base[0] * 1.15, base[1] * 1.05, base[2] * 0.95), lit)
    B.loft(ringpts, volc_col, jitter=0.025, cap_top=False)
    top = ringpts[-1]
    inner = [(MX + 0.6 * math.cos(i * TAU / segs), MY + 0.6 * math.sin(i * TAU / segs), G + H - 0.4) for i in range(segs)]
    B.loft([top, inner], (0.33, 0.29, 0.27), jitter=0.04)
    B.cone(0.55, 0.3, 0.12, (MX, MY, G + H - 0.38), (1.0, 0.45, 0.12), segs=10, kind="flame")  # faint glow in the crater
    for k in range(60):  # forest on the lower skirts
        th = r.uniform(0, TAU); d = r.uniform(R * 0.7, R * 1.05)
        x, y = MX + d * math.cos(th), MY + d * math.sin(th)
        if in_view(x, y, 10) and y > MY - R * 0.3:
            tree(x, y, r.uniform(1.4, 2.0), r=r)
    return smoke_plume(MX, MY, G + H, r)

def m_bunting(p0, p1, sag, r, n=None):
    """Banderitas: a string of small coloured fiesta pennants sagging between two points."""
    p0, p1 = V(p0), V(p1)
    L = (p1 - p0).length
    n = n or max(4, int(L / 0.42))
    a = math.atan2(p1.y - p0.y, p1.x - p0.x)
    cols = [(0.86, 0.12, 0.12), (0.98, 0.8, 0.12), (0.1, 0.32, 0.75), (0.95, 0.95, 0.92), (0.2, 0.6, 0.25), (0.95, 0.45, 0.1)]
    prev = None
    for k in range(n + 1):
        t = k / n
        p = p0 + (p1 - p0) * t - V((0, 0, sag * 4 * t * (1 - t)))
        if prev is not None:
            d = p - prev
            q = d.normalized().to_track_quat("Z", "Y").to_matrix()
            B.box((0.025, 0.025, d.length), (p + prev) / 2, (0.85, 0.82, 0.75), mat=q, jitter=0)
        if k < n:
            c = cols[k % len(cols)]
            q = p + (p1 - p0) * (0.5 / n) - V((0, 0, sag * 4 * (t + 0.5 / n) * (1 - t - 0.5 / n)))
            B.cone(0.22, 0.0, 0.38, (q.x, q.y, q.z - 0.19), c, segs=3, rot=(D(180), 0, a), scale=(1, 0.18, 1), kind="cloth", jitter=0.03)
        prev = p

def m_capiz_lamp(x, y, z):
    """Wrought-iron post lamp with a capiz-shell lantern and a live flame inside."""
    iron = (0.08, 0.08, 0.08)
    B.box((0.08, 0.08, 0.7), (x, y, z + 0.35), iron, kind="metal")
    B.box((0.36, 0.36, 0.05), (x, y, z + 0.72), iron, kind="metal")
    B.box((0.3, 0.3, 0.4), (x, y, z + 0.95), (1.0, 0.9, 0.72), kind="glow")
    B.cone(0.06, 0.01, 0.16, (x, y, z + 0.95), (1.0, 0.6, 0.15), segs=5, kind="flame")
    for dx, dy in ((-0.16, -0.16), (0.16, -0.16), (-0.16, 0.16), (0.16, 0.16)):
        B.box((0.04, 0.04, 0.44), (x + dx, y + dy, z + 0.95), iron, kind="metal")
    B.cone(0.3, 0.04, 0.22, (x, y, z + 1.26), iron, segs=4, rot=(0, 0, D(45)), kind="metal")

def m_flag(x, y, h, r):
    """Philippine flag on a white pole: blue over red, white triangle with a golden sun."""
    B.cone(0.06, 0.05, h, (x, y, G + h / 2), (0.92, 0.92, 0.9), segs=6, kind="metal")
    B.cone(0.1, 0.1, 0.1, (x, y, G + h + 0.05), (0.85, 0.7, 0.2), segs=6, kind="metal")
    fx, fz, W, H = x + 0.06, G + h - 0.75, 1.3, 0.65
    B.quad([(fx, y, fz + H / 2), (fx + W, y, fz + H / 2), (fx + W, y, fz + H), (fx, y, fz + H)], (0.05, 0.22, 0.62), kind="cloth")
    B.quad([(fx, y, fz), (fx + W, y, fz), (fx + W, y, fz + H / 2), (fx, y, fz + H / 2)], (0.8, 0.1, 0.12), kind="cloth")
    B.tri([(fx, y - 0.01, fz), (fx + 0.56, y - 0.01, fz + H / 2), (fx, y - 0.01, fz + H)], (0.97, 0.97, 0.95), kind="cloth")
    B.tri([(fx, y + 0.01, fz), (fx, y + 0.01, fz + H), (fx + 0.56, y + 0.01, fz + H / 2)], (0.97, 0.97, 0.95), kind="cloth")
    B.box((0.12, 0.03, 0.12), (fx + 0.2, y - 0.02, fz + H / 2), (0.98, 0.82, 0.15), kind="cloth")

def m_vendor_cart(x, y, a, r):
    """Pili-nut vendor's wooden cart with a striped umbrella, jars and baskets."""
    wood = (0.48, 0.3, 0.16)
    B.box((1.4, 0.8, 0.5), at(x, y, a, 0, 0, G + 0.6), wood, rot=(0, 0, a))
    B.box((1.45, 0.85, 0.06), at(x, y, a, 0, 0, G + 0.88), (0.6, 0.4, 0.22), rot=(0, 0, a))
    for dx in (-0.5, 0.5):
        B.cone(0.3, 0.3, 0.08, at(x, y, a, dx, 0.45, G + 0.3), (0.2, 0.14, 0.08), segs=10, rot=(D(90), 0, a))
    for k in range(5):
        B.cone(0.1, 0.1, 0.22, at(x, y, a, -0.5 + k * 0.25, -0.15, G + 1.02), (0.85, 0.9, 0.9), segs=6, kind="glass")
        B.cone(0.06, 0.06, 0.12, at(x, y, a, -0.5 + k * 0.25, -0.15, G + 1.0), (0.62, 0.42, 0.2), segs=6)
    B.cone(0.22, 0.28, 0.16, at(x, y, a, 0.35, 0.18, G + 0.99), (0.66, 0.52, 0.28), segs=8)
    B.box((0.06, 0.06, 1.5), at(x, y, a, 0, 0, G + 1.6), (0.75, 0.75, 0.72), kind="metal")
    for k in range(8):  # umbrella panels, alternating colours
        th = k * TAU / 8 + a
        c = (0.88, 0.15, 0.12) if k % 2 else (0.96, 0.93, 0.85)
        p0 = (x, y, G + 2.45)
        p1 = (x + 1.05 * math.cos(th), y + 1.05 * math.sin(th), G + 2.05)
        p2 = (x + 1.05 * math.cos(th + TAU / 8), y + 1.05 * math.sin(th + TAU / 8), G + 2.05)
        B.tri([p0, p1, p2], c, kind="cloth")
        B.tri([p0, p2, p1], c, kind="cloth")

def m_egret(x, y, a, r):
    """White cattle egret standing in a paddy."""
    w = (0.96, 0.95, 0.9)
    B.box((0.16, 0.34, 0.18), at(x, y, a, 0, 0, G + 0.42), w, rot=(D(-15), 0, a))
    B.box((0.06, 0.06, 0.22), at(x, y, a, 0, -0.18, G + 0.6), w, rot=(D(25), 0, a))
    B.box((0.09, 0.12, 0.08), at(x, y, a, 0, -0.24, G + 0.72), w, rot=(0, 0, a))
    B.box((0.03, 0.14, 0.03), at(x, y, a, 0, -0.34, G + 0.71), (0.95, 0.75, 0.15), rot=(0, 0, a))
    for dx in (-0.04, 0.04):
        B.box((0.025, 0.025, 0.34), at(x, y, a, dx, 0.02, G + 0.17), (0.2, 0.2, 0.18), rot=(0, 0, a))

def m_footbridge(x, y, a, L=3.2):
    """Bamboo footbridge across a stream."""
    for k in range(7):
        B.box((L, 0.1, 0.08), at(x, y, a, 0, -0.3 + k * 0.1, G + 0.32), jit(BAMBOO, 0.06), rot=(0, 0, a), jitter=0.03)
    for dx in (-L / 2 + 0.2, L / 2 - 0.2):
        for dy in (-0.35, 0.35):
            B.box((0.08, 0.08, 1.2), at(x, y, a, dx, dy, G + 0.6), BAMBOO_DK, rot=(0, 0, a))
    for dy in (-0.35, 0.35):
        B.box((L, 0.07, 0.07), at(x, y, a, 0, dy, G + 1.1), BAMBOO, rot=(0, 0, a))

def m_weeds(x, y, r, n=4, z=None):
    z = G if z is None else z
    for k in range(n):
        B.box((0.05, 0.05, r.uniform(0.15, 0.35)), (x + r.uniform(-0.15, 0.15), y + r.uniform(-0.15, 0.15), z + 0.1),
              jit((0.3, 0.5, 0.16), 0.15, r), rot=(r.uniform(-0.35, 0.35), r.uniform(-0.35, 0.35), 0), kind="leaf")

def theme_mayon():
    """Golden-hour Albay: the board set into a stone terrace with bamboo railings, fieldstone
    posts, benches and potted heliconias; beyond, a path down to the Cagsawa ruins (the belfry and
    broken church walls), people strolling, rice paddies and winding streams, nipa huts, coconut
    palms, and the perfect cone of Mayon trailing a wisp of smoke."""
    r = random.Random(11)
    def grass(x, y):
        if y < -50:
            return (0.3, 0.46, 0.18)
        return mix((0.34, 0.52, 0.18), (0.28, 0.48, 0.15), (math.sin(x * 0.21) * math.cos(y * 0.17) + 1) / 2)
    ground(grass, var=0.05, extent=110)
    # ---- the terrace: flagstones around the inlaid board, mortar showing between them
    TX, TY0, TY1 = 9.4, -9.6, 9.2
    B.box((TX * 2, TY1 - TY0, 0.004), (0, (TY0 + TY1) / 2, G + 0.002), (0.3, 0.28, 0.25), jitter=0)
    cobbles(-TX, TY0, TX, TY1, r, size=1.1, base=(0.47, 0.46, 0.43), z=0.006)
    for (w, d, x, y) in ((10.3, 0.42, 0, 4.24), (10.3, 0.42, 0, -4.24), (0.42, 8.9, 4.74, 0), (0.42, 8.9, -4.74, 0)):
        B.box((w, d, 0.01), (x, y, G + 0.008), (0.3, 0.27, 0.23), jitter=0)  # dark stone kerb framing the board
    for k in range(40):  # a few cracked or mossy flags and grass in the joints
        x, y = r.uniform(-TX, TX), r.uniform(TY0, TY1)
        if abs(x) < 5.2 and abs(y) < 4.7:
            continue
        B.box((r.uniform(0.15, 0.4), r.uniform(0.15, 0.4), 0.02), (x, y, G + 0.012), jit((0.3, 0.45, 0.16), 0.15, r))
    # ---- side railings: fieldstone posts, low stone wall, bamboo rails
    for sx in (-1, 1):
        x = sx * (TX + 0.25)
        posts = [9.0, 4.4, -0.2, -4.8, -9.4]
        fieldstone_wall(x, posts[0], x, posts[-1], 0.55, 0.62, r)
        for py in posts:
            m_pillar(x, py, 1.55, 0.86, r)
        for p0, p1 in zip(posts, posts[1:]):
            bamboo_railing(x, p0 - 0.48, x, p1 + 0.48, G + 0.55, r)
        m_bench(sx * 7.3, 1.4, 0, L=2.8)
        heliconia_pot(sx * 7.9, -8.3, r)
        heliconia_pot(sx * 8.1, 6.6, r)
    # ---- far wall with a gap where the path leads down to the ruins
    for sx in (-1, 1):
        fieldstone_wall(sx * 1.9, TY0 - 0.1, sx * (TX + 0.25), TY0 - 0.1, 0.95, 0.75, r)
        m_pillar(sx * 1.9, TY0 - 0.1, 1.45, 0.95, r)
    for k in range(3):  # steps down off the terrace
        B.box((3.0, 0.55, 0.12), (0, TY0 - 0.35 - k * 0.55, G + 0.06 - k * 0.0), jit(M_STONE_LT, 0.04, r))
    # ---- stone path from the terrace to the ruins, then fanning into the park
    path = [(0, -11.0), (0.6, -14.0), (-0.4, -17.5), (-2.5, -20.0)]
    for (x0, y0), (x1, y1) in zip(path, path[1:]):
        L = math.hypot(x1 - x0, y1 - y0); a = math.atan2(y1 - y0, x1 - x0)
        B.box((L + 0.4, 2.2, 0.02), ((x0 + x1) / 2, (y0 + y1) / 2, G + 0.01), (0.58, 0.52, 0.42), rot=(0, 0, a), jitter=0.02)
        for k in range(int(L / 0.7)):
            t = (k + 0.5) / int(L / 0.7)
            B.box((r.uniform(0.5, 0.8), r.uniform(0.4, 0.6), 0.02), (x0 + (x1 - x0) * t + r.uniform(-0.6, 0.6), y0 + (y1 - y0) * t, G + 0.022),
                  jit((0.66, 0.61, 0.52), 0.06, r))
    # ---- Cagsawa ruins park: belfry on the left, broken church walls to the right, low walls
    B.box((30, 15, 0.03), (2, -24.5, G + 0.008), (0.38, 0.55, 0.2), jitter=0.02)  # mown lawn
    cagsawa_tower(-8.0, -24.0, r)
    ruin_wall(-1.5, -26.0, 4.5, -26.0, [(0, 0.8), (0.25, 2.6), (0.45, 3.2), (0.6, 2.2), (1, 1.0)], 0.7, r, arches=[(0.42, 1.2, 2.2)])
    ruin_wall(6.5, -27.5, 14.5, -27.5, [(0, 1.4), (0.2, 3.8), (0.35, 4.6), (0.5, 4.2), (0.65, 3.9), (0.8, 2.4), (1, 1.6)], 0.8, r,
              arches=[(0.42, 1.8, 3.2), (0.78, 1.0, 1.8)])
    ruin_wall(6.5, -27.5, 6.5, -33.0, [(0, 2.4), (0.5, 1.6), (1, 0.7)], 0.7, r)
    ruin_wall(14.5, -27.5, 14.5, -32.0, [(0, 1.6), (0.6, 1.0), (1, 0.5)], 0.7, r)
    for k in range(22):  # fallen blocks
        x = r.choice([r.uniform(-2, 5), r.uniform(6, 15)]); y = r.uniform(-25.2, -31.5)
        B.box((r.uniform(0.3, 0.7), r.uniform(0.3, 0.6), r.uniform(0.2, 0.45)), (x, y, G + 0.15), ruin_stone(r), rot=(0, 0, r.uniform(0, 1)))
    fieldstone_wall(-15, -18.5, -4.5, -18.5, 0.75, 0.6, r)  # low walls of the park
    fieldstone_wall(3.5, -18.5, 17, -18.5, 0.75, 0.6, r)
    for x in (-4.5, 3.5):
        m_pillar(x, -18.5, 1.1, 0.7, r)
    for (x, y, a, sh, hat) in ((-1.6, -21.5, 0.3, (0.9, 0.88, 0.82), None), (-1.0, -21.9, 2.8, (0.82, 0.3, 0.28), None),
                               (2.0, -23.0, 1.2, (0.3, 0.45, 0.75), None), (-5.2, -22.0, -0.5, (0.95, 0.8, 0.3), None),
                               (9.8, -25.0, 0.2, (0.88, 0.88, 0.85), (0.9, 0.9, 0.88)), (10.6, -25.4, 3.0, (0.45, 0.65, 0.4), None),
                               (-9.8, -21.5, 1.6, (0.75, 0.25, 0.4), None), (0.6, -16.0, 0.0, (0.95, 0.95, 0.9), "salakot")):
        person(x, y, a, shirt=sh, hat=hat, s=0.7)
    for (x, y) in ((-11, -20.5), (-4.0, -27.5), (16.5, -24.5), (5.5, -21)):
        bush(x, y, 1.3, flowers=(0.9, 0.25, 0.45), r=r)
    for (x, y, s_) in ((-12.5, -28.5, 1.5), (-15.5, -24.5, 1.3), (19.5, -30.0, 1.5), (17.5, -22.0, 1.2)):
        tree(x, y, s_, r=r)
    # ---- streams winding through the fields
    left = [(-13.5, -2.0), (-14.5, -6.5), (-18.0, -10.5), (-17.0, -15.0), (-22.0, -19.0), (-30.0, -21.0), (-38.0, -27.0), (-52.0, -30.0)]
    right = [(13.5, 3.0), (15.5, -2.5), (19.5, -6.5), (18.5, -12.0), (24.0, -16.0), (32.0, -18.5), (40.0, -25.0), (56.0, -28.0)]
    river(left, 1.6, r)
    river(right, 1.8, r)
    def busy(x, y):
        return (abs(x - 2) < 19 and -36 < y < -8.0) or near_poly(x, y, left, 2.2) or near_poly(x, y, right, 2.4)
    paddy_grid(-58, -46, 58, -9.5, cell=(4.2, 3.0), seed=21, states=("water", "young", "green", "green", "young"), skip=busy)
    paddy_grid(-40, -9.5, -12.5, 8, seed=22, states=("young", "green", "water"), skip=busy)
    paddy_grid(12.5, -9.5, 40, 8, seed=23, states=("young", "green", "water"), skip=busy)
    for (x, y, a) in ((-24, -13.0, 0.6), (27, -11.0, 2.2), (-33, -33, -0.4)):
        carabao(x, y, a, s=0.9)
    for (x, y, a, sh) in ((-22.5, -12.5, 0.4, (0.85, 0.85, 0.8)), (25.5, -10.0, 1.0, (0.2, 0.35, 0.7)), (-31, -32, 0.2, (0.6, 0.15, 0.15)),
                          (30, -30, 2.0, (0.9, 0.85, 0.75))):
        person(x, y, a, shirt=sh, hat="salakot")
    for (x, y, a) in ((-28, -36, 0.3), (-40, -14, 0.2), (30, -38, -0.2), (44, -12, 0.4), (-15.5, -38, 0.1)):
        nipa_hut(x, y, a, 1.0, r=r)
        banana(x + 2.2, y + 0.8, 1.0, r=r)
    # ---- tree lines and palms
    for k in range(80):  # band of trees and palms at the foot of the volcano, low in front of it
        x = r.uniform(-70, 70); y = r.uniform(-54, -44)
        if not in_view(x, y, 8):
            continue
        if r.random() < 0.3:
            palm(x, y, r=r, s=r.uniform(0.9, 1.15))
        else:
            tree(x, y, r.uniform(0.9, 1.3) if abs(x - 8) < 22 else r.uniform(1.1, 1.6), r=r)
    for k in range(18):  # palms dotting the fields
        x = r.uniform(-50, 50); y = r.uniform(-40, -10)
        if busy(x, y) or not in_view(x, y, 6):
            continue
        palm(x, y, r=r, s=r.uniform(1.0, 1.25))
    for (x, y, lean, ang, s_) in ((-12.0, 4.0, 0.3, D(10), 1.55), (-11.2, -4.5, 0.2, D(-20), 1.35), (12.2, 5.0, 0.32, D(170), 1.6),
                                  (11.4, -3.6, 0.22, D(200), 1.4), (-12.5, -11.5, 0.2, D(60), 1.3), (13.0, -12.5, 0.25, D(110), 1.35),
                                  (-17.5, 9.0, 0.3, 0, 1.4),
                                  (17.0, 9.5, 0.3, D(180), 1.4)):
        palm(x, y, lean=lean, ang=ang, s=s_, r=r)
    for k in range(40):  # tropical undergrowth outside the railings
        sx = r.choice([-1, 1]); x = sx * r.uniform(10.3, 15); y = r.uniform(-10, 12)
        if near_poly(x, y, left if sx < 0 else right, 1.6):
            continue
        if r.random() < 0.3:
            banana(x, y, r.uniform(0.8, 1.1), r=r)
        else:
            bush(x, y, r.uniform(1.0, 1.6), palette=((0.12, 0.36, 0.1), (0.2, 0.46, 0.13), (0.16, 0.42, 0.12)), r=r)
    scatter(lambda x, y, rr: tree(x, y, rr.uniform(1.3, 2.0), r=rr), 14, 16, 40, 41, arc=(0, math.pi))  # behind the camera
    scatter(lambda x, y, rr: palm(x, y, r=rr, s=1.2), 6, 16, 40, 42, arc=(0, math.pi))
    # ---- fiesta touches, lamps, a flag, a vendor, egrets, footbridges and weeds
    for sx in (-1, 1):
        x = sx * (TX + 0.25)
        for py in (4.4, -4.8):
            m_capiz_lamp(x, py, G + 1.81)
        for p0, p1 in ((9.0, 4.4), (4.4, -0.2), (-0.2, -4.8), (-4.8, -9.4)):
            m_bunting((x, p0, G + 2.0), (x, p1, G + 2.0), 0.35, r)
        m_bunting((x, TY0 - 0.1, G + 2.0), (sx * 1.9, TY0 - 0.1, G + 1.9), 0.45, r)
    m_bunting((-1.9, TY0 - 0.1, G + 1.9), (1.9, TY0 - 0.1, G + 1.9), 0.3, r)
    m_flag(4.8, -18.0, 5.2, r)
    m_vendor_cart(-3.4, -13.4, D(15), r)
    person(-2.4, -12.4, D(200), shirt=(0.95, 0.9, 0.78), hat="salakot", s=0.7)
    m_footbridge(-17.6, -12.8, D(8))
    m_footbridge(19.0, -9.2, D(-12))
    for k in range(16):
        x = r.choice([-1, 1]) * r.uniform(13, 42); y = r.uniform(-42, -9)
        if near_poly(x, y, left, 1.5) or near_poly(x, y, right, 1.5) or not in_view(x, y, 4):
            continue
        m_egret(x, y, r.uniform(0, TAU), r)
    for k in range(70):  # weeds in the joints along the walls and the kerb
        side = r.random()
        if side < 0.4:
            x, y = r.choice([-1, 1]) * r.uniform(TX - 0.3, TX - 0.05), r.uniform(TY0, TY1)
        elif side < 0.7:
            x, y = r.uniform(-TX, TX), TY0 + r.uniform(0.05, 0.3)
        else:
            x, y = r.choice([-1, 1]) * r.uniform(4.95, 5.2), r.uniform(-4.4, 4.4)
        m_weeds(x, y, r, n=3)
    for k in range(40):  # lawn tufts around the ruins
        m_weeds(r.uniform(-14, 17), r.uniform(-33, -19), r, n=3)
    for (x, y, s_) in ((-12.8, -16.5, 1.0), (14.0, -20.5, 1.3), (-4.6, -33.5, 1.1), (21.5, -26.0, 0.9)):  # lahar boulders
        B.cone(0.9 * s_, 0.5 * s_, 0.9 * s_, (x, y, G + 0.4 * s_), (0.26, 0.25, 0.24), segs=6, rot=(0, 0, r.uniform(0, 1)), jitter=0.08)
    # ---- the volcano and the hills
    mayon_cone(24.0, -62.0, 11.5, 28.0, r)
    for (hx, hy, hr, hh) in ((-40, -66, 16, 5.5), (-24, -62, 9, 3.4), (-58, -70, 14, 4.2), (50, -66, 12, 4.0)):
        lump(hx, hy, hr, hh, r, color=(0.27, 0.45, 0.18))
    far_ridge(-100, -130, 130, 4, 8, (0.5, 0.55, 0.6), 7, step=7)
    for (x, y, z, s_) in ((-28, -80, 16, 2.0), (-50, -74, 13, 1.5), (-6, -92, 20, 1.6), (34, -88, 19, 1.8), (54, -76, 14, 1.4)):
        lowpoly_cloud(x, y, z, s_, r)
    # Laid out as seen from the player's seat (screen right = +x); the game turns the scenery
    # half a turn, which would swap left and right, so the build mirrors it back.
    return dict(sky="#92bfe2", fog="#f2d4ae", sun="#ffcf8c", fill=0.6, skyLight="#ffecd2", hideTable=True, mirror=True,
                board=dict(light="#e3d5b3", dark="#a48a63", line="#f6f0e2", corner="#d9a73c"))

# ------------------------------------------------------------------ CHOCOLATE HILLS (Bohol)
# The board is set into the plank floor of a hilltop viewing deck (bamboo railings, a nipa
# pavilion, a coin binocular, a tarsier on a post). Below, a green valley full of hills.
BH_WOOD = (0.34, 0.2, 0.1)
BH_WOOD_LT = (0.4, 0.25, 0.13)
BH_WOOD_DK = (0.27, 0.16, 0.08)
BH_BAMBOO = (0.62, 0.5, 0.25)
BH_BAMBOO_DK = (0.42, 0.33, 0.15)
BH_THATCH = (0.72, 0.46, 0.16)
BH_THATCH_DK = (0.48, 0.32, 0.13)
BH_DECK_X, BH_DECK_Y0, BH_DECK_Y1 = 11.6, -11.4, 15.0
BH_VALLEY = GROUND - 6.5          # valley floor, below the hilltop deck
BH_MOUND_C = (BH_DECK_Y0 + BH_DECK_Y1) / 2
BH_MOUND_TOP = (BH_DECK_X + 0.6, (BH_DECK_Y1 - BH_DECK_Y0) / 2 + 0.6)
BH_MOUND_BOT = (BH_DECK_X + 12.0, (BH_DECK_Y1 - BH_DECK_Y0) / 2 + 10.0)

def bh_dome(x, y, R, H, r, palette, base_green=(0.2, 0.36, 0.1), segs=12, rings=6):
    """A Chocolate Hill: a faceted haystack dome, grass-green at the foot, sun-baked brown above."""
    pts = []
    wob = [r.uniform(0.92, 1.08) for _ in range(segs)]
    for k in range(rings + 1):
        t = k / rings
        rr = R * math.cos(t * math.pi / 2) ** 0.85 + 0.12 * (1 - t)
        z = H * math.sin(t * math.pi / 2) ** 1.15
        pts.append([(x + rr * wob[i] * math.cos(i * TAU / segs + k * 0.13),
                     y + rr * wob[i] * math.sin(i * TAU / segs + k * 0.13), G + z) for i in range(segs)])
    tone = r.choice(palette)
    def col(f):
        t = (f.calc_center_median().z - G) / H
        if t < 0.1:
            return jit(base_green, 0.1, r)
        if t < 0.22:
            return jit(mix(base_green, tone, 0.6), 0.08, r)
        return jit(mix(tone, (tone[0] * 1.2, tone[1] * 1.14, tone[2] * 1.05), t), 0.06, r)
    B.loft(pts, col, jitter=0.04)

def bh_tarsier(x, y, z, S, a=0.0):
    """Bohol's big-eyed tarsier, hugging a post at height z, facing direction a (0 = toward the camera)."""
    def P(dx, dy, dz):
        return at(x, y, a, dx * S, dy * S, z + dz * S)
    def bx(size, d, c, rot=(0, 0, 0)):
        B.box((size[0] * S, size[1] * S, size[2] * S), P(*d), c, rot=(rot[0], rot[1], a + rot[2]))
    fur, fur2, eye = (0.5, 0.34, 0.2), (0.44, 0.3, 0.17), (0.8, 0.55, 0.14)
    bx((0.62, 0.55, 0.85), (0, 0.32, 0.0), fur)                     # body
    bx((0.86, 0.72, 0.72), (0, 0.36, 0.72), fur2)                   # head
    for sx in (-1, 1):
        for rad, dy, c in ((0.25, 0.73, (0.95, 0.9, 0.78)), (0.2, 0.76, eye), (0.1, 0.79, (0.03, 0.02, 0.02))):
            B.cone(rad * S, rad * S, 0.05 * S, P(sx * 0.21, dy, 0.75), c, segs=12, rot=(D(90), 0, a))
        B.cone(0.035 * S, 0.035 * S, 0.05 * S, P(sx * 0.17, 0.82, 0.8), (1, 1, 1), segs=6, rot=(D(90), 0, a))
        bx((0.3, 0.08, 0.36), (sx * 0.47, 0.34, 1.15), fur, rot=(0, sx * D(25), 0))      # ears
        bx((0.18, 0.05, 0.24), (sx * 0.47, 0.38, 1.15), (0.66, 0.46, 0.38), rot=(0, sx * D(25), 0))
        bx((0.12, 0.42, 0.12), (sx * 0.24, 0.1, 0.2), fur, rot=(D(30), 0, 0))           # arms round the post
        bx((0.14, 0.12, 0.2), (sx * 0.17, -0.12, 0.38), (0.62, 0.48, 0.36))
        bx((0.14, 0.4, 0.14), (sx * 0.26, 0.15, -0.45), fur, rot=(D(-25), 0, 0))       # legs
    bx((0.1, 0.06, 0.06), (0, 0.74, 0.5), (0.26, 0.15, 0.1))           # nose
    bx((0.06, 0.06, 1.2), (0.05, 0.42, -1.0), (0.36, 0.28, 0.2), rot=(D(10), 0, 0))     # tail

def bh_bamboo_post(x, y, h, w=0.2, z=None):
    z = G if z is None else z
    B.box((w, w, h), (x, y, z + h / 2), BH_BAMBOO, jitter=0.06)
    for k in range(1, int(h / 0.55)):
        B.box((w + 0.04, w + 0.04, 0.05), (x, y, z + k * 0.55), BH_BAMBOO_DK, jitter=0.02)
    B.box((w + 0.05, w + 0.05, 0.06), (x, y, z + h), BH_BAMBOO_DK)

def bh_bamboo_rail(x0, y0, x1, y1, r, h=1.15, step=2.4):
    L = math.hypot(x1 - x0, y1 - y0); a = math.atan2(y1 - y0, x1 - x0)
    n = max(1, round(L / step))
    for k in range(n + 1):
        t = k / n
        bh_bamboo_post(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, h + 0.12)
    for hz, w in ((h, 0.16), (h * 0.55, 0.12)):
        B.box((L, w, w), ((x0 + x1) / 2, (y0 + y1) / 2, G + hz), jit(BH_BAMBOO, 0.05, r), rot=(0, 0, a), jitter=0.05)
        for k in range(int(L / 1.4)):  # nodes along the poles
            t = (k + 0.5) / int(L / 1.4)
            B.box((0.05, w + 0.04, w + 0.04), (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, G + hz), BH_BAMBOO_DK, rot=(0, 0, a), jitter=0)

def bh_stone_pillar(x, y, h=1.6):
    for k in range(4):
        B.box((0.86, 0.86, h / 4 - 0.02), (x, y, G + h / 8 + k * h / 4), jit((0.42, 0.4, 0.36), 0.08), rot=(0, 0, (k % 2) * 0.06))
    B.box((1.0, 1.0, 0.14), (x, y, G + h + 0.07), (0.5, 0.48, 0.44))

def bh_plank_deck(r):
    """Plank floor running toward the view, staggered butt joints, dark gaps, a fascia beam round it."""
    B.box((2 * BH_DECK_X, BH_DECK_Y1 - BH_DECK_Y0, 0.3), (0, BH_MOUND_C, G - 0.15), (0.12, 0.07, 0.04), jitter=0)
    w = 0.44
    x = -BH_DECK_X
    col = 0
    while x < BH_DECK_X - 0.01:
        y = BH_DECK_Y0 + (col % 3) * 1.3 - 1.3 * (col % 3 > 0)
        tone = jit(r.choice([BH_WOOD, BH_WOOD_LT, (0.37, 0.22, 0.11), (0.3, 0.18, 0.09)]), 0.05, r)
        while y < BH_DECK_Y1 - 0.01:
            L = r.uniform(3.2, 4.6)
            ya, yb = max(BH_DECK_Y0, y + 0.03), min(BH_DECK_Y1, y + L - 0.03)
            c = jit(tone, 0.06, r)
            B.quad([(x + 0.025, ya, G + 0.004), (x + w - 0.025, ya, G + 0.004), (x + w - 0.025, yb, G + 0.004), (x + 0.025, yb, G + 0.004)], c)
            for yy in (ya + 0.12, yb - 0.12):  # nail heads
                B.quad([(x + 0.1, yy - 0.03, G + 0.006), (x + 0.16, yy - 0.03, G + 0.006), (x + 0.16, yy + 0.03, G + 0.006), (x + 0.1, yy + 0.03, G + 0.006)], (0.12, 0.1, 0.08))
            y += L
        x += w
        col += 1
    for (sx, sy, cx, cy) in ((2 * BH_DECK_X + 0.5, 0.35, 0, BH_DECK_Y0 - 0.1), (0.35, BH_DECK_Y1 - BH_DECK_Y0, -BH_DECK_X - 0.1, BH_MOUND_C),
                             (0.35, BH_DECK_Y1 - BH_DECK_Y0, BH_DECK_X + 0.1, BH_MOUND_C)):
        B.box((sx, sy, 0.55), (cx, cy, G - 0.22), BH_WOOD_DK, jitter=0.03)
    for k in range(9):  # posts under the far edge, down the slope
        x = -BH_DECK_X + k * BH_DECK_X * 2 / 8
        B.box((0.3, 0.3, 3.4), (x, BH_DECK_Y0 + 0.2, G - 1.9), BH_WOOD_DK)

def bh_bench(x, y, a, r):
    for d in (-1.0, 1.0):
        B.box((0.12, 0.42, 0.42), at(x, y, a, d, 0, G + 0.21), BH_WOOD_DK, rot=(0, 0, a))
    B.box((2.6, 0.5, 0.1), at(x, y, a, 0, 0, G + 0.46), jit(BH_WOOD_LT, 0.05, r), rot=(0, 0, a))
    B.box((2.6, 0.08, 0.36), at(x, y, a, 0, -0.26, G + 0.75), jit(BH_WOOD, 0.05, r), rot=(D(-12), 0, a))

def bh_plant_pot(x, y, r, s=1.0):
    B.cone(0.34 * s, 0.46 * s, 0.62 * s, (x, y, G + 0.31 * s), (0.62, 0.3, 0.17), segs=10)
    B.cone(0.5 * s, 0.5 * s, 0.09 * s, (x, y, G + 0.62 * s), (0.52, 0.25, 0.14), segs=10)
    for k in range(9):
        ang = k * TAU / 9 + r.uniform(-0.2, 0.2)
        dv = V((math.cos(ang) * 0.7, math.sin(ang) * 0.7, r.uniform(0.6, 1.1))).normalized()
        q = dv.to_track_quat("Y", "Z").to_matrix()
        B.box((0.2 * s, 0.85 * s, 0.03), V((x, y, G + 0.7 * s)) + dv * 0.4 * s, jit((0.2, 0.46, 0.13), 0.12, r), mat=q, kind=bh_kind("leaf"))

def bh_binocular(x, y):
    """Coin-operated viewer on a post, lenses toward the hills."""
    steel, dark = (0.5, 0.53, 0.56), (0.08, 0.08, 0.09)
    B.cone(0.4, 0.45, 0.14, (x, y, G + 0.07), steel, segs=10)
    B.cone(0.12, 0.12, 1.3, (x, y, G + 0.75), steel, segs=8)
    B.box((0.75, 0.46, 0.42), (x, y, G + 1.55), steel, kind=bh_kind("metal"))
    B.box((0.3, 0.3, 0.32), (x, y + 0.05, G + 1.25), (0.42, 0.45, 0.48))
    for dx in (-0.18, 0.18):
        B.cone(0.15, 0.15, 0.35, (x + dx, y - 0.38, G + 1.58), steel, segs=10, rot=(D(90), 0, 0), kind=bh_kind("metal"))
        B.cone(0.11, 0.11, 0.04, (x + dx, y - 0.56, G + 1.58), (0.25, 0.38, 0.5), segs=10, rot=(D(90), 0, 0), kind=bh_kind("glass"))
        B.cone(0.08, 0.08, 0.14, (x + dx, y + 0.28, G + 1.6), dark, segs=8, rot=(D(90), 0, 0))
    B.box((0.8, 0.5, 0.08), (x, y, G + 1.8), steel)

def bh_pavilion(x, y, r):
    """Nipa-roofed viewing pavilion with a bench and table."""
    W, Dp, H = 4.4, 4.0, 2.6
    B.box((W + 0.4, Dp + 0.4, 0.22), (x, y, G + 0.11), jit(BH_WOOD_LT, 0.04, r))
    for dx in (-1, 1):
        for dy in (-1, 1):
            B.box((0.26, 0.26, H), (x + dx * W / 2, y + dy * Dp / 2, G + 0.22 + H / 2), BH_WOOD_DK)
    for (x0, y0, x1, y1) in ((x - W / 2, y - Dp / 2, x + W / 2, y - Dp / 2), (x + W / 2, y - Dp / 2, x + W / 2, y + Dp / 2),
                             (x - W / 2, y - Dp / 2, x - W / 2, y + Dp / 2 - 1.4)):
        L = math.hypot(x1 - x0, y1 - y0); a = math.atan2(y1 - y0, x1 - x0)
        for hz in (0.65, 1.1):
            B.box((L, 0.1, 0.1), ((x0 + x1) / 2, (y0 + y1) / 2, G + 0.22 + hz), BH_WOOD, rot=(0, 0, a))
        for k in range(1, int(L / 0.32)):
            t = k / int(L / 0.32)
            B.box((0.06, 0.06, 0.45), (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, G + 0.22 + 0.87), BH_WOOD, rot=(0, 0, a))
    B.box((W - 0.5, 0.5, 0.1), (x, y - Dp / 2 + 0.45, G + 0.7), BH_WOOD_LT)          # bench along the back
    B.box((W - 0.5, 0.08, 0.5), (x, y - Dp / 2 + 0.2, G + 0.98), BH_WOOD)
    B.box((1.6, 1.0, 0.1), (x, y + 0.2, G + 0.95), BH_WOOD_LT)                       # table
    B.box((0.16, 0.16, 0.72), (x, y + 0.2, G + 0.58), BH_WOOD_DK)
    top = G + 0.22 + H
    for dx in (-1, 1):
        B.box((W + 0.3, 0.18, 0.18), (x, y + dx * Dp / 2, top), BH_WOOD_DK)
        B.box((0.18, Dp + 0.3, 0.18), (x + dx * W / 2, y, top), BH_WOOD_DK)
    B.cone(4.3, 0.5, 2.0, (x, y, top + 0.97), BH_THATCH, segs=4, rot=(0, 0, D(45)), scale=(1.06, 0.96, 1), jitter=0.05)
    B.cone(4.45, 4.3, 0.18, (x, y, top - 0.1), BH_THATCH_DK, segs=4, rot=(0, 0, D(45)), scale=(1.06, 0.96, 1))
    B.cone(0.9, 0.05, 0.9, (x, y, top + 2.3), jit(BH_THATCH, 0.05, r), segs=4, rot=(0, 0, D(45)))
    for k in range(40):  # ragged thatch fringe
        ang = k * TAU / 40
        R = min(3.05 / max(abs(math.cos(ang)), abs(math.sin(ang))), 3.6)
        B.box((0.5, 0.08, r.uniform(0.25, 0.42)), (x + R * math.cos(ang) * 1.02, y + R * math.sin(ang) * 0.92, top - 0.3),
              jit(BH_THATCH, 0.1, r), rot=(0, 0, ang + D(90)))

def bh_mound_s(x, y):
    """Where (x, y) sits on the hilltop slope: 0 at the deck edge, 1 at the valley floor (superellipse)."""
    lo, hi = 0.0, 1.0
    if ((abs(x) / BH_MOUND_TOP[0]) ** 4 + (abs(y - BH_MOUND_C) / BH_MOUND_TOP[1]) ** 4) < 1:
        return -1.0
    for _ in range(30):
        s = (lo + hi) / 2
        hx = BH_MOUND_TOP[0] + (BH_MOUND_BOT[0] - BH_MOUND_TOP[0]) * s
        hy = BH_MOUND_TOP[1] + (BH_MOUND_BOT[1] - BH_MOUND_TOP[1]) * s
        if (abs(x) / hx) ** 4 + (abs(y - BH_MOUND_C) / hy) ** 4 > 1:
            lo = s
        else:
            hi = s
    return min(1.0, hi) if hi < 1.0 else 2.0

def bh_mound_z(s):
    s = max(0.0, min(1.0, s))
    return GROUND - 0.3 - (GROUND - 0.3 - BH_VALLEY) * (1 - (1 - s) ** 2.2) ** 0.8 if s < 1 else BH_VALLEY

def bh_hilltop_mound(r):
    rings = []
    segs = 48
    for k in range(9):
        s = k / 8
        hx = BH_MOUND_TOP[0] + (BH_MOUND_BOT[0] - BH_MOUND_TOP[0]) * s
        hy = BH_MOUND_TOP[1] + (BH_MOUND_BOT[1] - BH_MOUND_TOP[1]) * s
        ring = []
        for i in range(segs):
            t = i * TAU / segs
            c, sn = math.cos(t), math.sin(t)
            ex = math.copysign(abs(c) ** 0.5, c); ey = math.copysign(abs(sn) ** 0.5, sn)
            wob = 1 + (0.04 * math.sin(i * 1.7 + k) if 0 < k < 8 else 0)
            ring.append((ex * hx * wob, BH_MOUND_C + ey * hy * wob, bh_mound_z(s) - (0.02 if k == 8 else 0)))
        rings.append(ring)
    B.loft(rings, lambda f: jit(mix((0.2, 0.38, 0.1), (0.26, 0.42, 0.12), r.random()), 0.08, r), jitter=0.04)

def bh_kind(kind):
    """Material kind if this build of the shared builder has it, else plain matte."""
    return kind if kind in KINDS else "matte"

BH_RIVER = [(-80, -52), (-50, -46), (-30, -50), (-12, -47), (4, -52), (20, -50), (34, -58), (60, -64), (90, -70)]

def bh_river_dist(x, y):
    best = 1e9
    for (x0, y0), (x1, y1) in zip(BH_RIVER, BH_RIVER[1:]):
        dx, dy = x1 - x0, y1 - y0
        u = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(x - x0 - dx * u, y - y0 - dy * u))
    return best

def bh_river(r):
    """Slow green river winding across the valley, sandy banks, a few reeds."""
    for (x0, y0), (x1, y1) in zip(BH_RIVER, BH_RIVER[1:]):
        L = math.hypot(x1 - x0, y1 - y0); a = math.atan2(y1 - y0, x1 - x0)
        c = ((x0 + x1) / 2, (y0 + y1) / 2)
        B.box((L + 0.6, 4.2, 0.03), (c[0], c[1], G + 0.015), (0.5, 0.44, 0.3), rot=(0, 0, a), jitter=0.03)
        B.box((L + 0.6, 2.8, 0.03), (c[0], c[1], G + 0.05), (0.16, 0.34, 0.32), rot=(0, 0, a), kind="water", jitter=0.02)
    for (x, y) in BH_RIVER[1:-1]:
        B.cone(2.1, 2.1, 0.03, (x, y, G + 0.015), (0.5, 0.44, 0.3), segs=10)
        B.cone(1.4, 1.4, 0.03, (x, y, G + 0.051), (0.16, 0.34, 0.32), segs=10, kind="water")
    for k in range(60):
        seg = r.randrange(len(BH_RIVER) - 1)
        (x0, y0), (x1, y1) = BH_RIVER[seg], BH_RIVER[seg + 1]
        u = r.random(); a = math.atan2(y1 - y0, x1 - x0) + math.pi / 2
        side = r.choice([-1, 1]) * r.uniform(1.5, 2.0)
        x, y = x0 + (x1 - x0) * u + math.cos(a) * side, y0 + (y1 - y0) * u + math.sin(a) * side
        for j in range(3):
            B.box((0.06, 0.06, r.uniform(0.5, 0.9)), (x + r.uniform(-0.2, 0.2), y + r.uniform(-0.2, 0.2), G + 0.35),
                  jit((0.36, 0.5, 0.18), 0.12, r), rot=(r.uniform(-0.25, 0.25), r.uniform(-0.25, 0.25), 0), kind=bh_kind("leaf"))

def bh_bamboo_bridge(x, y, a):
    for k in range(-5, 6):
        B.box((0.36, 3.2, 0.08), at(x, y, a, k * 0.38, 0, G + 0.42), jit(BH_BAMBOO, 0.06), rot=(0, 0, a))
    for sy in (-1.5, 1.5):
        B.box((4.4, 0.1, 0.1), at(x, y, a, 0, sy, G + 1.0), BH_BAMBOO, rot=(0, 0, a))
        for k in (-2, 0, 2):
            B.box((0.12, 0.12, 0.9), at(x, y, a, k, sy, G + 0.5), BH_BAMBOO_DK, rot=(0, 0, a))

def bh_capiz_lantern(x, y, z, s=1.0):
    """Hanging capiz-shell lantern: warm pearly glow in a dark frame."""
    B.box((0.03, 0.03, 0.35 * s), (x, y, z + 0.32 * s), (0.08, 0.06, 0.04))
    B.cone(0.24 * s, 0.24 * s, 0.34 * s, (x, y, z), (1.0, 0.86, 0.62), segs=6, kind="glow")
    B.cone(0.28 * s, 0.05 * s, 0.14 * s, (x, y, z + 0.24 * s), (0.25, 0.16, 0.08), segs=6)
    B.cone(0.05 * s, 0.26 * s, 0.1 * s, (x, y, z - 0.22 * s), (0.25, 0.16, 0.08), segs=6)

def bh_banderitas(p0, p1, r, sag=0.5, n=None):
    """Fiesta bunting: a string of little triangle flags hung between two points."""
    p0, p1 = V(p0), V(p1)
    L = (p1 - p0).length
    n = n or int(L / 0.55)
    d = (p1 - p0).normalized()
    side = V((-d.y, d.x, 0)).normalized() if abs(d.z) < 0.99 else V((1, 0, 0))
    cols = [(0.85, 0.12, 0.12), (0.98, 0.8, 0.12), (0.1, 0.3, 0.75), (0.95, 0.95, 0.92), (0.2, 0.6, 0.25)]
    prev = p0
    for k in range(1, n + 1):
        u = k / n
        p = p0 + (p1 - p0) * u - V((0, 0, sag * 4 * u * (1 - u)))
        seg = p - prev
        q = seg.normalized().to_track_quat("X", "Z").to_matrix()
        B.box((seg.length, 0.02, 0.02), (prev + p) / 2, (0.85, 0.82, 0.72), mat=q, jitter=0)
        if k < n:
            c = cols[k % len(cols)]
            w = 0.22
            B.tri([tuple(p - seg.normalized() * w), tuple(p + seg.normalized() * w), tuple(p - V((0, 0, 0.38)) + side * 0.01)],
                  jit(c, 0.06, r), kind=bh_kind("cloth"))
            B.tri([tuple(p + seg.normalized() * w), tuple(p - seg.normalized() * w), tuple(p - V((0, 0, 0.38)) - side * 0.01)],
                  jit(c, 0.06, r), kind=bh_kind("cloth"))
        prev = p

def bh_ph_flag(x, y, h=5.2):
    """Philippine flag on a white pole: blue over red, white hoist triangle with the golden sun."""
    B.box((0.12, 0.12, h), (x, y, G + h / 2), (0.92, 0.92, 0.9), kind=bh_kind("metal"))
    B.cone(0.1, 0.1, 0.1, (x, y, G + h + 0.05), (0.85, 0.7, 0.2), segs=8, kind=bh_kind("metal"))
    W, H = 1.9, 0.95
    z0 = G + h - 0.1 - H
    for z1, z2, c in ((z0 + H / 2, z0 + H, (0.05, 0.2, 0.6)), (z0, z0 + H / 2, (0.78, 0.08, 0.12))):
        for sgn in (1, -1):
            B.quad([(x - 0.06, y + 0.012 * sgn, z1), (x - 0.06 - W, y + 0.012 * sgn, z1), (x - 0.06 - W, y + 0.012 * sgn, z2),
                    (x - 0.06, y + 0.012 * sgn, z2)][::sgn], c, kind=bh_kind("cloth"))
    for sgn in (1, -1):
        B.tri([(x - 0.06, y + 0.02 * sgn, z0), (x - 0.06, y + 0.02 * sgn, z0 + H), (x - 0.06 - H * 0.87, y + 0.02 * sgn, z0 + H / 2)][::sgn],
              (0.96, 0.96, 0.94), kind=bh_kind("cloth"))
        B.cone(0.11, 0.11, 0.02, (x - 0.06 - H * 0.3, y + 0.03 * sgn, z0 + H / 2), (0.98, 0.8, 0.15), segs=8, rot=(D(90), 0, 0), kind=bh_kind("cloth"))

def bh_bird(x, y, z, s, a):
    for sx in (-1, 1):
        B.box((0.7 * s, 0.12 * s, 0.05 * s), at(x, y, a, sx * 0.3 * s, 0, z), (0.12, 0.1, 0.1), rot=(0, sx * D(20), a), jitter=0)

def theme_chocolate():
    """Golden-morning Chocolate Hills from a hilltop viewing deck: the board set into the planks, bamboo
    railings, a nipa pavilion, a coin binocular and a tarsier on a post; below, a green valley of
    brown haystack hills, forest, farms, a winding road and huts, with blue ridges far off."""
    global G
    r = random.Random(12)
    G0 = GROUND
    # ---- the deck (ground level = board level)
    bh_plank_deck(r)
    bh_bamboo_rail(-BH_DECK_X, BH_DECK_Y0 + 0.25, BH_DECK_X, BH_DECK_Y0 + 0.25, r)
    for sx in (-1, 1):
        bh_bamboo_rail(sx * BH_DECK_X, BH_DECK_Y0 + 0.25, sx * BH_DECK_X, 6.0, r)
        bh_stone_pillar(sx * BH_DECK_X, BH_DECK_Y0 + 0.25)
        bh_stone_pillar(sx * BH_DECK_X, 2.0)
        bh_stone_pillar(sx * BH_DECK_X, 6.0)
        bh_bench(sx * (BH_DECK_X - 1.1), 1.2, D(90) * -sx, r)
    bh_pavilion(7.9, -8.6, r)
    bh_binocular(-1.8, BH_DECK_Y0 + 1.0)
    for (x, y, s_) in ((-9.8, BH_DECK_Y0 + 0.9, 1.1), (2.6, BH_DECK_Y0 + 0.9, 1.0), (-BH_DECK_X + 0.8, -4.2, 1.0),
                       (BH_DECK_X - 0.8, -4.6, 1.0), (BH_DECK_X - 0.8, 5.0, 0.9), (-BH_DECK_X + 0.8, 4.8, 0.9)):
        bh_plant_pot(x, y, r, s_)
    bh_bamboo_post(-6.6, BH_DECK_Y0 + 0.25, 3.4, w=0.3)
    bh_tarsier(-6.6, BH_DECK_Y0 + 0.5, G0 + 2.25, 0.62, D(10))
    bh_bamboo_post(-BH_DECK_X, BH_DECK_Y0 + 0.25, 3.4, w=0.3)
    top = G0 + 0.22 + 2.6
    bh_banderitas((-BH_DECK_X, BH_DECK_Y0 + 0.25, G0 + 3.3), (-6.6, BH_DECK_Y0 + 0.25, G0 + 3.3), r, sag=0.45)
    bh_banderitas((-6.6, BH_DECK_Y0 + 0.25, G0 + 3.3), (7.9 - 2.2, -8.6 + 2.0, top), r, sag=0.7)
    for dx in (-1, 1):
        for dy in (-1, 1):
            bh_capiz_lantern(7.9 + dx * 1.4, -8.6 + dy * 1.2, top - 0.45)
    for (x, y) in ((-BH_DECK_X, 2.0), (BH_DECK_X, 2.0), (-BH_DECK_X, BH_DECK_Y0 + 0.25)):
        bh_capiz_lantern(x, y, G0 + 1.95, 1.1)
    bh_ph_flag(BH_DECK_X - 0.2, BH_DECK_Y0 + 0.4)
    for (x, a, sh) in ((-3.6, 0.0, (0.85, 0.25, 0.25)), (-4.4, 0.3, (0.95, 0.85, 0.3)), (3.8, -0.2, (0.3, 0.5, 0.8))):
        person(x, BH_DECK_Y0 + 1.1, a, shirt=sh, s=0.75)
    # ---- the hill under the deck, with trees and bushes on its slopes
    bh_hilltop_mound(r)
    placed = 0
    for _ in range(900):
        if placed >= 70:
            break
        x = r.uniform(-BH_MOUND_BOT[0], BH_MOUND_BOT[0]); y = r.uniform(BH_MOUND_C - BH_MOUND_BOT[1], BH_MOUND_C + BH_MOUND_BOT[1])
        s = bh_mound_s(x, y)
        if not (0.08 < s < 0.95) or (y > 6 and abs(x) < 15):
            continue
        G = bh_mound_z(s)
        if y < BH_DECK_Y0 and abs(x) < BH_DECK_X + 2:
            tree(x, y, r.uniform(0.9, 1.3), r=r, trunk_h=0.9)
        elif r.random() < 0.15:
            palm(x, y, s=r.uniform(0.9, 1.2), r=r)
        else:
            tree(x, y, r.uniform(1.1, 1.7), r=r, trunk_h=1.0)
        placed += 1
    for (x, y) in ((-14.0, 4.0), (14.2, 3.0), (-13.4, -8.5), (13.8, -6.0)):
        G = bh_mound_z(bh_mound_s(x, y))
        palm(x, y, h=r.uniform(6.5, 7.5), lean=0.25, ang=D(180) if x < 0 else 0.0, r=r, s=1.3)
    for (x, y) in ((-13.0, 9.0), (13.0, 8.5), (-12.6, -2.0), (12.8, -10.5), (-12.8, -11.6)):
        G = bh_mound_z(bh_mound_s(x, y))
        bush(x, y, 2.2, r=r)
    # ---- the valley
    G = BH_VALLEY
    ground(lambda x, y: mix((0.22, 0.4, 0.11), (0.28, 0.45, 0.13), 0.5 + 0.5 * math.sin(x * 0.07 + y * 0.05)), extent=125, cell=6.0, var=0.07)
    browns = [(0.36, 0.19, 0.06), (0.42, 0.23, 0.08), (0.34, 0.2, 0.07), (0.46, 0.27, 0.1), (0.39, 0.22, 0.08)]
    hills = []
    tries = 0
    while len(hills) < 78 and tries < 12000:
        tries += 1
        y = -r.uniform(14, 118)
        x = r.uniform(-1, 1) * (0.72 * (14.4 - y) + 18)
        R = r.uniform(2.4, 3.8) * (1 + (-y) / 90)
        if (x / (BH_MOUND_BOT[0] + R)) ** 2 + ((y - BH_MOUND_C) / (BH_MOUND_BOT[1] + R)) ** 2 < 1:
            continue
        if bh_river_dist(x, y) < R + 2.2:
            continue
        if any((x - hx) ** 2 + (y - hy) ** 2 < (R + hr) ** 2 * 1.5 for hx, hy, hr in hills):
            continue
        hills.append((x, y, R))
    for x, y, R in hills:
        bh_dome(x, y, R, R * r.uniform(0.85, 1.05), r, browns)
    def near_hill(x, y, pad=0.4):
        return any((x - hx) ** 2 + (y - hy) ** 2 < (hr + pad) ** 2 for hx, hy, hr in hills)
    def off_mound(x, y):
        return (x / (BH_MOUND_BOT[0] + 0.5)) ** 2 + ((y - BH_MOUND_C) / (BH_MOUND_BOT[1] + 0.5)) ** 2 > 1
    # winding dirt road and farm plots
    road_pts = [(-60, -30), (-34, -27), (-20, -33), (-8, -30), (2, -38), (14, -36), (22, -46), (12, -58), (18, -72), (8, -95)]
    road(road_pts, w=1.6, color=(0.6, 0.46, 0.3), dash=(0.6, 0.46, 0.3))
    paddy_grid(-30, -42, 30, -26, seed=22, cell=(3.4, 2.4), states=("young", "green", "gold", "green"),
               skip=lambda x, y: near_hill(x, y, 1.2) or not off_mound(x, y) or abs(y + 33) > 6)
    for (x, y, a) in ((-30, -24.5, 0.2), (-26.5, -25.5, -0.3), (6.0, -33.0, 0.1), (19.5, -40.5, -0.4), (-14, -36, 0.3)):
        if not near_hill(x, y, 1.6):
            nipa_hut(x, y, a, 1.0, r=r)
    carabao(-22, -30, 1.2, 0.9)
    carabao(9.0, -44.0, -0.6, 0.85)
    bh_river(r)
    bh_bamboo_bridge(18.3, -50.3, math.atan2(-12, -10) + D(90))
    tricycle(-12.0, -31.6, D(10))
    for (x, y) in ((-26.0, -28.6), (-7.5, -32.0), (5.0, -35.0)):
        person(x, y, r.uniform(0, TAU), shirt=jit(r.choice([(0.9, 0.9, 0.85), (0.8, 0.3, 0.25), (0.3, 0.45, 0.75)]), 0.1, r), hat="salakot", s=0.8)
    # forest between the hills
    placed = 0
    for _ in range(4000):
        if placed >= 150:
            break
        y = -r.uniform(12, 70)
        x = r.uniform(-1, 1) * (0.72 * (14.4 - y) + 10)
        if not off_mound(x, y) or near_hill(x, y, 0.3) or bh_river_dist(x, y) < 2.4 or abs(y + 33) < 5 and abs(x) < 28:
            continue
        if r.random() < 0.08:
            palm(x, y, s=r.uniform(0.8, 1.1), r=r)
        else:
            tree(x, y, r.uniform(0.8, 1.3), r=r, trunk_h=0.7)
        placed += 1
    for (fy, h0, h1, c, sd) in ((-130, 7, 12, (0.36, 0.46, 0.44), 31), (-116, 4, 7, (0.27, 0.4, 0.27), 32)):
        rr = random.Random(sd)
        x = -150
        while x < 150:  # rolling blue-green ridges on the horizon
            w = rr.uniform(12, 22)
            B.cone(w, w * 0.35, rr.uniform(h0, h1), (x, fy + rr.uniform(-5, 5), G + h0 / 2), jit(c, 0.04, rr), segs=8, scale=(1.6, 0.7, 1))
            x += w * 1.1
    G = G0
    for (x, y, z, s_) in ((-34, -88, 16, 1.9), (-6, -100, 20, 1.5), (22, -92, 15, 2.0), (46, -80, 18, 1.6), (-56, -76, 14, 1.4)):
        lowpoly_cloud(x, y, z, s_, r)
    for k in range(9):
        bh_bird(r.uniform(-30, 30), r.uniform(-60, -28), r.uniform(7, 12), r.uniform(0.6, 0.9), r.uniform(-0.5, 0.5))
    # Laid out as seen from the player's seat (screen right = +x); the build mirrors it for the game.
    return dict(sky="#8fbfe0", fog="#ece8d0", sun="#ffe0b4", fill=0.6, skyLight="#fff0d8", hideTable=True, mirror=True,
                board=dict(light="#ecc994", dark="#b27c4a", line="#fbefd2", corner="#e0b23a"))

# ------------------------------------------------------------------ BANAUE (Ifugao)
def terraced_mountain(cx, cy, R, steps, dz, seed, stretch=(1.0, 1.0)):
    """Stacked terraces whose outlines follow wavy contour lines. Each level: stone/mud wall,
    a dike rim, then a paddy (flooded mirror, young green, ripe green) on top."""
    r = random.Random(seed)
    harm = [(r.uniform(0.08, 0.17), r.randint(2, 6), r.uniform(0, TAU)) for _ in range(4)]
    segs = 48
    wall_c = [(0.26, 0.4, 0.16), (0.3, 0.44, 0.18), (0.36, 0.34, 0.24), (0.22, 0.36, 0.14)]
    last = None
    for k in range(steps):
        t = k / steps
        rr = R * (1 - t) ** 0.85 + 0.8
        pts = []
        for i in range(segs):
            th = i * TAU / segs
            q = rr * (1 + sum(a * math.sin(n * th + p + t * 1.3) for a, n, p in harm))
            pts.append((cx + q * math.cos(th) * stretch[0], cy + q * math.sin(th) * stretch[1]))
        last = pts
        z0, z1 = G + k * dz, G + (k + 1) * dz
        top_k = r.random()
        if k >= steps - 3:
            top, kind = (0.13, 0.32, 0.1), "matte"
        elif top_k < 0.38:
            top, kind = (0.6, 0.76, 0.82), "water"
        elif top_k < 0.75:
            top, kind = (0.3, 0.58, 0.15), "matte"
        else:
            top, kind = (0.45, 0.66, 0.2), "matte"
        if kind == "water":
            B.prism(pts, z0, z1 + 0.04, lambda f: jit(r.choice(wall_c), 0.08, r), (0.3, 0.42, 0.16), jitter=0.05)
            inner = [(cx + (x - cx) * 0.965, cy + (y - cy) * 0.965) for x, y in pts]
            B.prism(inner, z1 + 0.04, z1 + 0.05, top, top, kind_top="water", kind_side="water")
        else:
            B.prism(pts, z0, z1, lambda f: jit(r.choice(wall_c), 0.08, r), top, kind_top=kind, jitter=0.05)
            if k < steps - 3:  # rice rows following the contour
                inner = [(cx + (x - cx) * 0.93, cy + (y - cy) * 0.93) for x, y in pts]
                B.prism(inner, z1, z1 + 0.06, jit(top, 0.1, r), jit(top, 0.12, r), jitter=0.05)
    topz = G + steps * dz
    xs = [p[0] for p in last]; ys = [p[1] for p in last]
    for k in range(int((max(xs) - min(xs)) * 2) + 4):  # forest cap
        tx = r.uniform(min(xs) + 0.5, max(xs) - 0.5); ty = r.uniform(min(ys) + 0.5, max(ys) - 0.5)
        B.box((1.1, 1.1, 0.9), (tx, ty, topz + 0.45), jit((0.1, 0.28, 0.09), 0.15, r))
        B.box((0.7, 0.7, 0.6), (tx + 0.2, ty, topz + 1.1), jit((0.13, 0.33, 0.1), 0.15, r))
    return topz

def ifugao_house(x, y, a=0.0, s=1.0):
    wood, wood_dk, thatch = (0.3, 0.2, 0.12), (0.2, 0.13, 0.08), (0.5, 0.4, 0.2)
    for dx in (-0.55, 0.55):
        for dy in (-0.55, 0.55):
            B.box((0.2 * s, 0.2 * s, 1.5 * s), at(x, y, a, dx * s, dy * s, G + 0.75 * s), wood_dk, rot=(0, 0, a))
            B.cone(0.28 * s, 0.28 * s, 0.07 * s, at(x, y, a, dx * s, dy * s, G + 1.2 * s), (0.25, 0.17, 0.1), segs=10)
    B.box((1.6 * s, 1.6 * s, 0.12 * s), (x, y, G + 1.55 * s), wood, rot=(0, 0, a))
    B.cone(0.9 * s, 1.18 * s, 0.75 * s, (x, y, G + 1.98 * s), wood, segs=4, rot=(0, 0, a + D(45)))
    B.box((0.35 * s, 0.05, 0.5 * s), at(x, y, a, 0, 0.82 * s, G + 1.95 * s), (0.06, 0.04, 0.03), rot=(D(-14), 0, a))
    B.cone(1.6 * s, 0.05, 2.5 * s, (x, y, G + 3.55 * s), jit(thatch, 0.06), segs=4, rot=(0, 0, a + D(45)), jitter=0.05)
    B.cone(1.62 * s, 1.5 * s, 0.25 * s, (x, y, G + 2.4 * s), (0.42, 0.33, 0.16), segs=4, rot=(0, 0, a + D(45)))
    for k in range(4):
        B.box((0.4 * s, 0.05, 0.05), at(x, y, a, 0, 1.0 * s + k * 0.1 * s, G + 0.3 * s + k * 0.33 * s), wood, rot=(0, 0, a))
    for dx in (-0.18, 0.18):
        B.box((0.06, 0.06, 1.6 * s), at(x, y, a, dx * s, 1.15 * s, G + 0.8 * s), wood, rot=(D(-15), 0, a))

def theme_banaue():
    r = random.Random(13)
    ground(lambda x, y: (0.24, 0.44, 0.15))
    mts = [(-16, -34, 15, 22, 0.42, 1, (1.2, 0.9)), (8, -46, 18, 26, 0.42, 2, (1.3, 0.9)),
           (30, -30, 13, 20, 0.42, 3, (1.0, 1.1)), (-36, -16, 12, 18, 0.42, 4, (0.9, 1.2)),
           (34, -8, 10, 14, 0.42, 5, (0.9, 1.3)), (-30, -48, 14, 22, 0.42, 6, (1.2, 0.9))]
    for cx, cy, R, st, dz, sd, stc in mts:
        terraced_mountain(cx, cy, R, st, dz, sd, stc)
    far_ridge(-80, -120, 120, 8, 13, (0.2, 0.36, 0.26), 31, step=9)
    far_ridge(-105, -140, 140, 11, 17, (0.36, 0.5, 0.5), 32, step=11)
    terraced_mountain(-14, -14, 5.5, 4, 0.32, 41, (1.4, 0.7))
    terraced_mountain(15, -15, 6, 4, 0.32, 42, (1.3, 0.7))
    for k in range(40):  # stream across the valley floor
        t = k / 40
        x = -50 + t * 100
        y = -9.5 - 2.0 * math.sin(t * 7) - 1.0
        B.box((2.8, 1.2, 0.06), (x, y, G + 0.03), (0.42, 0.6, 0.65), kind="water", jitter=0.03, rot=(0, 0, 0.25 * math.cos(t * 7)))
        if k % 2:
            B.box((0.4, 0.3, 0.25), (x + r.uniform(-1, 1), y + r.uniform(-0.6, 0.6), G + 0.1), (0.5, 0.5, 0.48))
    by = -10.5  # hanging footbridge
    for sx in (-1, 1):
        B.box((0.15, 0.15, 1.6), (-2 + sx * 0.7, by - 1.8, G + 0.8), (0.3, 0.2, 0.12))
        B.box((0.15, 0.15, 1.6), (-2 + sx * 0.7, by + 1.8, G + 0.8), (0.3, 0.2, 0.12))
    for k in range(12):
        B.box((1.2, 0.22, 0.05), (-2, by - 1.65 + k * 0.3, G + 0.55 - 0.25 * math.sin(k / 11 * math.pi)), (0.55, 0.42, 0.22))
    for (x, y, a) in ((-5.5, -22.5, 0.2), (-2.5, -24.5, -0.1), (1.5, -23.0, 0.05), (4.5, -25.5, -0.2), (-8.0, -26, 0.3)):
        ifugao_house(x, y, a, 1.0)
    B.box((15, 6, 0.08), (-1.5, -24, G + 0.04), (0.38, 0.33, 0.2))
    for (x, y) in ((-6, -20), (3, -20.5), (6, -22)):
        person(x, y, r.uniform(0, 6), shirt=(0.62, 0.1, 0.1), pants=(0.1, 0.1, 0.12), s=0.7)
    for k in range(16):
        B.box((0.8, 0.5, 0.15), (-0.5 + 0.1 * math.sin(k), -12.8 - k * 0.55, G + 0.08 + k * 0.03), (0.5, 0.47, 0.42))
    for (x, y, z, s) in ((-18, -40, 5.2, 1.4), (12, -50, 6.5, 1.6), (30, -34, 4.5, 1.2), (-36, -22, 4.0, 1.1), (-4, -58, 9, 1.8)):
        cloud(x, y, z, s=s, r=r, color=(0.93, 0.95, 0.96))
    scatter(lambda x, y, rr: tree(x, y, rr.uniform(0.9, 1.4), palette=((0.1, 0.3, 0.1), (0.14, 0.36, 0.12)), r=rr), 30, 8, 28, 51, view=6)
    scatter(lambda x, y, rr: banana(x, y, rr.uniform(0.8, 1.1), r=rr), 12, 8, 20, 52)
    scatter(lambda x, y, rr: bamboo(x, y, rr.uniform(0.8, 1.0), r=rr), 6, 9, 20, 53)
    grass_tufts(50, 7, 20, 54)
    return dict(sky="#a6d0e4", fog="#d4e4e8", sun="#fff4e4", hideTable=True)

# ------------------------------------------------------------------ INTRAMUROS (Manila)
CREAM = (0.8, 0.74, 0.6)
ADOBE = (0.5, 0.43, 0.33)

def arch_opening(x, y, z, w, h, a=0.0, depth=0.06, color=(0.07, 0.06, 0.05)):
    B.box((w, depth, h - w / 2), at(x, y, a, 0, 0, z + (h - w / 2) / 2), color, rot=(0, 0, a), jitter=0)
    B.cone(w / 2, w / 2, depth, at(x, y, a, 0, 0, z + h - w / 2), color, segs=10, rot=(D(90), 0, a), jitter=0)

def manila_cathedral(cx, cy, tower=1):
    """Romanesque-revival facade with three portals, statues in niches, rose window, pediment and
    cross; copper-green dome on an octagonal drum; separate four-stage bell tower on the right."""
    cream, cream_dk, trim, copper = CREAM, (0.68, 0.62, 0.5), (0.88, 0.84, 0.72), (0.34, 0.52, 0.44)
    fy = cy + 6.0
    B.box((8.6, 14, 5.2), (cx, cy - 1.0, G + 2.6), cream)
    B.box((12.4, 9, 3.6), (cx, cy - 3.0, G + 1.8), cream_dk)
    B.box((9.2, 1.0, 5.8), (cx, fy, G + 2.9), cream)
    B.box((5.6, 1.0, 2.0), (cx, fy, G + 6.8), cream)
    B.box((9.4, 1.1, 0.25), (cx, fy, G + 5.8), trim)
    B.box((5.8, 1.1, 0.2), (cx, fy, G + 7.8), trim)
    for side in (-1, 1):
        B.box((1.2, 0.9, 0.9), (cx + side * 3.2, fy, G + 6.25), cream_dk, rot=(0, side * D(-35), 0))
    B.tri([(cx - 3.0, fy + 0.55, G + 7.9), (cx + 3.0, fy + 0.55, G + 7.9), (cx, fy + 0.55, G + 9.0)], trim)
    B.tri([(cx + 3.0, fy - 0.5, G + 7.9), (cx - 3.0, fy - 0.5, G + 7.9), (cx, fy - 0.5, G + 9.0)], trim)
    B.quad([(cx - 3.0, fy - 0.5, G + 7.9), (cx - 3.0, fy + 0.55, G + 7.9), (cx, fy + 0.55, G + 9.0), (cx, fy - 0.5, G + 9.0)], trim)
    B.quad([(cx + 3.0, fy + 0.55, G + 7.9), (cx + 3.0, fy - 0.5, G + 7.9), (cx, fy - 0.5, G + 9.0), (cx, fy + 0.55, G + 9.0)], trim)
    for (dx, w, h) in ((-2.9, 1.2, 2.6), (0, 1.7, 3.3), (2.9, 1.2, 2.6)):
        arch_opening(cx + dx, fy + 0.52, G, w, h, color=(0.2, 0.12, 0.08))
        B.box((w + 0.35, 0.15, 0.15), (cx + dx, fy + 0.58, G + h + 0.12), trim)
    for dx in (-4.3, -1.5, 1.5, 4.3):
        for o in (-0.18, 0.18):
            B.box((0.22, 0.25, 5.6), (cx + dx + o, fy + 0.55, G + 2.8), trim, jitter=0.02)
    for dx in (-2.9, 2.9):
        arch_opening(cx + dx, fy + 0.53, G + 3.6, 0.8, 1.6, color=(0.5, 0.45, 0.36))
        B.box((0.3, 0.2, 0.9), (cx + dx, fy + 0.62, G + 4.15), (0.92, 0.9, 0.86))
        B.box((0.2, 0.2, 0.2), (cx + dx, fy + 0.62, G + 4.7), (0.92, 0.9, 0.86))
    B.cone(1.0, 1.0, 0.12, (cx, fy + 0.55, G + 4.6), trim, segs=16, rot=(D(90), 0, 0))
    B.cone(0.8, 0.8, 0.14, (cx, fy + 0.56, G + 4.6), (0.25, 0.32, 0.55), segs=16, rot=(D(90), 0, 0), kind="gloss")
    for k in range(8):
        B.box((0.06, 0.16, 1.55), (cx, fy + 0.6, G + 4.6), trim, rot=(0, k * math.pi / 8, 0))
    arch_opening(cx, fy + 0.53, G + 6.0, 1.1, 1.6, color=(0.5, 0.45, 0.36))
    B.box((0.35, 0.2, 1.0), (cx, fy + 0.62, G + 6.6), (0.92, 0.9, 0.86))
    B.box((0.1, 0.1, 0.9), (cx, fy + 0.0, G + 9.45), (0.85, 0.72, 0.3), kind="gloss")
    B.box((0.5, 0.1, 0.1), (cx, fy + 0.0, G + 9.6), (0.85, 0.72, 0.3), kind="gloss")
    for k in range(-3, 4):
        arch_opening(cx + 4.32, cy - 1 + k * 1.8, G + 2.8, 0.6, 1.4, a=D(90), color=(0.22, 0.28, 0.45))
        arch_opening(cx - 4.32, cy - 1 + k * 1.8, G + 2.8, 0.6, 1.4, a=D(-90), color=(0.22, 0.28, 0.45))
    dx_, dy_ = cx, cy - 4.0
    B.cone(2.6, 2.6, 1.6, (dx_, dy_, G + 6.0), cream, segs=8, rot=(0, 0, D(22.5)))
    for k in range(8):
        a = k * TAU / 8
        arch_opening(dx_ + 2.42 * math.cos(a), dy_ + 2.42 * math.sin(a), G + 5.45, 0.5, 1.0, a=a - math.pi / 2, color=(0.2, 0.25, 0.4))
    rings = []
    for k in range(7):
        t = k / 6
        rr = 2.75 * math.cos(t * math.pi / 2) + 0.35 * t
        rings.append([(dx_ + rr * math.cos(i * TAU / 16), dy_ + rr * math.sin(i * TAU / 16), G + 6.8 + 2.2 * math.sin(t * math.pi / 2)) for i in range(16)])
    def dome_col(f):
        c = f.calc_center_median()
        k = int((math.degrees(math.atan2(c.y - dy_, c.x - dx_)) + 360) // 22.5)
        return copper if k % 2 else (0.3, 0.46, 0.39)
    B.loft(rings, dome_col, jitter=0.03)
    B.cone(0.42, 0.42, 0.8, (dx_, dy_, G + 9.4), cream, segs=8)
    B.cone(0.48, 0.05, 0.5, (dx_, dy_, G + 10.05), copper, segs=8)
    B.box((0.08, 0.08, 0.6), (dx_, dy_, G + 10.55), (0.85, 0.72, 0.3), kind="gloss")
    tx, ty = cx + 7.6 * tower, cy + 4.0
    for (z, w, h) in ((0, 2.6, 3.0), (3.0, 2.3, 2.0), (5.0, 2.0, 1.8), (6.8, 1.7, 1.4)):
        B.box((w, w, h), (tx, ty, G + z + h / 2), cream if z in (0, 5.0) else cream_dk, jitter=0.02)
        B.box((w + 0.25, w + 0.25, 0.18), (tx, ty, G + z + h), trim)
        if z > 0:
            for side in range(4):
                a = side * math.pi / 2
                ox, oy = rot2(0, w / 2 + 0.01, a)
                arch_opening(tx + ox, ty + oy, G + z + 0.25, w * 0.42, h * 0.7, a=a, color=(0.1, 0.09, 0.08))
    B.cone(0.95, 0.2, 1.1, (tx, ty, G + 8.75), copper, segs=8)
    B.box((0.08, 0.08, 0.6), (tx, ty, G + 9.5), (0.85, 0.72, 0.3), kind="gloss")
    B.cone(0.25, 0.25, 0.3, (tx, ty + 1.16, G + 4.0), (0.95, 0.95, 0.9), segs=12, rot=(D(90), 0, 0))
    B.box((0.04, 0.05, 0.2), (tx, ty + 1.32, G + 4.05), (0.05, 0.05, 0.05))

def bahay_na_bato(x, y, a=0.0, w=4.0, d=3.2, wall=(0.86, 0.82, 0.72), wood=(0.36, 0.22, 0.12), roof=(0.62, 0.24, 0.16)):
    """Spanish-era stone-and-wood house: adobe ground floor, overhanging timber upper floor with
    capiz-shell sliding windows and ventanillas, red-tiled hip roof."""
    B.box((w, d, 2.0), at(x, y, a, 0, 0, G + 1.0), ADOBE, rot=(0, 0, a))
    arch_opening(*at(x, y, a, 0, d / 2 + 0.02, G), 1.0, 1.7, a=a, color=(0.25, 0.15, 0.08))
    for dx in (-1.3, 1.3):
        B.box((0.6, 0.06, 0.8), at(x, y, a, dx, d / 2 + 0.02, G + 1.1), (0.12, 0.1, 0.08), rot=(0, 0, a))
    B.box((w + 0.5, d + 0.5, 1.7), at(x, y, a, 0, 0.1, G + 2.85), wall, rot=(0, 0, a))
    B.box((w + 0.55, d + 0.55, 0.15), at(x, y, a, 0, 0.1, G + 2.0), wood, rot=(0, 0, a))
    n = int(w / 0.55)
    for k in range(n):
        px = -w / 2 + (k + 0.5) * w / n
        B.box((w / n * 0.9, 0.05, 0.95), at(x, y, a, px, d / 2 + 0.36, G + 3.0), (0.93, 0.9, 0.8), rot=(0, 0, a))
        B.box((0.05, 0.07, 0.95), at(x, y, a, px + w / n / 2, d / 2 + 0.37, G + 3.0), wood, rot=(0, 0, a))
        B.box((w / n * 0.9, 0.07, 0.05), at(x, y, a, px, d / 2 + 0.37, G + 3.0), wood, rot=(0, 0, a))
        B.box((w / n * 0.8, 0.06, 0.25), at(x, y, a, px, d / 2 + 0.36, G + 2.3), (0.12, 0.08, 0.05), rot=(0, 0, a))
    B.box((w + 0.6, 0.12, 0.12), at(x, y, a, 0, d / 2 + 0.42, G + 3.55), wood, rot=(0, 0, a))
    B.cone(max(w, d) * 0.78, 0.15, 1.3, at(x, y, a, 0, 0.1, G + 4.35), roof, segs=4, rot=(0, 0, a + D(45)),
           scale=(w / max(w, d) * 1.15, d / max(w, d) * 1.15, 1), jitter=0.06)

def kalesa(x, y, a=0.0):
    horse, dark = (0.42, 0.28, 0.16), (0.1, 0.08, 0.07)
    B.box((0.45, 1.2, 0.5), at(x, y, a, 0, -1.2, G + 1.0), horse, rot=(0, 0, a))
    for dx in (-0.14, 0.14):
        for dy in (-1.65, -0.8):
            B.box((0.1, 0.1, 0.75), at(x, y, a, dx, dy, G + 0.38), dark, rot=(0, 0, a))
    B.box((0.28, 0.5, 0.3), at(x, y, a, 0, -1.9, G + 1.35), horse, rot=(D(35), 0, a))
    B.box((0.1, 0.4, 0.12), at(x, y, a, 0, -1.75, G + 1.5), dark, rot=(D(20), 0, a))
    B.box((1.2, 1.3, 0.7), at(x, y, a, 0, 0.3, G + 1.05), (0.18, 0.2, 0.3), rot=(0, 0, a), kind="gloss")
    B.box((1.3, 1.4, 0.08), at(x, y, a, 0, 0.3, G + 2.0), (0.12, 0.12, 0.14), rot=(0, 0, a))
    for dx in (-0.6, 0.6):
        B.box((0.06, 0.06, 0.6), at(x, y, a, dx, 0.9, G + 1.7), (0.7, 0.6, 0.25), rot=(0, 0, a))
        B.cone(0.48, 0.48, 0.07, at(x, y, a, dx * 1.08, 0.35, G + 0.48), (0.55, 0.15, 0.1), segs=12, rot=(0, D(90), a))
    for dx in (-0.12, 0.12):
        B.box((0.05, 1.3, 0.05), at(x, y, a, dx * 3, -0.7, G + 0.95), (0.3, 0.2, 0.1), rot=(0, 0, a))

def gas_lamp(x, y):
    B.box((0.3, 0.3, 0.3), (x, y, G + 0.15), (0.08, 0.08, 0.08))
    B.box((0.12, 0.12, 2.6), (x, y, G + 1.45), (0.08, 0.08, 0.08))
    B.box((0.32, 0.32, 0.45), (x, y, G + 2.95), (1.0, 0.86, 0.55), kind="glow")
    B.cone(0.3, 0.05, 0.25, (x, y, G + 3.3), (0.08, 0.08, 0.08), segs=4, rot=(0, 0, D(45)))

def _old_acacia(x, y, s=1.0, r=None):
    r = r or rnd
    B.box((0.32 * s, 0.32 * s, 2.2 * s), (x, y, G + 1.1 * s), (0.3, 0.22, 0.14))
    for k in range(3):
        a = k * TAU / 3 + r.uniform(0, 0.5)
        B.box((0.16 * s, 0.16 * s, 1.4 * s), (x + math.cos(a) * 0.4 * s, y + math.sin(a) * 0.4 * s, G + 2.5 * s), (0.3, 0.22, 0.14),
              rot=(math.sin(a) * 0.6, -math.cos(a) * 0.6, 0))
    for k in range(9):
        sz = r.uniform(0.9, 1.5) * s
        B.box((sz * 1.3, sz * 1.3, sz * 0.4), (x + r.uniform(-1.5, 1.5) * s, y + r.uniform(-1.5, 1.5) * s,
                                                G + 2.9 * s + r.uniform(0, 0.55) * s + k * 0.013),
              jit(r.choice([(0.16, 0.38, 0.12), (0.21, 0.45, 0.14), (0.13, 0.32, 0.1)]), 0.08, r), rot=(0, 0, r.uniform(0, 1)), kind="leaf")

def city_wall(x0, y0, x1, y1, h=3.6, thick=2.2, r=None):
    r = r or rnd
    L = math.hypot(x1 - x0, y1 - y0); a = math.atan2(y1 - y0, x1 - x0)
    n = max(1, int(L / 2.0))
    for k in range(n):
        t = (k + 0.5) / n
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        c = jit(mix(ADOBE, (0.42, 0.38, 0.3), r.random()), 0.05, r)
        B.box((L / n + 0.02, thick, h), (x, y, G + h / 2), c, rot=(0, 0, a), jitter=0.06)
        B.box((L / n * 0.5, thick * 0.35, 0.6), at(x, y, a, -L / n * 0.22, -thick * 0.3, G + h + 0.3), c, rot=(0, 0, a))
        B.box((L / n, thick * 0.05, 0.9), at(x, y, a, 0, thick / 2 + 0.01, G + 0.45), (0.22, 0.32, 0.14), rot=(0, 0, a), jitter=0.12)

def garita(x, y):
    B.cone(0.6, 0.6, 1.4, (x, y, G + 4.3), ADOBE, segs=8)
    B.cone(0.75, 0.1, 0.7, (x, y, G + 5.35), (0.45, 0.38, 0.3), segs=8)
    B.box((0.25, 0.05, 0.5), (x, y + 0.6, G + 4.4), (0.05, 0.05, 0.05))

STONE = (0.44, 0.37, 0.28)
STONE_LT = (0.54, 0.46, 0.35)
STONE_DK = (0.33, 0.28, 0.21)

def cobbles(x0, y0, x1, y1, r, size=0.62, base=(0.4, 0.35, 0.28), z=0.006):
    """Irregular cobblestone paving: rows of slightly varied stones with dark joints showing between."""
    y = y0
    row = 0
    while y < y1:
        h = size * r.uniform(0.75, 1.0)
        x = x0 - (size * 0.5 if row % 2 else 0)
        while x < x1:
            w = size * r.uniform(0.8, 1.35)
            xa, xb = max(x0, x + 0.04), min(x1, x + w - 0.04)
            if xb > xa:
                c = jit(mix(base, (0.54, 0.47, 0.37), r.random() * 0.7), 0.1, r)
                B.quad([(xa, y + 0.04, G + z), (xb, y + 0.04, G + z), (xb, y + h - 0.04, G + z), (xa, y + h - 0.04, G + z)], c)
            x += w
        y += h
        row += 1

def parapet(x0, y0, x1, y1, h=1.05, thick=0.85, r=None, piers=3.4):
    """Low bastion parapet of dressed stone blocks with a capstone course and square piers."""
    r = r or rnd
    L = math.hypot(x1 - x0, y1 - y0); a = math.atan2(y1 - y0, x1 - x0)
    n = max(1, int(L / 0.9))
    for k in range(n):  # coursed blocks, two rows, staggered
        t = (k + 0.5) / n
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        for row in range(2):
            off = (0.22 if row else -0.22) * (L / n)
            c = jit(mix(STONE, STONE_DK, r.random() * 0.5), 0.06, r)
            B.box((L / n * 0.98, thick, h / 2 - 0.02), at(x, y, a, off * 0.2, 0, G + h / 4 + row * h / 2), c, rot=(0, 0, a), jitter=0.03)
    B.box((L + 0.1, thick + 0.16, 0.16), ((x0 + x1) / 2, (y0 + y1) / 2, G + h + 0.08), STONE_LT, rot=(0, 0, a))
    m = max(1, int(L / piers))
    for k in range(m + 1):
        t = k / m
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        B.box((thick + 0.3, thick + 0.3, h + 0.45), (x, y, G + (h + 0.45) / 2), jit(STONE_LT, 0.04, r), rot=(0, 0, a))
        B.box((thick + 0.45, thick + 0.45, 0.14), (x, y, G + h + 0.52), STONE_DK, rot=(0, 0, a))

def lantern(x, y, z):
    """Black iron lantern with a warm glow, on a short post."""
    B.box((0.12, 0.12, 0.55), (x, y, z + 0.27), (0.07, 0.07, 0.07), kind="metal")
    B.box((0.42, 0.42, 0.08), (x, y, z + 0.58), (0.07, 0.07, 0.07), kind="metal")
    B.box((0.18, 0.18, 0.26), (x, y, z + 0.78), (1.0, 0.72, 0.32), kind="flame")
    B.box((0.32, 0.32, 0.46), (x, y, z + 0.85), (0.95, 0.85, 0.65), kind="glass", jitter=0)
    for dx, dy in ((-0.17, -0.17), (0.17, -0.17), (-0.17, 0.17), (0.17, 0.17)):
        B.box((0.05, 0.05, 0.5), (x + dx, y + dy, z + 0.85), (0.07, 0.07, 0.07), kind="metal")
    B.cone(0.33, 0.06, 0.26, (x, y, z + 1.21), (0.07, 0.07, 0.07), segs=4, rot=(0, 0, D(45)), kind="metal")
    B.box((0.08, 0.08, 0.14), (x, y, z + 1.4), (0.07, 0.07, 0.07), kind="metal")

def street_lamp(x, y, z=None):
    z = G if z is None else z
    B.box((0.3, 0.3, 0.25), (x, y, z + 0.12), (0.08, 0.08, 0.08))
    B.box((0.1, 0.1, 2.8), (x, y, z + 1.6), (0.08, 0.08, 0.08), kind="metal")
    B.box((0.3, 0.3, 0.4), (x, y, z + 3.2), (1.0, 0.85, 0.55), kind="glow")
    B.cone(0.28, 0.05, 0.22, (x, y, z + 3.52), (0.08, 0.08, 0.08), segs=4, rot=(0, 0, D(45)), kind="metal")

def flower_pot(x, y, z, r):
    """Terracotta pot with a bougainvillea bush in magenta bloom."""
    B.cone(0.42, 0.55, 0.7, (x, y, z + 0.35), (0.66, 0.33, 0.2), segs=10)
    B.cone(0.6, 0.6, 0.1, (x, y, z + 0.7), (0.58, 0.28, 0.17), segs=10)
    for k in range(9):
        sz = r.uniform(0.3, 0.5)
        B.box((sz, sz, sz * 0.8), (x + r.uniform(-0.45, 0.45), y + r.uniform(-0.45, 0.45), z + 0.85 + r.uniform(0, 0.55)),
              jit((0.18, 0.4, 0.13), 0.1, r), rot=(0, 0, r.uniform(0, 1)), kind="leaf")
    for k in range(26):
        B.box((0.16, 0.16, 0.14), (x + r.uniform(-0.6, 0.6), y + r.uniform(-0.6, 0.6), z + 0.95 + r.uniform(0, 0.7)),
              jit(r.choice([(0.88, 0.2, 0.55), (0.95, 0.35, 0.65), (0.78, 0.15, 0.45)]), 0.06, r), kind="leaf")

def cannon(x, y, a):
    """Spanish bronze-and-iron cannon on a wooden carriage with spoked wheels; barrel points along +x (rotated by a)."""
    wood, iron = (0.36, 0.22, 0.12), (0.12, 0.12, 0.12)
    for dy in (-0.32, 0.32):  # carriage cheeks
        B.box((1.6, 0.14, 0.5), at(x, y, a, -0.1, dy, G + 0.55), wood, rot=(0, D(-8), a))
    B.box((1.4, 0.5, 0.12), at(x, y, a, -0.35, 0, G + 0.3), wood, rot=(0, 0, a))
    B.box((1.2, 0.16, 0.16), at(x, y, a, -1.2, 0, G + 0.12), wood, rot=(0, D(12), a))  # trail
    for dy in (-0.48, 0.48):  # wheels with hub and spokes
        cx, cy, cz = at(x, y, a, 0.35, dy, G + 0.45)
        B.cone(0.45, 0.45, 0.1, (cx, cy, cz), wood, segs=14, rot=(D(90), 0, a))
        B.cone(0.36, 0.36, 0.12, (cx, cy, cz), (0.26, 0.16, 0.09), segs=14, rot=(D(90), 0, a))
        for k in range(4):
            B.box((0.06, 0.13, 0.8), (cx, cy, cz), wood, rot=(0, k * D(45), a), jitter=0)
        B.cone(0.12, 0.12, 0.2, (cx, cy, cz), iron, segs=8, rot=(D(90), 0, a))
    rings = []  # barrel: tapered, with a muzzle swell and a cascabel knob
    prof = [(-0.95, 0.27), (-0.6, 0.27), (-0.55, 0.3), (-0.5, 0.25), (0.6, 0.2), (0.7, 0.22), (1.15, 0.17), (1.2, 0.22), (1.32, 0.22), (1.34, 0.15)]
    for (px, pr) in prof:
        ring = []
        for i in range(12):
            t = i * TAU / 12
            ring.append(at(x, y, a, px, pr * math.cos(t), G + 0.95 + pr * math.sin(t) + px * 0.08))
        rings.append(ring)
    B.loft(rings, (0.42, 0.3, 0.16), kind="metal", jitter=0.02)  # bronze
    B.cone(0.12, 0.12, 0.16, at(x, y, a, -1.05, 0, G + 0.87), (0.42, 0.3, 0.16), segs=8, rot=(0, D(90), a), kind="metal")
    for k in range(4):  # stacked shot
        B.cone(0.12, 0.12, 0.2, at(x, y, a, -0.6 + (k % 2) * 0.26, 0.9, G + 0.12 + (k // 2) * 0.2), iron, segs=8)

def garita_corner(x, y, z):
    """Domed stone sentry box (garita) on a bastion corner, with an arched doorway and slit windows."""
    B.cone(0.95, 1.1, 0.5, (x, y, z + 0.25), STONE_DK, segs=10)
    B.cone(0.85, 0.85, 2.0, (x, y, z + 1.5), STONE_LT, segs=10)
    B.cone(1.0, 1.0, 0.18, (x, y, z + 2.55), STONE, segs=10)
    rings = []
    for k in range(6):
        t = k / 5
        rr = 0.92 * math.cos(t * math.pi / 2) + 0.06
        rings.append([(x + rr * math.cos(i * TAU / 10), y + rr * math.sin(i * TAU / 10), z + 2.64 + 0.85 * math.sin(t * math.pi / 2)) for i in range(10)])
    B.loft(rings, STONE_LT, jitter=0.03)
    B.cone(0.12, 0.02, 0.5, (x, y, z + 3.7), STONE_DK, segs=6)
    arch_opening(x, y + 0.84, z + 0.5, 0.6, 1.4, color=(0.1, 0.08, 0.07))
    for ang in (D(60), D(120), D(-60)):
        B.box((0.12, 0.08, 0.5), (x + 0.86 * math.cos(ang), y + 0.86 * math.sin(ang), z + 1.8), (0.1, 0.08, 0.07), rot=(0, 0, ang + D(90)))

def fort_santiago_gate(cx, fy):
    """Baroque gate of Fort Santiago: rusticated stone front with a deep arch, paired pilasters,
    the carved relief panel of Santiago Matamoros above, a scrolled pediment with finials and the
    royal arms; massive flanking walls with embrasures."""
    st, st_lt, st_dk, relief = (0.62, 0.56, 0.46), (0.72, 0.66, 0.55), (0.48, 0.43, 0.35), (0.55, 0.5, 0.4)
    B.box((7.0, 2.6, 5.2), (cx, fy - 1.3, G + 2.6), st)
    for k in range(9):  # rusticated courses
        B.box((7.05, 2.62, 0.06), (cx, fy - 1.3, G + 0.55 * (k + 1)), st_dk, jitter=0)
    arch_opening(cx, fy + 0.02, G, 2.2, 3.6, color=(0.07, 0.06, 0.05))
    for k in range(9):  # voussoirs round the arch
        t = math.pi * k / 8
        B.box((0.35, 0.12, 0.42), (cx + 1.3 * math.cos(t), fy + 0.04, G + 2.5 + 1.3 * math.sin(t)), st_lt, rot=(0, -t + D(90), 0))
    for dx in (-2.75, -1.75, 1.75, 2.75):  # pilasters with capitals and bases
        B.box((0.5, 0.35, 5.2), (cx + dx, fy + 0.12, G + 2.6), st_lt)
        B.box((0.7, 0.45, 0.3), (cx + dx, fy + 0.15, G + 0.15), st_dk)
        B.box((0.75, 0.5, 0.3), (cx + dx, fy + 0.16, G + 5.05), st_dk)
    B.box((7.4, 0.7, 0.35), (cx, fy + 0.1, G + 5.35), st_lt)  # entablature
    B.box((4.4, 2.2, 2.6), (cx, fy - 1.1, G + 6.8), st)  # attic with relief
    B.box((2.8, 0.2, 2.0), (cx, fy + 0.05, G + 6.8), relief)
    B.box((1.0, 0.3, 0.55), (cx - 0.1, fy + 0.2, G + 6.5), (0.42, 0.37, 0.29))  # horse
    for dx in (-0.4, 0.25):
        B.box((0.12, 0.2, 0.5), (cx + dx, fy + 0.2, G + 6.05), (0.42, 0.37, 0.29))
    B.box((0.25, 0.25, 0.6), (cx - 0.15, fy + 0.25, G + 7.05), (0.42, 0.37, 0.29))  # rider
    B.box((0.08, 0.08, 0.9), (cx + 0.2, fy + 0.3, G + 7.25), (0.42, 0.37, 0.29), rot=(0, D(-35), 0))  # sword
    for side in (-1, 1):  # scrolls and finials
        B.cone(0.5, 0.5, 0.35, (cx + side * 2.55, fy - 0.2, G + 6.0), st_lt, segs=10, rot=(D(90), 0, 0))
        B.box((0.9, 2.0, 0.5), (cx + side * 2.6, fy - 1.1, G + 5.75), st)
        B.cone(0.28, 0.04, 0.9, (cx + side * 3.4, fy - 0.1, G + 5.95), st_lt, segs=6)
        B.cone(0.22, 0.22, 0.22, (cx + side * 3.4, fy - 0.1, G + 5.6), st_lt, segs=6)
    B.tri([(cx - 2.4, fy + 0.02, G + 8.1), (cx + 2.4, fy + 0.02, G + 8.1), (cx, fy + 0.02, G + 9.4)], st_lt)
    B.box((4.8, 0.5, 0.25), (cx, fy - 0.1, G + 8.1), st_dk)
    B.box((0.7, 0.3, 0.8), (cx, fy + 0.08, G + 8.65), relief)  # arms
    B.cone(0.22, 0.03, 0.9, (cx, fy - 0.2, G + 9.75), st_lt, segs=6)
    B.box((0.32, 0.32, 0.32), (cx, fy - 0.2, G + 9.25), st_lt)
    for side in (-1, 1):  # flanking walls with embrasures
        B.box((6.0, 3.0, 4.2), (cx + side * 6.4, fy - 1.6, G + 2.1), st_dk)
        for k in range(3):
            B.box((0.9, 3.0, 0.7), (cx + side * (4.2 + k * 2.0), fy - 1.6, G + 4.55), st_dk)
        B.box((0.4, 0.1, 0.6), (cx + side * 6.4, fy - 0.08, G + 2.2), (0.07, 0.06, 0.05))

def _old_lowpoly_cloud(x, y, z, s, r):
    """Faceted cloud: a few overlapping low-segment lumps, warm-lit underside."""
    for k in range(r.randint(4, 6)):
        rr = r.uniform(1.4, 2.6) * s
        cx, cz = x + r.uniform(-3.2, 3.2) * s, z + r.uniform(-0.3, 0.8) * s
        B.cone(rr, rr * 0.45, rr * 0.9, (cx, y + r.uniform(-1, 1) * s, cz), jit((0.99, 0.97, 0.93), 0.02, r), segs=6,
               rot=(0, 0, r.uniform(0, 1)), scale=(1.5, 0.9, 1.0), jitter=0.03)
        B.cone(rr * 1.05, rr * 1.05, 0.4 * s, (cx, y, cz - rr * 0.45), (0.96, 0.86, 0.74), segs=6, scale=(1.5, 0.9, 1.0), jitter=0.02)

def far_town(r):
    """Low skyline of colonial and modern blocks beyond the walls, fading into the haze."""
    for k in range(34):
        x = r.uniform(-75, 75); y = r.uniform(-52, -78)
        if abs(x) < 16 and y > -60:
            continue
        w, d, h = r.uniform(3, 7), r.uniform(3, 6), r.uniform(2.5, 9 if abs(x) > 30 else 6)
        c = jit(r.choice([(0.86, 0.82, 0.74), (0.8, 0.78, 0.74), (0.74, 0.72, 0.7), (0.9, 0.86, 0.78)]), 0.04, r)
        B.box((w, d, h), (x, y, G + h / 2), c)
        if h < 6 and r.random() < 0.7:
            B.cone(max(w, d) * 0.75, 0.1, 1.2, (x, y, G + h + 0.6), (0.62, 0.27, 0.17), segs=4, rot=(0, 0, D(45)),
                   scale=(w / max(w, d), d / max(w, d), 1))
        else:
            for i in range(int(h / 1.2)):
                B.box((w + 0.02, d * 0.3, 0.25), (x, y + d / 2 - d * 0.14, G + 0.8 + i * 1.2), (0.45, 0.5, 0.56))

def banderitas(p0, p1, sag, r, n=None):
    """String of small triangular fiesta flags (cloth, so they flutter) between two points."""
    p0, p1 = V(p0), V(p1)
    n = n or max(4, int((p1 - p0).length / 0.55))
    cols = [(0.86, 0.15, 0.15), (0.98, 0.82, 0.18), (0.15, 0.35, 0.8), (0.95, 0.95, 0.92), (0.2, 0.6, 0.25)]
    along = (p1 - p0).normalized()
    for k in range(n):
        t0, t1 = k / n, (k + 0.8) / n
        a = p0.lerp(p1, t0) - V((0, 0, sag * 4 * t0 * (1 - t0)))
        b = p0.lerp(p1, t1) - V((0, 0, sag * 4 * t1 * (1 - t1)))
        tip = (a + b) / 2 - V((0, 0, 0.38))
        c = jit(cols[k % len(cols)], 0.05, r)
        B.tri([a, b, tip], c, kind="cloth")
        B.tri([b, a, tip], c, kind="cloth")
    seg = 10
    for k in range(seg):
        t0, t1 = k / seg, (k + 1) / seg
        a = p0.lerp(p1, t0) - V((0, 0, sag * 4 * t0 * (1 - t0)))
        b = p0.lerp(p1, t1) - V((0, 0, sag * 4 * t1 * (1 - t1)))
        d = b - a
        B.box((0.025, 0.025, d.length), (a + b) / 2, (0.2, 0.18, 0.15), mat=d.normalized().to_track_quat("Z", "Y").to_matrix(), jitter=0)

def ph_flag(x, y, z, h=3.2, a=0.0):
    """Philippine flag on a pole: blue over red, white hoist triangle with a golden sun (cloth)."""
    B.box((0.08, 0.08, h), (x, y, z + h / 2), (0.75, 0.75, 0.72), kind="metal")
    B.box((0.16, 0.16, 0.12), (x, y, z + h + 0.06), (0.85, 0.7, 0.25), kind="metal")
    L, H = 1.7, 0.85
    def p(u, v, du=0.0):
        return V(at(x, y, a, 0.06 + u, du, z + h - 0.05 - v))
    B.quad([p(0, 0), p(L, 0), p(L, H / 2), p(0, H / 2)], (0.05, 0.22, 0.62), kind="cloth")
    B.quad([p(0, H / 2), p(L, H / 2), p(L, H), p(0, H)], (0.8, 0.1, 0.13), kind="cloth")
    B.tri([p(0, 0, 0.004), p(0.75, H / 2, 0.004), p(0, H, 0.004)], (0.96, 0.96, 0.93), kind="cloth")
    B.box((0.16, 0.02, 0.16), p(0.24, H / 2, 0.008), (0.98, 0.8, 0.15), rot=(0, 0, a), kind="cloth", jitter=0)
    B.quad([p(0, H / 2), p(0, 0), p(L, 0), p(L, H / 2)], (0.05, 0.22, 0.62), kind="cloth")  # back faces
    B.quad([p(0, H), p(0, H / 2), p(L, H / 2), p(L, H)], (0.8, 0.1, 0.13), kind="cloth")

def vendor_cart(x, y, a, body, awning, goods):
    """Street vendor cart (sorbetes, kakanin) with a striped awning that flaps in the breeze."""
    B.box((1.4, 0.8, 0.7), at(x, y, a, 0, 0, G + 0.75), body, rot=(0, 0, a), kind="gloss")
    for dx in (-0.55, 0.55):
        B.cone(0.3, 0.3, 0.08, at(x, y, a, dx, 0.44, G + 0.3), (0.12, 0.1, 0.08), segs=10, rot=(D(90), 0, a))
    for dx, dy in ((-0.62, -0.32), (0.62, -0.32), (-0.62, 0.32), (0.62, 0.32)):
        B.box((0.05, 0.05, 1.2), at(x, y, a, dx, dy, G + 1.7), (0.75, 0.75, 0.72), rot=(0, 0, a), kind="metal")
    for k in range(6):
        c = awning if k % 2 == 0 else (0.96, 0.95, 0.9)
        B.box((1.6 / 6, 1.0, 0.04), at(x, y, a, -0.8 + (k + 0.5) * 1.6 / 6, 0, G + 2.32), c, rot=(D(-6), 0, a), kind="cloth", jitter=0)
    for k in range(5):
        B.box((0.18, 0.18, 0.18), at(x, y, a, -0.5 + k * 0.25, -0.1, G + 1.2), jit(goods, 0.1), rot=(0, 0, a))

def wall_torch(x, y, z, a=0.0):
    B.box((0.08, 0.3, 0.08), at(x, y, a, 0, 0.12, z), (0.08, 0.08, 0.08), rot=(D(30), 0, a), kind="metal")
    B.cone(0.12, 0.08, 0.18, at(x, y, a, 0, 0.25, z + 0.15), (0.1, 0.09, 0.08), segs=6, kind="metal")
    B.cone(0.1, 0.0, 0.32, at(x, y, a, 0, 0.25, z + 0.38), (1.0, 0.62, 0.2), segs=5, kind="flame")

def lily_pads(x0, x1, y0, y1, n, r):
    for k in range(n):
        x, y = r.uniform(x0, x1), r.uniform(y0, y1)
        if abs(x) < 3:
            continue
        B.cone(r.uniform(0.25, 0.45), r.uniform(0.25, 0.45), 0.02, (x, y, G + 0.06), jit((0.2, 0.45, 0.15), 0.1, r), segs=7, kind="leaf", jitter=0)
        if r.random() < 0.3:
            B.box((0.12, 0.12, 0.1), (x + 0.1, y, G + 0.1), (0.95, 0.7, 0.85), kind="leaf")

def wall_vines(x0, x1, y, top, r, n=14):
    for k in range(n):
        x = r.uniform(x0, x1)
        L = r.uniform(0.8, 2.4)
        for j in range(int(L / 0.3)):
            B.box((r.uniform(0.25, 0.45), 0.12, 0.3), (x + r.uniform(-0.15, 0.15), y, top - 0.15 - j * 0.3),
                  jit((0.2, 0.42, 0.13), 0.12, r), kind="leaf")

def theme_intramuros():
    """Golden-hour Intramuros: the board on a stone bastion inside the walls, with parapets, lanterns,
    cannons and a garita around it; beyond, a moat with an arched bridge, the walls of Fort Santiago
    with its baroque gate, Manila Cathedral, bahay na bato houses, acacias and palms."""
    r = random.Random(14)
    ground((0.33, 0.29, 0.23), var=0.05, extent=95)
    cobbles(-16, -10.2, 16, 12, r)  # bastion floor
    for x in (-8.6, 8.6):  # side parapets
        parapet(x, 8.0, x, -9.3, r=r)
    for (x, y) in ((-8.6, -2.5), (-8.6, 4.3), (8.6, -2.5), (8.6, 4.3)):
        lantern(x, y, G + 1.59)
    parapet(-8.6, -9.3, -2.4, -9.3, r=r)  # far parapet, opening onto the bridge
    parapet(2.4, -9.3, 8.6, -9.3, r=r)
    parapet(-8.6, -9.3, -15.5, -9.3, r=r)
    parapet(8.6, -9.3, 15.5, -9.3, r=r)
    parapet(-15.5, -9.3, -15.5, 9.0, r=r, h=0.8)
    parapet(15.5, -9.3, 15.5, 9.0, r=r, h=0.8)
    flower_pot(-8.6, -5.9, G + 1.59, r)
    flower_pot(-2.4, -9.3, G + 1.59, r)
    flower_pot(8.6, 0.9, G + 1.59, r)
    garita_corner(8.6, -9.3, G + 1.59)
    garita_corner(-15.5, -9.3, G + 1.2)
    cannon(-12.3, -2.0, D(160))
    cannon(-12.3, 3.6, D(185))
    cannon(12.2, -3.0, D(20))
    cannon(12.2, 3.0, D(-5))
    for (x, y) in ((-11.0, 6.5), (11.5, 6.8)):
        flower_pot(x, y, G, r)
    # moat with an arched stone bridge
    B.box((110, 3.6, 0.05), (0, -11.9, G + 0.02), (0.27, 0.4, 0.33), kind="water", jitter=0)
    for k in range(40):
        B.box((r.uniform(0.6, 2.2), 0.08, 0.02), (r.uniform(-50, 50), r.uniform(-13.4, -10.4), G + 0.05), (0.45, 0.58, 0.5), kind="water", jitter=0)
    for (y0, y1) in ((-10.1, -9.8), (-14.0, -13.7)):
        for xs in ((-55, -2.4), (2.4, 55)):
            B.box((xs[1] - xs[0], y0 - y1 if y0 > y1 else y1 - y0, 0.4), ((xs[0] + xs[1]) / 2, (y0 + y1) / 2, G + 0.2), STONE_DK)
    B.box((4.8, 4.6, 0.5), (0, -11.9, G + 0.25), STONE)  # bridge deck
    for sx in (-2.25, 2.25):
        B.box((0.35, 4.6, 0.7), (sx, -11.9, G + 0.85), STONE_LT)
    arch_opening(0, -9.58, G - 0.2, 2.4, 1.1, color=(0.12, 0.16, 0.14))
    for k in range(7):
        t = math.pi * k / 6
        B.box((0.3, 0.12, 0.3), (1.35 * math.cos(t), -9.56, G + 0.7 + 0.5 * math.sin(t)), STONE_LT, rot=(0, -t + D(90), 0))
    # promenade outside the walls
    cobbles(-40, -19.0, 40, -14.0, r, size=0.9, base=(0.38, 0.33, 0.27), z=0.008)
    for x in (-20, -12, -4.5, 4.5, 12, 20, 28, -28):
        street_lamp(x, -14.6)
    kalesa(-14.5, -16.6, D(-90))
    kalesa(16.0, -17.2, D(90))
    for k in range(14):
        x = r.uniform(-30, 30); y = r.uniform(-18.5, -14.6)
        person(x, y, r.uniform(0, TAU), shirt=jit(r.choice([(0.92, 0.9, 0.85), (0.85, 0.35, 0.3), (0.3, 0.45, 0.75), (0.95, 0.8, 0.3)]), 0.1, r), s=0.7)
    # city walls with Fort Santiago's gate
    city_wall(-60, -21.0, -16.0, -21.0, h=3.4, r=r)
    city_wall(4.0, -21.0, 60, -21.0, h=3.4, r=r)
    fort_santiago_gate(-6.0, -19.6)
    for x in (-30, -22, -14, 14, 22, 30):
        street_lamp(x, -20.4, G + 3.4)
    for k in range(8):
        x = r.choice([-1, 1]) * r.uniform(12, 34)
        person(x, -21.0, r.uniform(0, TAU), shirt=jit(r.choice([(0.92, 0.9, 0.85), (0.85, 0.35, 0.3), (0.3, 0.45, 0.75)]), 0.1, r), s=0.7)
    # fiesta details: banderitas over the promenade, flag over the gate, vendor carts, torches,
    # lily pads in the moat, vines on the walls
    for (xa, xb) in ((-28, -20), (-20, -12), (-12, -4.5), (4.5, 12), (12, 20), (20, 28)):
        banderitas((xa, -14.6, G + 3.1), (xb, -14.6, G + 3.1), 0.5, r)
    banderitas((-4.5, -14.6, G + 3.1), (4.5, -14.6, G + 3.1), 0.7, r)
    ph_flag(-6.0, -20.3, G + 8.2, h=3.0, a=D(180))
    vendor_cart(-23.5, -17.6, 0, (0.95, 0.85, 0.3), (0.85, 0.2, 0.2), (0.95, 0.6, 0.75))
    vendor_cart(23.0, -18.0, D(180), (0.3, 0.55, 0.8), (0.2, 0.5, 0.85), (0.6, 0.35, 0.2))
    for x in (-9.8, -2.2):
        wall_torch(x, -19.3, G + 2.4, a=D(180))
    lily_pads(-30, 30, -13.4, -10.4, 46, r)
    wall_vines(-40, -16.5, -19.75, G + 3.4, r, n=12)
    wall_vines(4.5, 40, -19.75, G + 3.4, r, n=12)
    # inside the walls: cathedral, houses, trees
    manila_cathedral(11.0, -36.0, tower=-1)
    for (x, y, a, w, wall, roof) in ((-22, -30, 0, 5.0, (0.9, 0.84, 0.72), (0.66, 0.27, 0.16)),
                                    (-30, -36, 0, 4.4, (0.86, 0.86, 0.8), (0.6, 0.25, 0.17)),
                                    (-14, -36, 0, 4.0, (0.92, 0.86, 0.74), (0.64, 0.26, 0.15)),
                                    (24, -30, 0, 4.8, (0.88, 0.82, 0.7), (0.62, 0.25, 0.15)),
                                    (32, -36, 0, 4.4, (0.86, 0.84, 0.78), (0.6, 0.24, 0.16)),
                                    (21.5, -6.0, D(90), 6.0, (0.93, 0.88, 0.76), (0.66, 0.27, 0.15)),
                                    (21.5, 2.5, D(90), 5.0, (0.9, 0.86, 0.78), (0.62, 0.26, 0.16)),
                                    (-22.0, -3.0, D(-90), 5.0, (0.9, 0.85, 0.74), (0.64, 0.26, 0.15))):
        bahay_na_bato(x, y, a, w=w, wall=wall, roof=roof)
    for (x, y, s_) in ((-18.5, -24.5, 1.35), (-27, -25.5, 1.2), (-11.5, -26, 1.1), (-34, -28, 1.3), (-19, -12.5, 1.3)):
        acacia(x, y, s_, r=r)
    for (x, y) in ((17.0, -24.5), (19.0, -26.5), (27.5, -23.5), (14.5, -13.0), (18.0, -15.5)):
        palm(x, y, lean=r.uniform(0.15, 0.35), ang=D(90) + r.uniform(-0.6, 0.6), r=r, s=1.15)
    for (x, y) in ((-12.5, -24), (-24, -24), (3.0, -25), (-3.0, -25)):
        bush(x, y, 1.2, flowers=(0.9, 0.25, 0.55), r=r)
    scatter(lambda x, y, rr: acacia(x, y, rr.uniform(1.0, 1.4), r=rr), 12, 28, 48, 61, view=6)
    far_town(r)
    for (x, y, z, s_) in ((-30, -80, 15, 2.0), (-4, -92, 19, 1.6), (24, -84, 14, 2.2), (46, -76, 17, 1.6), (-52, -72, 13, 1.5)):
        lowpoly_cloud(x, y, z, s_, r)
    # Laid out as seen from the player's seat (screen right = +x); the game turns the scenery
    # half a turn, which would swap left and right, so the build mirrors it back.
    return dict(sky="#8fb8d6", fog="#f0c89a", sun="#ffc678", fill=0.55, skyLight="#ffe6c8", hideTable=True, mirror=True,
                board=dict(light="#cdbb9c", dark="#a8977b", line="#f2ece0", corner="#e0b23a"))

# ------------------------------------------------------------------ BORACAY (Aklan)
# Golden-hour White Beach: the board set into the sand, with sand ripples, shells, starfish,
# sandcastles, striped umbrellas and loungers on both sides; a foamy shoreline, turquoise shallows
# deepening to blue, paraw sailboats and bancas, Willy's Rock with its grotto, the low sun and its
# glittering path, and hazy islands on the horizon. In the game, screen right is Blender -X.
SAND = (0.97, 0.9, 0.76)
SAND_DK = (0.9, 0.8, 0.63)
WET = (0.8, 0.7, 0.55)
SHORE = -7.2

def banca(x, y, a=0.0, trim=(0.1, 0.4, 0.8), roof=None):
    """Motorised banca: white hull with a coloured gunwale stripe and raised prow and stern,
    bamboo outriggers on curved arms, a small canopy, moored in the shallows."""
    white, bamboo_c = (0.96, 0.96, 0.94), (0.72, 0.6, 0.38)
    B.box((0.72, 3.4, 0.4), at(x, y, a, 0, 0, G + 0.22), white, rot=(0, 0, a), kind="gloss")
    B.box((0.5, 3.0, 0.2), at(x, y, a, 0, 0, G + 0.08), (0.2, 0.22, 0.25), rot=(0, 0, a))
    B.box((0.76, 3.44, 0.1), at(x, y, a, 0, 0, G + 0.4), trim, rot=(0, 0, a), kind="gloss")
    for sgn in (-1, 1):  # raised, tapering prow and stern
        B.box((0.36, 0.9, 0.18), at(x, y, a, 0, sgn * 1.95, G + 0.42), white, rot=(sgn * D(-14), 0, a), kind="gloss")
        B.box((0.38, 0.5, 0.06), at(x, y, a, 0, sgn * 2.25, G + 0.55), trim, rot=(sgn * D(-14), 0, a))
    for sgn in (-1, 1):  # outrigger floats and arms
        B.box((0.13, 3.3, 0.13), at(x, y, a, sgn * 1.75, 0, G + 0.1), bamboo_c, rot=(0, 0, a))
        for dy in (-1.0, 0.0, 1.0):
            B.box((1.75, 0.08, 0.08), at(x, y, a, sgn * 0.88, dy, G + 0.5), bamboo_c, rot=(0, sgn * D(12), a))
    cr = roof or trim
    for dy in (0.0, 1.0):  # canopy posts and roof
        for dx in (-0.28, 0.28):
            B.box((0.05, 0.05, 0.7), at(x, y, a, dx, dy, G + 0.75), (0.9, 0.9, 0.88), rot=(0, 0, a))
    B.box((0.8, 1.4, 0.06), at(x, y, a, 0, 0.5, G + 1.12), cr, rot=(0, 0, a), kind="cloth")
    B.box((0.5, 0.9, 0.3), at(x, y, a, 0, -0.7, G + 0.55), (0.3, 0.3, 0.32), rot=(0, 0, a))  # engine box

def paraw(x, y, a, sail, stripe=None, s=1.0):
    """Paraw: slim double-outrigger sailboat with a tall triangular sail on a mast and boom."""
    hull, bamboo_c = (0.93, 0.93, 0.9), (0.48, 0.36, 0.2)
    p = lambda dx, dy, z: at(x, y, a, dx * s, dy * s, G + z * s)
    B.box((0.5 * s, 3.4 * s, 0.32 * s), p(0, 0, 0.18), hull, rot=(0, 0, a), kind="gloss")
    B.box((0.52 * s, 3.42 * s, 0.06 * s), p(0, 0, 0.35), stripe or sail, rot=(0, 0, a))
    for sgn in (-1, 1):
        B.box((0.3 * s, 0.6 * s, 0.14 * s), p(0, sgn * 1.85, 0.3), hull, rot=(sgn * D(-18), 0, a))
        B.box((0.12 * s, 3.0 * s, 0.12 * s), p(sgn * 1.65, 0, 0.1), bamboo_c, rot=(0, 0, a))
        for dy in (-0.8, 0.8):
            B.box((1.65 * s, 0.07 * s, 0.07 * s), p(sgn * 0.82, dy, 0.42), bamboo_c, rot=(0, sgn * D(8), a))
    for dx in (-1.2, 1.2):  # trampoline nets
        B.box((0.9 * s, 1.5 * s, 0.03 * s), p(dx, 0, 0.44), (0.85, 0.82, 0.72), rot=(0, 0, a))
    B.box((0.08 * s, 0.08 * s, 4.6 * s), p(0, 0.3, 2.5), bamboo_c)
    B.box((0.06 * s, 2.0 * s, 0.06 * s), p(0, 1.25, 0.95), bamboo_c, rot=(D(-6), 0, a))
    B.tri([p(0.01, 0.35, 0.8), p(0.01, 2.25, 1.0), p(0.01, 0.32, 4.75)], sail, kind="cloth")
    B.tri([p(-0.01, 0.35, 0.8), p(-0.01, 0.32, 4.75), p(-0.01, 2.25, 1.0)], tuple(v * 0.85 for v in sail), kind="cloth")
    if stripe:
        for side in (0.02, -0.02):
            B.tri([p(side, 0.36, 2.2), p(side, 1.38, 1.6) if side > 0 else p(side, 0.34, 3.0),
                   p(side, 0.34, 3.0) if side > 0 else p(side, 1.38, 1.6)], stripe, kind="cloth")

def willys_rock(x, y):
    """Dark volcanic-limestone islet off White Beach: tapered, pitted rock with scrub on top,
    concrete steps up from the sand bar and the white statue of the Virgin Mary in her grotto."""
    r = random.Random(71)
    lime = [(0.3, 0.29, 0.27), (0.36, 0.34, 0.31), (0.24, 0.23, 0.22), (0.42, 0.39, 0.35)]
    for k in range(8):  # tapered core, stacked rings of rough blocks
        t = k / 7
        rad = 2.7 * (1 - t * 0.6)
        z = G + 0.3 + k * 0.5
        for i in range(8):
            a = i * TAU / 8 + r.uniform(-0.2, 0.2) + k
            s = r.uniform(0.8, 1.25) * (1 - t * 0.4)
            B.box((s * 1.3, s, 0.7), (x + rad * 0.6 * math.cos(a), y + rad * 0.45 * math.sin(a), z),
                  r.choice(lime), rot=(r.uniform(-0.25, 0.25), r.uniform(-0.25, 0.25), a), jitter=0.1)
    for k in range(16):  # wave-cut base, darker and wet, with foam around it
        a = r.uniform(0, TAU)
        B.box((r.uniform(0.6, 1.1),) * 2 + (0.5,), (x + 2.3 * math.cos(a), y + 1.6 * math.sin(a), G + 0.15), (0.16, 0.17, 0.17), jitter=0.1)
        B.box((r.uniform(0.5, 1.0), 0.18, 0.03), (x + 2.9 * math.cos(a), y + 2.1 * math.sin(a), G + 0.1), (0.97, 0.99, 1.0),
              rot=(0, 0, a + D(90)), jitter=0)
    for k in range(12):  # scrub and pandan on the crown and ledges
        a = r.uniform(0, TAU)
        B.box((r.uniform(0.4, 0.8),) * 2 + (0.45,), (x + r.uniform(-0.9, 0.9), y + r.uniform(-0.6, 0.6), G + 3.7 + r.uniform(0, 0.3)),
              jit((0.2, 0.44, 0.15), 0.15, r))
        B.box((0.35, 0.35, 0.3), (x + 1.6 * math.cos(a), y + 1.1 * math.sin(a), G + r.uniform(1.4, 2.8)), jit((0.22, 0.45, 0.15), 0.15, r))
    gx, gy, gz = x + 0.1, y + 0.4, G + 4.0  # grotto: white arch on a plinth, statue with blue mantle, halo
    B.box((1.6, 1.2, 0.4), (gx, gy, gz), (0.95, 0.95, 0.94))
    B.box((1.4, 0.35, 1.8), (gx, gy - 0.35, gz + 1.05), (0.93, 0.93, 0.91))
    B.cone(0.7, 0.7, 0.35, (gx, gy - 0.35, gz + 1.95), (0.93, 0.93, 0.91), segs=10, rot=(D(90), 0, 0))
    B.box((0.42, 0.34, 0.5), (gx, gy + 0.05, gz + 0.45), (0.98, 0.98, 1.0))
    B.box((0.36, 0.3, 0.55), (gx, gy + 0.05, gz + 0.95), (0.98, 0.98, 1.0))
    B.box((0.48, 0.3, 0.75), (gx, gy + 0.0, gz + 0.85), (0.4, 0.6, 0.92))
    B.box((0.24, 0.24, 0.26), (gx, gy + 0.06, gz + 1.36), (0.98, 0.98, 1.0))
    B.box((0.3, 0.1, 0.32), (gx, gy - 0.06, gz + 1.38), (0.4, 0.6, 0.92))
    B.cone(0.22, 0.22, 0.03, (gx, gy - 0.12, gz + 1.42), (1.0, 0.88, 0.45), segs=12, rot=(D(90), 0, 0), kind="glow")
    for k in range(11):  # steps from the sand bar, with a white handrail
        B.box((0.75, 0.42, 0.14), (x + 2.0 - k * 0.14, y + 2.4 - k * 0.2, G + 0.35 + k * 0.36), (0.93, 0.93, 0.9))
    B.box((0.06, 0.06, 4.4), (x + 2.25, y + 1.4, G + 2.3), (0.97, 0.97, 0.97), rot=(D(29), D(-6), 0))
    B.box((3.6, 2.2, 0.08), (x + 1.8, y + 3.3, G + 0.07), (0.92, 0.88, 0.76))  # sand bar

def beach_umbrella(x, y, c1, c2, r, tilt=0.0):
    """Eight-panel parasol in two alternating colours, on a white pole, with a pair of loungers and towels."""
    tx, ty = math.sin(tilt) * 0.5, 0
    B.box((0.08, 0.08, 2.5), (x + tx / 2, y, G + 1.25), (0.85, 0.86, 0.88), rot=(0, tilt, 0), kind="metal")
    top = (x + tx, y + ty, G + 2.38)
    for k in range(8):
        a0, a1 = k * TAU / 8, (k + 1) * TAU / 8
        c = c1 if k % 2 else c2
        p0 = (x + tx + 1.45 * math.cos(a0), y + 1.45 * math.sin(a0), G + 1.95)
        p1 = (x + tx + 1.45 * math.cos(a1), y + 1.45 * math.sin(a1), G + 1.95)
        B.tri([top, p1, p0], c, kind="cloth")
        B.tri([top, p0, p1], tuple(v * 0.7 for v in c), kind="cloth")
        B.box((0.5, 0.04, 0.16), ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, G + 1.88), c, rot=(0, 0, (a0 + a1) / 2 + D(90)), jitter=0, kind="cloth")
    B.box((0.14, 0.14, 0.14), (top[0], top[1], top[2] + 0.06), (0.95, 0.95, 0.93))
    towels = [(0.2, 0.6, 0.9), (0.98, 0.55, 0.35), (0.98, 0.85, 0.3), (0.3, 0.75, 0.6), (0.95, 0.45, 0.6)]
    for dx in (0.95, -0.95):
        lounger(x + dx, y + 0.4, 0.0, r.choice(towels), r)

def lounger(x, y, a, towel, r=None):
    """Wooden sun lounger with a raised backrest and a towel laid on it."""
    wood = (0.95, 0.93, 0.9)
    for dy in (-0.75, 0.75):
        for dx in (-0.32, 0.32):
            B.box((0.06, 0.06, 0.28), at(x, y, a, dx, dy, G + 0.14), (0.7, 0.7, 0.68), rot=(0, 0, a), kind="metal")
    B.box((0.72, 1.6, 0.08), at(x, y, a, 0, 0.1, G + 0.3), wood, rot=(0, 0, a))
    B.box((0.72, 0.75, 0.08), at(x, y, a, 0, -0.95, G + 0.55), wood, rot=(D(-38), 0, a))
    B.box((0.6, 1.4, 0.04), at(x, y, a, 0, 0.15, G + 0.36), towel, rot=(0, 0, a), kind="cloth")
    B.box((0.6, 0.6, 0.04), at(x, y, a, 0, -0.95, G + 0.6), towel, rot=(D(-38), 0, a), kind="cloth")
    for k in range(3):
        B.box((0.6, 0.06, 0.045), at(x, y, a, 0, -0.3 + k * 0.4, G + 0.37), (0.98, 0.98, 0.95), rot=(0, 0, a), jitter=0)

def sandcastle(x, y, s, r, flag=(0.95, 0.25, 0.2)):
    """Sandcastle with a keep, four round towers with crenellations, a gate, a moat ring and a flag."""
    c, cd = (0.92, 0.84, 0.66), (0.84, 0.74, 0.56)
    B.cone(1.25 * s, 1.25 * s, 0.04, (x, y, G + 0.01), (0.78, 0.68, 0.52), segs=12, jitter=0)  # dug moat
    B.box((1.4 * s, 1.2 * s, 0.5 * s), (x, y, G + 0.25 * s), c)
    for i in range(5):
        B.box((0.16 * s, 0.16 * s, 0.14 * s), (x - 0.56 * s + i * 0.28 * s, y + 0.55 * s, G + 0.56 * s), cd)
    B.box((0.7 * s, 0.6 * s, 0.5 * s), (x, y, G + 0.75 * s), c)
    for dx, dy in ((-0.65, -0.55), (0.65, -0.55), (-0.65, 0.55), (0.65, 0.55)):
        B.cone(0.24 * s, 0.2 * s, 0.8 * s, (x + dx * s, y + dy * s, G + 0.4 * s), c, segs=8)
        for k in range(4):
            a = k * TAU / 4 + 0.4
            B.box((0.08 * s, 0.08 * s, 0.1 * s), (x + dx * s + 0.17 * s * math.cos(a), y + dy * s + 0.17 * s * math.sin(a), G + 0.85 * s), cd)
    B.cone(0.3 * s, 0.04 * s, 0.5 * s, (x, y, G + 1.25 * s), cd, segs=8)
    B.box((0.3 * s, 0.05, 0.36 * s), (x, y + 0.61 * s, G + 0.18 * s), (0.45, 0.38, 0.28), jitter=0)
    B.box((0.03, 0.03, 0.7 * s), (x, y, G + 1.7 * s), (0.9, 0.9, 0.9))
    B.tri([(x, y, G + 2.0 * s), (x + 0.4 * s, y, G + 1.9 * s), (x, y, G + 1.78 * s)], flag, kind="cloth")
    B.tri([(x, y, G + 2.0 * s), (x, y, G + 1.78 * s), (x + 0.4 * s, y, G + 1.9 * s)], flag, kind="cloth")

def bucket_spade(x, y, color, r):
    B.cone(0.2, 0.26, 0.36, (x, y, G + 0.18), color, segs=8, kind="gloss")
    B.box((0.05, 0.05, 0.4), (x + 0.4, y + 0.1, G + 0.16), (0.95, 0.85, 0.2), rot=(D(70), 0, 0.4))
    B.box((0.18, 0.04, 0.2), (x + 0.4, y - 0.12, G + 0.04), (0.95, 0.85, 0.2), rot=(D(80), 0, 0.4))

def starfish(x, y, a, r):
    c = jit(r.choice([(0.95, 0.45, 0.3), (0.98, 0.6, 0.3), (0.9, 0.35, 0.35)]), 0.08, r)
    for k in range(5):
        aa = a + k * TAU / 5
        B.box((0.06, 0.2, 0.04), (x + 0.09 * math.cos(aa), y + 0.09 * math.sin(aa), G + 0.02), c, rot=(0, 0, aa + D(90)), jitter=0)

def shell(x, y, a, r):
    c = jit(r.choice([(1.0, 0.88, 0.82), (0.98, 0.8, 0.75), (0.95, 0.92, 0.86), (0.98, 0.72, 0.6)]), 0.05, r)
    B.cone(0.14, 0.02, 0.06, (x, y, G + 0.03), c, segs=6, rot=(0, 0, a), scale=(1, 0.75, 1))
    for k in (-1, 0, 1):
        B.box((0.02, 0.15, 0.065), (x + k * 0.05, y, G + 0.03), tuple(v * 0.88 for v in c), rot=(0, 0, a + k * 0.35), jitter=0)

def coconut(x, y, r):
    B.cone(0.15, 0.12, 0.22, (x, y, G + 0.11), (0.36, 0.25, 0.13), segs=6, rot=(D(80), 0, r.uniform(0, TAU)))

def sand_ripples(r, x0, x1, y0, y1, n):
    """Long, shallow wind ripples across the dry sand."""
    k = 0
    while k < n:
        x, y = r.uniform(x0, x1), r.uniform(y0, y1)
        if in_clear(x, y, 0.4):
            continue
        k += 1
        L = r.uniform(1.6, 3.6)
        a = r.uniform(-0.25, 0.25)
        for seg in range(3):
            sx, sy = rot2((seg - 1) * L / 3, 0, a)
            B.box((L / 3 + 0.05, 0.07, 0.015), (x + sx, y + sy + 0.12 * math.sin(seg * 1.7 + x), G + 0.008),
                  jit(mix(SAND, SAND_DK, 0.5), 0.02, r), rot=(0, 0, a + 0.2 * math.sin(seg + y)), jitter=0)

def footprints(r, x, y, a, n):
    for k in range(n):
        side = 0.13 if k % 2 else -0.13
        px, py = at(x, y, a, side, k * 0.42, 0)[:2]
        if in_clear(px, py, 0.3):
            continue
        B.box((0.13, 0.24, 0.012), (px, py, G + 0.006), (0.86, 0.77, 0.6), rot=(0, 0, a), jitter=0)

def foam_line(y, amp, freq, phase, x0, x1, w, color, z, step=1.6):
    """Wavy band of surf foam along the shore."""
    x = x0
    while x < x1:
        ya = y + amp * math.sin(x * freq + phase)
        yb = y + amp * math.sin((x + step) * freq + phase)
        B.quad([(x, ya, G + z), (x + step, yb, G + z), (x + step, yb + w, G + z), (x, ya + w, G + z)], color)
        x += step

def nipa_bar(x, y, a, r):
    """Beachfront bar: bamboo posts, a thatched hip roof, a counter with stools, and a string of lights."""
    post = (0.5, 0.38, 0.22)
    for dx in (-1.7, 1.7):
        for dy in (-1.3, 1.3):
            B.box((0.18, 0.18, 2.3), at(x, y, a, dx, dy, G + 1.15), post, rot=(0, 0, a))
    B.box((3.2, 0.55, 1.0), at(x, y, a, 0, -1.0, G + 0.5), (0.62, 0.45, 0.25), rot=(0, 0, a))
    B.box((3.4, 0.75, 0.1), at(x, y, a, 0, -1.0, G + 1.05), (0.42, 0.28, 0.16), rot=(0, 0, a))
    for k in range(5):  # roof thatch in layered tiers
        B.cone(2.9 - k * 0.45, 2.45 - k * 0.45, 0.32, (x, y, G + 2.45 + k * 0.28), jit((0.72, 0.58, 0.32), 0.05, r),
               segs=4, rot=(0, 0, a + D(45)), scale=(1.25, 0.95, 1), jitter=0.06)
    for k in range(11):
        B.box((0.1, 0.1, 0.1), at(x, y, a, -2.0 + k * 0.4, -1.75, G + 2.15 - 0.18 * math.sin(k / 10 * math.pi)),
              r.choice([(1, 0.85, 0.4), (1, 0.5, 0.4), (0.5, 0.9, 1), (0.6, 1, 0.6)]), kind="glow")
    for k in range(3):
        B.cone(0.22, 0.22, 0.7, at(x, y, a, -1 + k, -1.9, G + 0.35), (0.6, 0.4, 0.2), segs=8)
    for k in range(4):  # bottles on the counter
        B.box((0.08, 0.08, 0.22), at(x, y, a, -1.2 + k * 0.7, -1.0, G + 1.2), r.choice([(0.3, 0.6, 0.3), (0.6, 0.35, 0.2)]), kind="glass")

def lifeguard_tower(x, y):
    wood, red = (0.95, 0.94, 0.9), (0.9, 0.22, 0.18)
    for dx in (-0.6, 0.6):
        for dy in (-0.6, 0.6):
            B.box((0.12, 0.12, 2.4), (x + dx, y + dy, G + 1.2), wood, rot=(dy * 0.08, -dx * 0.08, 0))
    B.box((1.7, 1.7, 0.12), (x, y, G + 2.4), wood)
    B.box((1.7, 0.08, 0.6), (x, y - 0.82, G + 2.75), red)
    for dx in (-0.82, 0.82):
        B.box((0.08, 1.7, 0.6), (x + dx, y, G + 2.75), red)
    B.cone(1.35, 0.1, 0.6, (x, y, G + 3.65), red, segs=4, rot=(0, 0, D(45)))
    for k in range(6):
        B.box((0.7, 0.08, 0.06), (x, y + 0.95 + k * 0.15, G + 0.3 + k * 0.36), wood)
    B.box((0.06, 0.06, 1.4), (x + 0.7, y - 0.7, G + 3.6), wood)
    for side in (1, -1):
        B.tri([(x + 0.7, y - 0.7, G + 4.3), (x + 0.7, y - 0.7, G + 3.9), (x + 1.3, y - 0.7, G + 4.1)][::side], (0.95, 0.85, 0.15), kind="cloth")

def island(x, y, w, h, r, green=(0.36, 0.42, 0.34), rock=(0.52, 0.42, 0.44)):
    """Distant faceted island: a hazy rock base, a green crown and a thin sand fringe."""
    B.cone(w, w * 0.35, h, (x, y, G + h / 2), rock, segs=7, scale=(1.5, 0.55, 1), jitter=0.06)
    B.cone(w * 0.75, w * 0.15, h * 0.5, (x + w * 0.1, y, G + h * 0.95), green, segs=7, scale=(1.5, 0.55, 1), jitter=0.06)
    B.cone(w * 1.08, w * 1.04, 0.2, (x, y, G + 0.12), (0.93, 0.8, 0.7), segs=9, scale=(1.5, 0.55, 1), jitter=0)

def tiki_torch(x, y, r):
    """Bamboo tiki torch: a lashed pole, a woven cup and a flickering flame."""
    B.box((0.1, 0.1, 1.9), (x, y, G + 0.95), (0.62, 0.5, 0.3))
    for z in (0.5, 1.1, 1.6):
        B.box((0.13, 0.13, 0.05), (x, y, G + z), (0.42, 0.32, 0.18))
    B.cone(0.1, 0.17, 0.3, (x, y, G + 2.0), (0.4, 0.28, 0.15), segs=6)
    B.cone(0.13, 0.02, 0.5, (x, y, G + 2.4), (1.0, 0.55, 0.15), segs=6, kind="flame", jitter=0)
    B.cone(0.07, 0.01, 0.3, (x, y, G + 2.34), (1.0, 0.85, 0.35), segs=5, kind="flame", jitter=0)

def bonfire(x, y, r):
    """Sunset beach bonfire: a ring of stones, crossed driftwood, flames and embers, with log seats."""
    for k in range(10):
        a = k * TAU / 10
        B.box((0.26, 0.22, 0.18), (x + 0.75 * math.cos(a), y + 0.75 * math.sin(a), G + 0.09), jit((0.42, 0.4, 0.38), 0.1, r), rot=(0, 0, a))
    for k in range(5):
        a = k * TAU / 5 + 0.3
        B.box((1.1, 0.14, 0.14), (x, y, G + 0.18), (0.4, 0.3, 0.2), rot=(0, D(18), a))
    B.cone(0.38, 0.04, 0.75, (x, y, G + 0.5), (1.0, 0.45, 0.1), segs=6, kind="flame", jitter=0)
    B.cone(0.22, 0.02, 0.95, (x + 0.12, y - 0.08, G + 0.6), (1.0, 0.7, 0.2), segs=5, kind="flame", jitter=0)
    B.cone(0.18, 0.01, 0.6, (x - 0.15, y + 0.1, G + 0.5), (1.0, 0.9, 0.45), segs=5, kind="flame", jitter=0)
    B.cone(0.6, 0.6, 0.03, (x, y, G + 0.03), (0.9, 0.3, 0.08), segs=10, kind="glow", jitter=0)
    for a in (D(30), D(150), D(270)):
        B.box((1.4, 0.34, 0.34), (x + 1.7 * math.cos(a), y + 1.7 * math.sin(a), G + 0.17), (0.5, 0.38, 0.26), rot=(0, 0, a + D(90)))

def beach_ball(x, y, r):
    cols = [(0.95, 0.2, 0.2), (0.98, 0.98, 0.95), (0.2, 0.5, 0.95), (0.98, 0.85, 0.2), (0.98, 0.98, 0.95), (0.3, 0.8, 0.4)]
    for k in range(6):
        B.cone(0.24, 0.24, 0.42, (x, y, G + 0.24), cols[k], segs=6, rot=(D(90), 0, k * TAU / 12), kind="gloss", jitter=0)

def swim_ring(x, y, color):
    for k in range(10):
        a = k * TAU / 10
        B.box((0.3, 0.22, 0.18), (x + 0.42 * math.cos(a), y + 0.42 * math.sin(a), G + 0.1), color if k % 2 else (0.98, 0.98, 0.98),
              rot=(0, 0, a + D(90)), kind="gloss", jitter=0)

def crab(x, y, a, r):
    c = (0.9, 0.35, 0.2)
    B.box((0.26, 0.2, 0.1), (x, y, G + 0.07), c, rot=(0, 0, a))
    for sgn in (-1, 1):
        B.box((0.1, 0.08, 0.06), at(x, y, a, sgn * 0.2, 0.12, G + 0.06), c, rot=(0, 0, a))
        for k in range(3):
            B.box((0.14, 0.025, 0.025), at(x, y, a, sgn * 0.17, -0.07 + k * 0.06, G + 0.03), c, rot=(0, 0, a))
    for sgn in (-0.06, 0.06):
        B.box((0.03, 0.03, 0.08), at(x, y, a, sgn, 0.08, G + 0.15), (0.05, 0.05, 0.05), rot=(0, 0, a))

def gull(x, y, z, a, s=1.0):
    """A gliding seagull, seen as a white body with bent grey-tipped wings."""
    B.box((0.12 * s, 0.45 * s, 0.1 * s), (x, y, z), (0.97, 0.97, 0.96), rot=(0, 0, a))
    for sgn in (-1, 1):
        B.box((0.55 * s, 0.16 * s, 0.03 * s), at(x, y, a, sgn * 0.27 * s, 0, z + 0.08 * s), (0.95, 0.95, 0.95), rot=(0, sgn * D(-18), a))
        B.box((0.4 * s, 0.13 * s, 0.03 * s), at(x, y, a, sgn * 0.7 * s, -0.03 * s, z + 0.1 * s), (0.55, 0.57, 0.6), rot=(0, sgn * D(14), a))

def theme_boracay():
    r = random.Random(15)
    # sand: dry and warm near the board, a darker wet band at the water's edge
    cell = 2.5
    for i in range(int(180 / cell)):
        for j in range(int(75 / cell)):
            x0, y0 = -90 + i * cell, SHORE - 1.5 + j * cell
            yc = y0 + cell / 2
            c = mix(WET, SAND, (yc - SHORE) / 3.0) if yc < SHORE + 3 else mix(SAND, (0.94, 0.86, 0.7), (yc - 2) / 25)
            B.quad([(x0, y0, G), (x0 + cell, y0, G), (x0 + cell, y0 + cell, G), (x0, y0 + cell, G)], jit(c, 0.025, r), jitter=0)
    sand_ripples(r, -30, 30, SHORE + 2.0, 13, 90)
    for (x, y, a, n) in ((9.5, -2.0, D(200), 16), (-10.5, 0.5, D(170), 14), (4.0, 8.0, D(90), 18), (-6.0, 9.5, D(-80), 14)):
        footprints(r, x, y, a, n)
    for k in range(70):  # shells, starfish and coconuts on the sand
        x, y = r.uniform(-24, 24), r.uniform(SHORE + 0.4, 12)
        if in_clear(x, y, 0.4):
            continue
        (starfish if k % 6 == 0 else shell)(x, y, r.uniform(0, TAU), r)
    for (x, y) in ((-13.2, 3.2), (-12.6, 3.6), (14.6, 1.8), (15.1, 2.4), (-17.0, -2.0), (19.5, 0.2)):
        coconut(x, y, r)
    # surf: foam fringes, wet sheen and lacy wave edges
    foam_line(SHORE - 0.05, 0.25, 0.32, 0.0, -90, 90, 0.35, (0.99, 0.99, 1.0), 0.02)
    foam_line(SHORE - 0.7, 0.3, 0.26, 1.3, -90, 90, 0.22, (0.92, 0.98, 0.98), 0.05)
    foam_line(SHORE - 1.9, 0.35, 0.21, 2.4, -90, 90, 0.16, (0.85, 0.96, 0.96), 0.07)
    for k in range(40):
        B.box((r.uniform(0.4, 1.4), 0.12, 0.02), (r.uniform(-40, 40), SHORE + r.uniform(0.1, 0.5), G + 0.008), (0.86, 0.8, 0.68), jitter=0)
    # sea: turquoise shallows deepening to blue, with wave crests and glints
    bands = [(SHORE + 0.3, SHORE - 2.0, (0.62, 0.92, 0.88)), (SHORE - 2.0, SHORE - 4.5, (0.4, 0.86, 0.84)),
             (SHORE - 4.5, SHORE - 8.0, (0.2, 0.74, 0.78)), (SHORE - 8.0, SHORE - 13.0, (0.12, 0.6, 0.7)),
             (SHORE - 13.0, SHORE - 22.0, (0.08, 0.48, 0.62)), (SHORE - 22.0, SHORE - 40.0, (0.08, 0.38, 0.55)),
             (SHORE - 40.0, -220.0, (0.18, 0.36, 0.5))]
    for i, (y0, y1, c) in enumerate(bands):
        B.box((260, y0 - y1, 0.06), (0, (y0 + y1) / 2, G + 0.0 + i * 0.003), c, kind="water", jitter=0.0)
    for k in range(70):  # sandy patches and coral shadows in the shallows
        B.box((r.uniform(0.6, 2.2), r.uniform(0.3, 0.9), 0.02), (r.uniform(-45, 45), r.uniform(SHORE - 7, SHORE - 1), G + 0.07),
              (0.48, 0.88, 0.86) if k % 3 else (0.22, 0.58, 0.6), kind="water", jitter=0.05)
    for k in range(140):
        x = r.uniform(-90, 90); y = r.uniform(SHORE - 6, -110)
        B.box((r.uniform(1.0, 3.6), 0.14, 0.04), (x, y, G + 0.1), (0.85, 0.96, 0.98), kind="water", jitter=0.0)
    SX, SY = 1.0, -46.0  # low sun with halos, and its glittering path across the water
    B.cone(2.1, 2.1, 0.2, (SX, SY, G + 5.6), (1.0, 0.86, 0.5), segs=24, rot=(D(90), 0, 0), kind="glow", jitter=0)
    B.cone(2.7, 2.7, 0.1, (SX, SY - 0.3, G + 5.6), (1.0, 0.72, 0.45), segs=24, rot=(D(90), 0, 0), kind="glow", jitter=0)
    B.cone(3.6, 3.6, 0.1, (SX, SY - 0.6, G + 5.6), (1.0, 0.6, 0.45), segs=24, rot=(D(90), 0, 0), kind="glow", jitter=0)
    for k in range(40):
        t = k / 40
        y = SY + 3 + t * (SHORE - 4 - SY - 3)
        w = 0.6 + t * 2.4
        if r.random() < 0.3:
            continue
        B.box((w * r.uniform(0.4, 1.0), 0.18 + t * 0.3, 0.02), (SX + r.uniform(-0.8, 0.8) * (1 + t), y, G + 0.12),
              mix((1.0, 0.72, 0.4), (1.0, 0.88, 0.66), t), kind="glow", jitter=0.0)
    for (x, y, w, h, g) in ((-42, -78, 13, 4.0, (0.4, 0.44, 0.38)), (-26, -86, 8, 2.4, (0.46, 0.46, 0.42)),
                            (36, -80, 15, 4.6, (0.4, 0.44, 0.38)), (58, -88, 10, 3.0, (0.46, 0.46, 0.42)),
                            (12, -98, 7, 1.8, (0.55, 0.5, 0.5))):
        island(x, y, w, h, r, green=g)
    willys_rock(-10.5, -17.5)
    paraw(3.5, -24, 0.3, (0.95, 0.25, 0.2), stripe=(0.98, 0.98, 0.95))
    paraw(14, -29, -0.2, (0.98, 0.82, 0.2), stripe=(0.2, 0.5, 0.85))
    paraw(22, -40, 0.5, (0.2, 0.72, 0.72))
    paraw(-20, -33, -0.4, (0.6, 0.3, 0.75), stripe=(0.98, 0.98, 0.95))
    paraw(-30, -46, 0.2, (0.95, 0.5, 0.25), s=0.9)
    paraw(32, -52, -0.3, (0.95, 0.95, 0.92), stripe=(0.85, 0.2, 0.15), s=0.9)
    for (x, y, a, tr, rf) in ((10.0, -11.0, D(80), (0.15, 0.45, 0.85), (0.95, 0.95, 0.95)),
                              (16.0, -12.0, D(95), (0.88, 0.22, 0.2), (0.98, 0.85, 0.3)),
                              (-17.5, -11.0, D(100), (0.15, 0.62, 0.38), (0.95, 0.95, 0.95)),
                              (22.0, -14.5, D(70), (0.98, 0.72, 0.12), (0.2, 0.5, 0.85)),
                              (-24.0, -13.5, D(85), (0.2, 0.5, 0.85), (0.95, 0.4, 0.35))):
        banca(x, y, a, tr, roof=rf)
    # palms leaning over the sand, and beach bars set back
    for (x, y, lean, s_) in ((-12.5, 4.5, 0.6, 1.25), (-15.5, -1.5, 0.45, 1.15), (-20, 3.0, 0.35, 1.2), (-26, -0.5, 0.5, 1.1),
                             (13.0, 5.0, 0.55, 1.2), (16.5, -2.0, 0.5, 1.2), (21.5, 2.5, 0.4, 1.15), (28, -1.0, 0.55, 1.1),
                             (-11.0, 11.0, 0.5, 1.3), (12.0, 12.0, 0.45, 1.3)):
        palm(x, y, lean=lean, ang=D(-90) + r.uniform(-0.6, 0.6) - (0.5 if x < 0 else -0.5), r=r, s=s_)
    scatter(lambda x, y, rr: palm(x, y, lean=rr.uniform(0.2, 0.5), r=rr, s=1.1), 26, 26, 55, 51, arc=(D(12), D(168)))
    for (x, y, a) in ((-24, 7.5, D(180)), (25, 8.0, D(180)), (-34, 4.0, D(185)), (35, 5.0, D(175))):
        nipa_bar(x, y, a, r)
    lifeguard_tower(19.0, -3.2)
    # umbrellas, loungers, sandcastles and people on both sides of the board
    for (x, y, c1, c2) in ((9.8, -3.6, (0.95, 0.42, 0.3), (0.98, 0.95, 0.9)), (-10.0, -3.2, (0.25, 0.6, 0.92), (0.98, 0.95, 0.9)),
                           (12.5, 1.8, (0.98, 0.82, 0.2), (0.98, 0.95, 0.9)), (-13.5, 1.0, (0.3, 0.75, 0.45), (0.98, 0.95, 0.9)),
                           (-17.5, -4.6, (0.95, 0.5, 0.7), (0.98, 0.95, 0.9)), (17.5, 3.0, (0.2, 0.55, 0.9), (0.98, 0.85, 0.3))):
        beach_umbrella(x, y, c1, c2, r)
    sandcastle(8.6, -6.0, 1.0, r)
    sandcastle(-8.2, -5.6, 0.75, r, flag=(0.2, 0.5, 0.95))
    sandcastle(10.5, 6.5, 0.8, r, flag=(0.98, 0.8, 0.2))
    bucket_spade(9.8, -5.6, (0.95, 0.3, 0.25), r)
    bucket_spade(-7.0, -5.0, (0.2, 0.6, 0.95), r)
    for (x, y, c) in ((-11.6, -6.0, (0.98, 0.78, 0.12)), (-13.2, -5.9, (0.92, 0.26, 0.2)), (14.2, -6.3, (0.2, 0.6, 0.9))):
        B.box((0.7, 2.6, 0.28), (x, y, G + 0.14), c, rot=(0, 0, D(10)), kind="gloss")
        B.box((0.5, 0.8, 0.06), (x, y + 0.1, G + 0.3), (0.12, 0.12, 0.12), rot=(0, 0, D(10)))
    for (x, y) in ((8.0, -0.8), (-8.0, -0.8), (7.6, -5.0), (-7.4, -4.0)):
        tiki_torch(x, y, r)
    bonfire(12.9, -3.9, r)
    beach_ball(7.9, -2.4, r)
    swim_ring(4.2, SHORE - 2.6, (0.95, 0.4, 0.6))
    swim_ring(-12.5, SHORE - 3.4, (0.98, 0.75, 0.15))
    for k in range(7):
        x, y = r.choice([-1, 1]) * r.uniform(7.8, 14), r.uniform(SHORE + 0.4, -1.5)
        if not in_clear(x, y, 0.5):
            crab(x, y, r.uniform(0, TAU), r)
    for (x, y, z, a, s_) in ((-4, -22, 7.5, 0.4, 1.0), (-2.6, -24, 8.2, 0.6, 0.9), (6, -28, 9.5, -0.3, 1.0), (12, -18, 6.8, 2.6, 0.9),
                             (-14, -30, 10.0, 1.2, 1.1), (18, -34, 11.0, 0.2, 1.0), (1.5, -40, 12.0, 0.9, 1.2)):
        gull(x, y, G + z, a, s_)
    people = [((0.95, 0.4, 0.3), (0.2, 0.3, 0.6)), ((0.3, 0.7, 0.9), (0.95, 0.95, 0.9)), ((0.98, 0.95, 0.9), (0.85, 0.3, 0.3)),
              ((0.98, 0.8, 0.2), (0.2, 0.25, 0.3)), ((0.4, 0.8, 0.5), (0.3, 0.45, 0.8))]
    for (x, y, a) in ((8.2, -4.6, 0.6), (-9.0, -4.4, -0.3), (11.5, -1.0, 2.4), (-12.0, -1.5, 3.4), (15.0, -5.2, 1.0),
                      (-15.5, -6.2, 0.2), (6.5, -6.6, 2.8), (-6.8, -6.8, 1.6), (18.5, 5.5, 3.0), (-18.0, 4.5, 3.2),
                      (-22.0, -5.0, 0.4), (23.5, -5.5, 2.2)):
        sh, pa = r.choice(people)
        person(x, y, a, shirt=sh, pants=pa, s=0.7)
    for k in range(6):  # swimmers' heads in the shallows
        x = r.choice([-1, 1]) * r.uniform(5, 20)
        B.box((0.2, 0.2, 0.22), (x, SHORE - r.uniform(2.5, 5), G + 0.12), (0.55, 0.4, 0.3))
    for (x, y, rr, hh) in ((-42, 18, 14, 6), (38, 20, 16, 7), (0, 42, 20, 9)):
        lump(x, y, rr, hh, r, color=(0.18, 0.42, 0.14), sx=1.0, segs=14)
    for (x, y, z, s_) in ((-34, -84, 15, 2.0), (-10, -95, 20, 1.6), (26, -88, 16, 2.2), (52, -76, 13, 1.6), (-56, -74, 12, 1.5)):
        lowpoly_cloud(x, y, z, s_, r)
    return dict(sky="#f39a78", fog="#ffcfa6", sun="#ffc284", fill=0.7, skyLight="#ffe3c6", hideTable=True,
                sunAt=[1.0, -46.0],  # the painted sun (SX, SY above), so the key light comes from it
                board=dict(light="#f2e3c4", dark="#dcc69c", line="#fffaf0", corner="#f07a55"))

# ------------------------------------------------------------------ low-poly trees and clouds
# Faceted, hand-made low-poly look (Joseph's reference, 2026-12-21): lumpy canopies on a bent,
# twisted trunk with roots, rocks at the foot, and clouds of piled-up faceted lumps.
# Each map calls these with its own random generator. To keep every map's layout exactly as it
# was, the old helper (kept as _old_<name>) is replayed against a builder that draws nothing, so
# it uses up the same random numbers; the new shape then gets its own generator seeded by place.

class _NoDraw:
    def __getattr__(self, name):
        return lambda *a, **k: None

def _replay(fn, *a, **k):
    global B
    keep = B
    B = _NoDraw()
    try:
        fn(*a, **k)
    finally:
        B = keep

def _seeded(x, y, salt=0):
    return random.Random(int(round(x * 97)) * 100003 + int(round(y * 89)) * 7919 + salt)

BARK = (0.4, 0.17, 0.09)
ROCK = (0.5, 0.41, 0.38)
LEAF_TINT = (0.34, 0.5, 0.15)

def _near(x, y):
    return math.hypot(x, y) < 20

def _lod(x, y):
    d = math.hypot(x, y)
    return 2 if d < 20 else 1 if d < 34 else 0

def _green(c, rr):
    return jit(mix(c, LEAF_TINT, 0.3), 0.08, rr)

def _trunk(x, y, h, r0, r1, rr, lean=0.12):
    """Bent, slightly twisted six-sided trunk with a flared foot. Returns the top point."""
    a = rr.uniform(0, TAU)
    twist = rr.uniform(-0.6, 0.6)
    wob = rr.uniform(0, TAU)
    rings, top = [], None
    for i in range(6):
        t = i / 5
        cx = x + math.cos(a) * lean * h * t ** 1.5 + math.sin(t * 3.2 + wob) * 0.05 * h
        cy = y + math.sin(a) * lean * h * t ** 1.5 + math.cos(t * 2.7 + wob) * 0.04 * h
        z = G - 0.05 + h * t
        rad = (r0 + (r1 - r0) * t) * (1.4 if i == 0 else 1.0)
        rings.append([(cx + math.cos(k * TAU / 6 + twist * t) * rad, cy + math.sin(k * TAU / 6 + twist * t) * rad, z)
                      for k in range(6)])
        top = V((cx, cy, z))
    B.loft(rings, jit(BARK, 0.06, rr), jitter=0.06)
    return top

def _limb(start, a, tilt, length, r0, rr):
    """Tapered limb from `start` (thick end) toward angle `a`, `tilt` radians from straight up."""
    d = V((math.sin(tilt) * math.cos(a), math.sin(tilt) * math.sin(a), math.cos(tilt)))
    B.cone(r0, r0 * 0.3, length, start + d * (length / 2), jit(BARK, 0.06, rr), segs=5, rot=(0, tilt, a))
    return start + d * length

def _roots(x, y, s, rr, n=4):
    for k in range(n):
        a = k * TAU / n + rr.uniform(-0.4, 0.4)
        _limb(V((x, y, G + 0.22 * s)), a, math.pi - 1.25, 0.75 * s, 0.1 * s, rr)

def _foot(x, y, s, rr, palette):
    """A rock or two and a clump of grass at the foot of the tree."""
    if rr.random() < 0.6:
        for k in range(rr.randint(1, 2)):
            a = rr.uniform(0, TAU)
            B.blob(rr.uniform(0.22, 0.35) * s, (x + math.cos(a) * 0.45 * s, y + math.sin(a) * 0.45 * s, G + 0.06 * s),
                   jit(ROCK, 0.06, rr), scale=(1.2, 1.0, 0.8), subdiv=1, seed=rr.randint(0, 1 << 30))
        a = rr.uniform(0, TAU)
        B.blob(0.24 * s, (x + math.cos(a) * 0.5 * s, y + math.sin(a) * 0.5 * s, G + 0.05 * s), _green(palette[0], rr),
               scale=(1.3, 1.1, 0.6), subdiv=1, kind="leaf", seed=rr.randint(0, 1 << 30))

def tree(x, y, s=1.0, palette=((0.13, 0.36, 0.11), (0.18, 0.43, 0.13), (0.1, 0.3, 0.09)), r=None, trunk_h=1.0):
    _replay(_old_tree, x, y, s, palette, r, trunk_h)
    rr = _seeded(x, y, 1)
    lod = _lod(x, y)  # 2 near the board, 1 middle distance, 0 far away
    h = (1.25 + 0.45 * trunk_h) * s
    top = _trunk(x, y, h, 0.2 * s, 0.12 * s, rr)
    if lod == 2:
        _roots(x, y, s, rr)
    leaf = lambda: _green(rr.choice(palette), rr)
    sd = lambda: rr.randint(0, 1 << 30)
    B.blob(1.05 * s, top + V((0, 0, 0.45 * s)), leaf(), scale=(1.3, 1.2, 0.78), subdiv=2 if lod == 2 else 1, kind="leaf", seed=sd(),
           rot_z=rr.uniform(0, TAU))
    n = (2, 4, rr.randint(4, 6))[lod]
    a0 = rr.uniform(0, TAU)
    for k in range(n):
        a = a0 + k * TAU / n + rr.uniform(-0.3, 0.3)
        d = rr.uniform(0.75, 1.05) * s
        B.blob(rr.uniform(0.55, 0.8) * s, top + V((math.cos(a) * d, math.sin(a) * d, rr.uniform(-0.15, 0.45) * s)), leaf(),
               scale=(1.15, 1.1, 0.85), subdiv=2 if lod == 2 and k % 2 == 0 else 1, kind="leaf", seed=sd(), rot_z=rr.uniform(0, TAU))
    # limbs reaching out of the crown, each with its own small tuft
    for k in range((0, 1, rr.randint(1, 2))[lod]):
        a = rr.uniform(0, TAU)
        end = _limb(V((x, y, G)) + (top - V((x, y, G))) * 0.62, a, rr.uniform(0.9, 1.15), 0.95 * s, 0.07 * s, rr)
        B.blob(0.42 * s, end + V((0, 0, 0.12 * s)), leaf(), scale=(1.25, 1.15, 0.7), subdiv=1, kind="leaf", seed=sd())
    if lod == 2:
        _foot(x, y, s, rr, palette)

def coconut_palm(x, y, h, lean, ang, s, r):
    """Coconut palm: a ringed, curving trunk and a full crown of long fronds that arch and droop."""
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

def palm(x, y, h=None, lean=None, ang=None, s=1.0, r=None):
    r = r or rnd
    h = h or r.uniform(3.6, 5.2) * s
    lean = r.uniform(0.15, 0.45) if lean is None else lean
    ang = r.uniform(0, TAU) if ang is None else ang
    _replay(_old_palm, x, y, h, lean, ang, s, r)
    coconut_palm(x, y, h, lean, ang, s, _seeded(x, y, 6))

def acacia(x, y, s=1.0, r=None):
    _replay(_old_acacia, x, y, s, r)
    rr = _seeded(x, y, 2)
    near = _near(x, y)
    palette = [(0.16, 0.38, 0.12), (0.21, 0.45, 0.14), (0.13, 0.32, 0.1)]
    leaf = lambda: _green(rr.choice(palette), rr)
    sd = lambda: rr.randint(0, 1 << 30)
    top = _trunk(x, y, 2.2 * s, 0.24 * s, 0.15 * s, rr, lean=0.08)
    if near:
        _roots(x, y, s * 1.1, rr)
    B.blob(1.45 * s, top + V((0, 0, 0.75 * s)), leaf(), scale=(1.45, 1.4, 0.5), subdiv=2 if near else 1, kind="leaf", seed=sd(),
           rot_z=rr.uniform(0, TAU))
    a0 = rr.uniform(0, TAU)
    for k in range(5):
        a = a0 + k * TAU / 5 + rr.uniform(-0.25, 0.25)
        end = _limb(top - V((0, 0, 0.35 * s)), a, rr.uniform(0.85, 1.1), 1.35 * s, 0.09 * s, rr) if k < 3 else \
            top + V((math.cos(a) * 1.2 * s, math.sin(a) * 1.2 * s, 0.2 * s))
        B.blob(rr.uniform(0.7, 0.95) * s, end + V((0, 0, 0.35 * s)), leaf(), scale=(1.35, 1.3, 0.55),
               subdiv=2 if near and k < 3 else 1, kind="leaf", seed=sd(), rot_z=rr.uniform(0, TAU))
    if near:
        _foot(x, y, s, rr, palette)

def bush(x, y, s=1.0, palette=((0.14, 0.38, 0.11), (0.19, 0.44, 0.13)), flowers=None, r=None):
    _replay(_old_bush, x, y, s, palette, flowers, r)
    rr = _seeded(x, y, 3)
    for k in range(rr.randint(2, 3)):
        rad = rr.uniform(0.36, 0.5) * s
        B.blob(rad, (x + rr.uniform(-0.28, 0.28) * s, y + rr.uniform(-0.28, 0.28) * s, G + rad * 0.35), _green(rr.choice(palette), rr),
               scale=(1.15, 1.1, 0.9), subdiv=1, kind="leaf", seed=rr.randint(0, 1 << 30), rot_z=rr.uniform(0, TAU))
    if flowers:
        for k in range(rr.randint(3, 5)):
            B.blob(0.08 * s, (x + rr.uniform(-0.38, 0.38) * s, y + rr.uniform(-0.38, 0.38) * s, G + rr.uniform(0.32, 0.55) * s),
                   jit(flowers, 0.1, rr), subdiv=1, kind="leaf", seed=k, rough=0.05, flat=1.0)

def _cloud_heap(x, y, z, s, rr, top, under):
    """A big faceted lump in the middle with smaller ones piled round its flat base."""
    sd = lambda: rr.randint(0, 1 << 30)
    B.blob(2.0 * s, (x + rr.uniform(-0.5, 0.5) * s, y, z + 0.7 * s), jit(top, 0.02, rr), scale=(1.25, 0.9, 1.0), subdiv=2,
           seed=sd(), rough=0.12, under=under, flat=0.45, rot_z=rr.uniform(0, TAU))
    n = rr.randint(6, 9)
    for k in range(n):
        t = (k + 0.5) / n
        rad = rr.uniform(0.6, 1.25) * s * (1.0 - 0.45 * abs(t - 0.5) * 2)
        B.blob(rad, (x + (t - 0.5) * 7.0 * s + rr.uniform(-0.3, 0.3) * s, y + rr.uniform(-0.9, 0.9) * s, z + rr.uniform(-0.15, 0.35) * s),
               jit(top, 0.02, rr), scale=(1.2, 1.0, 0.9), subdiv=2 if rad > 0.95 * s else 1, seed=sd(), rough=0.12, under=under,
               flat=0.45, rot_z=rr.uniform(0, TAU))

def cloud(x, y, z, s=1.0, r=None, color=(0.97, 0.97, 0.99)):
    _replay(_old_cloud, x, y, z, s, r, color)
    _cloud_heap(x, y, z, s * 0.85, _seeded(x, z, 4), color, mix(color, (0.72, 0.76, 0.84), 0.8))

def lowpoly_cloud(x, y, z, s, r):
    _replay(_old_lowpoly_cloud, x, y, z, s, r)
    _cloud_heap(x, y, z, s, _seeded(x, z, 5), (0.99, 0.98, 0.96), (0.84, 0.84, 0.89))


THEMES = dict(mayon=theme_mayon, chocolate_hills=theme_chocolate, banaue=theme_banaue,
              intramuros=theme_intramuros, boracay=theme_boracay)

# ------------------------------------------------------------------ export + preview
def add_preview_stand_ins():
    """Board + a few pieces, only for the preview render (not exported)."""
    def mat(c):
        m_ = bpy.data.materials.new("pv"); m_.use_nodes = True
        m_.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*c, 1)
        return m_
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -0.06))
    b = bpy.context.object; b.scale = (9.9, 8.9, 0.24); b.data.materials.append(mat((0.36, 0.2, 0.1)))
    light, darkc = mat((0.82, 0.76, 0.55)), mat((0.5, 0.55, 0.25))
    for i in range(9):
        for j in range(8):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(i - 4, j - 3.5, 0.07))
            s = bpy.context.object; s.scale = (0.98, 0.98, 0.02); s.data.materials.append(darkc if (i + j) % 2 else light)
    if PIECES and os.path.isdir(PIECES):
        keys = ["general5", "colonel", "captain", "sergeant", "private", "spy", "flag", "major", "lt1"]
        for i, k in enumerate(keys):
            before = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=os.path.join(PIECES, f"{k}.glb"))
            for o in set(bpy.data.objects) - before:
                if o.parent is None:
                    o.scale = (0.56, 0.56, 0.56)
                    o.location = (i - 4, 2.5 + (i % 2), 0.08)
                    o.rotation_euler = (0, 0, math.pi)
                    if o.animation_data:
                        o.animation_data.action = None
                        for t in o.animation_data.nla_tracks:
                            t.mute = True

def render_preview(meta, path):
    scene = bpy.context.scene
    add_preview_stand_ins()
    def hexrgb(h):
        h = h.lstrip("#"); return tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))
    w = bpy.data.worlds.new("w"); w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (*hexrgb(meta["sky"]), 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
    scene.world = w
    bpy.ops.object.light_add(type="SUN", location=(0, 0, 20))
    sun = bpy.context.object; sun.data.energy = 3.4; sun.rotation_euler = (D(52), D(8), D(-28))
    sun.data.color = hexrgb(meta["sun"]); sun.data.angle = D(3)
    scene.view_settings.view_transform = "Standard"
    scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"
    scene.cycles.samples = 20; scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    # the game's themed fixed camera: 15.9 units out, 25 deg up, aimed at (0, -3.2, 1.6); fov 42 vertical
    tgt = bpy.data.objects.new("tgt", None); bpy.context.collection.objects.link(tgt)
    tgt.location = (0, -3.2, 1.6)
    bpy.ops.object.camera_add(location=(0, 14.38, 6.71))
    cam = bpy.context.object; scene.camera = cam
    cam.data.sensor_fit = "VERTICAL"; cam.data.angle = D(42); cam.data.clip_end = 400
    cam.constraints.new("TRACK_TO").target = tgt
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("RENDERED", path)

def build(name):
    global B
    bpy.ops.wm.read_factory_settings(use_empty=True)
    B = Builder()
    meta = THEMES[name]()
    if meta.pop("mirror", False):
        bm = B.bm
        bmesh.ops.scale(bm, vec=(-1, 1, 1), verts=bm.verts)
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    ob = B.finish(name)
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    os.makedirs(OUT, exist_ok=True)
    glb = os.path.join(OUT, f"{name}.glb")
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True, export_yup=True,
                              export_vertex_color="ACTIVE")
    meta.update(id=name, ground=GROUND, clearZone=[CLEAR_X, CLEAR_Y], tris=tris)
    with open(os.path.join(OUT, f"{name}.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print("EXPORTED", name, os.path.getsize(glb), "TRIS", tris)
    if DO_RENDER:
        render_preview(meta, os.path.join(OUT, f"{name}_preview.png"))

for t in (THEMES if THEME == "all" else [THEME]):
    build(t)

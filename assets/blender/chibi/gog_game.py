"""Game version of a smooth chibi piece: light mesh, baked textures, skeleton, moves.

Usage: python gog_game.py RANK BRANCH OUT_DIR [TRIS] [--poses]

The detailed figure is built by gog_smooth.py. Its big forms are thinned out to
about TRIS triangles and everything (small ornaments too) is baked on to them.
--poses also renders a sheet of the moves for checking.
"""
import math
import os
import sys

RANK, BRANCH, OUT = sys.argv[1:4]
TRIS = int(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[4].isdigit() else 6000
POSES = "--poses" in sys.argv
sys.argv = ["gog_smooth.py", RANK, BRANCH, OUT, "--look"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
import bmesh  # noqa: E402
import gog_smooth as S  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

G = S.G
K = G.SCALE
X, Y, Z = (Vector(q) for q in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
BASE_SIZE, MAP_SIZE = 1024, 512
HELD = S.HELD
RIFLE, FLAG, SPY = bool(S.get("rifle")), bool(S.get("flagpole")), RANK == "spy"

# --------------------------------------------- what is kept, and which bone moves it
COMMANDER = RANK == "commander"
WIDE = False                       # set by gog_lowpoly.py: broad shoulders and a big head change a few moves
BOTH, BAKED, LIGHT = 1, 0, 2       # in both meshes / only baked / only in the light mesh
keep, bone = [None], ["head"]
KEEP, BONE, GRIP = [], [], {}
FLAT = {"tie", "ink", "mouth", "lace"}
plain_emit = G.emit


HANDFUL, MAP = {}, []               # what a commander holds, by side; the printed map sheets
taking = [None]


def emit(vs, fs, mat, cols=None):
    if taking[0] is not None:       # a commander's props are meshes of their own
        HANDFUL.setdefault(taking[0], []).append((list(vs), [list(f) for f in fs], mat))
        return
    plain_emit(vs, fs, mat, cols)
    k = keep[0]
    if k is None:
        k = BAKED if mat in FLAT else BOTH
    KEEP.extend([k] * len(fs))
    BONE.extend([bone[0] if G.GROUP[0] == "body" else "head"] * len(fs))


def patched(name, fn):
    """Replace a builder function in both modules."""
    for m in (G, S):
        if hasattr(m, name):
            setattr(m, name, fn)


def judged(name, rule):
    old = getattr(G, name)

    def fn(*a, **k):
        prev = keep[0]
        if prev is None:
            keep[0] = rule(*a, **k)
        try:
            return old(*a, **k)
        finally:
            keep[0] = prev
    patched(name, fn)


def pipe_rule(path, r, mat, n=8, closed=False, normals=None, flat=1.0, cap=True):
    q = max(r(i / 10) for i in range(11)) if callable(r) else r
    return BOTH if q >= .045 and (normals is None or flat >= .4) else BAKED


def block_rule(c, ax, ay, az, size, mat, *a, **k):
    return BOTH if sorted(size)[1] >= .24 else BAKED


G.emit = emit
plain_pipe, plain_plait = G.pipe, G.plait
for name in ("star", "leaf", "patch"):
    judged(name, lambda *a, **k: BAKED)
judged("dome", lambda p, n, r, h, mat, *a, **k: BOTH if r >= .3 else BAKED)
judged("pipe", pipe_rule)
judged("block", block_rule)


def plait(path, nor, width, thick, period, r, mat="gold", closed=False, n=6):
    """Braids are baked on to one plain cord."""
    prev = keep[0]
    keep[0] = BAKED
    plain_plait(path, nor, width, thick, period, r, mat, closed, n)
    if width >= .1 and not closed:
        keep[0] = LIGHT
        plain_pipe(path[::6] + [path[-1]], width / 2 + r * .8, mat, 6)
    keep[0] = prev


patched("plait", plait)


def on_bone(module, name, which):
    old = getattr(module, name)

    def fn(*a, **k):
        prev = bone[0]
        bone[0] = which(*a)
        try:
            return old(*a, **k)
        finally:
            bone[0] = prev
    setattr(module, name, fn)


side = lambda s: "R" if s < 0 else "L"
for m in (G, S):
    on_bone(m, "arm", lambda s: "arm." + side(s))
    on_bone(m, "leg", lambda s: "leg." + side(s))
on_bone(G, "hand", lambda s, *a: "hand." + side(s))
on_bone(S, "fist", lambda s, *a: "hand." + side(s))
on_bone(G, "epaulette", lambda *a: "torso")
on_bone(S, "shoulder_board", lambda *a: "torso")
for name in ("rifle", "flag"):
    on_bone(S, name, lambda c: (GRIP.update({-1: c.copy()}), "hand.R")[1])

if COMMANDER:
    plain_hold = S.hold

    def hold(kind, c, s):
        GRIP[s], taking[0] = c.copy(), s
        plain_hold(kind, c, s)
        taking[0] = None

    S.hold = hold
    S.sheet = lambda at: MAP.append((taking[0], at))


# ------------------------------------------------------------------------- meshes
def apart(ob, way):
    """Move head, arms and legs away from the body for baking, so that no part leaves
    a dark print on the one behind it; way -1 puts them back."""
    wide = 2.6 if COMMANDER else 1.6           # clear of the fringed epaulettes
    for v in ob.data.vertices:
        g = group_of(ob, v)
        q = -1 if g.endswith("R") else 1
        grip = q in HELD
        off = {"hea": (0, 0, 1.6), "arm": (wide * q, 0, 0), "han": (wide * q, -1.4 * grip, -1.2 * (not grip)), "leg": (.8 * q, 0, -1.8)}.get(g[:3])
        if off:
            v.co += Vector(off) * K * way
    ob.data.update()


def wrist_ball(s, p, mat):
    """Closes the cuff when the wrist turns."""
    prev, bone[0] = bone[0], "hand." + side(s)
    n, m = 14, 7
    rings = [[p + Vector((math.cos(a) * math.sin(b), math.sin(a) * math.sin(b), math.cos(b))) * .47 for a in (2 * math.pi * i / n for i in range(n))]
             for b in (math.pi * (j + .4) / (m - .2) for j in range(m))]
    G.hard(*G.cage(rings), mat)
    bone[0] = prev


def build():
    G.GROUP[0] = "head"
    G.head()
    for v in G.V:
        v.z = 5.80 + (v.z - 5.80) * 1.15
    G.GROUP[0], bone[0] = "body", "torso"
    G.uniform()
    for s in (-1, 1) if not S.get("original") else ():
        wrist_ball(s, joints()["hand." + side(s)][0], "glove" if S.get("gloves") else "skin")
    names = list(G.MATS)
    cloth = {G.MAT_ID[k] for k in names if k.startswith("flag")}
    k = [BAKED - 1 if FLAG and m in cloth else q for q, m in zip(KEEP, G.FM)]     # the game waves its own cloth
    made = []
    for title, want in (("high", (BOTH, BAKED)), ("low", (BOTH, LIGHT))):
        ids = [i for i, q in enumerate(k) if q in want]
        used = {}
        faces = [[used.setdefault(j, len(used)) for j in G.F[i]] for i in ids]
        me = bpy.data.meshes.new(title)
        me.from_pydata([G.V[j] * K for j in used], [], faces)
        me.color_attributes.new("tint", "FLOAT_COLOR", "POINT").data.foreach_set("color", [c for j in used for c in (*G.VC[j], 1)])
        me.polygons.foreach_set("material_index", [G.FM[i] for i in ids])
        ob = bpy.data.objects.new(title, me)
        bpy.context.collection.objects.link(ob)
        groups = {}
        for f, i in zip(faces, ids):
            groups.setdefault(BONE[i], set()).update(f)
        for g, vs in groups.items():
            ob.vertex_groups.new(name=g).add(list(vs), 1, "REPLACE")
        made.append(ob)
    return made


def active(ob, *more):
    bpy.ops.object.select_all(action="DESELECT")
    for o in (ob, *more):
        o.select_set(True)
    bpy.context.view_layer.objects.active = ob


def group_of(ob, v):
    return ob.vertex_groups[v.groups[0].group].name


def lighten(low):
    """Drop faces that can never be seen, then thin the mesh out."""
    me = low.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    me.update()
    owner = [group_of(low, v)[:3] for v in me.vertices]          # hea, tor, arm, han, leg
    trees = {}
    for g in set(owner):
        fs = [tuple(p.vertices) for p in me.polygons if owner[p.vertices[0]] == g]
        trees[g] = BVHTree.FromPolygons([v.co for v in me.vertices], fs)
    dirs = [Vector((math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z))
            for z, a in (((i + .5) / 40 * 2 - 1, i * 2.399963) for i in range(40))]
    hidden = []
    for p in me.polygons:
        t = trees[owner[p.vertices[0]]]
        # a big triangle may be covered in the middle only, so look from more points on it
        a, b, c = (me.vertices[i].co for i in p.vertices)
        n = 1 if p.area < 2e-4 else 7
        spots = [a.lerp(b, (i + .5) / n).lerp(c, (j + .5) / n) for i in range(n) for j in range(n)] if n > 1 else [p.center]
        look = [d for d in dirs if d.dot(p.normal) > .08]
        if all(t.ray_cast(o + p.normal * .0025, d, 3)[0] is not None for o in spots for d in look):
            hidden.append(p.index)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in hidden], context="FACES")
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
    n0 = len(bm.faces)
    bm.to_mesh(me)
    bm.free()
    active(low)
    mod = low.modifiers.new("d", "DECIMATE")
    mod.ratio = min(1, TRIS / n0)
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="d")
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(58))
    print("LIGHT", G.NAME, len(hidden), "hidden,", n0, "to", len(me.polygons), flush=True)


def unwrap(low):
    active(low)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.003, area_weight=.4)
    bpy.ops.object.mode_set(mode="OBJECT")
    # the head is what players look at, so it gets more of the picture
    me, uv = low.data, low.data.uv_layers[0].data
    for p in me.polygons:
        if group_of(low, me.vertices[p.vertices[0]]) == "head":
            for i in p.loop_indices:
                uv[i].uv = uv[i].uv * 1.35
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin=.004)
    bpy.ops.object.mode_set(mode="OBJECT")


def bake(high, low):
    G.BEVEL_SAMPLES, G.AO_SAMPLES = 4, 8
    slots = G.materials(high)
    for s in slots:
        for n in s["nt"].nodes:
            if n.type == "AMBIENT_OCCLUSION":
                n.only_local = True
    m = bpy.data.materials.new("Piece")
    m.use_nodes = True
    m.use_backface_culling = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    low.data.materials.clear()
    low.data.materials.append(m)
    low.data.polygons.foreach_set("material_index", [0] * len(low.data.polygons))
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    r = sc.render.bake
    r.use_selected_to_active, r.cage_extrusion, r.max_ray_distance, r.margin = True, .032, .075, 6
    active(low, high)
    T = {}
    for name, samples in (("basecolor", 4), ("orm", 3), ("normal", 4)):
        im = bpy.data.images.new(f"{G.NAME}_{name}", BASE_SIZE, BASE_SIZE)
        if name != "basecolor":
            im.colorspace_settings.name = "Non-Color"
        t = T[name] = nt.nodes.new("ShaderNodeTexImage")
        t.image = im
        nt.nodes.active = t
        sc.cycles.samples = samples
        for s in slots:
            if name == "normal":
                s["nt"].links.new(s["pb"].outputs[0], s["out"].inputs[0])
            else:
                s["nt"].links.new(s[name], s["em"].inputs[0])
                s["nt"].links.new(s["em"].outputs[0], s["out"].inputs[0])
        bpy.ops.object.bake(type="NORMAL" if name == "normal" else "EMIT")
        if name != "basecolor":
            im.scale(MAP_SIZE, MAP_SIZE)
        im.pack()
    sp, nm = nt.nodes.new("ShaderNodeSeparateColor"), nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(T["basecolor"].outputs[0], b.inputs["Base Color"])
    nt.links.new(T["orm"].outputs[0], sp.inputs[0])
    nt.links.new(sp.outputs[1], b.inputs["Roughness"])
    nt.links.new(sp.outputs[2], b.inputs["Metallic"])
    nt.links.new(T["normal"].outputs[0], nm.inputs["Color"])
    nt.links.new(nm.outputs[0], b.inputs["Normal"])
    bpy.data.objects.remove(high)


# ----------------------------------------------------------------------- skeleton
def joints():
    J = {"torso": (Vector((0, 0, 2.6)), Vector((0, 0, 5.75))), "head": (Vector((0, -.05, 5.80)), Vector((0, -.05, 8.3)))}
    for s, q in ((-1, "R"), (1, "L")):
        V = lambda x, y, z: Vector((x * s, y, z))
        if s in HELD:
            a, e, w, h = V(1.30, .02, 5.28), V(1.94, -.22, 4.28), V(2.05, -.95, 4.07), GRIP[s]
        else:
            a, e, w, h = V(1.30, .02, 5.28), V(1.92, -.04, 4.30), V(2.18, -.16, 3.42), V(2.34, -.42, 2.36)
        J["arm." + q], J["fore." + q], J["hand." + q] = (a, e), (e, w), (w, h)
        J["leg." + q], J["shin." + q] = (V(.78, 0, 2.60), V(.80, -.03, 1.55)), (V(.80, -.03, 1.55), V(.82, 0, .30))
    return J


PARENT = {"torso": "root", "head": "torso", "arm": "torso", "fore": "arm", "hand": "fore", "leg": "root", "shin": "leg"}


def skeleton(J):
    ad = bpy.data.armatures.new("Rig")
    rig = bpy.data.objects.new("Rig", ad)
    bpy.context.collection.objects.link(rig)
    active(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    b = ad.edit_bones.new("root")
    b.head, b.tail = (0, 0, 0), (0, .2, 0)
    for n, (h, t) in J.items():
        b = ad.edit_bones.new(n)
        b.head, b.tail, b.roll = h * K, t * K, 0
        p = PARENT[n.split(".")[0]]
        b.parent = ad.edit_bones[p + n[-2:] if p in ("arm", "fore", "leg") else p]
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def weights(low, J):
    """Elbows and knees bend softly and the coat's skirt follows the thighs; the rest follows one bone."""
    smooth = lambda t: (lambda u: u * u * (3 - 2 * u))(max(0, min(1, t)))
    new = []
    for v in low.data.vertices:
        g = group_of(low, v)
        p, kind, q = v.co / K, g.split(".")[0], g[-2:]
        if kind == "arm":
            a, e = J["arm" + q]
            w = J["fore" + q][1]
            ax = ((e - a).normalized() + (w - e).normalized()).normalized()
            t = smooth((p - e).dot(ax) / .9 + .5)
            new.append({"arm" + q: 1 - t, "fore" + q: t})
        elif kind == "leg":
            t = smooth((1.55 - p.z) / .8 + .5)
            top = .8 * smooth((p.z - 2.0) / .9)          # the hips turn with the coat
            new.append({"leg" + q: (1 - t) * (1 - top), "shin" + q: t, "torso": (1 - t) * top})
        elif kind == "torso" and p.z < 2.9:
            t, half = .85 * smooth((2.9 - p.z) / 1.0), smooth(p.x / 1.1 + .5)
            new.append({"torso": 1 - t, "leg.L": t * half, "leg.R": t * (1 - half)})
        else:
            new.append({g: 1})
    low.vertex_groups.clear()
    made = {n: low.vertex_groups.new(name=n) for n in J}
    for i, w in enumerate(new):
        for n, k in w.items():
            if k > .001:
                made[n].add([i], k, "REPLACE")


def attach(rig, o, bone_name):
    mw = o.matrix_world.copy()
    o.parent, o.parent_type, o.parent_bone = rig, "BONE", bone_name
    bpy.context.view_layer.update()
    o.matrix_world = mw


def anchor(rig, name, p, bone_name):
    e = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(e)
    e.location = p * K
    bpy.context.view_layer.update()
    attach(rig, e, bone_name)


def prop(rig, name, J, parts):
    """Small hand-held thing, shown by the game only while it is used."""
    w, h = J["hand.R"]
    d = (h - w).normalized()
    f = (-Y - d * (-Y).dot(d)).normalized()
    o = d.cross(f)
    G.V.clear(), G.F.clear(), G.FM.clear(), G.FG.clear(), G.VC.clear()
    KEEP.clear(), BONE.clear()
    c = w + d * 1.0 + f * -.06 + o * .02
    for x, y, z, size, mat, bev in parts:          # x along the arm, y towards the thumb, z across
        G.block(c + d * x + f * y + o * z, d, o, f, size, mat, .96, bev, 2)
    me = bpy.data.meshes.new(name)
    me.from_pydata([v * K for v in G.V], [], G.F)
    kinds = sorted(set(G.FM))
    for k in kinds:
        hexc, rough, metal = list(G.MATS.values())[k][:3]
        m = bpy.data.materials.new(name + str(k))
        m.use_nodes = True
        m.use_backface_culling = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*G.lin(hexc), 1)
        b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
        me.materials.append(m)
    me.polygons.foreach_set("material_index", [kinds.index(k) for k in G.FM])
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.update()
    attach(rig, ob, "hand.R")


def flat_material(k):
    """Plain material for a prop, shared by name."""
    name = "prop " + k
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    hexc, rough, metal = G.MATS[k][:3]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*G.lin(hexc), 1)
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    return m


def printed_map():
    if "Map" in bpy.data.materials:
        return bpy.data.materials["Map"]
    w, h = 384, 288
    im = bpy.data.images.new("map", w, h)
    px = []
    for j in range(h):
        for i in range(w):
            px += [*(c ** (1 / 2.2) for c in S.map_colour((i + .5) / w, (j + .5) / h)), 1]
    im.pixels.foreach_set(px)
    im.pack()
    m = bpy.data.materials.new("Map")
    m.use_nodes = True
    m.use_backface_culling = True
    nt = m.node_tree
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = im
    nt.links.new(t.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"])
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = .8
    return m


def solid(name, parts, most):
    """One light mesh from the parts of a prop."""
    kinds = sorted({mat for _, _, mat in parts})
    vs, fs, mi = [], [], []
    for v, f, mat in parts:
        fs += [[len(vs) + i for i in q] for q in f]
        mi += [kinds.index(mat)] * len(f)
        vs += [p * K for p in v]
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    for k in kinds:
        me.materials.append(flat_material(k))
    me.polygons.foreach_set("material_index", mi)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    active(ob)
    n = sum(len(f) - 2 for f in fs)
    if n > most:
        mod = ob.modifiers.new("d", "DECIMATE")
        mod.ratio = most / n
        bpy.ops.object.modifier_apply(modifier="d")
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(40))
    return ob


def commander_props(rig):
    for s, parts in HANDFUL.items():
        name = "PropR" if s < 0 else "PropL"
        ob = solid(name, parts, 1500)
        for at in [a for q, a in MAP if q == s]:
            nu, nv = 10, 4
            vs, uvs, fs = [], [], []
            for sgn in (1, -1):
                o = len(vs)
                for i in range(nu + 1):
                    for j in range(nv + 1):
                        u, v = i / nu, j / nv
                        p = at(u, v)
                        n = (at(u + .01, v) - p).cross(at(u, v + .01) - p).normalized()
                        vs.append((p + n * .012 * sgn) * K)
                        uvs.append((u, v))
                q = [(o + i * (nv + 1) + j, o + (i + 1) * (nv + 1) + j, o + (i + 1) * (nv + 1) + j + 1, o + i * (nv + 1) + j + 1)
                     for i in range(nu) for j in range(nv)]
                fs += q if sgn > 0 else [f[::-1] for f in q]
            me = bpy.data.meshes.new("Sheet")
            me.from_pydata(vs, [], fs)
            uv = me.uv_layers.new(name="UVMap")
            for lp in me.loops:
                uv.data[lp.index].uv = uvs[lp.vertex_index]
            me.materials.append(printed_map())
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
            paper = bpy.data.objects.new("Sheet", me)
            bpy.context.collection.objects.link(paper)
            ob.data.uv_layers.new(name="UVMap")
            active(ob, paper)
            bpy.ops.object.join()
        bpy.context.view_layer.update()
        attach(rig, ob, "hand." + side(s))
        print("PROP", name, len(ob.data.polygons), flush=True)
    # the pistol takes the place of whatever the right hand holds; barrel towards the front
    c, parts = GRIP[-1], []
    for at, size, mat, bev in (((0, -.44, .52), (.25, 1.20, .25), "gun", .04), ((0, -.20, .36), (.20, .62, .16), "gunstock", .03),
                               ((0, .02, -.02), (.21, .30, .80), "gunstock", .05), ((0, -1.02, .53), (.15, .12, .15), "gold", .03),
                               ((0, .10, .67), (.06, .10, .08), "gun", .01), ((0, -.90, .67), (.05, .10, .07), "gun", .01)):
        taking[0] = "gun"
        HANDFUL["gun"] = []
        G.block(c + Vector(at), G.X, -Y, G.Z, (size[0], size[1], size[2]), mat, .96, bev, 2)
        parts += HANDFUL.pop("gun")
        taking[0] = None
    ob = solid("Pistol", parts, 900)
    bpy.context.view_layer.update()
    attach(rig, ob, "hand.R")
    anchor(rig, "Muzzle", c + Vector((0, -1.12, .53)), "hand.R")


# -------------------------------------------------------------------------- moves
def animate(rig, J):
    rest = {b.name: b.matrix_local.to_3x3() for b in rig.data.bones}
    names = list(J)
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    rig.animation_data_create()
    E = lambda x=0, y=0, z=0: (Matrix.Rotation(math.radians(z), 3, "Z") @ Matrix.Rotation(math.radians(y), 3, "Y")
                               @ Matrix.Rotation(math.radians(x), 3, "X"))

    def reach(q, target, pole=(0, .4, -1), hand=None):
        """Bend the arm so that the hand's centre meets target (body space). Returns
        turns for the arm and forearm; hand is an extra turn of the hand itself."""
        a, e = J["arm." + q]
        h = J["hand." + q][1]
        T = Vector(target) - a
        if WIDE and hand is not None:      # the turned hand itself, not the wrist, ends up at the target
            w = J["hand." + q][0]
            T, h = T - hand @ (h - w), w
        l1, l2 = (e - a).length, (h - e).length
        D = min(max(T.length, abs(l1 - l2) + .05), (l1 + l2) * .995)
        u = T.normalized()
        c = (l1 * l1 + D * D - l2 * l2) / (2 * l1 * D)
        pl = Vector(pole)
        pl = (pl - u * pl.dot(u)).normalized()
        elbow = u * l1 * c + pl * l1 * math.sqrt(max(0, 1 - c * c))
        r1 = (e - a).rotation_difference(elbow).to_matrix()
        r2 = (h - e).rotation_difference(r1.inverted() @ (u * D - elbow)).to_matrix()
        out = {"arm." + q: r1, "fore." + q: r2}
        if hand is not None:       # wanted turn of the hand in body space
            out["hand." + q] = (r1 @ r2).inverted() @ hand
        return out

    def key(frame, pose):
        for n in names:
            pb = rig.pose.bones[n]
            v = pose.get(n)
            pb.rotation_quaternion = (rest[n].inverted() @ (v or Matrix.Identity(3)) @ rest[n]).to_quaternion()
            pb.keyframe_insert("rotation_quaternion", frame=frame)
        pb = rig.pose.bones["torso"]
        up = pose.get("up", (0, 0, 0))
        pb.location = rest["torso"].inverted() @ (Vector(up) * K)
        pb.keyframe_insert("location", frame=frame)

    def action(name, frames):
        act = bpy.data.actions.new(name)
        rig.animation_data.action = act
        for f, *ps in frames:
            pose = {}
            for p in ps:
                pose.update(p)
            key(f, pose)
        tr = rig.animation_data.nla_tracks.new()
        tr.name = name
        tr.strips.new(name, int(frames[0][0]), act)
        rig.animation_data.action = None

    legs = lambda l, lk, r, rk: {"leg.L": E(-l), "shin.L": E(lk), "leg.R": E(-r), "shin.R": E(rk)}
    held = RIFLE or FLAG
    R0, L0 = J["hand.R"][1], J["hand.L"][1]
    body = lambda x=0, y=0, z=0, up=(0, 0, 0): {"torso": E(x, y, z), "up": up}
    head = lambda x=0, y=0, z=0: {"head": E(x, y, z)}
    if COMMANDER:
        return commander_moves(J, E, reach, action, legs, body, head)
    HR = lambda x, y, z, **k: reach("R", (x, y, z), **k)
    HL = lambda x, y, z, **k: reach("L", (x, y, z), **k)
    wide = 13 if SPY else 26

    # standing: breathing, a slow look about
    a = {**HR(R0.x, R0.y - .05, R0.z + (.03 if held else .08), hand=E() if held else None), **HL(L0.x + .04, L0.y - .05, L0.z + .06)}
    action("Idle", [(1, {}), (25, a, body(1.2, up=(0, 0, .02)), head(0, 0, 7)), (49, {})])

    def step(s):
        l = legs(wide, 4, -wide, 26) if s > 0 else legs(-wide, 26, wide, 4)
        out = {**l, **body(4, 0, -5 * s)}
        out.update(HL(2.15, -.42 + .95 * s, 2.62 + .22 * abs(s)))
        out.update(HR(R0.x, R0.y, R0.z, hand=E(3 * s)) if held else HR(-2.15, -.42 - .95 * s, 2.62 + .22))
        return out

    def mid(s):       # one foot passes, lifted
        out = {**legs(16 if s > 0 else 0, 46 if s > 0 else 2, 0 if s > 0 else 16, 2 if s > 0 else 46), **body(3, up=(0, 0, .12))}
        out.update(HR(R0.x, R0.y, R0.z + .08, hand=E()) if held else {})
        return out
    action("Move", [(1, step(1)), (7, mid(-1)), (13, step(-1)), (19, mid(1)), (25, step(1))])

    stance = legs(16, 14, -14, 10)
    if RIFLE:
        aim = lambda k: {**stance, **body(7 - 3 * k, 0, 10), **head(0, 0, -8),
                         **HR(-1.45, -.95 + .28 * k, 3.75, pole=(-.7, 1, .1), hand=E(86 + 4 * k)),
                         **HL(-.75, -2.2 + .28 * k, 3.95, pole=(.9, 0, -.7))}
        if WIDE:            # turned side-on, so that the other hand reaches the barrel
            aim = lambda k: {**stance, **body(6 - 3 * k, 0, -44), **head(0, 0, 40),
                             **HR(-1.20 - .14 * k, -1.42 + .14 * k, 4.05, pole=(-.8, 1, -.1), hand=E(0, 0, 50) @ E(86 + 4 * k)),
                             **HL(-.22 - .14 * k, -2.18 + .14 * k, 4.10, pole=(.9, 0, -.7))}
        attack = [(1, {}), (6, aim(0))]
    elif FLAG:
        aim = lambda k: {**stance, **body(6, 0, 6), **HR(-1.75, -1.35 - .3 * k, 4.7, hand=E(16 + 8 * k)),
                         **HL(1.1, -2.6, 5.2 + .2 * k)}
        attack = [(1, {}), (6, aim(0))]
    else:
        aim = lambda k: {**stance, **body(5 - 3 * k, 0, 8), **head(0, 0, -6), **HR(-.75, -2.9 + .3 * k, 5.35 + .28 * k),
                         **HL(1.7, -.9, 3.0)}
        attack = [(1, {}), (6, aim(0))]
    for f in (8, 15, 21, 27):
        attack += [(f - 1, aim(0)), (f, aim(1)), (f + 3, aim(0))]
    action("Attack", attack + [(38, aim(0)), (46, {})])

    # close combat; the frames of the blows match CLIP_BLOWS in the game's anim.ts
    if held:        # the weapon stays in the hand: jab with it
        hold = 38 if RIFLE else 14
        gR = HR(-1.6, -1.25, 4.35, hand=E(hold))
        jR = HR(-1.15, -2.55, 4.75, hand=E(hold + 22))
        hR = HR(-.7, -2.45, 5.1, hand=E(hold + 26, 0, -18))
        wR = HR(-2.75, -.5, 4.9, hand=E(hold - 30, -7)) if WIDE else HR(-2.35, -.5, 5.2, hand=E(hold - 30))
    else:
        gR, jR = HR(-.95, -1.75, 4.9, pole=(-.8, .2, -1)), HR(-.45, -3.0, 5.4)
        hR, wR = HR(.25, -2.6, 5.5, pole=(-1, 0, -.2)), HR(-2.9, .3, 6.2, pole=(-1, 0, -.4))
    gL, jL = HL(.95, -1.75, 4.9, pole=(.8, .2, -1)), HL(.45, -3.0, 5.4)
    wL, sL = HL(2.9, .3, 6.2, pole=(1, 0, -.4)), HL(-.3, -2.6, 5.5, pole=(1, 0, -.2))
    guard = {**stance, **body(6), **gR, **gL}
    action("Punch", [(1, guard), (5, guard, jR, body(11, 0, 20)), (9, guard), (13, guard, jL, body(11, 0, -20)), (17, guard),
                     (21, guard, hR, body(9, 0, 30)), (26, guard)])
    fold = {"leg.R": E(-70), "shin.R": E(80), "leg.L": E(4), "shin.L": E(6)}
    kick = {"leg.R": E(-88), "shin.R": E(6), "leg.L": E(8), "shin.L": E(4)}
    action("Kick", [(1, guard), (5, guard, fold, body(-6)), (8, guard, kick, body(-15)), (12, guard, kick, body(-15)),
                    (16, guard, fold), (20, guard), (24, guard, jR, body(11, 0, 20)), (28, guard)])
    if held:
        up_, thrust = wR, jR
    else:
        up_, thrust = HR(-2.0, -.6, 6.9, pole=(-1, .3, -.3)), HR(-.55, -3.0, 5.0)
    s1, s2 = {**stance, **gL, **up_, **body(-4, 0, -14)}, {**stance, **gL, **thrust, **body(15, 0, 16)}
    action("Stab", [(1, s1), (6, s2), (10, s2), (15, s1), (20, s2), (26, s1)])
    action("Brawl", [(1, stance, wR, gL, body(-2, 0, -25)), (6, stance, hR, gL, body(12, 0, 28)), (10, stance, wL, gR, body(-2, 0, 25)),
                     (15, stance, sL, gR, body(12, 0, -28)), (19, stance, gR, gL, body(-8), head(-12)),
                     (23, stance, gR, gL, body(18), head(18)), (28, stance, wR, gL, body(-2, 0, -25))])
    if held:        # with something in the right hand the left one salutes across the chest
        sal = {**HL(-.35, -1.75, 4.75, pole=(1, 0, -.5)), **head(-3), **HR(R0.x, R0.y, R0.z, hand=E())}
    else:
        sal = {**(HR(-1.66, -1.05, 7.95, pole=(-1, .1, -.3)) if WIDE else HR(-1.42, -1.42, 7.75, pole=(-1, .25, -.45))), **head(-3)}
    action("Salute", [(1, {}), (8, sal), (30, sal), (38, {})])
    down = {**body(-82, up=(0, 1.2, -1.9)), **legs(70, 10, 78, 6), **head(-12, 0, 14), **HL(2.9, .2, 4.4), **HR(-2.9, .2, 4.4)}
    action("Death", [(1, {}), (6, body(-12), HL(2.8, -1, 4.6), HR(-2.8, -1, 4.6)), (24, down), (36, down)])


def commander_moves(J, E, reach, action, legs, body, head):
    """Frames follow Commanders.tsx: shots on frames 10 and 19 of Shoot, hurt on frame 4 of Hit."""
    def grip(q, target, turn=None, pole=(.6, .5, -.7)):
        """Closed hand at target (body space), turned by `turn`; the bar in it stays upright without one."""
        a, e = J["arm." + q]
        w, h = J["hand." + q]
        H = turn or Matrix.Identity(3)
        l1, l2 = (e - a).length, (w - e).length
        T = Vector(target) - H @ (h - w) - a
        D = min(max(T.length, abs(l1 - l2) + .05), (l1 + l2) * .995)
        u = T.normalized()
        c = (l1 * l1 + D * D - l2 * l2) / (2 * l1 * D)
        pl = Vector(((-1 if q == "R" else 1) * pole[0], pole[1], pole[2]))
        pl = (pl - u * pl.dot(u)).normalized()
        elbow = u * l1 * c + pl * l1 * math.sqrt(max(0, 1 - c * c))
        r1 = (e - a).rotation_difference(elbow).to_matrix()
        r2 = (w - e).rotation_difference(r1.inverted() @ (u * D - elbow)).to_matrix()
        return {"arm." + q: r1, "fore." + q: r2, "hand." + q: (r1 @ r2).inverted() @ H}

    R0, L0 = J["hand.R"][1], J["hand.L"][1]
    left = S.get("left")
    R = lambda x=0, y=0, z=0, turn=None: grip("R", R0 + Vector((x, y, z)), turn)
    if left:
        L = lambda x=0, y=0, z=0, turn=None: grip("L", L0 + Vector((x, y, z)), turn)
    else:
        L = lambda x=0, y=0, z=0, turn=None: reach("L", L0 + Vector((x, y, z)))
    cane = left == "saber"          # stands on the ground
    ease = L(0, 0, 0) if cane else L(.03, -.04, .09)
    breath = [{}, {**R(-.02, -.04, .10), **ease, **body(1.4, up=(0, 0, .025)), **head(0, 0, 5)}]
    action("Idle", [(1, {}), (23, breath[1]), (46, {}), (68, breath[1], head(1, 0, -6)), (91, {})])

    if left:
        sal = {**R(.05, -.05, 2.55, E(0, 6, 0)), **head(-4), **body(-2)}
    else:                           # a flag is only lifted; the free hand salutes across the chest
        sal = {**R(0, 0, .45), **reach("L", (-.30, -1.80, 4.75), pole=(1, 0, -.5)), **head(-4), **body(-2)}
    action("Salute", [(1, {}), (10, sal), (32, sal), (43, {})])

    fist = L(0, 0, 0) if cane else L(0, .1, 2.5) if left else reach("L", (2.2, -.7, 6.9))
    calm = L(0, 0, 0) if cane else L(0, 0, .6)
    win = lambda z, t: {**R(-.05, .25, z, E(0, -8, 0)), **head(-8, 0, t), **body(-4)}
    action("Victory", [(1, win(1.5, 6), calm), (11, win(2.75, 0), fist, {"up": (0, 0, .16)}), (21, win(1.5, -6), calm),
                       (31, win(2.75, 0), fist, {"up": (0, 0, .16)}), (41, win(1.5, 6), calm)])

    drop = lambda k: {**legs(16 * k, 26 * k, 10 * k, 22 * k), **body(13 * k, 0, 4 * k, (0, 0, -.10 * k)), **head(24 * k, 0, 10 * k),
                      **R(.10, .25 * k, -.95 * k, E(18 * k)), **(L(0, .1, .25 * k, E(-14 * k)) if cane else L(-.05, .2 * k, -.6 * k, E(16 * k)))}
    action("Defeat", [(1, {}), (22, drop(1)), (34, drop(.92), head(24, 0, -10)), (48, drop(1), head(26, 0, 8)), (61, drop(1))])

    stance = legs(14, 12, -12, 9)
    aim = lambda k: {**stance, **body(4 - 4 * k, 0, 10), **head(0, 0, -8), **grip("R", (-1.15, -2.55 + .30 * k, 5.05 + .30 * k), E(-16 * k, 0, -8)),
                     **(L(0, 0, .1) if left else L(.2, .1, .3))}
    action("Shoot", [(1, {}), (7, aim(0)), (9, aim(0)), (10, aim(1)), (14, aim(0)), (18, aim(0)), (19, aim(1)), (23, aim(0)),
                     (31, aim(0)), (41, {})])

    ouch = {**legs(-10, 6, 16, 26), **body(-17, 0, 14, (0, .18, -.03)), **head(-14, 0, 16), **R(-.30, .1, 1.0, E(-20, -24, 0)),
            **(L(.2, 0, .5, E(-14, 20, 0)) if left else L(.5, -.5, 1.5))}
    action("Hit", [(1, {}), (4, ouch), (9, ouch, body(-13, 0, 10, (0, .16, -.03))), (18, body(9, 0, -4), head(12, 0, -6), R(0, .1, -.1),
                   L(0, 0, 0)), (31, {})])

    eye = E(-34, 0, 10) if S.get("right") in ("spyglass", "binoculars") else E(0)
    up = {"spyglass": 1.9, "binoculars": 2.0, "baton": .5, "mapflag": .1}[S.get("right")]
    scan = lambda t: {**R(.45 if up > 1 else 0, -.2 if up > 1 else 0, up, eye), **head(-3, 0, t), **body(0, 0, t * .3)}
    action("Look", [(1, {}), (15, scan(30)), (32, scan(34)), (47, scan(-30)), (62, scan(-32)), (75, {})])

    if left:
        aimed = {**grip("R", (-1.25, -2.35, 5.15), E(58, 0, -4)), **body(5, 0, 12), **head(0, 0, -10)}
    else:
        aimed = {**reach("L", (.95, -3.0, 5.3)), **body(5, 0, -12), **head(0, 0, 10)}
    action("Point", [(1, {}), (10, aimed), (16, aimed, body(3, 0, 10 if left else -10)), (22, aimed), (30, aimed), (41, {})])
    action("Nod", [(1, {}), (6, head(15)), (11, head(-4)), (16, head(11)), (23, {})])
    sway = lambda k: {**body(0, 3 * k, 4 * k, (.10 * k, 0, -.02)), **head(0, -4 * k, 8 * k), **legs(3 * k, 5 * max(0, k), -3 * k, 5 * max(0, -k))}
    action("Shift", [(1, {}), (15, sway(1)), (30, sway(1)), (44, sway(-1)), (54, sway(-1)), (67, {})])


def main():
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    high, low = build()
    lighten(low)
    unwrap(low)
    apart(high, 1), apart(low, 1)
    bake(high, low)
    apart(low, -1)
    low.data.color_attributes.remove(low.data.color_attributes["tint"])
    J = joints()
    weights(low, J)
    rig = skeleton(J)
    low.name = low.data.name = "Body"
    low.parent = rig
    low.modifiers.new("Rig", "ARMATURE").object = rig
    if FLAG:
        c = GRIP[-1]
        anchor(rig, "FlagCloth", Vector((c.x + .10, c.y + .02, 12.78)), "hand.R")
    elif COMMANDER:
        commander_props(rig)
    elif not RIFLE:
        prop(rig, "Pistol", J, [(.62, .22, 0, (1.05, .20, .24), "gun", .04), (.42, .06, 0, (.62, .17, .12), "gunstock", .03),
                                (.12, -.10, 0, (.26, .19, .62), "gunstock", .04)])
        if SPY:
            prop(rig, "Knife", J, [(.02, .0, 0, (.50, .17, .20), "gunstock", .04), (.32, .0, 0, (.09, .20, .40), "silver", .02),
                                   (.86, .0, 0, (1.0, .06, .20), "silver", .02)])
    animate(rig, J)
    bpy.ops.object.select_all(action="SELECT")
    path = os.path.join(OUT, G.NAME + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_animations=True, export_animation_mode="ACTIONS",
                              export_image_format="WEBP", export_image_quality=80, export_yup=True, export_influence_nb=4,
                              export_optimize_animation_size=True)
    print("GAME", G.NAME, len(low.data.polygons), os.path.getsize(path), flush=True)
    if POSES:
        sheet(rig, low)


def sheet(rig, low):
    cam = G.studio([o for o in bpy.context.scene.objects if o.type == "MESH" and o.name not in ("Pistol", "Knife")])
    sc = bpy.context.scene
    sc.cycles.adaptive_threshold = .1
    sc.cycles.samples = 8
    sc.render.resolution_x, sc.render.resolution_y = 300, 330
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    shots = [("Idle", 1, 24), ("Idle", 1, -40), ("Move", 1, 60), ("Move", 7, 60), ("Attack", 12, 30), ("Attack", 12, 80), ("Punch", 5, 40),
             ("Punch", 21, 40), ("Kick", 8, 60), ("Stab", 6, 60), ("Brawl", 1, 30), ("Salute", 15, 24), ("Death", 30, 50)]
    if COMMANDER:
        shots = [("Idle", 1, 24), ("Idle", 23, -40), ("Salute", 20, 30), ("Victory", 11, 20), ("Defeat", 50, 40), ("Shoot", 9, 40),
                 ("Shoot", 10, 85), ("Hit", 4, 60), ("Look", 32, 20), ("Look", 62, 20), ("Point", 20, 40), ("Nod", 6, 60), ("Shift", 20, 10)]
    for i, (n, f, a) in enumerate(shots):
        rig.animation_data.action = bpy.data.actions[n]
        sc.frame_set(f)
        for o in ("Pistol", "Knife"):
            if o in bpy.data.objects:
                bpy.data.objects[o].hide_render = {"Pistol": n not in ("Attack", "Shoot"), "Knife": n != "Stab"}[o]
        if "PropR" in bpy.data.objects:
            bpy.data.objects["PropR"].hide_render = n == "Shoot"
        G.aim(cam, a, (0, 0, 1.0), 4.2, 1.35, 62)
        sc.render.filepath = os.path.join(os.path.abspath(OUT), f"pose_{i:02d}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()

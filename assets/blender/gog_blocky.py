"""Game of the Generals pieces - blocky low-poly style (no base).

Usage:
  blender --background --factory-startup --python gog_blocky.py -- <rank_key|all> <out_dir> [render]
"""
import bpy, bmesh, math, sys, os
from mathutils import Vector as V, Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
RANK = argv[0] if argv else "general5"
OUT_DIR = argv[1] if len(argv) > 1 else os.getcwd()
DO_RENDER = len(argv) > 2 and argv[2] == "render"
D = math.radians

def vinyl_normals(o):
    """Smooth shading with weighted normals: flat faces stay planar, bevelled corners shade round."""
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    bpy.ops.object.shade_smooth()
    wn = o.modifiers.new("wn", "WEIGHTED_NORMAL"); wn.keep_sharp = True; wn.weight = 100; wn.mode = "FACE_AREA"
    bpy.ops.object.modifier_apply(modifier=wn.name)
    o.select_set(False)


def lin(hexstr):
    """sRGB hex colour to linear RGB for Blender's Base Color."""
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


GEN = dict(hat="peaked", epaulette="gold", tie=True, pockets=True, holster=True)
FIELD = dict(hat="peaked", epaulette="olive", tie=True, pockets=True, holster=True, braid="half")
COMPANY = dict(hat="peaked", epaulette="olive", tie=True, pockets=True, holster=True)
ENLISTED = dict(hat="helmet", epaulette=None, tie=False, pockets=True)

RANKS = {
    "general5": dict(GEN, title="5-Star General", stars=5, braid="full", fringe=True, baton=True, hair="grey", moustache=True, ribbons=9),
    "general4": dict(GEN, title="4-Star General", stars=4, braid="full", fringe=True, baton=True, hair="grey", ribbons=9),
    "general3": dict(GEN, title="3-Star General", stars=3, braid="full", hair="grey", moustache=True, ribbons=6),
    "general2": dict(GEN, title="2-Star General", stars=2, braid="full", hair="dark", moustache=True, ribbons=6),
    "general1": dict(GEN, title="1-Star General", stars=1, braid="full", hair="dark", ribbons=6),
    "colonel": dict(FIELD, title="Colonel", suns=3, hair="dark", moustache=True, ribbons=6),
    "ltcolonel": dict(FIELD, title="Lieutenant Colonel", suns=2, hair="brown", ribbons=3),
    "major": dict(FIELD, title="Major", suns=1, hair="dark", ribbons=3),
    "captain": dict(COMPANY, title="Captain", bars=3, hair="brown", ribbons=3),
    "lt1": dict(COMPANY, title="1st Lieutenant", bars=2, hair="dark", ribbons=2),
    "lt2": dict(COMPANY, title="2nd Lieutenant", bars=1, hair="brown", ribbons=0),
    "sergeant": dict(ENLISTED, title="Sergeant", chevrons=3, hair="dark", moustache=True, prop="rifle", ribbons=2),
    "private": dict(ENLISTED, title="Private", hair="brown", prop="rifle", ribbons=0),
    "spy": dict(title="Spy", hat="fedora", coat="spy", tie=True, shirt="white", glasses=True, hair="dark", collar_up=True),
    "flag": dict(ENLISTED, title="Flag", hair="dark", prop="flag", ribbons=0, sash=True),
}

def build(rank_key, out_dir, do_render):
    cfg = dict(stars=0, suns=0, bars=0, chevrons=0, ribbons=0, coat="olive", shirt="khaki")
    cfg.update(RANKS[rank_key])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 24

    def mat(name, rgb, metal=0.0, rough=0.6):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*rgb, 1)
        b.inputs["Metallic"].default_value = metal
        b.inputs["Roughness"].default_value = rough
        return m

    HAIR = dict(grey=(0.62, 0.62, 0.6), dark=(0.03, 0.02, 0.015), brown=(0.16, 0.08, 0.03))
    spy = cfg["coat"] == "spy"
    # PBR values from Joseph's vinyl-toy style guide (2026-12-22): matte felt uniform, soft skin,
    # satin brushed gold, semi-gloss leather, satin ribbon, gunmetal satin.
    M = dict(
        coat=mat("Coat", (0.07, 0.07, 0.075) if spy else lin("#4A5335"), rough=0.82),
        coat_dk=mat("Coat Dark", (0.035, 0.035, 0.04) if spy else lin("#3A4229"), rough=0.82),
        trouser=mat("Trouser", (0.03, 0.03, 0.035) if spy else lin("#3F472D"), rough=0.82),
        shirt=mat("Shirt", lin("#E8E6DF") if cfg["shirt"] == "white" else lin("#B49A62"), rough=0.8),
        tie=mat("Tie", (0.02, 0.02, 0.02) if spy else lin("#2E331F"), rough=0.5),
        skin=mat("Skin", lin("#EAB892"), rough=0.6),
        hair=mat("Hair", HAIR[cfg.get("hair", "dark")], rough=0.7),
        black=mat("Black", lin("#242220"), rough=0.38),
        white=mat("White", lin("#E8E6DF"), rough=0.8),
        gold=mat("Gold", lin("#D4A438"), metal=0.9, rough=0.32),
        silver=mat("Silver", (0.85, 0.85, 0.87), metal=0.9, rough=0.3),
        wood=mat("Wood", lin("#5C3A22"), rough=0.55),
        gunmetal=mat("Gunmetal", lin("#4D5054"), metal=0.8, rough=0.4),
        belt=mat("Belt", lin("#5C432D"), rough=0.38),
        helmet=mat("Helmet", lin("#505A36"), rough=0.7),
        flag=mat("Flag Cloth", lin("#B82927"), rough=0.5),
        red=mat("Red", lin("#B82927"), rough=0.5), blue=mat("Blue", lin("#1F4FA8"), rough=0.5),
        green=mat("Green", lin("#2E8A3E"), rough=0.5), yellow=mat("Yellow", lin("#F2C230"), rough=0.5),
    )

    PARTS = []
    ANCHORS = []  # (name, bone, world location): empties the game attaches things to

    def reg(o, m, bone, bevel=0.0):
        o.data.materials.append(M[m])
        # Vinyl-toy look: every block gets a 2-segment micro-bevel (0.02-0.04 units, smaller on
        # thin parts) so its edges catch rim light; weighted normals later keep the faces flat.
        md = min(o.dimensions)
        width = bevel or min(0.032, md * 0.22)
        if md >= 0.02 and width >= 0.004:
            bv = o.modifiers.new("bev", "BEVEL"); bv.width = width; bv.segments = 2
            bv.limit_method = "ANGLE"; bv.harden_normals = False
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = o; o.select_set(True)
        bpy.ops.object.convert(target="MESH")
        bpy.ops.object.shade_flat()
        o.select_set(False)
        o["bone"] = bone
        PARTS.append(o)
        return o

    def box(bone, m, size, loc, rot=(0, 0, 0), bevel=0.0):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
        o = bpy.context.object; o.scale = size
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        return reg(o, m, bone, bevel)

    def rod(bone, m, a, b, r, segs=6):
        a, b = V(a), V(b); d = b - a
        bpy.ops.mesh.primitive_cylinder_add(vertices=segs, radius=r, depth=d.length, location=(a + b) / 2,
                                            rotation=d.to_track_quat("Z", "Y").to_euler())
        return reg(bpy.context.object, m, bone)

    def star(bone, m, loc, size, normal=(0, -1, 0), depth=0.012, points=5, inner=0.42):
        bm = bmesh.new()
        n = points * 2
        pts = [bm.verts.new(((size if i % 2 == 0 else size * inner) * math.cos(math.pi / 2 + i * math.pi / points),
                             (size if i % 2 == 0 else size * inner) * math.sin(math.pi / 2 + i * math.pi / points), 0))
               for i in range(n)]
        f = bm.faces.new(pts)
        ext = bmesh.ops.extrude_face_region(bm, geom=[f])
        for v in [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]:
            v.co.z += depth
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new("star"); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new("star", me); bpy.context.collection.objects.link(o)
        o.rotation_euler = V(normal).to_track_quat("Z", "Y").to_euler(); o.location = loc
        return reg(o, m, bone)

    # ------------------------------------------------------------ layout
    FEET = 0.0
    LEG_TOP = 0.6
    TORSO_TOP = 1.2
    HEAD_C = V((0, 0, 1.4))
    SH = 1.15
    ARM_X = 0.45
    fy = -0.15

    def build_legs():
        for s in (1, -1):
            b = "leg.L" if s > 0 else "leg.R"
            x = 0.15 * s
            box(b, "trouser", (0.29, 0.29, 0.5), (x, 0, FEET + 0.09 + 0.25))
            if cfg.get("braid") == "full":
                box(b, "gold", (0.012, 0.06, 0.46), (x + 0.146 * s, 0, FEET + 0.34))
            box(b, "black", (0.3, 0.32, 0.1), (x, -0.01, FEET + 0.05))
            box(b, "black", (0.3, 0.08, 0.06), (x, -0.19, FEET + 0.03))
            if cfg["hat"] == "helmet":   # combat boots: taller with laces band
                box(b, "black", (0.3, 0.3, 0.06), (x, 0, FEET + 0.12))

    def build_torso():
        w, dpt, h = 0.6, 0.3, TORSO_TOP - LEG_TOP
        box("torso", "coat", (w, dpt, h), (0, 0, LEG_TOP + h / 2))
        box("torso", "belt" if not spy else "coat_dk", (w + 0.01, dpt + 0.01, 0.06), (0, 0, LEG_TOP + 0.1))
        box("torso", "gold" if not spy else "black", (0.07, 0.02, 0.05), (0, fy - 0.008, LEG_TOP + 0.1))
        if cfg.get("holster"):
            box("torso", "belt", (0.06, 0.12, 0.12), (-0.31, -0.02, LEG_TOP + 0.06))
        if cfg.get("tie"):
            bm = bmesh.new()
            vs = [bm.verts.new(p) for p in ((-0.11, fy - 0.004, TORSO_TOP), (0.11, fy - 0.004, TORSO_TOP),
                                           (0, fy - 0.004, TORSO_TOP - 0.24))]
            bm.faces.new(vs[::-1])
            me = bpy.data.meshes.new("shirt"); bm.to_mesh(me); bm.free()
            o = bpy.data.objects.new("shirt", me); bpy.context.collection.objects.link(o)
            o.modifiers.new("s", "SOLIDIFY").thickness = 0.006
            reg(o, "shirt", "torso")
            box("torso", "tie", (0.05, 0.012, 0.2), (0, fy - 0.012, TORSO_TOP - 0.12))
            box("torso", "tie", (0.065, 0.016, 0.045), (0, fy - 0.014, TORSO_TOP - 0.03))
            for s in (1, -1):
                box("torso", "coat_dk", (0.04, 0.012, 0.27), (0.07 * s, fy - 0.006, TORSO_TOP - 0.12), rot=(0, D(-24 * s), 0))
                if not spy:
                    star("torso", "silver" if cfg["epaulette"] == "gold" else "gold",
                         (0.15 * s, fy - 0.006, TORSO_TOP - 0.05), 0.022)
        else:
            # combat shirt: collar + front placket
            box("torso", "coat_dk", (0.3, 0.31, 0.05), (0, 0, TORSO_TOP - 0.02))
            box("torso", "coat_dk", (0.03, 0.012, 0.5), (0, fy - 0.006, LEG_TOP + 0.3))
        if spy:
            # trench coat: double-breasted buttons, raised collar, epaulette tabs
            for z in (LEG_TOP + 0.22, LEG_TOP + 0.34):
                for s in (1, -1):
                    box("torso", "black", (0.03, 0.015, 0.03), (0.09 * s, fy - 0.007, z))
            box("torso", "coat", (0.5, 0.36, 0.1), (0, 0.01, TORSO_TOP + 0.03))
            box("torso", "coat_dk", (0.42, 0.3, 0.11), (0, 0.03, TORSO_TOP + 0.035))
        else:
            for z in (LEG_TOP + 0.18, LEG_TOP + 0.27):
                box("torso", "gold" if cfg.get("tie") else "coat_dk", (0.03, 0.015, 0.03), (0, fy - 0.007, z))
        if cfg.get("pockets"):
            for s in (1, -1):
                box("torso", "coat_dk", (0.15, 0.014, 0.12), (0.16 * s, fy - 0.006, LEG_TOP + 0.34))
                box("torso", "coat", (0.16, 0.02, 0.04), (0.16 * s, fy - 0.01, LEG_TOP + 0.41))
                box("torso", "gold" if cfg.get("tie") else "coat_dk", (0.025, 0.02, 0.025), (0.16 * s, fy - 0.018, LEG_TOP + 0.4))
        cols = ["red", "blue", "yellow", "green", "white", "red", "blue", "green", "yellow"]
        for i in range(cfg["ribbons"]):
            box("torso", cols[i], (0.04, 0.014, 0.025), (0.1 + (i % 3) * 0.042, fy - 0.008, LEG_TOP + 0.46 + (i // 3) * 0.027))
        if cfg.get("braid") == "full":
            box("torso", "red", (0.03, 0.012, 0.05), (-0.16, fy - 0.016, LEG_TOP + 0.26))
            star("torso", "gold", (-0.16, fy - 0.018, LEG_TOP + 0.22), 0.028)
        if cfg["hat"] == "helmet" and not cfg.get("sash"):
            # name tape + ammo pouches on the belt
            box("torso", "white", (0.14, 0.012, 0.03), (-0.16, fy - 0.014, LEG_TOP + 0.44))
            for s in (1, -1):
                box("torso", "coat_dk", (0.1, 0.06, 0.08), (0.18 * s, fy - 0.03, LEG_TOP + 0.1))
        if cfg.get("sash"):
            box("torso", "red", (0.09, 0.32, 0.7), (0, 0, LEG_TOP + 0.3), rot=(0, D(-40), 0))

    def epaulette_insignia(x, s, top):
        n_st, n_sun, n_bar = cfg["stars"], cfg["suns"], cfg["bars"]
        for i in range(n_st):
            star("arm.L" if s > 0 else "arm.R", "silver", (x, (i - (n_st - 1) / 2) * 0.062, top), 0.026, normal=(0, 0, 1), depth=0.01)
        for i in range(n_sun):
            star("arm.L" if s > 0 else "arm.R", "gold", (x, (i - (n_sun - 1) / 2) * 0.085, top), 0.034, normal=(0, 0, 1),
                 depth=0.01, points=8, inner=0.55)
        for i in range(n_bar):
            box("arm.L" if s > 0 else "arm.R", "silver", (0.13, 0.03, 0.014), (x, (i - (n_bar - 1) / 2) * 0.06, top + 0.005))

    def build_arms():
        for s in (1, -1):
            b = "arm.L" if s > 0 else "arm.R"
            x = ARM_X * s
            box(b, "coat", (0.29, 0.29, 0.44), (x, 0, TORSO_TOP - 0.22))
            box(b, "skin", (0.27, 0.27, 0.15), (x, 0, LEG_TOP + 0.075))
            if cfg.get("braid") == "full":
                for z in (LEG_TOP + 0.2, LEG_TOP + 0.24):
                    box(b, "gold", (0.3, 0.3, 0.022), (x, 0, z))
            elif spy:
                box(b, "coat_dk", (0.3, 0.3, 0.05), (x, 0, LEG_TOP + 0.18))   # cuff strap
            if not spy:
                box(b, "blue" if cfg["hat"] != "helmet" else "coat_dk", (0.012, 0.1, 0.1), (x + 0.146 * s, 0, TORSO_TOP - 0.14))
                star(b, "gold", (x + 0.153 * s, 0, TORSO_TOP - 0.14), 0.035, normal=(s, 0, 0))
            # chevrons on the upper sleeve, below the patch
            for k in range(cfg["chevrons"]):
                z = TORSO_TOP - 0.26 - k * 0.045
                for t in (1, -1):
                    box(b, "gold", (0.012, 0.085, 0.025), (x + 0.148 * s, 0.035 * t, z), rot=(D(30 * t), 0, 0))
            ep = cfg.get("epaulette")
            if ep:
                box(b, "gold" if ep == "gold" else "coat_dk", (0.32, 0.34, 0.05), (x, 0, TORSO_TOP + 0.02))
                box(b, "gold", (0.03, 0.03, 0.02), (x - 0.12 * s, 0, TORSO_TOP + 0.05))   # button
                epaulette_insignia(x, s, TORSO_TOP + 0.046)
                if cfg.get("fringe"):
                    for i in range(6):
                        box(b, "gold", (0.025, 0.03, 0.09), (x + 0.16 * s, -0.14 + i * 0.056, TORSO_TOP - 0.03))
                    for i in range(3):
                        for yy in (-0.165, 0.165):
                            box(b, "gold", (0.04, 0.025, 0.08), (x + 0.12 * s - 0.06 * s * i, yy, TORSO_TOP - 0.025))
            elif spy:
                box(b, "coat_dk", (0.3, 0.1, 0.03), (x, 0, TORSO_TOP + 0.01))
        hand = V((ARM_X, 0, LEG_TOP + 0.075))
        prop = cfg.get("prop")
        if cfg.get("baton"):
            a = V((ARM_X, -0.08, LEG_TOP + 0.2)); b = V((ARM_X, -0.5, LEG_TOP - 0.08))
            rod("arm.L", "wood", a, b, 0.03)
            u = (a - b).normalized()
            rod("arm.L", "gold", a + u * 0.04, a - u * 0.03, 0.04)
            rod("arm.L", "gold", b - u * 0.04, b + u * 0.03, 0.04)
        elif prop == "rifle":
            # held at the hip, muzzle forward and slightly up
            def P(y, z=0.0):
                return hand + V((0, y, z + (-y) * 0.15))
            box("arm.L", "wood", (0.08, 0.26, 0.12), P(0.2, -0.04), rot=(D(-8.5), 0, 0))       # stock
            box("arm.L", "gunmetal", (0.07, 0.36, 0.08), P(-0.1), rot=(D(-8.5), 0, 0))        # receiver
            box("arm.L", "gunmetal", (0.05, 0.06, 0.14), P(-0.05, -0.09), rot=(D(-8.5), 0, 0))  # magazine
            box("arm.L", "wood", (0.08, 0.22, 0.07), P(-0.36), rot=(D(-8.5), 0, 0))           # handguard
            rod("arm.L", "gunmetal", P(-0.45), P(-0.72), 0.018)                              # barrel
            box("arm.L", "gunmetal", (0.02, 0.03, 0.05), P(-0.66, 0.05), rot=(D(-8.5), 0, 0))  # front sight
        elif prop == "flag":
            # Tall pole. The cloth is not modelled: the game adds a waving cloth at the "FlagCloth"
            # anchor (its top-left corner, next to the pole top).
            bot = hand + V((0, -0.05, -0.45)); top = hand + V((0, -0.05, 2.6))
            rod("arm.L", "wood", bot, top, 0.028)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=4, radius=0.055, location=top + V((0, 0, 0.045)))
            reg(bpy.context.object, "gold", "arm.L")
            ANCHORS.append(("FlagCloth", "arm.L", V((ARM_X + 0.03, -0.05, top.z - 0.04))))

    def build_head():
        c = HEAD_C
        hs = 0.4
        box("head", "skin", (0.22, 0.22, 0.06), (0, 0, TORSO_TOP + 0.03))
        box("head", "skin", (hs, hs, hs), c, bevel=0.03)
        hfy = c.y - hs / 2 - 0.004
        for s in (1, -1):
            if cfg.get("glasses"):
                pass
            else:
                box("head", "black", (0.05, 0.012, 0.075), (0.085 * s, hfy, c.z + 0.03))
                box("head", "white", (0.018, 0.014, 0.022), (0.075 * s, hfy - 0.002, c.z + 0.05))
            box("head", "hair", (0.1, 0.02, 0.03), (0.09 * s, hfy - 0.004, c.z + 0.1), rot=(0, D(-10 * s), 0))
            box("head", "hair", (0.03, 0.3, 0.16), (0.2 * s, 0.03, c.z + 0.06))
            if cfg.get("moustache"):
                box("head", "hair", (0.13, 0.03, 0.05), (0.055 * s, hfy - 0.008, c.z - 0.07), rot=(0, D(-14 * s), 0))
        if cfg.get("glasses"):
            box("head", "black", (0.33, 0.02, 0.08), (0, hfy - 0.006, c.z + 0.03))
            box("head", "white", (0.03, 0.024, 0.02), (-0.1, hfy - 0.008, c.z + 0.05))
            box("head", "white", (0.03, 0.024, 0.02), (0.07, hfy - 0.008, c.z + 0.05))
            box("head", "black", (0.02, 0.3, 0.02), (0.205, -0.03, c.z + 0.04))
            box("head", "black", (0.02, 0.3, 0.02), (-0.205, -0.03, c.z + 0.04))
        box("head", "hair", (0.36, 0.03, 0.18), (0, c.y + hs / 2 + 0.01, c.z + 0.05))
        if cfg.get("moustache"):
            box("head", "black", (0.09, 0.012, 0.018), (0, hfy, c.z - 0.13))
        else:   # smile
            box("head", "black", (0.11, 0.012, 0.02), (0, hfy, c.z - 0.09))
            for s in (1, -1):
                box("head", "black", (0.02, 0.012, 0.03), (0.06 * s, hfy, c.z - 0.075))
        box("head", "skin", (0.06, 0.05, 0.07), (0, hfy - 0.02, c.z - 0.01))
        {"peaked": cap_peaked, "helmet": cap_helmet, "fedora": cap_fedora}[cfg["hat"]]()

    def cap_peaked():
        top = HEAD_C.z + 0.2
        box("head", "coat", (0.43, 0.43, 0.09), (0, 0, top + 0.03))
        box("head", "coat", (0.5, 0.52, 0.08), (0, -0.02, top + 0.11), bevel=0.01)
        box("head", "black", (0.44, 0.18, 0.03), (0, -0.27, top - 0.005), rot=(D(-12), 0, 0))
        if cfg.get("braid") in ("full", "half"):
            box("head", "gold", (0.42, 0.03, 0.025), (0, -0.33, top + 0.008), rot=(D(-12), 0, 0))
        if cfg.get("braid") == "full":
            for s in (1, -1):
                for k in range(3):
                    box("head", "gold", (0.05, 0.02, 0.025), (s * (0.05 + k * 0.06), -0.27 - 0.01 * k, top + 0.005 + 0.004 * k),
                        rot=(D(-12), 0, D(20 * s)))
        box("head", "gold" if cfg.get("braid") else "black", (0.44, 0.02, 0.025), (0, -0.218, top + 0.04))
        box("head", "gold", (0.1, 0.02, 0.07), (0, -0.28, top + 0.11))
        for s in (1, -1):
            box("head", "gold", (0.08, 0.016, 0.035), (0.08 * s, -0.276, top + 0.12), rot=(0, D(-20 * s), 0))
        star("head", "silver", (0, -0.292, top + 0.11), 0.03)

    def cap_helmet():
        top = HEAD_C.z + 0.2
        box("head", "helmet", (0.46, 0.46, 0.2), (0, 0.0, top + 0.06), bevel=0.04)
        box("head", "helmet", (0.52, 0.54, 0.035), (0, 0.0, top - 0.04), bevel=0.01)
        box("head", "coat_dk", (0.47, 0.47, 0.05), (0, 0, top + 0.02))       # helmet band
        for s in (1, -1):
            box("head", "black", (0.015, 0.04, 0.22), (0.21 * s, -0.04, HEAD_C.z - 0.06))   # chin strap
        box("head", "black", (0.4, 0.04, 0.015), (0, -0.2, HEAD_C.z - 0.17))
        if cfg["chevrons"]:
            for t in (1, -1):
                box("head", "gold", (0.06, 0.014, 0.018), (0.025 * t, -0.235, top + 0.06), rot=(0, D(30 * t), 0))

    def cap_fedora():
        top = HEAD_C.z + 0.2
        box("head", "coat_dk", (0.62, 0.62, 0.03), (0, 0, top + 0.0), bevel=0.01)
        box("head", "coat_dk", (0.4, 0.4, 0.2), (0, 0, top + 0.11), bevel=0.02)
        box("head", "black", (0.41, 0.41, 0.05), (0, 0, top + 0.04))
        box("head", "black", (0.2, 0.42, 0.03), (0, 0, top + 0.205))           # crown dent
        box("head", "black", (0.03, 0.42, 0.03), (0, 0, top + 0.215))

    build_legs()
    build_torso()
    build_arms()
    build_head()

    # ------------------------------------------------------------ rig
    BONES = [
        ("root", (0, 0, 0), (0, 0.3, 0), None),
        ("torso", (0, 0, LEG_TOP), (0, 0, TORSO_TOP), "root"),
        ("head", (0, 0, TORSO_TOP), (0, 0, TORSO_TOP + 0.45), "torso"),
        ("arm.L", (ARM_X, 0, SH), (ARM_X, 0, LEG_TOP), "torso"),
        ("arm.R", (-ARM_X, 0, SH), (-ARM_X, 0, LEG_TOP), "torso"),
        ("leg.L", (0.15, 0, LEG_TOP), (0.15, 0, FEET), "torso"),
        ("leg.R", (-0.15, 0, LEG_TOP), (-0.15, 0, FEET), "torso"),
    ]
    ad = bpy.data.armatures.new("Rig")
    rig = bpy.data.objects.new(f"{cfg['title']} Rig", ad)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, h, t, p in BONES:
        eb = ad.edit_bones.new(name); eb.head, eb.tail = h, t; eb.roll = 0
        if p:
            eb.parent = ad.edit_bones[p]; eb.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.object.select_all(action="DESELECT")
    for o in PARTS:
        o.vertex_groups.new(name=o["bone"]).add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
        o.select_set(True)
    bpy.context.view_layer.objects.active = PARTS[0]
    bpy.ops.object.join()
    body = bpy.context.object
    body.name = body.data.name = cfg["title"]
    for k in list(body.keys()):
        del body[k]
    vinyl_normals(body)
    body.parent = rig
    body.modifiers.new("Armature", "ARMATURE").object = rig

    def attach(o, bone):
        """Parent an object to a bone, keeping its rest-pose world transform."""
        mw = o.matrix_world.copy()
        o.parent = rig; o.parent_type = "BONE"; o.parent_bone = bone
        bpy.context.view_layer.update()
        o.matrix_world = mw

    for name, bone, loc in ANCHORS:
        e = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(e)
        e.location = loc
        bpy.context.view_layer.update()
        attach(e, bone)

    if spy:
        # Knife in the right hand, blade along the arm; hidden in game except during a knife fight.
        hz = LEG_TOP + 0.04
        bits = []
        for m, size, loc in (("wood", (0.05, 0.05, 0.13), (-ARM_X, -0.02, hz)),
                             ("silver", (0.1, 0.06, 0.02), (-ARM_X, -0.02, hz - 0.075)),
                             ("silver", (0.016, 0.055, 0.26), (-ARM_X, -0.02, hz - 0.21))):
            bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
            o = bpy.context.object; o.scale = size
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            o.data.materials.append(M[m]); bits.append(o)
        bpy.ops.object.select_all(action="DESELECT")
        for o in bits:
            o.select_set(True)
        bpy.context.view_layer.objects.active = bits[0]
        bpy.ops.object.join()
        knife = bpy.context.object; knife.name = knife.data.name = "Knife"
        vinyl_normals(knife)
        attach(knife, "arm.R")

    # ------------------------------------------------------------ animation
    rig.animation_data_create()
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
    ALL = [b[0] for b in BONES]

    def aim_euler(bone, target):
        pb = rig.pose.bones[bone]
        for p in rig.pose.bones:
            p.rotation_euler = (0, 0, 0); p.location = (0, 0, 0)
        bpy.context.view_layer.update()
        head = rig.matrix_world @ pb.head
        y = (V(target) - head).normalized()
        zr = V((0, 0, 1)) if abs(y.z) < 0.95 else V((0, -1, 0))
        x = y.cross(zr).normalized(); z = x.cross(y).normalized()
        m = Matrix((x, y, z)).transposed().to_4x4(); m.translation = head
        pb.matrix = m
        bpy.context.view_layer.update()
        e = tuple(math.degrees(c) for c in pb.rotation_euler)
        pb.rotation_euler = (0, 0, 0)
        return e

    SALUTE = aim_euler("arm.R", (-0.3, -0.42, HEAD_C.z + 0.2))
    POINT = aim_euler("arm.R", (-0.45, -1.0, SH + 0.05))
    LEFT_UP = aim_euler("arm.L", (0.3, -0.8, SH + 0.5))
    SUPPORT = aim_euler("arm.R", (0.1, -0.7, SH - 0.25))

    def key(frame, pose):
        for name in ALL:
            pb = rig.pose.bones[name]
            v = pose.get(name, (0, 0, 0))
            rot, loc = (v.get("rot", (0, 0, 0)), v.get("loc", (0, 0, 0))) if isinstance(v, dict) else (v, (0, 0, 0))
            pb.rotation_euler = tuple(D(a) for a in rot); pb.location = loc
            pb.keyframe_insert("rotation_euler", frame=frame)
            pb.keyframe_insert("location", frame=frame)

    def make_action(name, frames):
        act = bpy.data.actions.new(name)
        rig.animation_data.action = act
        for f, pose in frames:
            key(f, pose)
        tr = rig.animation_data.nla_tracks.new(); tr.name = name
        tr.strips.new(name, int(frames[0][0]), act)
        rig.animation_data.action = None

    A = lambda d: (d, 0, 0)
    prop = cfg.get("prop")
    left_swing = 0 if prop == "flag" else (5 if prop == "rifle" else 15)
    make_action("Idle", [(1, {}), (25, {"head": (0, 0, 8), "arm.R": (0, 0, -3), "arm.L": (0, 0, 3), "torso": (1.5, 0, 0)}), (49, {})])
    walk = lambda s: {"leg.L": A(-30 * s), "leg.R": A(30 * s), "arm.R": A(-30 * s), "arm.L": A(left_swing * s)}
    bob = {"torso": {"loc": (0, 0.03, 0)}}
    make_action("Move", [(1, walk(1)), (7, bob), (13, walk(-1)), (19, bob), (25, walk(1))])
    lunge = {"torso": (8, 0, 12), "leg.L": A(-20), "leg.R": A(15)}
    if prop == "rifle":
        aim = dict(lunge, **{"arm.R": SUPPORT, "arm.L": A(-12), "head": (-5, 0, -8)})
        recoil = dict(aim, **{"torso": (3, 0, 12), "arm.L": A(-25)})
        attack = [(1, {}), (8, aim), (14, aim), (16, recoil), (20, aim), (30, {})]
    elif prop == "flag":
        wave = lambda a: {"arm.L": (0, 0, a), "arm.R": POINT, "torso": (4, 0, 6)}
        attack = [(1, {}), (8, wave(20)), (14, wave(-10)), (20, wave(20)), (26, wave(-10)), (34, {})]
    else:
        strike = dict(lunge, **{"arm.R": POINT, "arm.L": A(-20)})
        attack = [(1, {}), (8, {"arm.L": LEFT_UP, "torso": (-4, 0, -10)}), (14, strike), (24, strike), (34, {})]
    make_action("Attack", attack)

    # Close-combat clips for takedowns (loop while two pieces fight). Fronts face -Y.
    GUARD_R = aim_euler("arm.R", (-0.2, -0.55, SH + 0.05))
    GUARD_L = aim_euler("arm.L", (0.2, -0.55, SH + 0.05))
    JAB_R = aim_euler("arm.R", (-0.08, -1.3, SH + 0.12))
    JAB_L = aim_euler("arm.L", (0.08, -1.3, SH + 0.12))
    HOOK_R = aim_euler("arm.R", (0.25, -0.9, SH + 0.25))
    guard = {"arm.R": GUARD_R, "arm.L": GUARD_L, "torso": (6, 0, 0), "leg.L": A(-12), "leg.R": A(10)}
    make_action("Punch", [
        (1, guard),
        (5, dict(guard, **{"arm.R": JAB_R, "torso": (12, -14, 0)})),
        (9, guard),
        (13, dict(guard, **{"arm.L": JAB_L, "torso": (12, 14, 0)})),
        (17, guard),
        (21, dict(guard, **{"arm.R": HOOK_R, "torso": (10, 22, 0)})),
        (26, guard),
    ])
    KICK = aim_euler("leg.R", (-0.15, -0.95, LEG_TOP + 0.15))
    CHAMBER = aim_euler("leg.R", (-0.15, -0.5, LEG_TOP - 0.15))
    make_action("Kick", [
        (1, guard),
        (5, dict(guard, **{"leg.R": CHAMBER, "torso": (-4, 0, 0)})),
        (8, dict(guard, **{"leg.R": KICK, "torso": (-14, 0, 0)})),
        (12, dict(guard, **{"leg.R": KICK, "torso": (-14, 0, 0)})),
        (16, dict(guard, **{"leg.R": CHAMBER})),
        (20, guard),
        (24, dict(guard, **{"arm.R": JAB_R, "torso": (12, -14, 0)})),
        (28, guard),
    ])
    RAISE = aim_euler("arm.R", (-0.35, 0.15, SH + 0.65))
    THRUST = aim_euler("arm.R", (-0.05, -1.3, SH - 0.05))
    stance = {"arm.L": GUARD_L, "torso": (4, 0, 0), "leg.L": A(-12), "leg.R": A(10)}
    make_action("Stab", [
        (1, dict(stance, **{"arm.R": RAISE, "torso": (-4, -10, 0)})),
        (6, dict(stance, **{"arm.R": THRUST, "torso": (16, 10, 0)})),
        (10, dict(stance, **{"arm.R": THRUST, "torso": (14, 8, 0)})),
        (15, dict(stance, **{"arm.R": RAISE, "torso": (-4, -10, 0)})),
        (20, dict(stance, **{"arm.R": THRUST, "torso": (16, 10, 0)})),
        (26, dict(stance, **{"arm.R": RAISE, "torso": (-4, -10, 0)})),
    ])
    WIND_R = aim_euler("arm.R", (-0.7, 0.25, SH + 0.45))
    SWING_R = aim_euler("arm.R", (0.35, -0.95, SH + 0.05))
    WIND_L = aim_euler("arm.L", (0.7, 0.25, SH + 0.45))
    SWING_L = aim_euler("arm.L", (-0.35, -0.95, SH + 0.05))
    brawl = {"leg.L": A(-15), "leg.R": A(12)}
    make_action("Brawl", [
        (1, dict(brawl, **{"arm.R": WIND_R, "arm.L": GUARD_L, "torso": (-2, -25, 0)})),
        (6, dict(brawl, **{"arm.R": SWING_R, "arm.L": GUARD_L, "torso": (14, 25, 0)})),
        (10, dict(brawl, **{"arm.L": WIND_L, "arm.R": GUARD_R, "torso": (-2, 25, 0)})),
        (15, dict(brawl, **{"arm.L": SWING_L, "arm.R": GUARD_R, "torso": (14, -25, 0)})),
        (19, dict(brawl, **{"arm.R": GUARD_R, "arm.L": GUARD_L, "torso": (-8, 0, 0), "head": (-15, 0, 0)})),
        (23, dict(brawl, **{"arm.R": GUARD_R, "arm.L": GUARD_L, "torso": (22, 0, 0), "head": (25, 0, 0)})),
        (28, dict(brawl, **{"arm.R": WIND_R, "arm.L": GUARD_L, "torso": (-2, -25, 0)})),
    ])
    make_action("Salute", [(1, {}), (8, {"arm.R": SALUTE}), (30, {"arm.R": SALUTE}), (38, {})])
    fallen = {"torso": {"rot": (-85, 0, 0), "loc": (0, -0.55, 0)}, "arm.L": (-40, 0, 40), "arm.R": (-40, 0, -40),
              "head": (-10, 0, 15), "leg.L": A(-10), "leg.R": A(8)}
    make_action("Death", [(1, {}), (6, {"torso": (-12, 0, 0), "arm.L": (-30, 0, 20), "arm.R": (-30, 0, -20)}),
                          (24, fallen), (36, fallen)])

    # ------------------------------------------------------------ export
    os.makedirs(out_dir, exist_ok=True)
    glb = os.path.join(out_dir, f"{rank_key}.glb")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_animations=True,
                              export_animation_mode="ACTIONS", export_yup=True)
    tris = sum(len(p.vertices) - 2 for p in body.data.polygons)
    print("EXPORTED", rank_key, os.path.getsize(glb), "TRIS", tris)

    if do_render:
        bpy.ops.mesh.primitive_plane_add(size=30)
        bpy.context.object.data.materials.append(mat("Floor", (0.35, 0.5, 0.3), rough=0.9))
        def light(loc, rot, e, size):
            bpy.ops.object.light_add(type="AREA", location=loc)
            l = bpy.context.object; l.data.energy = e; l.data.size = size
            l.rotation_euler = tuple(D(a) for a in rot)
        light((-3, -4, 5), (45, 0, -35), 900, 4)
        light((4, -3, 3), (60, 0, 55), 350, 3)
        light((0, 4, 4), (-50, 0, 180), 450, 3)
        w = bpy.data.worlds.new("w"); w.use_nodes = True
        w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.45, 0.65, 0.95, 1)
        w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.5
        scene.world = w
        scene.view_settings.view_transform = "Standard"
        scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"
        scene.cycles.samples = 24; scene.cycles.use_denoising = True
        scene.render.resolution_x, scene.render.resolution_y = 600, 800
        bpy.ops.object.camera_add(); cam = bpy.context.object; scene.camera = cam; cam.data.lens = 50
        tgt = bpy.data.objects.new("tgt", None); bpy.context.collection.objects.link(tgt)
        cam.constraints.new("TRACK_TO").target = tgt
        for t in rig.animation_data.nla_tracks:
            t.mute = True
        shots = [("front", "Idle", 1, -30, 0.85, 5.0)]
        if prop == "flag":
            shots = [("front", "Idle", 1, -30, 1.2, 6.2)]
        for nm, act, fr, ang, tz, dist in shots:
            rig.animation_data.action = bpy.data.actions[act]
            scene.frame_set(fr)
            a = D(ang)
            cam.location = (dist * math.sin(a), -dist * math.cos(a), 1.5)
            tgt.location = (0, 0, tz)
            scene.render.filepath = os.path.join(out_dir, f"{rank_key}_{nm}.png")
            bpy.ops.render.render(write_still=True)
            print("RENDERED", scene.render.filepath)

keys = list(RANKS) if RANK == "all" else [RANK]
for k in keys:
    build(k, OUT_DIR, DO_RENDER)

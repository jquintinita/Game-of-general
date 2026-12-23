"""Commander-in-chief player avatars (Army, Navy, Marines, Air Force), blocky low-poly style.

Same look and rig as the game pieces (gog_blocky.py): a 7-bone rig, front facing -Y, feet at z=0.
Each avatar stands on a round display pedestal with a name plate (a separate "Pedestal" object,
so the game can hide it). Clips: Idle, Salute, Victory, Defeat.

Usage:
  blender --background --factory-startup --python gog_commanders.py -- <army|navy|marines|airforce|all> <out_dir> [render]
  (or with the bpy module: python -c "import sys; sys.argv=[..., '--', 'all', 'out']; exec(open(...).read())")
"""
import bpy, bmesh, math, sys, os
from mathutils import Vector as V, Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
WHO = argv[0] if argv else "army"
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


COMMANDERS = {
    "army": dict(title="Army Commander", label="ARMY", coat=lin("#4A5335"), coat_dk=lin("#3A4229"),
                 trouser=lin("#3F472D"), cap=lin("#3F472D"), cap_band=(0.025, 0.035, 0.012),
                 shirt=(0.35, 0.28, 0.15), tie=(0.02, 0.025, 0.012), plate=(0.06, 0.1, 0.03),
                 sash="red", gloves=True, moustache=True, face="smile", badge="eagle",
                 right="baton", left="map", piping=None, stripe=None),
    "navy": dict(title="Navy Commander", label="NAVY", coat=(0.92, 0.92, 0.9), coat_dk=(0.8, 0.8, 0.78),
                 trouser=(0.01, 0.015, 0.06), cap=(0.95, 0.95, 0.94), cap_band=(0.01, 0.01, 0.015),
                 shirt=(0.95, 0.95, 0.95), tie=None, plate=(0.02, 0.04, 0.14),
                 sash=None, gloves=False, beard=True, face="smile", badge="anchor",
                 right="spyglass", left=None, sword=True, cuffs=True, high_collar=True, piping=None, stripe=None),
    "marines": dict(title="Marines Commander", label="MARINES", coat=(0.02, 0.06, 0.03), coat_dk=(0.012, 0.035, 0.018),
                    trouser=(0.018, 0.05, 0.025), cap=(0.035, 0.07, 0.03), cap_band=(0.015, 0.03, 0.015),
                    shirt=None, tie=None, plate=(0.025, 0.07, 0.035),
                    sash="red", gloves=True, face="stern", scar=True, badge="ega",
                    right="binoculars", left="baton", piping="red", stripe="red", chevrons=True, high_collar=True),
    "airforce": dict(title="Air Force Commander", label="AIR FORCE", coat=(0.02, 0.06, 0.26), coat_dk=(0.012, 0.035, 0.15),
                     trouser=(0.018, 0.05, 0.22), cap=(0.018, 0.05, 0.22), cap_band=(0.008, 0.02, 0.09),
                     shirt=(0.6, 0.72, 0.92), tie=(0.01, 0.02, 0.08), plate=(0.025, 0.07, 0.25),
                     sash=None, gloves=False, face="grin", sunglasses=True, badge="wings",
                     right="mapflag", left=None, aiguillette=True, cuffs=True, piping=None, stripe=None),
}


def map_image(name):
    """A small hand-drawn campaign map (land, water, a route and objective marks) as an image texture."""
    W, H = 128, 96
    img = bpy.data.images.new(name, W, H)
    px = [0.0] * (W * H * 4)

    def put(x, y, c):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 4
            px[i:i + 4] = [c[0], c[1], c[2], 1.0]

    paper, water, land, land2 = (0.93, 0.88, 0.72), (0.45, 0.68, 0.85), (0.6, 0.78, 0.45), (0.48, 0.68, 0.36)
    for y in range(H):
        for x in range(W):
            # coast: a wavy line plus an island
            coast = 52 + 12 * math.sin(y * 0.11) + 6 * math.sin(y * 0.31 + 1)
            isl = (x - 100) ** 2 / 180 + (y - 26) ** 2 / 90 < 1
            c = land if x < coast or isl else water
            if c is land and ((x // 9 + y // 7) % 5 == 0):
                c = land2
            if x < 3 or y < 3 or x > W - 4 or y > H - 4:
                c = paper
            put(x, y, c)
    # grid lines
    for x in range(0, W, 16):
        for y in range(H):
            if y % 2 == 0:
                put(x, y, (0.55, 0.5, 0.4))
    for y in range(0, H, 16):
        for x in range(W):
            if x % 2 == 0:
                put(x, y, (0.55, 0.5, 0.4))
    # dashed red route with arrow marks and a few objective dots
    for t in range(0, 100):
        u = t / 100
        x = int(14 + u * 90)
        y = int(70 - u * 40 + 10 * math.sin(u * 6))
        if t % 6 < 4:
            for dx in (0, 1):
                for dy in (0, 1):
                    put(x + dx, y + dy, (0.8, 0.1, 0.08))
    for cx, cy in ((14, 70), (60, 48), (104, 30)):
        for dx in range(-3, 4):
            for dy in range(-3, 4):
                if dx * dx + dy * dy <= 9:
                    put(cx + dx, cy + dy, (0.15, 0.1, 0.08))
    img.pixels = px
    img.pack()
    return img


def build(key, out_dir, do_render):
    cfg = COMMANDERS[key]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 24

    def mat(name, rgb, metal=0.0, rough=0.6, image=None):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*rgb, 1)
        b.inputs["Metallic"].default_value = metal
        b.inputs["Roughness"].default_value = rough
        if image is not None:
            t = m.node_tree.nodes.new("ShaderNodeTexImage")
            t.image = image
            t.interpolation = "Closest"
            m.node_tree.links.new(t.outputs["Color"], b.inputs["Base Color"])
        return m

    M = dict(
        coat=mat("Coat", cfg["coat"], rough=0.82), coat_dk=mat("Coat Dark", cfg["coat_dk"], rough=0.82),
        trouser=mat("Trouser", cfg["trouser"], rough=0.82), cap=mat("Cap", cfg["cap"], rough=0.8), cap_band=mat("Cap Band", cfg["cap_band"], rough=0.6),
        shirt=mat("Shirt", cfg["shirt"] or (0.9, 0.9, 0.9)), tie=mat("Tie", cfg["tie"] or (0.05, 0.05, 0.05)),
        skin=mat("Skin", lin("#EAB892"), rough=0.6), skin_dk=mat("Stubble", (0.42, 0.3, 0.22)),
        hair=mat("Hair", (0.08, 0.045, 0.02)), black=mat("Black", lin("#242220"), rough=0.38),
        visor=mat("Visor", (0.01, 0.01, 0.01), rough=0.15),
        white=mat("White", lin("#E8E6DF"), rough=0.8), glove=mat("Glove", lin("#EFEDE6"), rough=0.8),
        gold=mat("Gold", lin("#D4A438"), metal=0.9, rough=0.32),
        brass=mat("Brass", lin("#B88A3A"), metal=0.85, rough=0.35),
        silver=mat("Silver", (0.9, 0.9, 0.92), metal=1.0, rough=0.22),
        wood=mat("Wood", (0.32, 0.14, 0.05), rough=0.45), leather=mat("Leather", lin("#5C432D"), rough=0.38),
        red=mat("Red", lin("#B82927"), rough=0.5), blue=mat("Blue", (0.05, 0.12, 0.55)),
        green=mat("Green", (0.05, 0.4, 0.12)), yellow=mat("Yellow", (0.95, 0.65, 0.05)),
        lens=mat("Lens", (0.02, 0.02, 0.025), metal=0.6, rough=0.08),
        olive=mat("Olive Drab", (0.16, 0.18, 0.09), rough=0.55),
        map=mat("Map", (1, 1, 1), rough=0.8, image=map_image("map")),
        plate=mat("Plate", cfg["plate"], rough=0.4),
        pedestal=mat("Pedestal", (0.42, 0.24, 0.1), rough=0.35), cream=mat("Pedestal Top", (0.9, 0.87, 0.8), rough=0.3),
    )

    PARTS, LOOSE = [], []
    # Hand props go into their own skinned meshes ("PropR", "PropL") so the game can hide the
    # right-hand prop while the commander draws the pistol (another mesh, "Pistol").
    GROUP = {"name": None}
    GROUPS = {}
    # Hand props are modelled where they sit in the held pose (arms raised HOLD_DEG forward). While
    # this is set, objects on an arm bone are turned back into the rest pose about the shoulder.
    HOLD_DEG = 28.0
    POSED = {"on": False}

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
        if POSED["on"] and bone in ("arm.L", "arm.R"):
            piv = Matrix.Translation((0, 0, 1.15))
            o.matrix_world = piv @ Matrix.Rotation(D(HOLD_DEG), 4, "X") @ piv.inverted() @ o.matrix_world
            bpy.ops.object.select_all(action="DESELECT")
            bpy.context.view_layer.objects.active = o; o.select_set(True)
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            o.select_set(False)
        if bone is None:
            LOOSE.append(o)
        else:
            o["bone"] = bone
            if GROUP["name"]:
                GROUPS.setdefault(GROUP["name"], []).append(o)
            else:
                PARTS.append(o)
        return o

    def box(bone, m, size, loc, rot=(0, 0, 0), bevel=0.0):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
        o = bpy.context.object; o.scale = size
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        return reg(o, m, bone, bevel)

    def rod(bone, m, a, b, r, segs=8):
        a, b = V(a), V(b); d = b - a
        bpy.ops.mesh.primitive_cylinder_add(vertices=segs, radius=r, depth=d.length, location=(a + b) / 2,
                                            rotation=d.to_track_quat("Z", "Y").to_euler())
        return reg(bpy.context.object, m, bone)

    def cone(bone, m, a, b, r1, r2, segs=10):
        a, b = V(a), V(b); d = b - a
        bpy.ops.mesh.primitive_cone_add(vertices=segs, radius1=r1, radius2=r2, depth=d.length, location=(a + b) / 2,
                                        rotation=d.to_track_quat("Z", "Y").to_euler())
        return reg(bpy.context.object, m, bone)

    def ball(bone, m, loc, r, scale=(1, 1, 1)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=r, location=loc)
        o = bpy.context.object; o.scale = scale
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        return reg(o, m, bone)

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

    def anchor(bone, loc, size, m="gold"):
        """Small anchor emblem facing -Y: shank, stock, curved arms and a ring."""
        x, y, z = loc
        s = size
        box(bone, m, (0.18 * s, 0.3 * s, 1.5 * s), (x, y, z))
        box(bone, m, (0.9 * s, 0.3 * s, 0.18 * s), (x, y, z + 0.5 * s))
        box(bone, m, (1.1 * s, 0.3 * s, 0.2 * s), (x, y, z - 0.7 * s))
        for k in (1, -1):
            box(bone, m, (0.2 * s, 0.3 * s, 0.5 * s), (x + 0.5 * s * k, y, z - 0.5 * s), rot=(0, D(-30 * k), 0))
        box(bone, m, (0.35 * s, 0.3 * s, 0.35 * s), (x, y, z + 0.85 * s))

    def text(bone, m, s, loc, size, depth=0.01):
        bpy.ops.object.text_add(location=loc, rotation=(D(90), 0, 0))
        o = bpy.context.object
        o.data.body = s; o.data.size = size; o.data.extrude = depth
        o.data.align_x = "CENTER"; o.data.align_y = "CENTER"
        return reg(o, m, bone)

    # ------------------------------------------------------------ layout (matches gog_blocky.py)
    FEET, LEG_TOP, TORSO_TOP, SH, ARM_X = 0.0, 0.6, 1.2, 1.15, 0.45
    HEAD_C = V((0, 0, 1.43))
    HS = 0.44
    fy = -0.15
    hfy = HEAD_C.y - HS / 2 - 0.003
    hand_z = LEG_TOP + 0.075

    # ------------------------------------------------------------ legs
    for s in (1, -1):
        b = "leg.L" if s > 0 else "leg.R"
        x = 0.15 * s
        box(b, "trouser", (0.29, 0.29, 0.5), (x, 0, FEET + 0.09 + 0.25))
        if cfg.get("stripe"):
            box(b, cfg["stripe"], (0.012, 0.06, 0.46), (x + 0.146 * s, 0, FEET + 0.34))
        box(b, "black", (0.3, 0.32, 0.1), (x, -0.01, FEET + 0.05), bevel=0.01)
        box(b, "black", (0.3, 0.09, 0.06), (x, -0.19, FEET + 0.03))

    # ------------------------------------------------------------ torso
    w, dpt, h = 0.62, 0.31, TORSO_TOP - LEG_TOP
    box("torso", "coat", (w, dpt, h), (0, 0, LEG_TOP + h / 2))
    # coat skirt flaring a little below the belt
    box("torso", "coat", (w + 0.02, dpt + 0.02, 0.12), (0, 0, LEG_TOP + 0.03))
    belt = "leather" if key in ("army", "marines") else ("white" if key == "navy" else "coat_dk")
    box("torso", belt, (w + 0.015, dpt + 0.015, 0.06), (0, 0, LEG_TOP + 0.11))
    box("torso", "gold", (0.08, 0.02, 0.055), (0, fy - 0.012, LEG_TOP + 0.11))
    # buttons down the front
    for z in (LEG_TOP + 0.2, LEG_TOP + 0.29, LEG_TOP + 0.38, LEG_TOP + 0.47):
        box("torso", "gold", (0.032, 0.016, 0.032), (0.0 if key != "navy" else -0.075, fy - 0.009, z))
        if key == "navy":
            box("torso", "gold", (0.032, 0.016, 0.032), (0.075, fy - 0.009, z))
    if cfg.get("high_collar"):
        box("torso", "coat", (0.34, 0.32, 0.08), (0, 0, TORSO_TOP + 0.01))
        if cfg.get("piping"):
            box("torso", cfg["piping"], (0.35, 0.33, 0.014), (0, 0, TORSO_TOP + 0.05))
        if key == "navy":
            box("torso", "gold", (0.06, 0.012, 0.03), (0.12, fy - 0.01, TORSO_TOP - 0.02))
            box("torso", "gold", (0.06, 0.012, 0.03), (-0.12, fy - 0.01, TORSO_TOP - 0.02))
    elif cfg.get("shirt"):
        # open lapels over shirt and tie
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in ((-0.12, fy - 0.004, TORSO_TOP), (0.12, fy - 0.004, TORSO_TOP),
                                       (0, fy - 0.004, TORSO_TOP - 0.25))]
        bm.faces.new(vs[::-1])
        me = bpy.data.meshes.new("shirt"); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new("shirt", me); bpy.context.collection.objects.link(o)
        o.modifiers.new("s", "SOLIDIFY").thickness = 0.006
        reg(o, "shirt", "torso")
        box("torso", "tie", (0.05, 0.012, 0.21), (0, fy - 0.012, TORSO_TOP - 0.125))
        box("torso", "tie", (0.065, 0.016, 0.045), (0, fy - 0.014, TORSO_TOP - 0.03))
        for s in (1, -1):
            box("torso", "coat_dk", (0.045, 0.012, 0.28), (0.075 * s, fy - 0.006, TORSO_TOP - 0.12), rot=(0, D(-24 * s), 0))
            box("torso", "gold" if key == "army" else "silver", (0.03, 0.012, 0.03), (0.16 * s, fy - 0.01, TORSO_TOP - 0.05))
    if cfg.get("piping"):
        box("torso", cfg["piping"], (0.014, 0.012, 0.5), (0.03, fy - 0.007, LEG_TOP + 0.32))
    # medal ribbons (left chest = wearer's left = +X) and hanging medals
    cols = ["red", "blue", "yellow", "green", "white", "red", "green", "blue", "yellow", "red", "white", "green"]
    rows = 4 if key == "army" else 3
    for i in range(rows * 3):
        box("torso", cols[i % len(cols)], (0.045, 0.014, 0.028),
            (0.1 + (i % 3) * 0.048, fy - 0.009, LEG_TOP + 0.47 - (i // 3) * 0.031))
    for i in range(3):
        mz = LEG_TOP + 0.47 - rows * 0.031 - 0.03
        box("torso", cols[i + 3], (0.022, 0.012, 0.035), (0.1 + i * 0.048, fy - 0.01, mz))
        ball("torso", "gold", (0.1 + i * 0.048, fy - 0.014, mz - 0.04), 0.022, (1, 0.45, 1))
    star("torso", "silver", (0.17, fy - 0.016, LEG_TOP + 0.24), 0.045, points=8, inner=0.5)
    if key == "navy":
        # pilot wings, name tag, anchor on the chest
        box("torso", "gold", (0.16, 0.012, 0.025), (0.15, fy - 0.01, LEG_TOP + 0.53))
        box("torso", "black", (0.13, 0.012, 0.035), (-0.15, fy - 0.01, LEG_TOP + 0.47))
        box("torso", "white", (0.09, 0.014, 0.008), (-0.15, fy - 0.012, LEG_TOP + 0.47))
        anchor("torso", (0.15, fy - 0.018, LEG_TOP + 0.33), 0.05)
    if key == "airforce":
        box("torso", "silver", (0.17, 0.012, 0.03), (0.15, fy - 0.01, LEG_TOP + 0.53))  # wings
        box("torso", "silver", (0.05, 0.014, 0.05), (0.15, fy - 0.014, LEG_TOP + 0.53))
        box("torso", "gold", (0.045, 0.014, 0.045), (-0.15, fy - 0.012, LEG_TOP + 0.47))  # badge
        for s in (1, -1):  # pocket flaps
            box("torso", "coat_dk", (0.15, 0.014, 0.04), (0.16 * s, fy - 0.009, LEG_TOP + 0.26))
    if cfg.get("sash"):
        # red sash over the right shoulder down to the left hip, gold-edged, with a tassel
        box("torso", "red", (0.11, 0.33, 0.78), (0.02, 0, LEG_TOP + 0.3), rot=(0, D(-38), 0))
        for e in (-1, 1):
            box("torso", "gold", (0.012, 0.335, 0.78), (0.02 + e * 0.055 * math.cos(D(38)), 0, LEG_TOP + 0.3 + e * 0.055 * math.sin(D(38))),
                rot=(0, D(-38), 0))
        rod("torso", "gold", (0.27, fy - 0.03, LEG_TOP + 0.08), (0.27, fy - 0.03, LEG_TOP - 0.08), 0.022)
        cone("torso", "gold", (0.27, fy - 0.03, LEG_TOP - 0.06), (0.27, fy - 0.03, LEG_TOP - 0.18), 0.045, 0.02)
    if cfg.get("aiguillette"):
        # gold rope loops from the right shoulder across the chest
        for i, (a, b) in enumerate((((-0.3, fy - 0.02, TORSO_TOP - 0.02), (-0.06, fy - 0.03, LEG_TOP + 0.38)),
                                    ((-0.06, fy - 0.03, LEG_TOP + 0.38), (-0.22, fy - 0.03, LEG_TOP + 0.3)),
                                    ((-0.3, fy - 0.02, TORSO_TOP - 0.04), (-0.12, fy - 0.03, LEG_TOP + 0.3)),
                                    ((-0.12, fy - 0.03, LEG_TOP + 0.3), (-0.26, fy - 0.03, LEG_TOP + 0.26)))):
            rod("torso", "gold", a, b, 0.014)
        cone("torso", "gold", (-0.22, fy - 0.03, LEG_TOP + 0.3), (-0.22, fy - 0.03, LEG_TOP + 0.2), 0.012, 0.028)

    # ------------------------------------------------------------ arms
    for s in (1, -1):
        b = "arm.L" if s > 0 else "arm.R"
        x = ARM_X * s
        box(b, "coat", (0.29, 0.29, 0.44), (x, 0, TORSO_TOP - 0.22))
        box(b, "glove" if cfg["gloves"] else "skin", (0.27, 0.27, 0.15), (x, 0, hand_z))
        if cfg["gloves"]:
            box(b, "glove", (0.3, 0.3, 0.06), (x, 0, LEG_TOP + 0.16))  # cuff of the glove
        if cfg.get("cuffs"):
            for z in (LEG_TOP + 0.2, LEG_TOP + 0.24, LEG_TOP + 0.28):
                box(b, "gold", (0.3, 0.3, 0.02), (x, 0, z))
        if cfg.get("piping"):
            box(b, cfg["piping"], (0.3, 0.3, 0.025), (x, 0, LEG_TOP + 0.2))
        if cfg.get("chevrons"):
            for k in range(3):
                for t in (1, -1):
                    box(b, "red", (0.014, 0.085, 0.028), (x + 0.149 * s, 0.035 * t, TORSO_TOP - 0.2 - k * 0.05), rot=(D(30 * t), 0, 0))
                    box(b, "gold", (0.016, 0.085, 0.01), (x + 0.15 * s, 0.035 * t, TORSO_TOP - 0.183 - k * 0.05), rot=(D(30 * t), 0, 0))
        # big gold epaulette with fringe
        box(b, "gold", (0.34, 0.36, 0.06), (x, 0, TORSO_TOP + 0.025), bevel=0.01)
        box(b, "gold", (0.035, 0.035, 0.025), (x - 0.12 * s, 0, TORSO_TOP + 0.06))
        star(b, "silver", (x + 0.02 * s, 0, TORSO_TOP + 0.057), 0.03, normal=(0, 0, 1), depth=0.01)
        for i in range(7):
            box(b, "gold", (0.026, 0.03, 0.11), (x + 0.17 * s, -0.15 + i * 0.05, TORSO_TOP - 0.035))
        for i in range(4):
            box(b, "gold", (0.03, 0.026, 0.11), (x + 0.1 * s - i * 0.06 * s, -0.18, TORSO_TOP - 0.035))
            box(b, "gold", (0.03, 0.026, 0.11), (x + 0.1 * s - i * 0.06 * s, 0.18, TORSO_TOP - 0.035))

    # ------------------------------------------------------------ head
    c = HEAD_C
    box("head", "skin", (0.22, 0.22, 0.06), (0, 0, TORSO_TOP + 0.03))
    box("head", "skin", (HS, HS, HS), c, bevel=0.035)
    box("head", "hair", (0.05, 0.36, 0.2), (0.215, 0.03, c.z + 0.06))
    box("head", "hair", (0.05, 0.36, 0.2), (-0.215, 0.03, c.z + 0.06))
    box("head", "hair", (0.4, 0.05, 0.14), (0, 0.215, c.z + 0.1))
    for s in (1, -1):
        box("head", "skin", (0.04, 0.07, 0.1), (0.235 * s, 0.0, c.z + 0.0))  # ears
    if cfg.get("sunglasses"):
        for s in (1, -1):
            box("head", "lens", (0.13, 0.02, 0.085), (0.088 * s, hfy - 0.012, c.z + 0.04), bevel=0.01)
            box("head", "gold", (0.14, 0.012, 0.012), (0.088 * s, hfy - 0.006, c.z + 0.085))
        box("head", "gold", (0.05, 0.012, 0.012), (0, hfy - 0.008, c.z + 0.07))
        for s in (1, -1):
            box("head", "gold", (0.012, 0.2, 0.012), (0.222 * s, -0.08, c.z + 0.075))
    else:
        for s in (1, -1):
            box("head", "black", (0.05, 0.012, 0.07), (0.088 * s, hfy, c.z + 0.035))
            box("head", "white", (0.018, 0.014, 0.022), (0.078 * s, hfy - 0.002, c.z + 0.055))
            tilt = -14 * s if cfg["face"] == "stern" else 8 * s
            box("head", "hair", (0.1, 0.02, 0.026), (0.09 * s, hfy - 0.004, c.z + 0.105), rot=(0, D(tilt), 0))
    # mouth
    if cfg["face"] == "smile":
        box("head", "black", (0.13, 0.012, 0.022), (0, hfy, c.z - 0.105))
        for s in (1, -1):
            box("head", "black", (0.03, 0.012, 0.03), (0.075 * s, hfy, c.z - 0.09), rot=(0, D(-35 * s), 0))
        box("head", "white", (0.1, 0.014, 0.012), (0, hfy - 0.002, c.z - 0.1))
    elif cfg["face"] == "grin":
        box("head", "black", (0.17, 0.012, 0.05), (0, hfy, c.z - 0.1))
        box("head", "white", (0.15, 0.014, 0.022), (0, hfy - 0.002, c.z - 0.088))
        for s in (1, -1):
            box("head", "black", (0.03, 0.012, 0.035), (0.095 * s, hfy, c.z - 0.075), rot=(0, D(-35 * s), 0))
    else:  # stern: flat, slightly down-turned
        box("head", "black", (0.12, 0.012, 0.02), (0, hfy, c.z - 0.1))
        for s in (1, -1):
            box("head", "black", (0.025, 0.012, 0.02), (0.07 * s, hfy, c.z - 0.112), rot=(0, D(30 * s), 0))
    if cfg.get("moustache"):
        for s in (1, -1):
            box("head", "hair", (0.11, 0.025, 0.045), (0.06 * s, hfy - 0.01, c.z - 0.055), rot=(0, D(-12 * s), 0))
            box("head", "hair", (0.035, 0.025, 0.04), (0.12 * s, hfy - 0.01, c.z - 0.04), rot=(0, D(-40 * s), 0))
    if cfg.get("beard"):
        box("head", "skin_dk", (0.42, 0.012, 0.11), (0, hfy + 0.001, c.z - 0.15))
        box("head", "skin_dk", (0.07, 0.012, 0.16), (0.185, hfy + 0.001, c.z - 0.06))
        box("head", "skin_dk", (0.07, 0.012, 0.16), (-0.185, hfy + 0.001, c.z - 0.06))
        box("head", "skin_dk", (0.14, 0.012, 0.03), (0, hfy - 0.001, c.z - 0.065))
        box("head", "skin", (0.2, 0.014, 0.05), (0, hfy - 0.0015, c.z - 0.1))  # lips area stays clear
        box("head", "black", (0.13, 0.016, 0.02), (0, hfy - 0.003, c.z - 0.105))
        box("head", "white", (0.1, 0.018, 0.01), (0, hfy - 0.004, c.z - 0.1))
    if cfg.get("scar"):
        box("head", "red", (0.012, 0.014, 0.09), (-0.11, hfy - 0.002, c.z + 0.0), rot=(0, D(25), 0))

    # peaked cap: crown, band, braid on the visor, badge
    top = c.z + HS / 2
    box("head", "cap", (0.5, 0.5, 0.13), (0, 0.01, top + 0.05), bevel=0.02)
    box("head", "cap", (0.56, 0.56, 0.06), (0, 0.0, top + 0.135), bevel=0.025)   # wide crown top
    box("head", "cap_band", (0.47, 0.47, 0.07), (0, 0.015, top + 0.0))
    box("head", "visor", (0.44, 0.16, 0.03), (0, -0.28, top - 0.03), rot=(D(-14), 0, 0))
    for zz in (0.0, 0.02):
        box("head", "gold", (0.42, 0.05, 0.012), (0, -0.315 + zz, top - 0.008 + zz * 0.4), rot=(D(-14), 0, 0))
    box("head", "gold", (0.44, 0.014, 0.018), (0, -0.236, top + 0.035))   # chin cord
    bx, bz = (0, top + 0.075)
    badge = cfg["badge"]
    if badge == "anchor":
        ball("head", "gold", (0, -0.25, bz), 0.06, (1.2, 0.3, 1))
        anchor("head", (0, -0.27, bz), 0.04, m="black")
    elif badge == "ega":  # eagle, globe and anchor
        ball("head", "gold", (0, -0.255, bz - 0.005), 0.045, (1, 0.4, 1))
        anchor("head", (0, -0.27, bz - 0.005), 0.032, m="gold")
        box("head", "gold", (0.1, 0.015, 0.02), (0, -0.262, bz + 0.05))
    elif badge == "wings":
        for s in (1, -1):
            box("head", "gold", (0.1, 0.014, 0.03), (0.06 * s, -0.262, bz + 0.005), rot=(0, D(-15 * s), 0))
        ball("head", "gold", (0, -0.262, bz), 0.03, (1, 0.5, 1))
    else:  # eagle
        for s in (1, -1):
            box("head", "gold", (0.08, 0.014, 0.035), (0.05 * s, -0.262, bz + 0.01), rot=(0, D(-25 * s), 0))
        ball("head", "gold", (0, -0.262, bz), 0.035, (1, 0.5, 1.2))
    # leaves of gold embroidery on the band (oak leaves)
    for s in (1, -1):
        for i in range(3):
            box("head", "gold", (0.05, 0.012, 0.02), (s * (0.09 + i * 0.05), -0.245, top + 0.005), rot=(0, D(20 * s), 0))

    # ------------------------------------------------------------ hand props
    reach = SH - hand_z
    rh = V((-ARM_X, -math.sin(D(HOLD_DEG)) * reach, SH - math.cos(D(HOLD_DEG)) * reach))
    lh = V((ARM_X, rh.y, rh.z))
    POSED["on"] = True

    def baton(bone, hand):
        # held near one end, the long end angled down and away from the body
        out = 1 if hand.x > 0 else -1
        a = hand + V((-0.03 * out, 0.04, 0.12)); b = hand + V((0.3 * out, -0.14, -0.36))
        rod(bone, "wood", a, b, 0.032)
        u = (a - b).normalized()
        rod(bone, "gold", a + u * 0.04, a - u * 0.04, 0.042)
        rod(bone, "gold", b - u * 0.04, b + u * 0.03, 0.042)
        if key == "marines":
            rod(bone, "gold", b, b + V((0, 0, -0.14)), 0.01)
            cone(bone, "red", b + V((0, 0, -0.12)), b + V((0, 0, -0.2)), 0.012, 0.03)

    for side, prop in (("arm.R", cfg.get("right")), ("arm.L", cfg.get("left"))):
        hand = rh if side == "arm.R" else lh
        GROUP["name"] = "PropR" if side == "arm.R" else "PropL"
        if prop == "baton":
            baton(side, hand)
        elif prop == "map":
            # folded map held up beside the body, printed face toward the viewer
            for i, ang in enumerate((-12, 12, -12)):
                p = box(side, "map", (0.14, 0.012, 0.34), hand + V((0.1 + (i - 1) * 0.135, -0.2, 0.18)), rot=(D(-10), 0, D(ang)))
                uv_project_front(p, i)
        elif prop == "spyglass":
            a = hand + V((-0.02, 0.1, 0.1)); b = hand + V((0.22, -0.32, -0.28))
            rod(side, "leather", a, a + (b - a) * 0.45, 0.05, 10)
            rod(side, "brass", a + (b - a) * 0.45, b, 0.042, 10)
            rod(side, "brass", a - (b - a).normalized() * 0.02, a + (b - a).normalized() * 0.03, 0.058, 10)
            rod(side, "lens", b, b + (b - a).normalized() * 0.01, 0.036, 10)
            for f in (0.3, 0.75):
                rod(side, "brass", a + (b - a) * f, a + (b - a) * (f + 0.04), 0.056, 10)
        elif prop == "binoculars":
            for s in (1, -1):
                a = hand + V((0.075 * s, -0.12, 0.05)); b = a + V((0, -0.26, 0))
                rod(side, "olive", a, b, 0.055, 10)
                rod(side, "black", b, b + V((0, -0.03, 0)), 0.06, 10)
                rod(side, "lens", b + V((0, -0.03, 0)), b + V((0, -0.035, 0)), 0.045, 10)
                rod(side, "black", a + V((0, 0.03, 0)), a, 0.04, 10)
            box(side, "olive", (0.1, 0.1, 0.05), hand + V((0, -0.24, 0.05)))
        elif prop == "mapflag":
            bot = hand + V((0, -0.02, -0.3)); topp = hand + V((0, -0.02, 0.85))
            rod(side, "wood", bot, topp, 0.025)
            ball(side, "gold", topp + V((0, 0, 0.04)), 0.045)
            p = box(side, "map", (0.4, 0.014, 0.3), (topp.x - 0.21, topp.y, topp.z - 0.19), rot=(0, D(-6), 0))
            uv_project_front(p, -1)
    GROUP["name"] = None
    POSED["on"] = False

    # Service pistol in the right hand, modelled in the rest pose (arm hanging): barrel along the
    # arm (-Z), grip toward the back (+Y). Raised straight forward in the Shoot clip, the barrel
    # points ahead and the grip down. Hidden in game except while shooting.
    GROUP["name"] = "Pistol"
    ph = V((-ARM_X, 0.0, hand_z - 0.02))
    box("arm.R", "black", (0.05, 0.12, 0.06), ph + V((0, 0.03, 0.0)), bevel=0.006)
    box("arm.R", "black", (0.056, 0.07, 0.27), ph + V((0, -0.06, -0.09)), bevel=0.006)
    box("arm.R", "silver", (0.058, 0.03, 0.2), ph + V((0, -0.08, -0.1)))
    rod("arm.R", "black", ph + V((0, -0.06, -0.22)), ph + V((0, -0.06, -0.25)), 0.016)
    box("arm.R", "black", (0.012, 0.05, 0.06), ph + V((0, -0.005, -0.06)))
    GROUP["name"] = None
    MUZZLE = ph + V((0, -0.06, -0.26))
    if cfg.get("sword"):
        # saber on the left hip: black scabbard with gold fittings, gold hilt with a knuckle guard
        hip = V((0.34, -0.2, LEG_TOP + 0.1))
        tip = hip + V((0.1, 0.42, -0.5))
        rod("torso", "black", hip, tip, 0.028)
        for f in (0.0, 0.5, 0.97):
            rod("torso", "gold", hip + (tip - hip) * f, hip + (tip - hip) * (f + 0.05), 0.033)
        grip_top = hip + V((-0.04, -0.12, 0.2))
        rod("torso", "white", hip, grip_top, 0.024)
        rod("torso", "gold", grip_top, grip_top + V((0.01, -0.02, 0.03)), 0.03)
        rod("torso", "gold", hip, grip_top + V((0, -0.06, 0)), 0.009)
        box("torso", "gold", (0.05, 0.1, 0.015), hip + V((0, -0.02, 0)))
        rod("torso", "gold", grip_top, grip_top + V((0, 0, -0.14)), 0.006)
        cone("torso", "gold", grip_top + V((0, 0, -0.12)), grip_top + V((0, 0, -0.2)), 0.008, 0.025)

    # ------------------------------------------------------------ pedestal + name plate (not rigged)
    rod(None, "pedestal", (0, 0, -0.16), (0, 0, -0.04), 0.7, 32)
    rod(None, "gold", (0, 0, -0.06), (0, 0, -0.02), 0.66, 32)
    rod(None, "cream", (0, 0, -0.03), (0, 0, 0.0), 0.6, 32)
    rod(None, "gold", (0, 0, -0.165), (0, 0, -0.145), 0.72, 32)
    pw = 0.16 + 0.085 * len(cfg["label"])
    box(None, "gold", (pw + 0.04, 0.03, 0.15), (0, -0.69, -0.1), bevel=0.008)
    box(None, "plate", (pw, 0.035, 0.11), (0, -0.697, -0.1))
    text(None, "yellow", cfg["label"], (0, -0.716, -0.1), 0.085, 0.004)

    # ------------------------------------------------------------ rig
    BONES = [
        ("torso", (0, 0, LEG_TOP), (0, 0, TORSO_TOP), None),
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
    for name, hd, tl, p in BONES:
        eb = ad.edit_bones.new(name); eb.head, eb.tail = hd, tl; eb.roll = 0
        if p:
            eb.parent = ad.edit_bones[p]; eb.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")

    def skin_join(objs, name):
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.vertex_groups.new(name=o["bone"]).add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.join()
        j = bpy.context.object
        j.name = j.data.name = name
        for k in list(j.keys()):
            del j[k]
        vinyl_normals(j)
        j.parent = rig
        j.modifiers.new("Armature", "ARMATURE").object = rig
        return j

    body = skin_join(PARTS, cfg["title"])
    for gname, objs in GROUPS.items():
        skin_join(objs, gname)
    # Where the pistol's shots leave the barrel, riding the right arm.
    muz = bpy.data.objects.new("Muzzle", None); bpy.context.collection.objects.link(muz)
    muz.location = MUZZLE
    bpy.context.view_layer.update()
    mw = muz.matrix_world.copy()
    muz.parent = rig; muz.parent_type = "BONE"; muz.parent_bone = "arm.R"
    bpy.context.view_layer.update()
    muz.matrix_world = mw

    bpy.ops.object.select_all(action="DESELECT")
    for o in LOOSE:
        o.select_set(True)
    bpy.context.view_layer.objects.active = LOOSE[0]
    bpy.ops.object.join()
    ped = bpy.context.object
    ped.name = ped.data.name = "Pedestal"
    vinyl_normals(ped)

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

    def keyframe(frame, pose):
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
            keyframe(f, pose)
        tr = rig.animation_data.nla_tracks.new(); tr.name = name
        tr.strips.new(name, int(frames[0][0]), act)
        rig.animation_data.action = None

    # Props are held in front of the body in the rest pose: arms slightly forward.
    # A pure swing about the shoulder's X axis (no roll), matching how the props were modelled.
    HOLD_R = HOLD_L = (-HOLD_DEG, 0, 0)
    hold = {}
    if cfg.get("right"):
        hold["arm.R"] = HOLD_R
    if cfg.get("left") or key == "army":
        hold["arm.L"] = HOLD_L
    SALUTE = aim_euler("arm.R", (-0.3, -0.42, HEAD_C.z + 0.22))
    UP_R = aim_euler("arm.R", (-0.75, -0.2, HEAD_C.z + 0.9))
    UP_L = aim_euler("arm.L", (0.75, -0.2, HEAD_C.z + 0.9))

    def merge(a, b):
        out = dict(a); out.update(b); return out

    make_action("Idle", [(1, hold), (30, merge(hold, {"head": (0, 0, 6), "torso": (1.5, 0, 0)})),
                         (60, merge(hold, {"head": (0, 0, -4)})), (90, hold)])
    make_action("Salute", [(1, hold), (8, merge(hold, {"arm.R": SALUTE, "torso": (-2, 0, 0)})),
                           (34, merge(hold, {"arm.R": SALUTE, "torso": (-2, 0, 0)})), (42, hold)])
    cheer = lambda bob: {"arm.R": UP_R, "arm.L": UP_L, "torso": {"rot": (-4, 0, 0), "loc": (0, bob, 0)}, "head": (-10, 0, 0)}
    make_action("Victory", [(1, hold), (6, cheer(0.06)), (12, cheer(0.0)), (18, cheer(0.06)), (24, cheer(0.0)),
                            (30, cheer(0.06)), (40, hold)])
    slump = merge(hold, {"head": (28, 0, 0), "torso": (10, 0, 0), "arm.R": (0, 0, -4), "arm.L": (0, 0, 4)})
    make_action("Defeat", [(1, hold), (12, slump), (40, merge(slump, {"head": (32, 0, 8)})), (60, slump)])

    # Shoot: draw, aim straight ahead, two shots (frames 10 and 19, recoil), lower.
    aim = merge(hold, {"arm.R": (-90, 0, 0), "torso": (0, 0, -6), "head": (-4, 0, 4)})
    kick = merge(aim, {"arm.R": (-104, 0, 0), "torso": {"rot": (-3, 0, -6), "loc": (0, 0, 0.02)}})
    make_action("Shoot", [(1, hold), (7, aim), (9, aim), (10, kick), (13, aim), (18, aim), (19, kick), (22, aim),
                          (32, aim), (40, hold)])
    # Hit: knocked back by a shot, staggers, recovers.
    hurt = merge(hold, {"torso": {"rot": (-16, 0, 5), "loc": (0, 0, 0.03)}, "head": (-22, 0, -6),
                        "arm.R": (-50, 0, -22), "arm.L": (-50, 0, 22)})
    make_action("Hit", [(1, hold), (4, hurt), (9, merge(hurt, {"torso": (-10, 0, -4)})),
                        (18, merge(hold, {"torso": (6, 0, 0), "head": (10, 0, 0)})), (30, hold)])
    # Idle fidgets the game picks at random.
    make_action("Look", [(1, hold), (10, merge(hold, {"head": (0, 0, 38), "torso": (0, 0, 8)})),
                         (30, merge(hold, {"head": (0, 0, 38), "torso": (0, 0, 8)})),
                         (42, merge(hold, {"head": (0, 0, -36), "torso": (0, 0, -8)})),
                         (62, merge(hold, {"head": (0, 0, -36), "torso": (0, 0, -8)})), (74, hold)])
    POINT = aim_euler("arm.R", (-0.9, -1.6, SH + 0.15))
    make_action("Point", [(1, hold), (8, merge(hold, {"arm.R": POINT, "head": (-6, 0, -10), "torso": (0, 0, -6)})),
                          (14, merge(hold, {"arm.R": POINT, "head": (-6, 0, -10), "torso": (-2, 0, -6)})),
                          (30, merge(hold, {"arm.R": POINT, "head": (-6, 0, -10), "torso": (0, 0, -6)})), (40, hold)])
    make_action("Nod", [(1, hold), (6, merge(hold, {"head": (16, 0, 0)})), (11, merge(hold, {"head": (-4, 0, 0)})),
                        (16, merge(hold, {"head": (14, 0, 0)})), (22, hold)])
    sway = lambda z: merge(hold, {"torso": {"rot": (0, -5 * z, 0), "loc": (0.04 * z, 0, 0)}, "leg.L": (0, 4 * z, 0),
                                  "leg.R": (0, 4 * z, 0), "head": (0, 4 * z, 0)})
    make_action("Shift", [(1, hold), (12, sway(1)), (26, sway(1)), (40, sway(-1)), (54, sway(-1)), (66, hold)])

    # ------------------------------------------------------------ export
    os.makedirs(out_dir, exist_ok=True)
    glb = os.path.join(out_dir, f"{key}.glb")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_animations=True,
                              export_animation_mode="ACTIONS", export_yup=True, export_image_format="AUTO")
    tris = sum(len(p.vertices) - 2 for p in body.data.polygons)
    print("EXPORTED", key, os.path.getsize(glb), "TRIS", tris)

    if do_render:
        render_preview(scene, rig, key, out_dir)


def uv_project_front(o, part):
    """Map the whole map image onto the front face (or a third of it for a folded panel)."""
    me = o.data
    uv = me.uv_layers.active or me.uv_layers.new()
    xs = [v.co.x for v in me.vertices]; zs = [v.co.z for v in me.vertices]
    x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
    for poly in me.polygons:
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            u = (v.x - x0) / max(1e-6, x1 - x0)
            w = (v.z - z0) / max(1e-6, z1 - z0)
            if part >= 0:
                u = (part + u) / 3
            uv.data[li].uv = (u, w)


def render_preview(scene, rig, key, out_dir):
    bpy.ops.object.light_add(type="AREA", location=(-3, -4, 5))
    l = bpy.context.object; l.data.energy = 900; l.data.size = 4; l.rotation_euler = (D(45), 0, D(-35))
    bpy.ops.object.light_add(type="AREA", location=(4, -3, 3))
    l = bpy.context.object; l.data.energy = 400; l.data.size = 3; l.rotation_euler = (D(60), 0, D(55))
    bpy.ops.object.light_add(type="AREA", location=(0, 4, 4))
    l = bpy.context.object; l.data.energy = 450; l.data.size = 3; l.rotation_euler = (D(-50), 0, D(180))
    w = bpy.data.worlds.new("w"); w.use_nodes = True
    bg = (0.55, 0.62, 0.45) if key in ("army", "marines") else (0.45, 0.6, 0.85)
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (*bg, 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
    scene.world = w
    scene.view_settings.view_transform = "Standard"
    scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"
    scene.cycles.samples = 32; scene.cycles.use_denoising = True
    scene.render.film_transparent = False
    scene.render.resolution_x, scene.render.resolution_y = 600, 760
    bpy.ops.object.camera_add(); cam = bpy.context.object; scene.camera = cam; cam.data.lens = 55
    tgt = bpy.data.objects.new("tgt", None); bpy.context.collection.objects.link(tgt)
    cam.constraints.new("TRACK_TO").target = tgt
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    rig.animation_data.action = bpy.data.actions["Idle"]
    scene.frame_set(1)
    a = D(-22)
    cam.location = (5.6 * math.sin(a), -5.6 * math.cos(a), 1.6)
    tgt.location = (0, 0, 0.82)
    scene.render.filepath = os.path.join(out_dir, f"{key}_preview.png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


keys = list(COMMANDERS) if WHO == "all" else [WHO]
for k in keys:
    build(k, OUT_DIR, DO_RENDER)

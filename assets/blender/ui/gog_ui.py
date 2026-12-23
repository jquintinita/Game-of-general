"""Metal signs, plates and digits for the game's on-screen display, in the look of the trailer's title sign.

    python gog_ui.py FONT_DIR OUT_DIR NAME...        (no NAME: list them all)

FONT_DIR holds bs.ttf (Big Shoulders Display 800), see README.md. Writes OUT_DIR/NAME.png with a clear
background; pack.py crops and shrinks them for the web. Coordinates are pixels of an 1179-wide picture,
100 pixels to one Blender unit, y down.
"""
import math
import random
import sys

import bpy
from mathutils import Vector

FONTS, OUT, *NAMES = sys.argv[1:]
CX, CY = 589.5, 345.5
random.seed(4)

# plain signs: lines of text and the metal of the letters; BARE ones have no plate behind them
SIGNS = {
    "your-move": (["YOUR MOVE"], "gold"),
    "their-move": (["OPPONENT'S MOVE"], "steel"),
    "deploy": (["DEPLOY YOUR ARMY"], "gold"),
    "won": (["YOUR PIECE", "WON THE CHALLENGE"], "gold"),
    "lost": (["YOUR PIECE", "WAS ELIMINATED"], "red"),
    "split": (["BOTH PIECES", "ELIMINATED"], "steel"),
}
BARE = {"deploy"}
# big signs with the winged star, like the game's title
RESULTS = {"victory": ("VICTORY", "gold"), "defeat": ("DEFEAT", "red"), "draw": ("DRAW", "steel")}
METALS = {
    "gold": ((.74, .53, .21), (.93, .72, .36), (.42, .27, .09)),
    "steel": ((.50, .49, .45), (.72, .70, .64), (.22, .21, .19)),
    "red": ((.62, .10, .06), (.80, .17, .10), (.28, .03, .02)),
}
# plates cut in nine by CSS border-image: size, corner cut, face, rail thickness, rivets
PLATES = {
    "plate": ((240, 240), 20, "green", .055, True),
    "btn-green": ((160, 110), 16, "green", .055, False),
    "btn-brass": ((160, 110), 16, "brass", .045, False),
    "btn-red": ((160, 110), 16, "enamel", .055, False),
}
DIGITS = "0123456789:-"
EVERY = [*SIGNS, *RESULTS, *PLATES, "round", "round-on", "digits", "digits-red"]


def P(x, y):
    return (x - CX) / 100, (CY - y) / 100


# ------------------------------------------------------------------ materials
def metal(name, top, mid, low, y0, y1, rough=.33, metallic=1., wear=.4, bump=.012, brushed=False):
    """Worn metal, shaded from `top` at y0 to `low` at y1."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, link = m.node_tree.nodes, m.node_tree.links.new
    b = n["Principled BSDF"]
    geo, sep, rng = (n.new(f"ShaderNode{k}") for k in ("NewGeometry", "SeparateXYZ", "MapRange"))
    link(geo.outputs["Position"], sep.inputs[0])
    rng.inputs[1].default_value, rng.inputs[2].default_value = P(0, y1)[1], P(0, y0)[1]
    link(sep.outputs["Y"], rng.inputs[0])
    ramp = n.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].color, e[1].color = (*low, 1), (*top, 1)
    e.new(.55).color = (*mid, 1)
    link(rng.outputs[0], ramp.inputs[0])
    blot = n.new("ShaderNodeTexNoise")
    for k, v in (("Scale", 2.2), ("Detail", 9), ("Roughness", .72)):
        blot.inputs[k].default_value = v
    link(geo.outputs["Position"], blot.inputs["Vector"])
    dark = n.new("ShaderNodeValToRGB")
    d = dark.color_ramp.elements
    d[0].position, d[1].position, d[0].color = .38, .62, (1 - wear,) * 3 + (1,)
    link(blot.outputs[0], dark.inputs[0])
    mix = n.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1
    link(ramp.outputs[0], mix.inputs[1])
    link(dark.outputs[0], mix.inputs[2])
    link(mix.outputs[0], b.inputs["Base Color"])
    grain, turn = n.new("ShaderNodeTexNoise"), n.new("ShaderNodeMapping")
    grain.inputs["Scale"].default_value, grain.inputs["Detail"].default_value = 16, 8
    link(geo.outputs["Position"], turn.inputs[0])
    link(turn.outputs[0], grain.inputs["Vector"])
    if brushed:
        turn.inputs["Scale"].default_value = (.12, 5, 1)
    ro = n.new("ShaderNodeMapRange")
    ro.inputs[3].default_value, ro.inputs[4].default_value = rough - .09, rough + .16
    link(grain.outputs[0], ro.inputs[0])
    link(ro.outputs[0], b.inputs["Roughness"])
    bu = n.new("ShaderNodeBump")
    bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = bump * 4, .02
    link(grain.outputs[0], bu.inputs["Height"])
    link(bu.outputs[0], b.inputs["Normal"])
    b.inputs["Metallic"].default_value = metallic
    return m


def face(kind, y0, y1):
    if kind == "green":
        return metal("green", (.055, .065, .042), (.045, .055, .036), (.03, .036, .024), y0, y1, .5, .55, .5, .05)
    if kind == "enamel":
        return metal("enamel", (.30, .035, .025), (.24, .025, .018), (.13, .012, .010), y0, y1, .42, .35, .35, .03)
    return metal("brass", *METALS["gold"], y0, y1, .36, wear=.18, brushed=True)


def rail_metal(y0, y1):
    return metal("frame", (.60, .45, .21), (.55, .40, .18), (.33, .23, .09), y0, y1, .36, wear=.5)


def rivet_metal(y0, y1):
    return metal("rivet", (.72, .54, .27), (.66, .48, .22), (.42, .29, .12), y0, y1, .3)


# --------------------------------------------------------------------- shapes
def curve(pts, z, mat, extrude=0, bevel=0, fill=True):
    c = bpy.data.curves.new("c", "CURVE")
    c.dimensions, c.fill_mode = ("2D", "BOTH") if fill else ("3D", "FULL")
    s = c.splines.new("POLY")
    s.points.add(len(pts) - 1)
    for q, p in zip(s.points, pts):
        q.co = (*P(*p), 0, 1)
    s.use_cyclic_u = True
    c.extrude, c.bevel_depth, c.bevel_resolution = extrude, bevel, 3
    o = bpy.data.objects.new("c", c)
    o.location.z = z
    c.materials.append(mat)
    bpy.context.scene.collection.objects.link(o)
    return o


def slab(pts, z, depth, mat, bevel=.03):
    return curve(pts, z - depth / 2, mat, max(.001, depth / 2 - bevel), bevel)


def rail(pts, z, mat, r=.045):
    return curve(pts, z, mat, 0, r, False)


def chamfer(x0, y0, x1, y1, cx, cy):
    return [(x0 + cx, y0), (x1 - cx, y0), (x1, y0 + cy), (x1, y1 - cy), (x1 - cx, y1), (x0 + cx, y1), (x0, y1 - cy), (x0, y0 + cy)]


def inset(box, d):
    x0, y0, x1, y1 = box
    return x0 + d, y0 + d, x1 - d, y1 - d


def rivet(x, y, z, mat, r=.05):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=r, location=(*P(x, y), z))
    o = bpy.context.object
    o.scale.z = .6
    o.data.materials.append(mat)
    bpy.ops.object.shade_smooth()


def text(t, xc, y0, y1, z, depth, mat, bevel=.026, spacing=1.045, squeeze=.86):
    """Capitals from y0 (top) to y1 (bottom), centred on xc. Returns the object and its left and right ends."""
    font = bpy.data.fonts.load(FONTS + "/bs.ttf", check_existing=True)

    def made(body):
        c = bpy.data.curves.new("t", "FONT")
        c.body, c.font, c.space_character, c.fill_mode = body, font, spacing, "BOTH"
        o = bpy.data.objects.new("t", c)
        bpy.context.scene.collection.objects.link(o)
        bpy.context.view_layer.update()
        return o

    h = made("H")
    cap = max(v[1] for v in h.bound_box)
    bpy.data.objects.remove(h)
    o = made(t)
    xs = [v[0] for v in o.bound_box]
    sy = (y1 - y0) / 100 / cap
    sx = sy * squeeze
    half = (max(xs) - min(xs)) * sx / 2
    c = o.data
    c.materials.append(mat)
    o.location = (P(xc, 0)[0] - half - min(xs) * sx, P(0, y1)[1], z - depth / 2)
    o.scale = (sx, sy, 1)
    c.extrude, c.bevel_depth, c.bevel_resolution = depth / 2 - bevel, bevel / sx * .55, 3
    bpy.context.view_layer.update()
    return o, xc - half * 100, xc + half * 100


def stem_rivets(o, x0, x1, rows, z, mat):
    """Rivets near the ends of the upright stems, found by casting rays at the letters."""
    dg = bpy.context.evaluated_depsgraph_get()

    def solid(x, y):
        h = bpy.context.scene.ray_cast(dg, (*P(x, y), 5), (0, 0, -1))
        return h[0] and h[4] and h[4].name == o.name
    middle = sum(rows) / 2
    for y in rows:
        x = int(x0)
        while x < x1:
            if solid(x, y):
                a = x
                while solid(x, y):
                    x += 1
                w, inner = x - a, 16 if y < middle else -16
                if 14 <= w <= 40 and solid(a + w / 2, y - 9) and solid(a + w / 2, y + 7):
                    rivet(a + w / 2, y, z, mat, .042)
                elif w > 40 and solid(a + 11, y + inner):
                    rivet(a + 13, y, z, mat, .042)
            x += 1


# ---------------------------------------------------------------------- signs
def sign(name):
    lines, kind = SIGNS[name]
    y, boxes = 118, []
    for i, t in enumerate(lines):
        h = 74 if len(lines) > 1 and i == 0 else 100
        z = .16 + .30
        o, a, b = text(t, CX, y, y + h, z, .28, metal(f"m{i}", *METALS[kind], y - 3, y + h + 2, rough=.36, wear=.3))
        boxes.append((a, b))
        y += h + 26
    if name in BARE:
        return
    y -= 26
    box = (min(a for a, _ in boxes) - 52, 118 - 32, max(b for _, b in boxes) + 52, y + 32)
    green, frame, steel = face("green", box[1], box[3]), rail_metal(box[1], box[3]), rivet_metal(box[1], box[3])
    slab(chamfer(*box, 26, 26), .15, .18, green)
    rail(chamfer(*box, 26, 26), .16, frame, .06)
    rail(chamfer(*inset(box, 11), 22, 22), .15, frame, .018)
    for x in (box[0] + 25, box[2] - 25):
        for v in (box[1] + 29, box[3] - 29):
            rivet(x, v, .17, steel, .05)


def result(name):
    t, kind = RESULTS[name]
    letters = metal("letters", *METALS[kind], 135, 330, wear=.35)
    o, a, b = text(t, CX, 138, 322, .66, .44, letters, .03)
    box = (a + 60, 110, b - 60, 352)
    green, frame, steel = face("green", 108, 352), rail_metal(90, 420), rivet_metal(90, 420)
    for y0, y1 in ((98, 118), (346, 372)):
        w = 130 if y0 < 200 else 90
        pts = chamfer(CX - w, y0, CX + w, y1, 18, 9)
        slab(pts, .06, .12, green)
        rail(pts, .08, frame, .03)
    slab(chamfer(*box, 36, 42), .18, .2, green)
    rail(chamfer(*box, 36, 42), .19, frame, .05)
    rail(chamfer(*inset(box, 10), 33, 38), .18, frame, .018)
    stem_rivets(o, a, b, (151, 309), .665, steel)
    for y, hw in ((84, 98), (98, 84), (112, 70)):          # wings
        for s in (-1, 1):
            slab([(CX + s * 20, y - 5), (CX + s * hw, y - 5), (CX + s * (hw - 10), y + 4), (CX + s * 20, y + 4)], .5, .14, frame, .022)
    bpy.ops.mesh.primitive_cylinder_add(vertices=72, radius=.33, depth=.12, location=(*P(CX, 92), .5))
    bpy.context.object.data.materials.append(green)
    ring((CX, 92), .34, .05, .56, steel)
    cx, cy = P(CX, 93)
    pts = [(cx + r * math.sin(i * math.pi / 5), cy + r * math.cos(i * math.pi / 5), .58) for i, r in enumerate((.44, .175) * 5)]
    me = bpy.data.meshes.new("star")
    me.from_pydata([*pts, (cx, cy, .82)], [], [(i, 10, (i + 1) % 10) for i in range(10)])
    me.materials.append(metal("star", (1, .86, .52), (1, .84, .48), (.8, .6, .3), 40, 140, .5, wear=.15))
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("star", me))


def ring(at, big, small, z, mat):
    bpy.ops.mesh.primitive_torus_add(major_radius=big, minor_radius=small, major_segments=96, minor_segments=20, location=(*P(*at), z))
    bpy.context.object.data.materials.append(mat)
    bpy.ops.object.shade_smooth()


def plate(name):
    (w, h), cut, kind, r, rivets = PLATES[name]
    box = (CX - w / 2, CY - h / 2, CX + w / 2, CY + h / 2)
    frame = rail_metal(box[1], box[3])
    slab(chamfer(*box, cut, cut), .1, .16, face(kind, box[1], box[3]))
    rail(chamfer(*box, cut, cut), .12, frame, r)
    if kind != "green" or rivets:
        d = 11 if rivets else 10
        rail(chamfer(*inset(box, d), cut - 3, cut - 3), .1, frame, .013)
    if rivets:
        for x in (box[0] + 23, box[2] - 23):
            for y in (box[1] + 23, box[3] - 23):
                rivet(x, y, .12, rivet_metal(box[1], box[3]), .042)


def round_button(name):
    y0, y1 = CY - 60, CY + 60
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=.56, depth=.12, location=(0, 0, 0))
    bpy.context.object.data.materials.append(face("brass" if name.endswith("on") else "green", y0, y1))
    ring((CX, CY), .56, .062, .06, rail_metal(y0, y1))


def digits(name):
    """Twelve equal cells, one figure each."""
    kind = "red" if name.endswith("red") else "gold"
    m = metal("digits", *METALS[kind], CY - 52, CY + 52, rough=.36, wear=.2)
    for i, c in enumerate(DIGITS):
        text(c, CX + (i - 5.5) * 80, CY - 50, CY + 50, .15, .30, m, .03, 1, .95)


# --------------------------------------------------------------------- render
def area(loc, size, energy, color):
    d = bpy.data.lights.new("a", "AREA")
    d.energy, d.size, d.color = energy, size, color
    o = bpy.data.objects.new("a", d)
    o.location = loc
    o.rotation_euler = (-Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)


def world():
    """Warm sky above, dark ground below: gives the metal its bright and dark bands."""
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    n, link = w.node_tree.nodes, w.node_tree.links.new
    co, sep, rng, ramp = (n.new(f"ShaderNode{k}") for k in ("TexCoord", "SeparateXYZ", "MapRange", "ValToRGB"))
    link(co.outputs["Generated"], sep.inputs[0])
    rng.inputs[1].default_value = -1
    link(sep.outputs["Y"], rng.inputs[0])
    link(rng.outputs[0], ramp.inputs[0])
    e = ramp.color_ramp.elements
    e[0].color, e[1].color = (.07, .05, .035, 1), (1, .78, .55, 1)
    e.new(.47).color = (.35, .24, .15, 1)
    e.new(.56).color = (1, .82, .6, 1)
    link(ramp.outputs[0], n["Background"].inputs[0])
    n["Background"].inputs[1].default_value = .95


def render(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if name in SIGNS:
        sign(name)
    elif name in RESULTS:
        result(name)
    elif name in PLATES:
        plate(name)
    else:
        (round_button if name.startswith("round") else digits)(name)
    sc = bpy.context.scene
    cam = bpy.data.cameras.new("c")
    o = bpy.data.objects.new("c", cam)
    sc.collection.objects.link(o)
    sc.camera = o
    o.location = (0, 0, 15)
    cam.sensor_width, cam.lens = 36, 36 * 15 / 11.79
    if name not in SIGNS and name not in RESULTS:
        cam.type, cam.ortho_scale = "ORTHO", 11.79
    if name.startswith("digits"):                  # seen a little from below, like the title's letters
        a = math.radians(13)
        o.location, o.rotation_euler = (0, -15 * math.sin(a), 15 * math.cos(a)), (a, 0, 0)
    area((-5, 8, 9), 5, 1500, (1, .86, .66))
    area((6, 5, 8), 4, 600, (1, .8, .6))
    area((0, -7, 7), 6, 260, (1, .72, .5))
    world()
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.max_bounces = 28, True, 5
    r = sc.render
    r.film_transparent = True
    big = name in PLATES or name.startswith(("round", "digits"))
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, 120 if big else 100 if name in RESULTS else 75
    if big:                                       # only the middle of the picture is used
        r.use_border = True
        r.border_min_x, r.border_max_x = (.05, .95) if name.startswith("digits") else (.36, .64)
        r.border_min_y, r.border_max_y = .28, .72
    sc.view_settings.view_transform = "Standard"
    r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGBA"
    r.filepath = f"{OUT}/{name}.png"
    bpy.ops.render.render(write_still=True)


for one in NAMES or [print("\n".join(EVERY))] * 0:
    render(one)

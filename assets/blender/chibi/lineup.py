"""Group picture of one branch: python lineup.py BRANCH OUT.png (pieces come from out/BRANCH/RANK/piece.blend)."""
import math, os, sys
B, OUTF = sys.argv[1:3]
sys.argv = [sys.argv[0], "/tmp"]
import bpy
from mathutils import Vector
import general5_smooth as G
FRONT = ["private", "sergeant", "lt2", "lt1", "general5", "captain", "major", "spy"]
BACK = ["ltcolonel", "general1", "general3", "flag", "general4", "general2", "colonel"]
bpy.ops.wm.read_factory_settings(use_empty=True)
allp = []
for row, y, names in ((0, 0, FRONT), (1, 1.05, BACK)):
    for i, r in enumerate(names):
        with bpy.data.libraries.load(os.path.abspath(f"out/{B}/{r}/piece.blend")) as (a, b):
            b.objects = a.objects
        x = (i - (len(names) - 1) / 2) * 1.20
        for o in b.objects:
            bpy.context.collection.objects.link(o)
            o.location = (x, y + .05 * abs(x), .72 * row)
            o.rotation_mode = "XYZ"
            o.rotation_euler = (0, 0, math.radians(-x * 2.2))
            allp.append(o)
cam = G.studio(allp)
sc = bpy.context.scene
# wider stage: a step for the back row, lights moved out
bpy.data.objects.remove(bpy.data.objects["Floor"])
bpy.data.objects["Backdrop"].scale = (1.6, 1.6, 1.6)
def slab(y0, y1, z, w):
    me = bpy.data.meshes.new("Step")
    vs = [(x, y, q) for q in (z - .6, z) for x, y in ((-w, y0), (w, y0), (w, y1), (-w, y1))]
    me.from_pydata(vs, [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    me.materials.append(bpy.data.materials["Floor"])
    o = bpy.data.objects.new("Step", me)
    sc.collection.objects.link(o)
    m = o.modifiers.new("b", "BEVEL"); m.width = .03; m.segments = 3
slab(-9, 2.6, 0, 9)
slab(.62, 2.6, .72, 4.9)
for n, k in (("Key", 2.6), ("Fill", 2.6), ("Rim warm", 2.4), ("Rim cool", 2.4), ("Backdrop glow", 1.7)):
    o = bpy.data.objects[n]
    o.location = Vector(o.location) * k
    o.data.size *= k * 1.2
    o.data.energy *= k * k * 1.35
    t = Vector((0, .5, 1.1)) if n != "Backdrop glow" else Vector((0, 6.5, 2.2))
    o.rotation_euler = (t - o.location).to_track_quat("-Z", "Y").to_euler()
G.aim(cam, 0, (0, .4, 1.42), 11.5, 2.6, 80)
cam.data.sensor_fit = "HORIZONTAL"; cam.data.sensor_width = 36; cam.data.lens = 43
sc.cycles.adaptive_threshold = .05
sc.render.resolution_x, sc.render.resolution_y = (int(q) for q in (sys.argv[3:] or os.environ.get("RES", "2000,960").split(",")))
sc.cycles.samples = int(os.environ.get("SPP", 24))
sc.render.filepath = os.path.abspath(OUTF)
bpy.ops.render.render(write_still=True)

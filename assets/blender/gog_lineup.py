"""Render all blocky GLBs in a lineup.
blender --background --factory-startup --python gog_lineup.py -- <glb_dir> <out_png>
"""
import bpy, math, sys, os
argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = argv[0], argv[1]
ORDER = ["general5", "general4", "general3", "general2", "general1",
         "colonel", "ltcolonel", "major", "captain", "lt1",
         "lt2", "sergeant", "private", "spy", "flag"]
D = math.radians
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
for i, k in enumerate(ORDER):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, f"{k}.glb"))
    new = [o for o in bpy.data.objects if o not in before]
    row, col = divmod(i, 5)
    for o in new:
        if o.parent is None:
            o.location.x += (col - 2) * 1.5
            o.location.y += row * 2.8
            if o.animation_data:
                o.animation_data.action = None
                for t in o.animation_data.nla_tracks:
                    t.mute = True
bpy.ops.mesh.primitive_plane_add(size=60)
fl = bpy.data.materials.new("Floor"); fl.use_nodes = True
fl.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.5, 0.3, 1)
bpy.context.object.data.materials.append(fl)
def light(loc, rot, e, size):
    bpy.ops.object.light_add(type="AREA", location=loc)
    l = bpy.context.object; l.data.energy = e; l.data.size = size
    l.rotation_euler = tuple(D(a) for a in rot)
light((-4, -8, 9), (40, 0, -25), 4000, 10)
light((6, -6, 5), (60, 0, 45), 1500, 8)
light((0, 10, 8), (-50, 0, 180), 1500, 8)
w = bpy.data.worlds.new("w"); w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.45, 0.65, 0.95, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.5
scene.world = w
scene.view_settings.view_transform = "Standard"
scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"
scene.cycles.samples = 32; scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = 1600, 1100
bpy.ops.object.camera_add(location=(0, -12.5, 10.5))
cam = bpy.context.object; scene.camera = cam; cam.data.lens = 42
tgt = bpy.data.objects.new("tgt", None); bpy.context.collection.objects.link(tgt)
tgt.location = (0, 2.6, 0.4)
cam.constraints.new("TRACK_TO").target = tgt
scene.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("RENDERED", OUT)

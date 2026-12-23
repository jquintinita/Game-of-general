"""Bake ambient occlusion into a theme GLB's vertex colours (Joseph's map guide, 2026-12-22).

Usage: python gog_bake_ao.py -- <in.glb> <out.glb> [strength]

Imports the scenery, bakes Cycles AO to a per-vertex colour layer, multiplies it into the
existing vertex colours (crevices, joints and the ground under props get darker), tints deep
upward-facing crevices toward moss, and exports the GLB again with the same materials.
Glow and flame materials are left untouched so lights stay bright.
"""
import sys
import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
src, dst = argv[0], argv[1]
strength = float(argv[2]) if len(argv) > 2 else 0.6
MOSS = np.array([0.30, 0.36, 0.17])

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
print("meshes", len(meshes), "tris", sum(len(o.data.polygons) for o in meshes))

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 24
scene.world = bpy.data.worlds.new("w")
scene.world.color = (1, 1, 1)
scene.world.light_settings.distance = 1.6  # AO reach in metres (board squares are 1 unit)

bake = []
for o in meshes:
    me = o.data
    if not me.color_attributes:
        continue
    base = me.color_attributes.active_color or me.color_attributes[0]
    me["base_col"] = base.name
    ao = me.color_attributes.new("AO", "FLOAT_COLOR", base.domain)
    me.color_attributes.active_color = ao
    bake.append(o)

bpy.ops.object.select_all(action="DESELECT")
for o in bake:
    o.select_set(True)
bpy.context.view_layer.objects.active = bake[0]
bpy.ops.object.bake(type="AO", target="VERTEX_COLORS", margin=0)

for o in bake:
    me = o.data
    base = me.color_attributes[me["base_col"]]
    ao = me.color_attributes["AO"]
    n = len(base.data)
    c = np.empty(n * 4, dtype=np.float32)
    a = np.empty(n * 4, dtype=np.float32)
    base.data.foreach_get("color", c)
    ao.data.foreach_get("color", a)
    c = c.reshape(-1, 4)
    occ = a.reshape(-1, 4)[:, 0]
    # Soft contact darkening: open faces stay as they were, crevices go darker.
    print(o.name, "AO percentiles", np.round(np.percentile(occ, [5, 25, 50, 75, 95]), 2))
    # Mostly open surfaces (AO above ~0.85) stay as they were; only real crevices darken.
    k = 1.0 - strength * np.clip((0.85 - occ) / 0.85, 0, 1) ** 1.1
    rgb = c[:, :3] * k[:, None]
    # Moss painted into deep crevices on upward-facing surfaces.
    if base.domain == "CORNER":
        up = np.empty(n * 3, dtype=np.float32)
        me.corner_normals.foreach_get("vector", up) if hasattr(me, "corner_normals") else None
        up = up.reshape(-1, 3)[:, 2] if hasattr(me, "corner_normals") else np.zeros(n)
    else:
        up = np.empty(n * 3, dtype=np.float32)
        me.vertices.foreach_get("normal", up)
        up = up.reshape(-1, 3)[:, 2]
    moss = np.clip((0.55 - occ) / 0.4, 0, 1) * np.clip(up, 0, 1) * 0.35
    rgb = rgb * (1 - moss[:, None]) + MOSS * k[:, None] * moss[:, None]
    # Lights (glow, flame) and water keep their colours.
    skip_slots = {i for i, m in enumerate(me.materials)
                  if m and any(m.name.startswith(p) for p in ("Theme glow", "Theme flame", "Theme water", "Theme glass"))}
    if skip_slots:
        mi = np.empty(len(me.polygons), dtype=np.int32)
        me.polygons.foreach_get("material_index", mi)
        bad_poly = np.isin(mi, list(skip_slots))
        keep = np.zeros(n, dtype=bool)
        if base.domain == "CORNER":
            ls = np.empty(len(me.polygons), dtype=np.int32)
            lt = np.empty(len(me.polygons), dtype=np.int32)
            me.polygons.foreach_get("loop_start", ls)
            me.polygons.foreach_get("loop_total", lt)
            for p_i in np.nonzero(bad_poly)[0]:
                keep[ls[p_i]:ls[p_i] + lt[p_i]] = True
        else:
            for p_i in np.nonzero(bad_poly)[0]:
                keep[list(me.polygons[p_i].vertices)] = True
        rgb[keep] = c[keep, :3]
    c[:, :3] = rgb
    base.data.foreach_set("color", c.ravel())
    me.color_attributes.active_color = base
    me.color_attributes.remove(ao)

bpy.ops.export_scene.gltf(
    filepath=dst, export_format="GLB", export_vertex_color="ACTIVE", export_animations=False,
    export_cameras=False, export_lights=False, export_apply=False,
)
print("done", dst)

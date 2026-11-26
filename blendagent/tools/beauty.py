"""Showcase ("beauty") render: the asset with its materials in a soft studio, EEVEE (Cycles fallback).

Runs INSIDE Blender, after the Workbench check renders (blender_side.py imports it). Parts without a
material get a neutral clay material, so plan-built objects still look decent. The studio (floor, lights,
camera) is added after the .blend was saved and removed again, so the asset file stays clean.
Only bpy / mathutils / math.
"""

import math

import bpy
from mathutils import Vector

FLOOR_RGB = (0.055, 0.058, 0.07)


def _mat(name, rgb, rough=0.5, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def _engine(scene):
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = eng
            return eng
        except TypeError:
            continue
    scene.render.engine = "CYCLES"
    return "CYCLES"


def render_beauty(out_path, bounds, resolution=800):
    scene = bpy.context.scene
    mn, mx = Vector(bounds[0]), Vector(bounds[1])
    center, size = (mn + mx) / 2, mx - mn
    radius = max(size.length / 2, 0.02)
    added = []

    clay = None
    for o in scene.objects:
        if o.type == "MESH" and not any(s.material for s in o.material_slots):
            clay = clay or _mat("_ba_clay", (0.6, 0.58, 0.55), rough=0.55)
            o.data.materials.append(clay)

    # floor (large, same tone as the background so it fades into it) + world
    bpy.ops.mesh.primitive_plane_add(size=radius * 40, location=(center.x, center.y, min(0.0, mn.z)))
    floor = bpy.context.active_object
    floor.data.materials.append(_mat("_ba_floor", FLOOR_RGB, rough=0.85))
    added.append(floor)
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (*FLOOR_RGB, 1.0)
    bg.inputs["Strength"].default_value = 0.25

    # three-point lights, sized and placed relative to the object
    # energy grows with distance^2 (lights sit at 5x the radius), so every asset size is lit the same
    for name, direction, power, sz in (("_ba_key", (-1.0, -1.2, 1.4), 270, 1.2), ("_ba_fill", (1.4, -0.8, 0.6), 110, 2.0),
                                       ("_ba_rim", (0.4, 1.5, 1.2), 260, 1.0)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = power * radius * radius
        ld.size = radius * sz
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = center + Vector(direction).normalized() * radius * 5
        lo.rotation_euler = (center - lo.location).to_track_quat("-Z", "Y").to_euler()
        added.append(lo)

    cam_data = bpy.data.cameras.new("_ba_beauty_cam")
    cam_data.lens = 60
    cam = bpy.data.objects.new("_ba_beauty_cam", cam_data)
    scene.collection.objects.link(cam)
    view = Vector((1.0, -1.25, 0.65)).normalized()
    fov = 2 * math.atan(cam_data.sensor_width / (2 * cam_data.lens))
    dist = radius / math.sin(fov / 2) * 1.05
    cam.location = center + view * dist
    cam.rotation_euler = (-view).to_track_quat("-Z", "Y").to_euler()
    cam_data.clip_start, cam_data.clip_end = dist / 100, dist * 50
    scene.camera = cam
    added.append(cam)

    engine = _engine(scene)
    scene.render.resolution_x = scene.render.resolution_y = resolution
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in
                                                           scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    scene.view_settings.look = "None"
    if engine == "CYCLES":
        scene.cycles.samples, scene.cycles.use_denoising = 48, True
    else:
        ee = scene.eevee
        for attr, val in (("taa_render_samples", 32), ("use_raytracing", True), ("use_shadows", True),
                          ("use_gtao", True)):
            if hasattr(ee, attr):
                setattr(ee, attr, val)
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)

    for o in added:
        data = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if data is not None and data.users == 0:
            {"MESH": bpy.data.meshes, "LIGHT": bpy.data.lights, "CAMERA": bpy.data.cameras}[data.id_type].remove(data)
    return out_path, engine


def _main():
    import json
    import sys
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = argv[argv.index("--out") + 1]
    pts = []
    for o in bpy.context.scene.objects:
        if o.type in {"MESH", "CURVE", "SURFACE", "META", "FONT"}:
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    if not pts:
        return
    mn = [min(p[i] for p in pts) for i in range(3)]
    mx = [max(p[i] for p in pts) for i in range(3)]
    path, engine = render_beauty(out, (mn, mx))
    with open(out + ".json", "w", encoding="utf-8") as f:
        json.dump({"path": path, "engine": engine}, f)


if __name__ == "__main__":
    _main()

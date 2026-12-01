"""Runs INSIDE Blender (blender -b --python blender_side.py -- <args>).

Steps:
1. Empty the scene.
2. Execute the user's bpy script, capturing any error.
3. Collect a JSON summary of every object (name, location, dimensions, world bbox).
4. Save the .blend file.
5. Render front / side / top views with Workbench.
6. Write everything to result.json, which executor.py reads back.

This file only uses the Python standard library + bpy, because it runs
inside Blender's bundled Python, not in our venv.
"""

import argparse
import json
import math
import os
import sys
import traceback

import bpy
from mathutils import Vector


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--script", required=True, help="Path to the user bpy script")
    p.add_argument("--out", required=True, help="Output folder for this run")
    p.add_argument("--resolution", type=int, default=512)
    p.add_argument("--no-render", action="store_true")
    p.add_argument("--beauty", action="store_true", help="also render a showcase image with materials")
    return p.parse_args(argv)


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    # Also drop the default "Collection" so new objects land directly in the Scene Collection
    # (LLM scripts often assume that, e.g. scene.collection.objects.unlink(obj)).
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    vl = bpy.context.view_layer
    vl.active_layer_collection = vl.layer_collection
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for block in list(coll):
            if block.users == 0:
                coll.remove(block)


def world_bbox(obj):
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    mn = [min(c[i] for c in corners) for i in range(3)]
    mx = [max(c[i] for c in corners) for i in range(3)]
    return mn, mx


def r(v, n=4):
    return [round(float(x), n) for x in v]


def scene_summary():
    objects = []
    for obj in bpy.context.scene.objects:
        item = {
            "name": obj.name,
            "type": obj.type,
            "location": r(obj.location),
            "rotation_euler": r(obj.rotation_euler),
            "dimensions": r(obj.dimensions),
            "parent": obj.parent.name if obj.parent else None,
        }
        if obj.type in {"MESH", "CURVE", "SURFACE", "META", "FONT"}:
            mn, mx = world_bbox(obj)
            item["bbox_min"] = r(mn)
            item["bbox_max"] = r(mx)
        if obj.type == "MESH":
            item["vertices"] = len(obj.data.vertices)
            item["faces"] = len(obj.data.polygons)
            item["materials"] = [m.name for m in obj.data.materials if m]
        objects.append(item)
    return objects


def mesh_contacts(objects, tol=0.006, max_samples=4000):
    """Which parts REALLY touch, measured on the evaluated meshes (BVH nearest-surface queries), not on
    bounding boxes: a curved backrest whose box touches the seat but whose surface floats behind it is caught.
    Adds item["touches"] = [names] and item["floor_contact"] = bool to the scene summary items."""
    from mathutils.bvhtree import BVHTree
    deps = bpy.context.evaluated_depsgraph_get()
    data = {}
    for obj in bpy.context.scene.objects:
        if obj.type not in {"MESH", "CURVE", "SURFACE", "META", "FONT"}:
            continue
        ev = obj.evaluated_get(deps)
        try:
            me = ev.to_mesh()
        except RuntimeError:
            continue
        if me is None or not len(me.vertices):
            continue
        mw = ev.matrix_world
        verts = [mw @ v.co for v in me.vertices]
        me.calc_loop_triangles()
        tris = [tuple(t.vertices) for t in me.loop_triangles]
        ev.to_mesh_clear()
        if not tris:
            continue
        step = max(1, len(verts) // max_samples)
        data[obj.name] = (BVHTree.FromPolygons(verts, tris), verts[::step], min(v.z for v in verts))
    names = list(data)
    touches = {n: set() for n in names}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            bvh_b, samples_a = data[b][0], data[a][1]
            bvh_a, samples_b = data[a][0], data[b][1]
            hit = any(bvh_b.find_nearest(v, tol)[0] is not None for v in samples_a) or \
                any(bvh_a.find_nearest(v, tol)[0] is not None for v in samples_b)
            if hit:
                touches[a].add(b)
                touches[b].add(a)
    for item in objects:
        if item["name"] in data:
            item["touches"] = sorted(touches[item["name"]])
            item["floor_contact"] = data[item["name"]][2] <= 0.01


def scene_bounds(objects):
    boxes = [(o["bbox_min"], o["bbox_max"]) for o in objects if "bbox_min" in o]
    if not boxes:
        return None
    mn = [min(b[0][i] for b in boxes) for i in range(3)]
    mx = [max(b[1][i] for b in boxes) for i in range(3)]
    return mn, mx


def setup_render(resolution):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = resolution
    scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "MATERIAL"
    shading.show_shadows = True
    shading.show_cavity = True
    shading.show_object_outline = True
    if scene.world is None:
        scene.world = bpy.data.worlds.new("World")


def render_views(out_dir, bounds, resolution):
    """Orthographic cameras looking from front (-Y), side (+X) and top (+Z)."""
    setup_render(resolution)
    scene = bpy.context.scene
    mn, mx = bounds
    center = Vector([(a + b) / 2 for a, b in zip(mn, mx)])
    size = Vector([b - a for a, b in zip(mn, mx)])
    dist = max(size) * 3 + 5

    # view name -> (camera direction from center, camera rotation (euler), visible axes)
    # Explicit rotations so every image has a fixed, documented orientation:
    #   front: looking +Y, X right, Z up | side: looking -X, Y right, Z up | top: looking -Z, X right, Y up
    h = math.pi / 2
    views = {
        "front": (Vector((0, -1, 0)), (h, 0, 0), (0, 2)),
        "side": (Vector((1, 0, 0)), (h, 0, h), (1, 2)),
        "top": (Vector((0, 0, 1)), (0, 0, 0), (0, 1)),
        # 3/4 view from front-right-above: the only view where hidden parts (e.g. back legs) show up.
        "iso": (Vector((1, -1, 0.8)).normalized(), None, None),
        # like a typical product photo (front-right, slightly above): compared with real photos (shape_match.py)
        "photo": (Vector((0.6, -1, 0.35)).normalized(), None, None),
    }

    cam_data = bpy.data.cameras.new("_ba_cam")
    cam_data.type = "ORTHO"
    cam_data.clip_start = 0.01
    cam_data.clip_end = dist * 4
    cam = bpy.data.objects.new("_ba_cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    paths = {}
    for name, (direction, rotation, axes) in views.items():
        cam.location = center + direction * dist
        if rotation is None:
            cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
            cam_data.ortho_scale = max(size.length, 0.01) * 1.05
        else:
            cam.rotation_euler = rotation
            cam_data.ortho_scale = max(size[axes[0]], size[axes[1]], 0.01) * 1.2
        path = os.path.join(out_dir, f"render_{name}.png")
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        paths[name] = path

    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.cameras.remove(cam_data)
    return paths


def export_glb(path):
    """Game-engine ready GLB of the asset. glTF only carries image textures, so procedural detail (grain / weave /
    bump noise) is replaced by the material's plain colour first; image textures and normal maps are kept. Runs
    after the .blend is saved, so the .blend keeps the procedural materials."""
    for mat in bpy.data.materials:
        if not mat.use_nodes or not mat.node_tree:
            continue
        b = mat.node_tree.nodes.get("Principled BSDF")
        if b is None:
            continue
        keep = {"Base Color": ("TEX_IMAGE", "MIX", "MIX_RGB"), "Normal": ("NORMAL_MAP",), "Roughness": ("TEX_IMAGE", "SEPARATE_COLOR"),
                "Metallic": ("TEX_IMAGE", "SEPARATE_COLOR")}
        for key, ok in keep.items():
            inp = b.inputs.get(key)
            if inp is None or not inp.is_linked:
                continue
            if all(link.from_node.type in ok for link in inp.links):
                continue
            for link in list(inp.links):
                mat.node_tree.links.remove(link)
            if key == "Base Color":
                inp.default_value = (*mat.diffuse_color[:3], 1.0)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=False, export_apply=True,
                              export_yup=True)
    return path


def main():
    args = parse_args()
    os.makedirs(args.out, exist_ok=True)
    result = {"success": False, "error": None, "objects": [], "blend_path": None, "renders": {}}

    clear_scene()

    with open(args.script, "r", encoding="utf-8") as f:
        code = f.read()
    try:
        repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        env = {"__name__": "__main__", "bpy": bpy,       # CC0 PBR textures (python -m blendagent.tools.textures)
               "TEXTURE_DIR": os.path.join(repo, "assets", "textures")}
        # Predefine the helper functions box(), lathe(), tube() (see bpy_helpers.py).
        helpers = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bpy_helpers.py")
        with open(helpers, "r", encoding="utf-8") as hf:
            exec(compile(hf.read(), "bpy_helpers.py", "exec"), env)
        # Then the parts library (blendagent/parts/*.py, _core first): make_turned_leg(), mat_wood(), ...
        parts_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "parts")
        for fn in sorted(os.listdir(parts_dir)):
            if fn.endswith(".py") and not fn.startswith("__") and fn != "test_parts.py":
                try:      # a broken part file must not break every script
                    with open(os.path.join(parts_dir, fn), "r", encoding="utf-8") as pf:
                        exec(compile(pf.read(), fn, "exec"), env)
                except Exception:
                    result.setdefault("parts_errors", []).append(traceback.format_exc(limit=3))
        env["__name__"] = "__main__"
        exec(compile(code, "generated_script.py", "exec"), env)
        result["success"] = True
    except Exception:
        result["error"] = traceback.format_exc(limit=5)

    try:
        # Scripts often set location/scale without a depsgraph update; without this,
        # matrix_world (and so bbox/dimensions) of the last-edited object is stale.
        bpy.context.view_layer.update()
        result["objects"] = scene_summary()
        try:
            mesh_contacts(result["objects"])
        except Exception:
            result["contacts_error"] = traceback.format_exc(limit=3)
        bounds = scene_bounds(result["objects"])
        result["scene_bounds"] = {"min": r(bounds[0]), "max": r(bounds[1])} if bounds else None

        blend_path = os.path.join(args.out, "scene.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)
        result["blend_path"] = blend_path

        if not args.no_render and bounds:
            result["renders"] = render_views(args.out, bounds, args.resolution)
    except Exception:
        result["post_error"] = traceback.format_exc(limit=5)

    if args.beauty and result.get("renders") and result.get("scene_bounds"):
        try:   # showcase render with materials (for people; the checks use the Workbench views)
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from beauty import render_beauty
            b = result["scene_bounds"]
            path, engine = render_beauty(os.path.join(args.out, "render_beauty.png"), (b["min"], b["max"]))
            result["renders"]["beauty"] = path
            result["beauty_engine"] = engine
        except Exception:
            result["beauty_error"] = traceback.format_exc(limit=5)

    if result["success"] and result.get("objects"):
        try:
            result["glb_path"] = export_glb(os.path.join(args.out, "asset.glb"))
        except Exception:
            result["glb_error"] = traceback.format_exc(limit=3)

    with open(os.path.join(args.out, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)


main()

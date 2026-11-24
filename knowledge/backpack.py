"""TITLE: School backpack with padded body, front pocket, top handle, straps and zip lines
TAGS: backpack, rucksack, school bag, bag, daypack, straps, pocket, zipper, handle, school, office, travel, soft, household, game asset
NOTES: Soft bags = bevelled box + subdivision (soften) then a slight bulge in -Y (front). A smaller
softened box is the front pocket, two curve tubes are the shoulder straps running down the back (+Y)
from the top to the bottom corners, a small curve loop is the top handle, and thin boxes mark the
zip lines. Stands upright on its bottom (z = 0).
"""
import bpy
import math

def asset_root(name):
    """Empty at the origin = asset pivot at the base centre; parent every part to it."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    return root


def box(name, size, center, bevel=0.0, rot=(0, 0, 0), parent=None):
    """Exact-size box (1 m cube + dimensions, scale applied) with optional rounded edges."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=center, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        m = o.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, 3, "ANGLE"
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    if parent:
        o.parent = parent
    return o


def tube(name, points, radius, parent=None, cyclic=False):
    """Round pipe along a smooth bezier through `points`; radius may be a number or one value per point."""
    radii = radius if isinstance(radius, (list, tuple)) else [radius] * len(points)
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", 1.0, 4, True
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, co, r in zip(sp.bezier_points, points, radii):
        bp.co, bp.radius = co, r
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    sp.use_cyclic_u = cyclic
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.shade_smooth()
    o.select_set(False)
    if parent:
        o.parent = parent
    return o


def soften(o, levels=2):
    """Puffy look (cushions, mattresses, bags): subdivision surface applied on a bevelled box."""
    m = o.modifiers.new("Soft", "SUBSURF")
    m.levels = levels
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth()
    return o


W, D, H = 0.3, 0.18, 0.42
root = asset_root("Backpack")
body = box("Backpack_Body", (W, D, H), (0, 0, H / 2), bevel=0.05)
soften(body)
for v in body.data.vertices:
    if v.co.y < 0:
        v.co.y *= 1 + 0.25 * (1 - (2 * v.co.z / H - 1) ** 2)    # front bulge
body.parent = root
pocket = box("Backpack_Pocket", (W * 0.75, 0.07, H * 0.4), (0, -D / 2 - 0.03, H * 0.28), bevel=0.025)
soften(pocket)
pocket.parent = root
box("Backpack_ZipMain", (W * 0.6, 0.006, 0.006), (0, -D / 2 - 0.028, H * 0.82), parent=root)
box("Backpack_ZipPocket", (W * 0.65, 0.006, 0.006), (0, -D / 2 - 0.068, H * 0.45), parent=root)
for s in (-1, 1):
    tube(f"Backpack_Strap_{s}", [(s * 0.06, D / 2 - 0.01, H - 0.03), (s * 0.08, D / 2 + 0.06, H * 0.6),
                                 (s * 0.11, D / 2 + 0.04, H * 0.2), (s * 0.12, D / 2 - 0.01, 0.04)], 0.012, parent=root)
tube("Backpack_Handle", [(-0.04, 0.02, H - 0.01), (0, 0.02, H + 0.05), (0.04, 0.02, H - 0.01)], 0.006, parent=root)

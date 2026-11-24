"""TITLE: Rectangular rug / carpet with rounded corners, fringe tassels on both short ends
TAGS: rug, carpet, mat, doormat, floor covering, fringe, tassels, living room, bedroom, textile, array, household, game asset
NOTES: A rug is a very thin bevelled box lying on the floor (z = 0) with soft rounded corners. The fringe
is a row of tiny thin boxes along both short edges, created with an ARRAY modifier (count + relative
offset) instead of a Python loop, then applied. A slightly raised inner border (second thin box)
adds detail.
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


L, W, T = 2.0, 1.4, 0.012
root = asset_root("Rug")
box("Rug_Base", (L, W, T), (0, 0, T / 2), bevel=0.004, parent=root)
box("Rug_Border", (L - 0.2, W - 0.2, 0.002), (0, 0, T + 0.001), parent=root)
for i, sx in enumerate((-1, 1)):
    f = box(f"Rug_Fringe_{i}", (0.06, 0.008, 0.003), (sx * (L / 2 + 0.03), -W / 2 + 0.02, 0.0015), parent=root)
    arr = f.modifiers.new("Row", "ARRAY")
    arr.count = 40
    arr.relative_offset_displace = (0, (W - 0.04) / 0.008 / 39, 0)    # spread evenly along Y
    bpy.context.view_layer.objects.active = f
    bpy.ops.object.modifier_apply(modifier=arr.name)

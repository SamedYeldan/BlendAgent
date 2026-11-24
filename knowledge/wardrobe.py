"""TITLE: Wardrobe / closet with two doors, handles, plinth and top cornice
TAGS: wardrobe, closet, cabinet, cupboard, doors, handles, plinth, furniture, bedroom, game asset
NOTES: A tall body box on a slightly inset plinth, with a cornice that overhangs on top. The two doors
are thin boxes on the front face (-Y) with a 3 mm gap between them; round handles are short horizontal
cylinders (rotated 90 deg around X so they stick out of the door) near the middle gap.
"""
import bpy
import math

def box(name, size, center, bevel=0.0, parent=None):
    """Exact-size box (1 m cube + dimensions, scale applied) with optional rounded edges."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    obj = bpy.context.active_object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        m = obj.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, 2, "ANGLE"
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    if parent:
        obj.parent = parent
    return obj


def asset_root(name):
    """Empty at the origin = the asset pivot at its base centre; parent all parts to it."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    return root


W, D, H, PLINTH = 1.0, 0.58, 2.0, 0.08
root = asset_root("Wardrobe")
box("Wardrobe_Plinth", (W - 0.04, D - 0.04, PLINTH), (0, 0.0, PLINTH / 2), bevel=0.005, parent=root)
body_h = H - PLINTH - 0.04
box("Wardrobe_Body", (W, D, body_h), (0, 0, PLINTH + body_h / 2), bevel=0.006, parent=root)
box("Wardrobe_Cornice", (W + 0.04, D + 0.03, 0.04), (0, -0.015, H - 0.02), bevel=0.01, parent=root)
door_w = (W - 0.03) / 2
for i, sx in enumerate((-1, 1)):
    x = sx * (door_w / 2 + 0.0015)
    box(f"Wardrobe_Door_{i}", (door_w, 0.02, body_h - 0.03), (x, -D / 2 - 0.01, PLINTH + body_h / 2),
        bevel=0.004, parent=root)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.012, depth=0.04,
                                        location=(sx * 0.05, -D / 2 - 0.04, PLINTH + body_h * 0.55),
                                        rotation=(math.radians(90), 0, 0))
    h = bpy.context.active_object
    h.name = f"Wardrobe_Handle_{i}"
    bpy.ops.object.shade_smooth()
    h.parent = root

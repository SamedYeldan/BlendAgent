"""TITLE: Wooden picket fence section with posts, rails and pointed pickets
TAGS: fence, picket, railing, garden, posts, rails, repeat, array, pattern, row, game asset
NOTES: Repeated parts are made in a for loop with a fixed spacing along X so they never overlap; the
section length is LENGTH and the pickets fill it evenly. Posts stand on the ground, two rails run
between them, and each picket is a box with a pointed top (a 4-sided cone rotated 45 deg around Z so its
square base matches the picket). Change LENGTH to make longer fences.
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


LENGTH, H = 2.4, 1.0
root = asset_root("Fence")
for i, x in enumerate((-LENGTH / 2, LENGTH / 2)):
    box(f"Fence_Post_{i}", (0.09, 0.09, H + 0.1), (x, 0, (H + 0.1) / 2), bevel=0.008, parent=root)
for i, z in enumerate((0.3, 0.75)):
    box(f"Fence_Rail_{i}", (LENGTH, 0.04, 0.08), (0, 0.05, z), bevel=0.005, parent=root)
n = 11
step = LENGTH / (n + 1)
for i in range(n):
    x = -LENGTH / 2 + step * (i + 1)
    body_h = H - 0.08
    box(f"Fence_Picket_{i}", (0.08, 0.025, body_h), (x, 0.085, body_h / 2), parent=root)
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.08 / math.sqrt(2), radius2=0, depth=0.08,
                                    location=(x, 0.085, body_h + 0.04), rotation=(0, 0, math.radians(45)))
    tip = bpy.context.active_object
    tip.name = f"Fence_PicketTip_{i}"
    tip.scale = (1, 0.025 / 0.08, 1)
    tip.parent = root

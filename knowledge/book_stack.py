"""TITLE: Stack of books lying on top of each other with slight random offsets and rotations
TAGS: books, book stack, pile of books, stacked, novels, library, study, school, office, desk, random, seed, household, game asset
NOTES: Stacking: each book's bottom z equals the previous book's top z (running z variable). Random size,
small random x/y offset and rotation around Z per book make the pile look natural; pages are a
slightly smaller lighter box inset from the cover on three sides, so books read as books. SEED
changes the pile.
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


import random
random.seed(9)
root = asset_root("Book_Stack")
z = 0.0
for i in range(6):
    w, d, t = random.uniform(0.15, 0.24), random.uniform(0.21, 0.3), random.uniform(0.02, 0.05)
    rz = math.radians(random.uniform(-12, 12))
    x, y = random.uniform(-0.015, 0.015), random.uniform(-0.015, 0.015)
    box(f"Book_Cover_{i}", (w, d, t), (x, y, z + t / 2), bevel=0.003, rot=(0, 0, rz), parent=root)
    box(f"Book_Pages_{i}", (w - 0.008, d - 0.012, t - 0.006), (x + 0.005 * math.cos(rz), y + 0.005 * math.sin(rz),
        z + t / 2), rot=(0, 0, rz), parent=root)
    z += t

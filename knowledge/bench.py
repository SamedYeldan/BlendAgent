"""TITLE: Park bench with slatted seat and backrest on two side frames
TAGS: bench, park bench, seat, slats, backrest, garden, outdoor, furniture, repeat, tilt, game asset
NOTES: Slats are thin boxes repeated with a fixed gap. The backrest slats are tilted back by rotating
around X and placed so their lower edge sits on the rear seat slat. Two side frames (legs + armrest)
stand on the ground and carry the seat at 0.45 m. Front faces -Y.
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


L, SEAT_Z, SEAT_D = 1.6, 0.45, 0.45
root = asset_root("Bench")
for i, x in enumerate((-L / 2 + 0.1, L / 2 - 0.1)):
    box(f"Bench_LegFront_{i}", (0.06, 0.06, SEAT_Z - 0.03), (x, -SEAT_D / 2 + 0.05, (SEAT_Z - 0.03) / 2),
        bevel=0.008, parent=root)
    box(f"Bench_LegBack_{i}", (0.06, 0.06, SEAT_Z - 0.03), (x, SEAT_D / 2 - 0.05, (SEAT_Z - 0.03) / 2),
        bevel=0.008, parent=root)
    box(f"Bench_SideRail_{i}", (0.06, SEAT_D, 0.05), (x, 0, SEAT_Z - 0.055), bevel=0.008, parent=root)
n = 5
for i in range(n):
    y = -SEAT_D / 2 + 0.045 + i * (SEAT_D - 0.09) / (n - 1)
    box(f"Bench_SeatSlat_{i}", (L, 0.07, 0.03), (0, y, SEAT_Z - 0.015), bevel=0.008, parent=root)
tilt = math.radians(15)
for i in range(3):
    h = 0.1 + i * 0.13
    y = SEAT_D / 2 - 0.03 + math.sin(tilt) * h
    s = box(f"Bench_BackSlat_{i}", (L, 0.03, 0.09), (0, y, SEAT_Z + h), bevel=0.008, parent=root)
    s.rotation_euler.x = -tilt
for i, x in enumerate((-L / 2 + 0.1, L / 2 - 0.1)):
    box(f"Bench_BackPost_{i}", (0.06, 0.05, 0.5), (x, SEAT_D / 2 - 0.02 + 0.06, SEAT_Z + 0.22),
        bevel=0.008, parent=root).rotation_euler.x = -tilt

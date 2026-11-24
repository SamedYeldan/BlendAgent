"""TITLE: Three-seat sofa with base, seat cushions, back cushions and armrests
TAGS: sofa, couch, settee, armchair, cushions, armrest, living room, furniture, soft, subdivision, game asset
NOTES: Base box on short feet; N seat cushions side by side on the base (bottom z = base top z), N back
cushions leaning on the back frame, two armrests at the ends standing on the base. Cushions use the
soft() helper (bevel + subdivision) for puffy edges. For an armchair set N = 1. Front faces -Y.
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



def soft(name, size, center, parent, tilt=0.0):
    obj = box(name, size, center, bevel=min(size) * 0.25, parent=parent)
    m = obj.modifiers.new("Soft", "SUBSURF")
    m.levels = 2
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth()
    obj.rotation_euler.x = tilt
    return obj


N, SEAT_W, D, FEET, BASE_T, ARM_W = 3, 0.6, 0.9, 0.08, 0.2, 0.18
W = N * SEAT_W + 2 * ARM_W
root = asset_root("Sofa")
for i, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
    box(f"Sofa_Foot_{i}", (0.05, 0.05, FEET), (sx * (W / 2 - 0.06), sy * (D / 2 - 0.06), FEET / 2),
        bevel=0.005, parent=root)
base_top = FEET + BASE_T
box("Sofa_Base", (W, D, BASE_T), (0, 0, FEET + BASE_T / 2), bevel=0.02, parent=root)
box("Sofa_BackFrame", (W, 0.18, 0.55), (0, D / 2 - 0.09, base_top + 0.275), bevel=0.03, parent=root)
for i, sx in enumerate((-1, 1)):
    soft(f"Sofa_Armrest_{i}", (ARM_W, D, 0.4), (sx * (W / 2 - ARM_W / 2), 0, base_top + 0.2), root)
for i in range(N):
    x = -N * SEAT_W / 2 + SEAT_W * (i + 0.5)
    soft(f"Sofa_SeatCushion_{i}", (SEAT_W - 0.01, D - 0.2, 0.16), (x, -0.08, base_top + 0.08), root)
    soft(f"Sofa_BackCushion_{i}", (SEAT_W - 0.01, 0.18, 0.45), (x, D / 2 - 0.25, base_top + 0.16 + 0.22),
         root, tilt=math.radians(-10))

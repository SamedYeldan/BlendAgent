"""TITLE: Double bed with frame, legs, soft mattress, pillows and headboard
TAGS: bed, double bed, mattress, pillow, headboard, frame, bedroom, furniture, soft, subdivision, game asset
NOTES: Soft items (mattress, pillows) are boxes with a SUBDIVISION SURFACE modifier on top of a small
bevel: the box keeps its overall size but gets puffy rounded corners. Pillows are additionally squashed
in Z. The mattress rests on the frame (bottom z = frame top z), pillows rest on the mattress at the head
end (+Y). The headboard stands on the floor behind the frame.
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



def soft(name, size, center, parent):
    obj = box(name, size, center, bevel=min(size) * 0.25, parent=parent)
    m = obj.modifiers.new("Soft", "SUBSURF")
    m.levels = 2
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth()
    return obj


W, L, FRAME_Z, FRAME_T, MATT_T = 1.6, 2.05, 0.3, 0.12, 0.22
root = asset_root("Bed")
leg_h = FRAME_Z - FRAME_T
for i, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
    box(f"Bed_Leg_{i}", (0.07, 0.07, leg_h), (sx * (W / 2 - 0.05), sy * (L / 2 - 0.05), leg_h / 2),
        bevel=0.008, parent=root)
box("Bed_Frame", (W, L, FRAME_T), (0, 0, FRAME_Z - FRAME_T / 2), bevel=0.01, parent=root)
soft("Bed_Mattress", (W - 0.04, L - 0.04, MATT_T), (0, 0, FRAME_Z + MATT_T / 2), root)
top = FRAME_Z + MATT_T
for i, sx in enumerate((-1, 1)):
    soft(f"Bed_Pillow_{i}", (0.65, 0.4, 0.13), (sx * 0.37, L / 2 - 0.3, top + 0.065), root)
box("Bed_Headboard", (W + 0.04, 0.06, 1.1), (0, L / 2 + 0.03, 0.55), bevel=0.015, parent=root)

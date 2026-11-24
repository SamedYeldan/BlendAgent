"""TITLE: Bathroom wall mirror with rounded frame, glass and small shelf below
TAGS: mirror, wall mirror, bathroom mirror, vanity, frame, rounded rectangle, shelf, bathroom, bedroom, household, game asset
NOTES: A rounded-rectangle frame: a bevelled box (big bevel = rounded corners) with a boolean DIFFERENCE of
a smaller rounded box gives a ring-like frame; the mirror glass is a thin box inside it. A small
shelf box on two brackets sits under it. The mirror stands upright on its lower edge at z = 0 with
the face to -Y (move it up onto a wall when placing).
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


W, H, T = 0.6, 0.8, 0.03
root = asset_root("Wall_Mirror")
zc = 0.2 + H / 2
frame = box("Mirror_Frame", (W, T, H), (0, 0, zc), bevel=0.06, parent=root)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, zc))
inner = bpy.context.active_object
inner.dimensions = (W - 0.08, 0.2, H - 0.08)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
bm = inner.modifiers.new("Round", "BEVEL")
bm.width, bm.segments = 0.04, 4
bpy.ops.object.modifier_apply(modifier=bm.name)
m = frame.modifiers.new("Opening", "BOOLEAN")
m.operation, m.object = "DIFFERENCE", inner
bpy.context.view_layer.objects.active = frame
bpy.ops.object.modifier_apply(modifier=m.name)
bpy.data.objects.remove(inner, do_unlink=True)
box("Mirror_Glass", (W - 0.08, 0.005, H - 0.08), (0, 0.005, zc), bevel=0.002, parent=root)
box("Mirror_Shelf", (W * 0.8, 0.12, 0.02), (0, -0.05, 0.12), bevel=0.005, parent=root)
for s in (-1, 1):
    box(f"Mirror_ShelfBracket_{s}", (0.02, 0.1, 0.11), (s * W * 0.3, -0.03, 0.055), parent=root)
box("Mirror_BackPlate", (W * 0.85, 0.01, 0.2), (0, 0.02, 0.1), parent=root)

"""TITLE: Wooden door in a frame with raised panels, hinges, handle and threshold
TAGS: door, wooden door, front door, interior door, frame, panels, hinges, handle, knob, house, building, rpg, game asset
NOTES: A door asset: frame (two jambs + head), door leaf box set slightly back inside it, four raised
panels (thin bevelled boxes) on the front (-Y) laid out on a 2x2 grid with margins, two hinges on
the left jamb side, and a lever handle + rose on the right. The door leaf's origin should be on the
hinge side if it will be animated (see the laptop example for setting a pivot).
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


def cyl(name, radius, depth, center, rot=(0, 0, 0), verts=32, parent=None, radius2=None):
    """Cylinder (or cone/taper when radius2 is given) centred at `center`, smooth by angle."""
    if radius2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=center, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=radius, radius2=radius2, depth=depth,
                                        location=center, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    if parent:
        o.parent = parent
    return o


W, H, T = 0.9, 2.05, 0.045
root = asset_root("Wooden_Door")
F = 0.08
for s in (-1, 1):
    box(f"Door_Jamb_{s}", (F, 0.12, H + F), (s * (W / 2 + F / 2), 0, (H + F) / 2), bevel=0.006, parent=root)
box("Door_Head", (W + 2 * F, 0.12, F), (0, 0, H + F / 2), bevel=0.006, parent=root)
box("Door_Threshold", (W + 2 * F, 0.16, 0.015), (0, 0, 0.0075), parent=root)
box("Door_Leaf", (W - 0.006, T, H - 0.02), (0, 0.0, 0.015 + (H - 0.02) / 2), bevel=0.004, parent=root)
pw, ph = (W - 0.24) / 2, (H - 0.45) / 2
for i, (sx, sz) in enumerate([(-1, 0), (1, 0), (-1, 1), (1, 1)]):
    cz = 0.15 + ph / 2 + sz * (ph + 0.12)
    box(f"Door_Panel_{i}", (pw, 0.012, ph), (sx * (pw / 2 + 0.04), -T / 2 - 0.006, cz), bevel=0.01, parent=root)
for k, z in enumerate((0.3, H - 0.3)):
    cyl(f"Door_Hinge_{k}", 0.012, 0.1, (-W / 2 - 0.004, -T / 2, z), verts=12, parent=root)
cyl("Door_HandleRose", 0.03, 0.012, (W / 2 - 0.08, -T / 2 - 0.006, 1.0), rot=(math.radians(90), 0, 0), parent=root)
box("Door_HandleLever", (0.12, 0.018, 0.018), (W / 2 - 0.13, -T / 2 - 0.03, 1.0), bevel=0.006, parent=root)
box("Door_HandleNeck", (0.018, 0.03, 0.018), (W / 2 - 0.08, -T / 2 - 0.018, 1.0), parent=root)

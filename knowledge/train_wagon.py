"""TITLE: Passenger train wagon with rounded roof, window row, doors, bogies with wheels and couplers
TAGS: train, wagon, railway carriage, passenger car, coach, railroad, bogie, wheels, windows, roof, transport, vehicle, boolean, array, game asset
NOTES: Body: long bevelled box; roof: a flattened half cylinder along X on top. The window row is cut with
ONE boolean: a single window-shaped cutter box with an ARRAY modifier (count N, constant offset)
applied first, then used as the boolean DIFFERENCE object - an efficient way to cut many identical
holes. Two bogies (frames) under the ends carry 4 wheels each (cylinders, axis Y) touching z = 0;
couplers are small boxes at both ends.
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


L, W, H, WR = 12.0, 2.8, 2.6, 0.45
root = asset_root("Train_Wagon")
floor_z = 2 * WR + 0.25
body = box("Wagon_Body", (L, W, H), (0, 0, floor_z + H / 2), bevel=0.08, parent=root)
roof = cyl("Wagon_Roof", W / 2, L - 0.1, (0, 0, floor_z + H), rot=(0, math.radians(90), 0), verts=32, parent=root)
roof.scale = (0.25, 1.0, 1.0)                         # local X = world Z after rotation: flatten
for v in roof.data.vertices:
    if v.co.x > 0:
        v.co.x = 0.0                                   # keep the upper half only
bpy.ops.mesh.primitive_cube_add(size=1, location=(-L / 2 + 1.6, 0, floor_z + H * 0.6))
cutter = bpy.context.active_object
cutter.dimensions = (0.9, W + 0.4, 0.8)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
arr = cutter.modifiers.new("Row", "ARRAY")
arr.use_relative_offset, arr.use_constant_offset = False, True
arr.constant_offset_displace = (1.25, 0, 0)
arr.count = 8
bpy.context.view_layer.objects.active = cutter
bpy.ops.object.modifier_apply(modifier=arr.name)
m = body.modifiers.new("Windows", "BOOLEAN")
m.operation, m.object = "DIFFERENCE", cutter
bpy.context.view_layer.objects.active = body
bpy.ops.object.modifier_apply(modifier=m.name)
bpy.data.objects.remove(cutter, do_unlink=True)
box("Wagon_Glass", (L - 0.4, W - 0.2, 0.85), (0, 0, floor_z + H * 0.6), parent=root)
for s in (-1, 1):
    box(f"Wagon_Door_{s}", (0.9, 0.03, 2.0), (s * (L / 2 - 0.6), -W / 2 - 0.01, floor_z + 1.05), bevel=0.02, parent=root)
    bx = s * (L / 2 - 2.2)
    box(f"Wagon_BogieFrame_{s}", (2.6, W - 0.5, 0.4), (bx, 0, 2 * WR + 0.06), bevel=0.03, parent=root)
    for ax in (-0.8, 0.8):
        for side in (-1, 1):
            cyl(f"Wagon_Wheel_{s}_{ax}_{side}", WR, 0.12, (bx + ax, side * (W / 2 - 0.35), WR),
                rot=(math.radians(90), 0, 0), parent=root)
    box(f"Wagon_Coupler_{s}", (0.5, 0.25, 0.25), (s * (L / 2 + 0.2), 0, floor_z + 0.1), bevel=0.02, parent=root)

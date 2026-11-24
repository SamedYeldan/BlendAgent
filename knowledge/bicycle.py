"""TITLE: Bicycle with spoked wheels, diamond frame, fork, handlebar, saddle, cranks and pedals
TAGS: bicycle, bike, cycle, wheels, spokes, frame, handlebar, saddle, pedals, crank, vehicle, transport, rod, radial, game asset
NOTES: Every tube is a rod(a, b) - a cylinder stretched between two 3D points and rotated with (b -
a).to_track_quat("Z", "Y") - so a frame is just a list of key points (rear hub, bottom bracket, seat
top, head tube top/bottom, front hub). Wheels stand in the XZ plane: tyre = torus rotated 90 deg
around X, spokes = rods from the hub to points on the rim at angle i * 2*pi/N. Wheels touch z = 0
(hub z = radius). Bike length along X, front = +X.
"""
import bpy
import math
from mathutils import Vector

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


def sphere(name, center, scale, rot=(0, 0, 0), segs=24, parent=None):
    """UV sphere of radius 1 scaled to `scale` (half sizes) - good for blobs, petals, leaves, cushions."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=segs // 2, radius=1, location=center, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.object.shade_smooth()
    if parent:
        o.parent = parent
    return o


def rod(name, a, b, r, parent=None, verts=12):
    """Cylinder from point a to point b (frames, spokes, legs, struts)."""
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d.length, location=(a + b) / 2)
    o = bpy.context.active_object
    o.name = name
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    bpy.ops.object.shade_smooth()
    if parent:
        o.parent = parent
    return o


R, WB = 0.34, 1.05
root = asset_root("Bicycle")
rear, front = Vector((-WB / 2, 0, R)), Vector((WB / 2, 0, R))
for tag, hub in (("Rear", rear), ("Front", front)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R - 0.018, minor_radius=0.018, major_segments=48,
                                     location=hub, rotation=(math.radians(90), 0, 0))
    t = bpy.context.active_object
    t.name = f"Bike_Tyre{tag}"
    bpy.ops.object.shade_smooth()
    t.parent = root
    cyl(f"Bike_Hub{tag}", 0.02, 0.08, hub, rot=(math.radians(90), 0, 0), verts=12, parent=root)
    for i in range(16):
        a = i * 2 * math.pi / 16
        rim = hub + Vector((math.cos(a), 0, math.sin(a))) * (R - 0.03)
        rod(f"Bike_Spoke{tag}_{i}", hub + Vector((0, 0.02 * (1 if i % 2 else -1), 0)), rim, 0.0015, root, 6)
bb = Vector((-0.02, 0, 0.3))
seat_top = Vector((-0.17, 0, 0.82))
head_top, head_bot = Vector((0.36, 0, 0.84)), Vector((0.39, 0, 0.68))
frame = [(bb, seat_top), (seat_top, head_top), (bb, head_bot), (head_bot, head_top), (rear, bb), (rear, seat_top + Vector((0.02, 0, -0.06)))]
for i, (a, b) in enumerate(frame):
    rod(f"Bike_FrameTube_{i}", a, b, 0.018, root)
rod("Bike_Fork", head_bot, front, 0.014, root)
rod("Bike_Stem", head_top, head_top + Vector((-0.02, 0, 0.1)), 0.014, root)
hb = head_top + Vector((-0.02, 0, 0.1))
rod("Bike_Handlebar", hb + Vector((0, -0.25, 0)), hb + Vector((0, 0.25, 0)), 0.012, root)
rod("Bike_SeatPost", seat_top, seat_top + Vector((-0.03, 0, 0.12)), 0.013, root)
sphere("Bike_Saddle", seat_top + Vector((-0.04, 0, 0.14)), (0.13, 0.07, 0.025), parent=root)
cyl("Bike_BottomBracket", 0.025, 0.16, bb, rot=(math.radians(90), 0, 0), verts=16, parent=root)
for s in (-1, 1):
    pedal = bb + Vector((0.14 * s, 0.09 * s, -0.08 * s))
    rod(f"Bike_Crank_{s}", bb + Vector((0, 0.07 * s, 0)), pedal, 0.01, root)
    box(f"Bike_Pedal_{s}", (0.09, 0.07, 0.02), pedal + Vector((0, 0.04 * s, 0)), parent=root)

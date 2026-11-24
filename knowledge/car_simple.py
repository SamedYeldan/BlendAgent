"""TITLE: Simple stylised car with rounded body, cabin, windows and four wheels
TAGS: car, vehicle, automobile, sedan, toy car, wheels, cabin, body, windows, mechanical, game asset
NOTES: Body and cabin are boxes with big bevels (rounded toy look). The cabin sits on the body (bottom
z = body top z) and is shorter than the body. Windows are thin dark boxes slightly outside the cabin
faces. Wheels are cylinders rotated 90 deg around Y (axle along X); their bottom touches z = 0 and they
overlap the body sides. Car length is along Y, front = -Y.
"""
import bpy
import math

L, W, BODY_H, CLEAR, WR = 4.0, 1.8, 0.55, 0.18, 0.32
root = bpy.data.objects.new("Car", None)
bpy.context.scene.collection.objects.link(root)


def rbox(name, size, center, bevel):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    o = bpy.context.active_object
    o.name = name
    o.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    m = o.modifiers.new("Bevel", "BEVEL")
    m.width, m.segments = bevel, 4
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    o.parent = root
    return o


body_z = CLEAR + BODY_H / 2
rbox("Car_Body", (W, L, BODY_H), (0, 0, body_z), 0.15)
cab_h, cab_l = 0.5, L * 0.5
cab_z = CLEAR + BODY_H + cab_h / 2
rbox("Car_Cabin", (W * 0.85, cab_l, cab_h), (0, 0.15, cab_z), 0.12)
rbox("Car_Windshield", (W * 0.75, 0.02, cab_h * 0.7), (0, 0.15 - cab_l / 2 - 0.005, cab_z), 0.005)
for i, sx in enumerate((-1, 1)):
    rbox(f"Car_SideWindow_{i}", (0.02, cab_l * 0.8, cab_h * 0.6), (sx * (W * 0.425 + 0.005), 0.15, cab_z), 0.005)
for i, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=WR, depth=0.25,
                                        location=(sx * (W / 2 - 0.1), sy * (L / 2 - 0.75), WR),
                                        rotation=(0, math.radians(90), 0))
    wh = bpy.context.active_object
    wh.name = f"Car_Wheel_{i}"
    bpy.ops.object.shade_smooth_by_angle()
    wh.parent = root

"""TITLE: Wheel with tyre (torus), rim, hub and spokes, standing upright
TAGS: wheel, tyre, tire, rim, hub, spokes, car wheel, bicycle wheel, cart, torus, rotation, mechanical, game asset
NOTES: Build the wheel lying flat (axis along Z, like the default torus) because the maths is easiest
there, then parent everything to an Empty and rotate the Empty 90 deg around Y: the axle ends up along X
and the wheel stands on its tread at z = 0 (Empty at z = wheel radius). Spokes are thin boxes rotated
around Z in steps of 360/N degrees.
"""
import bpy
import math

R_OUT, TYRE_T, N_SPOKES = 0.33, 0.06, 6
hub = bpy.data.objects.new("Wheel", None)
bpy.context.scene.collection.objects.link(hub)

bpy.ops.mesh.primitive_torus_add(major_radius=R_OUT - TYRE_T, minor_radius=TYRE_T, major_segments=48,
                                 minor_segments=16, location=(0, 0, 0))
tyre = bpy.context.active_object
tyre.name = "Wheel_Tyre"
tyre.scale = (1, 1, 1.4)                        # wider tread
bpy.ops.object.shade_smooth()
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=R_OUT - TYRE_T * 1.6, depth=0.05)
rim = bpy.context.active_object
rim.name = "Wheel_Rim"
bpy.ops.object.shade_smooth_by_angle()
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.05, depth=0.12)
h = bpy.context.active_object
h.name = "Wheel_Hub"
bpy.ops.object.shade_smooth_by_angle()
for obj in (tyre, rim, h):
    obj.parent = hub
for i in range(N_SPOKES):
    a = i * 2 * math.pi / N_SPOKES
    r = (R_OUT - TYRE_T * 1.6) / 2
    bpy.ops.mesh.primitive_cube_add(size=1, location=(math.cos(a) * r, math.sin(a) * r, 0.03))
    sp = bpy.context.active_object
    sp.name = f"Wheel_Spoke_{i}"
    sp.dimensions = (R_OUT - TYRE_T * 1.6, 0.03, 0.02)
    sp.rotation_euler.z = a
    sp.parent = hub
hub.rotation_euler = (0, math.radians(90), 0)   # axle along X, wheel stands up
hub.location = (0, 0, R_OUT)                     # tread touches the floor

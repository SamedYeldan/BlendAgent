"""TITLE: Kitchen kettle (lathe body, curved spout, arched handle, lid knob) and a round wall clock
TAGS: kettle, teapot, pot, spout, handle, lid, kitchen, clock, wall clock, clock face, hands, hour marks, household, lathe, curve, radial, game asset
NOTES: Kettle: one lathe profile for the bulbous body (wide bottom, narrower top) plus a lid disc and a
spherical knob on top; the spout is a tapered curve tube (per-point radius) starting INSIDE the body
wall and rising outwards (+X); the handle is a curve tube arching OVER the lid from the back (-X)
to the front, both ends inside the body (for a side handle, keep all handle points at x < 0). Wall clock (placed at x = 0.4, standing upright on its rim so it can be moved to
a wall): a lathe disc rotated 90 deg around X so the face looks -Y, 12 hour marks placed radially on
the face (angle step 30 deg), and two hands (thin boxes) rotated around the clock axis.
"""
import bpy
import math

root = bpy.data.objects.new("Kitchen_Items", None)
bpy.context.scene.collection.objects.link(root)


def lathe(name, profile, steps=48):
    verts = [(x, 0.0, z) for x, z in profile]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [(i, i + 1) for i in range(len(verts) - 1)], [])
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new("Lathe", "SCREW")
    m.axis, m.angle, m.steps, m.render_steps = "Z", math.radians(360), steps, steps
    m.use_merge_vertices = True
    m.merge_threshold = 0.0001
    m.use_normal_calculate = True
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    o.select_set(False)
    o.parent = root
    return o


def tube(name, points, radii):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", 1.0, 4
    cu.use_fill_caps = True
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, co, r in zip(sp.bezier_points, points, radii):
        bp.co, bp.radius = co, r
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.shade_smooth()
    o.select_set(False)
    o.parent = root
    return o


# --- Kettle ---
arc = [(0.075 + 0.025 * math.sin(math.pi * k / 10), 0.16 * k / 10) for k in range(11)]
lathe("Kettle_Body", [(0.0, 0.0)] + arc + [(0.06, 0.17), (0.0, 0.17)])
lathe("Kettle_Lid", [(0.0, 0.17), (0.065, 0.17), (0.06, 0.18), (0.0, 0.185)])
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.015, location=(0, 0, 0.195))
knob = bpy.context.active_object
knob.name = "Kettle_LidKnob"
bpy.ops.object.shade_smooth()
knob.parent = root
tube("Kettle_Spout", [(0.07, 0, 0.05), (0.12, 0, 0.09), (0.16, 0, 0.17)], [0.022, 0.014, 0.009])
tube("Kettle_Handle", [(-0.085, 0, 0.14), (-0.12, 0, 0.25), (0.0, 0, 0.27), (0.04, 0, 0.18)], [0.01] * 4)

# --- Wall clock (radius 0.15), upright on its rim, face towards -Y ---
CX, R = 0.45, 0.15
face = lathe("Clock_Body", [(0.0, 0.0), (R, 0.0), (R + 0.01, 0.01), (R + 0.01, 0.035), (R - 0.005, 0.04),
                            (R - 0.005, 0.03), (0.0, 0.03)])
face.rotation_euler.x = math.radians(90)       # disc axis Z -> -Y: the front (z = 0.04 side) faces -Y
face.location = (CX, 0.0, R + 0.01)
centre_y = -0.03
for h in range(12):
    a = h * math.pi / 6
    bpy.ops.mesh.primitive_cube_add(size=1, location=(CX + math.sin(a) * R * 0.85, centre_y - 0.002,
                                                       R + 0.01 + math.cos(a) * R * 0.85))
    mark = bpy.context.active_object
    mark.name = f"Clock_Mark_{h}"
    mark.dimensions = (0.008, 0.004, 0.025 if h % 3 else 0.04)
    mark.rotation_euler.y = a
    mark.parent = root
for name, length, ang in (("Clock_HandHour", R * 0.5, math.radians(300)), ("Clock_HandMinute", R * 0.75, math.radians(60))):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(CX + math.sin(ang) * length / 2, centre_y - 0.006,
                                                      R + 0.01 + math.cos(ang) * length / 2))
    hand = bpy.context.active_object
    hand.name = name
    hand.dimensions = (0.008, 0.003, length)
    hand.rotation_euler.y = ang
    hand.parent = root

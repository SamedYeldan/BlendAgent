"""TITLE: Street lamp with lathe base, tall pole, curved arm (curve tube) and hanging lamp head
TAGS: street lamp, lamp post, light pole, streetlight, curve, bezier, tube, arm, lathe, game asset
NOTES: The curved arm is a bezier curve with bevel_depth converted to a mesh: the easiest way to make any
bent pipe, handle or hook. The curve starts inside the pole top so the parts connect. The lamp head
hangs from the end of the arm and touches it. Base is a short lathe profile.
"""
import bpy
import math


def lathe(name, profile, steps=32):
    verts = [(x, 0.0, z) for x, z in profile]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [(i, i + 1) for i in range(len(verts) - 1)], [])
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    m = obj.modifiers.new("Lathe", "SCREW")
    m.axis, m.angle, m.steps, m.render_steps = "Z", math.radians(360), steps, steps
    m.use_merge_vertices = True
    m.merge_threshold = 0.0001         # default 1 cm merges points of small objects
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth()
    obj.select_set(False)
    return obj


def tube(name, points, radius):
    """Round pipe along a smooth bezier through `points`."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 4
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, co in zip(sp.bezier_points, points):
        bp.co = co
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.shade_smooth()
    obj.select_set(False)
    return obj


POLE_H = 4.0
lathe("StreetLamp_Base", [(0, 0), (0.18, 0), (0.18, 0.05), (0.1, 0.25), (0.07, 0.4), (0, 0.4)])
bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.06, depth=POLE_H, location=(0, 0, POLE_H / 2))
pole = bpy.context.active_object
pole.name = "StreetLamp_Pole"
bpy.ops.object.shade_smooth()
tube("StreetLamp_Arm", [(0, 0, POLE_H - 0.15), (0.15, 0, POLE_H + 0.25), (0.7, 0, POLE_H + 0.3)], 0.035)
lathe("StreetLamp_Head", [(0, POLE_H + 0.3), (0.05, POLE_H + 0.3), (0.2, POLE_H + 0.12),
                          (0.18, POLE_H + 0.08), (0, POLE_H + 0.08)])
head = bpy.data.objects["StreetLamp_Head"]
head.location.x = 0.7                       # mesh is built around Z; move it under the arm end

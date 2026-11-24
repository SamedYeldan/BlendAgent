"""TITLE: Bowl with open hollow inside and foot ring (soup / salad / cereal bowl)
TAGS: bowl, dish, basin, cereal bowl, soup bowl, salad bowl, hollow, open, solidify, lathe, kitchen, game asset
NOTES: An open hollow vessel is easiest as a single OPEN profile line (the outer wall only) revolved with
SCREW and thickened with SOLIDIFY - no boolean needed. The curve of the wall comes from points on a
circle arc. A separate small lathe ring under it is the foot; the bowl rests on the foot.
"""
import bpy
import math

def lathe(name, profile, steps=48, thickness=0.0, subsurf=0):
    """Revolve (x, z) points around Z. thickness>0 adds a SOLIDIFY wall for open, hollow shapes."""
    verts = [(x, 0.0, z) for x, z in profile]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [(i, i + 1) for i in range(len(verts) - 1)], [])
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    m = obj.modifiers.new("Lathe", "SCREW")
    m.axis, m.angle, m.steps, m.render_steps = "Z", math.radians(360), steps, steps
    m.use_merge_vertices = True
    m.merge_threshold = 0.0001         # default 1 cm merges points of small objects
    m.use_normal_calculate = True
    if thickness:
        obj.modifiers.new("Wall", "SOLIDIFY").thickness = thickness
    if subsurf:
        obj.modifiers.new("Smooth", "SUBSURF").levels = subsurf
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    obj.select_set(False)
    return obj


R, H, FOOT_H = 0.08, 0.06, 0.008
lathe("Bowl_Foot", [(0.0, 0.0), (0.035, 0.0), (0.033, FOOT_H), (0.0, FOOT_H)])
arc = [(R * math.sin(a), FOOT_H + H - H * math.cos(a)) for a in [i * (math.pi / 2) / 10 for i in range(11)]]
lathe("Bowl_Body", arc, thickness=0.004)

"""TITLE: Table lamp with lathe-turned base, thin pole and hollow flared shade
TAGS: lamp, light, shade, lathe, screw, revolve, profile, pole, base, smooth, hollow, vase, bottle
NOTES: Every round part is a half profile in the XZ plane revolved around Z with a SCREW modifier
(same technique as vases, bottles, glasses). The base profile gives a curved dome; the shade profile
is an open line with a SOLIDIFY modifier for wall thickness, so the shade is hollow and open at both
ends. Parts are stacked along Z: each part's bottom z = the top z of the part below.
"""
import bpy
import math


def lathe(name, profile, steps=64, thickness=0.0, subsurf=1):
    """Revolve a list of (x, z) points (x = distance from the Z axis) 360 degrees around Z."""
    verts = [(x, 0.0, z) for x, z in profile]
    edges = [(i, i + 1) for i in range(len(verts) - 1)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, edges, [])
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    m = obj.modifiers.new("Lathe", "SCREW")
    m.axis, m.angle, m.steps, m.render_steps = "Z", math.radians(360), steps, steps
    m.use_merge_vertices = True
    m.merge_threshold = 0.0001         # default 1 cm merges points of small objects
    m.use_normal_calculate = True
    if thickness:
        s = obj.modifiers.new("Wall", "SOLIDIFY")
        s.thickness = thickness
    if subsurf:
        obj.modifiers.new("Smooth", "SUBSURF").levels = subsurf
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.shade_smooth()
    obj.select_set(False)
    return obj


BASE_H, POLE_H = 0.035, 0.34
lathe("Lamp_Base", [(0.0, 0.0), (0.09, 0.0), (0.092, 0.01), (0.07, 0.028), (0.02, BASE_H),
                    (0.0, BASE_H)])
lathe("Lamp_Pole", [(0.0, BASE_H), (0.011, BASE_H), (0.009, BASE_H + POLE_H), (0.0, BASE_H + POLE_H)],
      steps=32, subsurf=0)
top = BASE_H + POLE_H
lathe("Lamp_Shade", [(0.15, top - 0.06), (0.12, top + 0.04), (0.075, top + 0.13)], thickness=0.004)

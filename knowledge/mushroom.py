"""TITLE: Mushroom with lathe-turned stem and domed cap
TAGS: mushroom, toadstool, fungus, nature, lathe, screw, revolve, dome, cap, stem, game asset
NOTES: Both parts are half profiles revolved around Z (lathe). The stem profile swells slightly at the
bottom; the cap profile is a dome with a curled rim and an underside, closed to the axis. The cap's lowest
inner point overlaps the stem top so they connect. Same lathe() helper works for vases, bottles, bowls.
"""
import bpy
import math


def lathe(name, profile, steps=48, subsurf=1):
    verts = [(x, 0.0, z) for x, z in profile]
    edges = [(i, i + 1) for i in range(len(verts) - 1)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, edges, [])
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    m = obj.modifiers.new("Lathe", "SCREW")
    m.axis, m.angle, m.steps, m.render_steps = "Z", math.radians(360), steps, steps
    m.use_merge_vertices = True
    m.use_normal_calculate = True
    if subsurf:
        obj.modifiers.new("Smooth", "SUBSURF").levels = subsurf
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.shade_smooth()
    obj.select_set(False)
    return obj


STEM_H = 0.09
lathe("Mushroom_Stem", [(0.0, 0.0), (0.025, 0.0), (0.02, 0.02), (0.016, STEM_H), (0.0, STEM_H)])
lathe("Mushroom_Cap", [(0.0, STEM_H - 0.005), (0.03, STEM_H), (0.06, STEM_H + 0.005),
                       (0.065, STEM_H + 0.015), (0.055, STEM_H + 0.04), (0.03, STEM_H + 0.06),
                       (0.0, STEM_H + 0.065)])

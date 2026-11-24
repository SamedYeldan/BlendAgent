"""TITLE: Set of drinking glasses: tumbler, tall glass and wine glass on a tray
TAGS: glass, drinking glass, tumbler, wine glass, goblet, cup, tray, tableware, kitchen, hollow, lathe, solidify, set, household, game asset
NOTES: Every glass is an OPEN lathe profile with SOLIDIFY (hollow, open top). A wine glass profile goes
from the foot disc, up the thin stem, then out into the bowl: one continuous line. Items are
arranged on a round tray (a lathe disc with a raised rim) with their bottoms on the tray surface.
"""
import bpy
import math

def asset_root(name):
    """Empty at the origin = asset pivot at the base centre; parent every part to it."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    return root


def lathe(name, profile, steps=48, thickness=0.0, parent=None, location=(0, 0, 0)):
    """Revolve (x, z) profile points around Z. thickness > 0 adds a SOLIDIFY wall (open hollow shapes)."""
    verts = [(x, 0.0, z) for x, z in profile]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [(i, i + 1) for i in range(len(verts) - 1)], [])
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new("Lathe", "SCREW")
    m.axis, m.angle, m.steps, m.render_steps = "Z", math.radians(360), steps, steps
    m.use_merge_vertices, m.merge_threshold = True, 0.0001
    m.use_normal_calculate = True
    if thickness:
        o.modifiers.new("Wall", "SOLIDIFY").thickness = thickness
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    for mod in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    o.select_set(False)
    o.location = location
    if parent:
        o.parent = parent
    return o


root = asset_root("Glass_Set")
TRAY_T = 0.012
lathe("Glass_Tray", [(0.0, 0.0), (0.16, 0.0), (0.165, 0.02), (0.158, 0.02), (0.152, TRAY_T), (0.0, TRAY_T)], parent=root)
z0 = TRAY_T
lathe("Glass_Tumbler", [(0.0, 0.0), (0.035, 0.0), (0.04, 0.09)], thickness=-0.002, parent=root,
      location=(-0.08, -0.03, z0))
lathe("Glass_Tall", [(0.0, 0.0), (0.03, 0.0), (0.033, 0.15)], thickness=-0.002, parent=root,
      location=(0.0, 0.07, z0))
wine = [(0.0, 0.0), (0.035, 0.0), (0.035, 0.003), (0.004, 0.006), (0.004, 0.08)]
wine += [(0.004 + 0.04 * math.sin(math.pi * k / 12), 0.08 + 0.09 * k / 10) for k in range(1, 11)]
lathe("Glass_Wine", wine, thickness=-0.0015, parent=root, location=(0.08, -0.04, z0))

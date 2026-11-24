"""TITLE: Round coffee table with lathe-turned top and pedestal, plus a lower shelf
TAGS: coffee table, side table, round table, pedestal, lathe, revolve, disc, shelf, living room, furniture, game asset
NOTES: A round table is cleaner as lathe profiles than as cylinders: the top profile gives a rounded edge,
the pedestal profile flares at the foot. A thin lathe disc halfway down is a lower shelf. Every part
touches the next one up the Z axis (shared z values in the profiles). Do NOT add a subdivision
modifier to short, sharp profiles: it rounds everything into blobs. Add extra profile points for
rounded edges instead, and use shade_smooth_by_angle.
"""
import bpy
import math


def lathe(name, profile, steps=64, subsurf=0):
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
    if subsurf:
        obj.modifiers.new("Smooth", "SUBSURF").levels = subsurf
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))   # smooth round sides, crisp rims
    obj.select_set(False)
    return obj


R, H, TOP_T = 0.45, 0.45, 0.03
lathe("CoffeeTable_Foot", [(0, 0), (0.22, 0), (0.22, 0.015), (0.06, 0.05), (0, 0.05)])
lathe("CoffeeTable_Pedestal", [(0, 0.05), (0.05, 0.05), (0.04, 0.12), (0.035, 0.25), (0.04, 0.38),
                                (0.05, H - TOP_T), (0, H - TOP_T)])
lathe("CoffeeTable_Shelf", [(0, 0.2), (0.3, 0.2), (0.3, 0.22), (0, 0.22)], subsurf=0)
lathe("CoffeeTable_Top", [(0, H - TOP_T), (R - 0.008, H - TOP_T), (R - 0.002, H - TOP_T + 0.004), (R, H - TOP_T / 2),
                           (R - 0.002, H - 0.004), (R - 0.008, H), (0, H)])

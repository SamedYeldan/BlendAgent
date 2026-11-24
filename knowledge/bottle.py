"""TITLE: Glass bottle (wine / water bottle) with body, shoulder, neck and cork, made by lathe
TAGS: bottle, wine bottle, water bottle, flask, jar, glass, neck, cork, lathe, revolve, profile, game asset
NOTES: The whole bottle is ONE lathe profile going from the base centre out to the base edge, up the
body, inwards over a curved shoulder (several points along an arc), up the neck and to the lip. Many
points on curves = smooth silhouette without subdivision. A short cylinder cork sits in the neck top.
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


H, R, NECK_R = 0.30, 0.037, 0.013
shoulder = [(NECK_R + (R - NECK_R) * math.cos(a), 0.19 + 0.045 * math.sin(a))
            for a in [i * math.pi / 2 / 6 for i in range(7)]]          # quarter arc body -> neck
profile = ([(0.0, 0.004), (R - 0.004, 0.0), (R, 0.006)] + shoulder +
           [(NECK_R, 0.27), (NECK_R + 0.002, 0.275), (NECK_R + 0.002, H), (0.0, H)])
lathe("Bottle_Glass", profile)
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=NECK_R - 0.002, depth=0.03, location=(0, 0, H + 0.005))
cork = bpy.context.active_object
cork.name = "Bottle_Cork"

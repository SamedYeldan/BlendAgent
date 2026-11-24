"""TITLE: Flower pot (terracotta planter) with rim, soil and a simple plant
TAGS: flower pot, plant pot, planter, terracotta, soil, plant, houseplant, leaves, lathe, hollow, game asset
NOTES: The pot is a lathe profile that includes the wall thickness (outside up, over the rim, inside
down to the floor of the pot) so it is hollow. The soil is a flat disc just below the rim inside the pot.
The plant is a few stretched noisy icospheres (leaves) on thin stems rising from the soil.
"""
import bpy
import math
import random
from mathutils import Vector, noise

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


random.seed(2)
H, R_TOP, R_BOT, WALL = 0.18, 0.09, 0.065, 0.008
lathe("Pot_Body", [(0.0, 0.0), (R_BOT, 0.0), (R_TOP - 0.004, H - 0.025), (R_TOP + 0.008, H - 0.02),
                   (R_TOP + 0.008, H), (R_TOP - WALL, H), (R_TOP - WALL, H - 0.025),
                   (R_BOT - WALL, 0.012), (0.0, 0.012)])
soil_z = H - 0.03
lathe("Pot_Soil", [(0.0, soil_z - 0.01), (R_TOP - WALL - 0.002, soil_z - 0.01),
                   (R_TOP - WALL - 0.002, soil_z), (0.0, soil_z)])
for i in range(4):
    ang = i * math.pi / 2 + random.uniform(-0.3, 0.3)
    top = Vector((math.cos(ang) * 0.04, math.sin(ang) * 0.04, soil_z + random.uniform(0.12, 0.2)))
    base = Vector((0, 0, soil_z))
    mid = (top + base) / 2
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.003, depth=(top - base).length, location=mid)
    stem = bpy.context.active_object
    stem.name = f"Plant_Stem_{i}"
    stem.rotation_euler = (top - base).to_track_quat("Z", "Y").to_euler()
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.035, location=top)
    leaf = bpy.context.active_object
    leaf.name = f"Plant_Leaf_{i}"
    leaf.scale = (1.4, 0.6, 0.35)
    leaf.rotation_euler.z = ang
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for v in leaf.data.vertices:
        v.co += v.normal * noise.noise(v.co * 40 + Vector((i, 0, 0))) * 0.004
    bpy.ops.object.shade_smooth()

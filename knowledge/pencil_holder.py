"""TITLE: Desk pencil holder cup with pencils and pens of different heights
TAGS: pencil holder, pen holder, pencil cup, pencils, pens, desk organizer, stationery, office, school, desk, lathe, hollow, household, game asset
NOTES: The cup is an open lathe profile + SOLIDIFY (hollow). Pencils are hexagonal prisms (cylinder with 6
vertices) with a cone tip; pens are round cylinders with a small clip box. Each one stands on the
cup's inner floor and leans slightly outward (rotation around X/Y by a few degrees) so they fan out
naturally.
"""
import bpy
import math

def asset_root(name):
    """Empty at the origin = asset pivot at the base centre; parent every part to it."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    return root


def cyl(name, radius, depth, center, rot=(0, 0, 0), verts=32, parent=None, radius2=None):
    """Cylinder (or cone/taper when radius2 is given) centred at `center`, smooth by angle."""
    if radius2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=center, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=radius, radius2=radius2, depth=depth,
                                        location=center, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    if parent:
        o.parent = parent
    return o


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


import random
random.seed(2)
root = asset_root("Pencil_Holder")
R, H = 0.04, 0.1
lathe("PencilHolder_Cup", [(0.0, 0.0), (R, 0.0), (R, H)], thickness=-0.003, parent=root)
for i in range(7):
    a = i * 2 * math.pi / 7
    r = 0.014
    lean = math.radians(random.uniform(4, 7))       # small lean: pencils must stay inside the cup wall
    rot = (-math.sin(a) * lean, math.cos(a) * lean, a)
    L = random.uniform(0.15, 0.19)
    cx, cy = math.cos(a) * r + math.cos(a) * math.sin(lean) * L / 2, math.sin(a) * r + math.sin(a) * math.sin(lean) * L / 2
    if i % 2:
        cyl(f"Pencil_{i}", 0.0045, L, (cx, cy, 0.004 + L / 2), rot=rot, verts=6, parent=root)
    else:
        cyl(f"Pen_{i}", 0.005, L, (cx, cy, 0.004 + L / 2), rot=rot, verts=16, parent=root)

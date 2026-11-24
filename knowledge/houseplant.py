"""TITLE: Potted houseplant (pilea / peperomia style) with arching leaf stalks and round leaves
TAGS: houseplant, potted plant, pilea, peperomia, money plant, ficus, indoor plant, leaves, stalks, pot, planter, living room, office, curve, household, game asset
NOTES: A tapered lathe pot with soil disc. Each leaf: a curve-tube stalk rising from the soil and arching
outwards at angle a = i * golden angle (137.5 deg, natural spiral spacing), ending in a leaf made of
a flattened sphere scaled into a broad heart-ish shape, tilted down and rotated to face outward,
with a thin midrib box. Different stalk heights layer the foliage.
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


def tube(name, points, radius, parent=None, cyclic=False):
    """Round pipe along a smooth bezier through `points`; radius may be a number or one value per point."""
    radii = radius if isinstance(radius, (list, tuple)) else [radius] * len(points)
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", 1.0, 4, True
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, co, r in zip(sp.bezier_points, points, radii):
        bp.co, bp.radius = co, r
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    sp.use_cyclic_u = cyclic
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.shade_smooth()
    o.select_set(False)
    if parent:
        o.parent = parent
    return o


def sphere(name, center, scale, rot=(0, 0, 0), segs=24, parent=None):
    """UV sphere of radius 1 scaled to `scale` (half sizes) - good for blobs, petals, leaves, cushions."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=segs // 2, radius=1, location=center, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.object.shade_smooth()
    if parent:
        o.parent = parent
    return o


import random
random.seed(5)
root = asset_root("Houseplant")
H, RT, RB = 0.3, 0.16, 0.12
lathe("Plant_Pot", [(0.0, 0.0), (RB, 0.0), (RT, H), (RT + 0.012, H), (RT + 0.012, H - 0.02)], thickness=0.01, parent=root)
lathe("Plant_Soil", [(0.0, H - 0.04), (RT - 0.01, H - 0.04), (RT - 0.01, H - 0.03), (0.0, H - 0.03)], parent=root)
soil = H - 0.03
for i in range(9):
    a = i * math.radians(137.5)
    c, s = math.cos(a), math.sin(a)
    h = random.uniform(0.35, 0.7)
    reach = random.uniform(0.18, 0.35)
    tip = (c * reach, s * reach, soil + h)
    tube(f"Plant_Stalk_{i}", [(c * 0.02, s * 0.02, soil), (c * reach * 0.3, s * reach * 0.3, soil + h * 0.8), tip],
         [0.008, 0.006, 0.004], parent=root)
    leaf = sphere(f"Plant_Leaf_{i}", (tip[0] + c * 0.09, tip[1] + s * 0.09, tip[2] - 0.02), (0.13, 0.1, 0.006),
                  rot=(0, math.radians(25), a), segs=20, parent=root)

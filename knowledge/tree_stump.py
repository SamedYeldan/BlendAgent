"""TITLE: Cut tree stump with root flare, exposed roots, bark noise and ringed top
TAGS: stump, tree stump, cut tree, roots, root flare, bark, tree rings, forest, nature, lathe, noise, seed, game asset
NOTES: A lathe profile with a wide flared bottom (root flare) and a flat top, then bark bumps with noise on
the side vertices only. Roots are tapered curve tubes that start inside the base and dive into the
ground (end below z = 0 is clipped by ending at z = 0). Annual rings: concentric thin tori on the
cut top.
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


import random
from mathutils import Vector, noise
random.seed(6)
H, R = 0.45, 0.22
root = asset_root("Tree_Stump")
prof = [(0.0, 0.0), (R * 1.6, 0.0), (R * 1.25, 0.05), (R * 1.05, 0.12), (R, 0.25), (R * 0.98, H), (0.0, H)]
st = lathe("Stump_Body", prof, steps=40, parent=root)
for v in st.data.vertices:
    if 0.01 < v.co.z < H - 0.01:
        rad = Vector((v.co.x, v.co.y, 0))
        v.co += rad.normalized() * noise.noise(v.co * 12) * 0.02
for i in range(5):
    a = i * 2 * math.pi / 5 + random.uniform(-0.3, 0.3)
    c, s = math.cos(a), math.sin(a)
    tube(f"Stump_Root_{i}", [(c * R * 0.8, s * R * 0.8, 0.12), (c * R * 1.6, s * R * 1.6, 0.04), (c * R * 2.4, s * R * 2.4, 0.016)],
         [0.07, 0.045, 0.015], parent=root)   # last z = last radius: the tip rests on the ground
for k, rr in enumerate((0.18, 0.13, 0.08, 0.04)):
    bpy.ops.mesh.primitive_torus_add(major_radius=rr, minor_radius=0.003, location=(0, 0, H))
    ring = bpy.context.active_object
    ring.name = f"Stump_Ring_{k}"
    ring.scale.z = 0.3
    ring.parent = root

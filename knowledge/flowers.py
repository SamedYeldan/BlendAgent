"""TITLE: Flowers: daisy (radial petals) and tulip (cupped petals) with curved stems and leaves
TAGS: flower, flowers, daisy, tulip, sunflower, petals, stem, leaf, bloom, garden, meadow, plant, nature, radial, curve, game asset
NOTES: Stems are bezier curve tubes from z = 0 up to the flower head with a slight S-bend. A DAISY head is
a flattened sphere centre plus N petals: elongated flattened spheres placed around the centre at equal
angles (rotation_euler.z = angle) and tilted slightly upwards. A TULIP head is 6 cupped petals: scaled
spheres arranged in a ring, each rotated around Z and tilted outwards so they form a closed cup.
Leaves are flattened, pointed spheres attached low on the stem. make_daisy / make_tulip take a position
so you can plant several; everything is parented to an Empty at the base centre.
"""
import bpy
import math
import random
from mathutils import Vector

random.seed(4)
root = bpy.data.objects.new("Flowers", None)
bpy.context.scene.collection.objects.link(root)


def tube(name, points, radius):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", radius, 2
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, co in zip(sp.bezier_points, points):
        bp.co = co
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.shade_smooth()
    o.select_set(False)
    o.parent = root
    return o


def blob(name, loc, scale, rot=(0, 0, 0), segs=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=segs // 2, radius=1, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    bpy.ops.object.shade_smooth()
    o.parent = root
    return o


def stem_with_leaf(tag, base, height):
    lean = Vector((random.uniform(-.03, .03), random.uniform(-.03, .03), 0))
    top = base + Vector((0, 0, height)) + lean
    tube(f"Flower_Stem_{tag}", [base, base + Vector((0.01, 0, height * 0.4)), base + lean * 0.5 + Vector((0, 0, height * 0.75)), top], 0.0025)
    ang = random.uniform(0, 2 * math.pi)
    leaf_loc = base + Vector((math.cos(ang) * 0.02, math.sin(ang) * 0.02, height * 0.2))
    blob(f"Flower_Leaf_{tag}", leaf_loc, (0.012, 0.045, 0.003), rot=(math.radians(55), 0, ang + math.pi / 2))
    return top


def make_daisy(tag, x, y, height=0.3, petals=14):
    top = stem_with_leaf(tag, Vector((x, y, 0)), height)
    blob(f"Daisy_Center_{tag}", top + Vector((0, 0, 0.004)), (0.012, 0.012, 0.006))
    for i in range(petals):
        a = i * 2 * math.pi / petals
        loc = top + Vector((math.cos(a) * 0.026, math.sin(a) * 0.026, 0.004))
        blob(f"Daisy_Petal_{tag}_{i}", loc, (0.018, 0.006, 0.002), rot=(0, math.radians(-12), a), segs=12)


def make_tulip(tag, x, y, height=0.35):
    top = stem_with_leaf(tag, Vector((x, y, 0)), height)
    for i in range(6):
        a = i * 2 * math.pi / 6 + (0.5 if i % 2 else 0)
        r = 0.011 if i % 2 else 0.013                  # inner and outer ring of petals
        loc = top + Vector((math.cos(a) * r, math.sin(a) * r, 0.028))
        p = blob(f"Tulip_Petal_{tag}_{i}", loc, (0.006, 0.016, 0.03), rot=(0, 0, a + math.pi / 2))
        p.rotation_euler = (math.radians(12) * math.cos(a + math.pi / 2), math.radians(12) * math.sin(a + math.pi / 2), a + math.pi / 2)


make_daisy("A", 0.0, 0.0)
make_daisy("B", 0.08, 0.05, height=0.26)
make_tulip("C", -0.07, 0.04)
make_tulip("D", 0.03, -0.07, height=0.32)

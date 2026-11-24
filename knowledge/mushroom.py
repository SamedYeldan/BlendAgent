"""TITLE: Cluster of fly-agaric style mushrooms with bulbous curved stems, ring, gilled caps and spots
TAGS: mushroom, toadstool, fly agaric, amanita, fungus, fungi, nature, forest floor, lathe, gills, spots, cluster, seed, game asset
NOTES: Each mushroom = lathe-turned stem with a bulb at the base and a small skirt ring, plus a cap made
from a lathe profile that includes the underside (so it has thickness). Gills are thin radial boxes under
the cap; white spots are small flattened spheres placed ON the cap surface using the same profile
formula (surface height at radius r), so they sit exactly on it. The stem is slightly bent by shifting
vertices in X with height. make_mushroom(scale, x, y, tilt) builds one; a cluster of 3 sizes looks
natural. Everything parented to an Empty at the base centre; SEED changes sizes and spot positions.
"""
import bpy
import math
import random

SEED = 3
random.seed(SEED)
root = bpy.data.objects.new("Mushrooms", None)
bpy.context.scene.collection.objects.link(root)


def lathe(name, profile, steps=48):
    verts = [(x, 0.0, z) for x, z in profile]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [(i, i + 1) for i in range(len(verts) - 1)], [])
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new("Lathe", "SCREW")
    m.axis, m.angle, m.steps, m.render_steps = "Z", math.radians(360), steps, steps
    m.use_merge_vertices = True
    m.merge_threshold = 0.0001         # default 1 cm merges points of small objects
    m.use_normal_calculate = True
    o.modifiers.new("Smooth", "SUBSURF").levels = 1
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    for mod in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.shade_smooth()
    o.select_set(False)
    o.parent = root
    return o


def make_mushroom(tag, s, x, y, bend):
    stem_h, cap_r = 0.12 * s, 0.07 * s
    stem = lathe(f"Mushroom_Stem_{tag}", [(0, 0), (0.028 * s, 0), (0.03 * s, 0.012 * s), (0.02 * s, 0.035 * s),
                                          (0.016 * s, 0.08 * s), (0.015 * s, stem_h), (0, stem_h)])
    for v in stem.data.vertices:
        v.co.x += bend * (v.co.z / stem_h) ** 2
    stem.location = (x, y, 0)
    top_x = x + bend
    lathe(f"Mushroom_Ring_{tag}", [(0.0155 * s, 0.092 * s), (0.024 * s, 0.08 * s), (0.026 * s, 0.077 * s),
                                    (0.017 * s, 0.084 * s)]).location = (x + bend * 0.45, y, 0)
    # Cap: underside from the stem out to the rim, then the dome back to the axis.
    dome = lambda r: stem_h + 0.012 * s + 0.045 * s * math.cos(min(r / cap_r, 1) * math.pi / 2) ** 0.8
    prof = [(0.0, stem_h - 0.004 * s), (0.016 * s, stem_h - 0.002 * s), (cap_r * 0.95, stem_h + 0.006 * s),
            (cap_r, stem_h + 0.012 * s)]
    prof += [(cap_r * (1 - k / 8), dome(cap_r * (1 - k / 8))) for k in range(1, 9)]
    cap = lathe(f"Mushroom_Cap_{tag}", prof)
    cap.location = (top_x, y, 0)
    # Gills under the cap.
    for g in range(24):
        a = g * 2 * math.pi / 24
        r_in, r_out = 0.018 * s, cap_r * 0.85        # stay inside the cap rim so gills are hidden
        r_mid = (r_in + r_out) / 2
        bpy.ops.mesh.primitive_cube_add(size=1, location=(top_x + math.cos(a) * r_mid, y + math.sin(a) * r_mid,
                                                          stem_h + 0.006 * s))
        gill = bpy.context.active_object
        gill.name = f"Mushroom_Gill_{tag}_{g}"
        gill.dimensions = (r_out - r_in, 0.0015 * s, 0.006 * s)
        gill.rotation_euler.z = a
        gill.parent = root
    # Spots on the dome surface.
    for k in range(random.randint(6, 10)):
        r = random.uniform(0.1, 0.8) * cap_r
        a = random.uniform(0, 2 * math.pi)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=6, radius=0.007 * s,
                                             location=(top_x + math.cos(a) * r, y + math.sin(a) * r, dome(r)))
        spot = bpy.context.active_object
        spot.name = f"Mushroom_Spot_{tag}_{k}"
        spot.scale = (1, 1, 0.4)
        bpy.ops.object.shade_smooth()
        spot.parent = root


make_mushroom("A", 1.0, 0.0, 0.0, 0.01)
make_mushroom("B", 0.7, 0.09, 0.05, 0.02)
make_mushroom("C", 0.5, -0.09, -0.06, -0.015)

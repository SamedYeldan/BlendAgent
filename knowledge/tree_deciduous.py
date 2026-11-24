"""TITLE: Deciduous tree (oak-like) with tapered bent trunk, branches and noisy leaf clumps
TAGS: tree, oak, deciduous, nature, foliage, leaves, trunk, branches, noise, organic, seed, variation, game asset
NOTES: Game-asset conventions: all parts are parented to an Empty named after the asset at (0, 0, 0),
so the asset's origin is the centre of its base and it sits on z = 0. The trunk is a tapered cone whose
vertices are pushed sideways more the higher they are (a gentle bend). Leaf clumps are icospheres whose
vertices are pushed along their normals by mathutils.noise (organic blobby shape). SEED changes the
random numbers, so the same script makes a different tree every time SEED changes. Every clump overlaps
a branch or the trunk top so nothing floats.
"""
import bpy
import math
import random
from mathutils import Vector, noise

SEED = 3
random.seed(SEED)


def noisy(obj, amp, freq, seed):
    """Organic look: move every vertex along its normal by 3D Perlin noise."""
    off = Vector((seed * 13.1, seed * 7.7, seed * 3.3))
    for v in obj.data.vertices:
        v.co += v.normal * noise.noise(v.co * freq + off) * amp


def smooth(obj):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()
    obj.select_set(False)


root = bpy.data.objects.new("Tree", None)          # Empty = asset origin at the base centre
bpy.context.scene.collection.objects.link(root)

TRUNK_H = random.uniform(2.4, 3.0)
bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.18, radius2=0.09, depth=TRUNK_H,
                                location=(0, 0, TRUNK_H / 2))
trunk = bpy.context.active_object
trunk.name = "Tree_Trunk"
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.subdivide(number_cuts=6)
bpy.ops.object.mode_set(mode="OBJECT")
bend = Vector((random.uniform(-0.25, 0.25), random.uniform(-0.25, 0.25), 0))
for v in trunk.data.vertices:
    t = (v.co.z + TRUNK_H / 2) / TRUNK_H            # 0 at the bottom, 1 at the top
    v.co += bend * (t ** 2)
noisy(trunk, 0.02, 4.0, SEED)
smooth(trunk)
trunk.parent = root
top = Vector((bend.x, bend.y, TRUNK_H))

# Branches: thin cylinders leaving the upper trunk at an angle; remember their tips.
tips = [top]
for i in range(4):
    ang = i * math.pi / 2 + random.uniform(-0.4, 0.4)
    length = random.uniform(0.7, 1.1)
    start = Vector((bend.x * 0.6, bend.y * 0.6, TRUNK_H * random.uniform(0.6, 0.8)))
    direction = Vector((math.cos(ang), math.sin(ang), 0.9)).normalized()
    mid = start + direction * length / 2
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.045, depth=length, location=mid)
    br = bpy.context.active_object
    br.name = f"Tree_Branch_{i}"
    br.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
    smooth(br)
    br.parent = root
    tips.append(start + direction * length)

# Leaf clumps at the trunk top and every branch tip.
for i, tip in enumerate(tips):
    r = random.uniform(0.55, 0.8) if i else 0.9
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=r, location=tip + Vector((0, 0, r * 0.3)))
    leaf = bpy.context.active_object
    leaf.name = f"Tree_Leaves_{i}"
    leaf.scale = (1.0, 1.0, random.uniform(0.75, 0.9))
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    noisy(leaf, r * 0.25, 2.2 / r, SEED + i)
    smooth(leaf)
    leaf.parent = root

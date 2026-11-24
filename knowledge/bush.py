"""TITLE: Bush / shrub from overlapping noisy blobs resting on the ground
TAGS: bush, shrub, hedge, foliage, plant, nature, blobs, cluster, noise, seed, variation, game asset
NOTES: A bush is a cluster of 4-7 noisy icospheres. Each blob is placed so its bottom is at or slightly
below z = 0 and it overlaps at least one neighbour (positions on a small ring around the centre), giving
one connected organic mass. Parent everything to an Empty at the origin. For a hedge, repeat along X.
"""
import bpy
import math
import random
from mathutils import Vector, noise

SEED = 5
random.seed(SEED)
root = bpy.data.objects.new("Bush", None)
bpy.context.scene.collection.objects.link(root)

n = random.randint(4, 7)
for i in range(n):
    r = random.uniform(0.25, 0.4)
    ang = i / n * 2 * math.pi
    d = 0.0 if i == 0 else random.uniform(0.2, 0.35)
    loc = Vector((math.cos(ang) * d, math.sin(ang) * d, r * 0.85 if i else r * 1.1))
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=r, location=loc)
    blob = bpy.context.active_object
    blob.name = f"Bush_Blob_{i}"
    off = Vector((SEED + i * 3.0, i * 1.3, SEED * 0.7))
    for v in blob.data.vertices:
        v.co += v.normal * noise.noise(v.co * (3.0 / r) + off) * r * 0.2
    for v in blob.data.vertices:                    # nothing below the ground
        if v.co.z + loc.z < 0:
            v.co.z = -loc.z
    bpy.context.view_layer.objects.active = blob
    blob.select_set(True)
    bpy.ops.object.shade_smooth()
    blob.select_set(False)
    blob.parent = root

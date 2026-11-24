"""TITLE: Trimmed garden hedge: leafy blobs packed into a box shape and clipped flat like a pruned shrub
TAGS: hedge, hedgerow, garden hedge, shrub wall, boxwood, privet, topiary, garden, park, bush, noise, clipping, join, nature, game asset
NOTES: A hedge = many overlapping noisy icospheres (leaf clumps) laid out on a grid along the length and
height, then every vertex is CLIPPED to the hedge box (|y| <= WIDTH/2, z <= H, z >= 0) so the sides
and top become flat-ish trimmed faces that still show leafy noise, and finally all blobs are joined
into one object. For a wild (untrimmed) hedge, skip the clipping. Change LENGTH for longer runs.
"""
import bpy
import math

def asset_root(name):
    """Empty at the origin = asset pivot at the base centre; parent every part to it."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    return root


import random
from mathutils import Vector, noise
random.seed(4)
LENGTH, WIDTH, H, R = 3.0, 0.7, 1.2, 0.26
root = asset_root("Hedge")
blobs = []
nx, nz = int(LENGTH / R) + 2, 5
for i in range(nx):
    for j in range(nz):
        x = -LENGTH / 2 + R * 0.7 + i * (LENGTH - 1.4 * R) / (nx - 1)
        z = R * 0.6 + j * (H - R * 1.1) / (nz - 1)
        x += random.uniform(-0.12, 0.12)          # jitter breaks the brick-like grid
        z += random.uniform(-0.08, 0.08)
        y = random.choice((-1, 1)) * random.uniform(0.0, 0.15)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=R * random.uniform(0.85, 1.2), location=(x, y, z))
        b = bpy.context.active_object
        off = Vector((i * 1.3, j * 2.1, 0.7))
        for v in b.data.vertices:
            v.co += v.normal * (noise.noise(v.co * 7 + off) * 0.07 + noise.noise(v.co * 30 + off) * 0.025)
            w = b.location + v.co
            w.y = max(-WIDTH / 2, min(WIDTH / 2, w.y + noise.noise(w * 25) * 0.015))
            w.z = max(0.0, min(H + noise.noise(w * 25) * 0.015, w.z))
            w.x = max(-LENGTH / 2, min(LENGTH / 2, w.x))
            v.co = w - b.location
        blobs.append(b)
bpy.ops.object.select_all(action="DESELECT")
for b in blobs:
    b.select_set(True)
bpy.context.view_layer.objects.active = blobs[0]
bpy.ops.object.join()
hedge = bpy.context.active_object
hedge.name = "Hedge_Body"
bpy.ops.object.shade_smooth()
hedge.parent = root

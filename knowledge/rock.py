"""TITLE: Natural rock / boulder with noise displacement and a flat base
TAGS: rock, stone, boulder, pebble, cliff, nature, noise, organic, displacement, seed, variation, game asset
NOTES: Start from an icosphere (even triangles, no poles), squash it with a non-uniform scale, push
vertices along their normals with two octaves of mathutils.noise (big lumps + small detail), then cut the
bottom flat by clamping z below 0 to 0 so the rock rests on the ground. The mesh origin is moved to the
base centre. Change SEED for a different rock; scale the SIZE for pebble vs boulder.
"""
import bpy
import random
from mathutils import Vector, noise

SEED = 11
SIZE = 0.8                       # metres across, roughly
random.seed(SEED)

bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=SIZE / 2, location=(0, 0, 0))
rock = bpy.context.active_object
rock.name = "Rock"
rock.scale = (random.uniform(0.9, 1.3), random.uniform(0.7, 1.0), random.uniform(0.5, 0.8))
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

off = Vector((SEED * 1.7, SEED * 3.1, SEED * 5.3))
for v in rock.data.vertices:
    n = v.co.normalized()
    big = noise.noise(v.co * (2.0 / SIZE) + off) * 0.18 * SIZE
    small = noise.noise(v.co * (8.0 / SIZE) + off) * 0.04 * SIZE
    v.co += n * (big + small)

# Sit on the ground: lift so the lowest point is at the bottom cut, then flatten the base.
min_z = min(v.co.z for v in rock.data.vertices)
cut = min_z + 0.15 * SIZE * 0.6
for v in rock.data.vertices:
    v.co.z = max(v.co.z, cut) - cut              # base becomes flat at z = 0
bpy.context.view_layer.objects.active = rock
rock.select_set(True)
bpy.ops.object.shade_smooth_by_angle()

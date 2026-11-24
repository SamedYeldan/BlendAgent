"""TITLE: Natural rock / boulder with sharp planar facets (random plane cuts) and a flat base
TAGS: rock, stone, boulder, cliff, pebble, nature, bmesh, bisect, facets, chiselled, noise, organic, seed, variation, game asset
NOTES: Real rocks have big flat broken faces with sharp edges, not a smooth blob. Recipe with bmesh:
1) icosphere, random non-uniform scale and noise along normals (lumpy base shape);
2) slice it with 8-12 random planes (bmesh.ops.bisect_plane with clear_outer=True) close to the surface
   and fill each hole (bmesh.ops.holes_fill): every cut leaves a large flat facet with a sharp edge;
3) a last horizontal cut at the bottom gives the flat base at z = 0;
4) shade_smooth_by_angle keeps facet edges sharp but softens the lumpy parts.
Change SEED for a different rock; SIZE is roughly the width in metres (pebble 0.1, boulder 1-2).
"""
import bpy
import bmesh
import math
import random
from mathutils import Vector, noise

SEED = 11
SIZE = 1.0
random.seed(SEED)

bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=SIZE / 2, location=(0, 0, 0))
rock = bpy.context.active_object
rock.name = "Rock"

bm = bmesh.new()
bm.from_mesh(rock.data)
sx, sy, sz = random.uniform(1.0, 1.4), random.uniform(0.8, 1.1), random.uniform(0.6, 0.85)
off = Vector((SEED * 3.1, SEED * 1.7, SEED * 2.3))
for v in bm.verts:
    v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
    v.co += v.co.normalized() * noise.noise(v.co * (3 / SIZE) + off) * SIZE * 0.08


def cut(point, normal):
    """Remove everything on the +normal side of the plane and cap the hole with a flat face."""
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=point, plane_no=normal, clear_outer=True)
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)


for i in range(random.randint(8, 12)):
    n = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-0.3, 1))).normalized()
    reach = max((v.co.dot(n) for v in bm.verts))
    cut(n * reach * random.uniform(0.7, 0.88), n)

min_z = min(v.co.z for v in bm.verts)
cut(Vector((0, 0, min_z + 0.1 * SIZE)), Vector((0, 0, -1)))     # flat bottom
base = min(v.co.z for v in bm.verts)
for v in bm.verts:
    v.co.z -= base                                               # rest on z = 0
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(rock.data)
bm.free()

bpy.context.view_layer.objects.active = rock
rock.select_set(True)
bpy.ops.object.shade_smooth_by_angle(angle=math.radians(28))

"""TITLE: Deciduous tree (oak / maple) with recursively branching tapered trunk and leaf clusters
TAGS: tree, oak, maple, deciduous, nature, foliage, leaves, canopy, trunk, branches, recursive, curve, taper, noise, seed, game asset
NOTES: Trunk and branches are ONE curve object with many splines. Each spline is a bezier through a few
points with a per-point radius (bp.radius) and curve.bevel_depth = 1, so branches taper smoothly and are
thick at the base (root flare). grow() is recursive: each branch spawns 2-3 thinner, shorter children that
bend upwards and outwards with random angles; the branch tips of the last level carry leaf clusters
(several small flattened noisy icospheres), which gives a fuller, more natural canopy than a few big blobs.
Change SEED for a different tree. All parts are parented to an Empty at the base centre.
"""
import bpy
import math
import random
from mathutils import Vector, Matrix, noise

SEED = 4
random.seed(SEED)

root = bpy.data.objects.new("Tree", None)
bpy.context.scene.collection.objects.link(root)

curve = bpy.data.curves.new("Tree_Wood", "CURVE")
curve.dimensions = "3D"
curve.bevel_depth = 1.0                # the real thickness comes from each point's radius
curve.bevel_resolution = 3
curve.use_fill_caps = True
tips = []


def add_spline(points, radii):
    sp = curve.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, co, r in zip(sp.bezier_points, points, radii):
        bp.co = co
        bp.radius = r
        bp.handle_left_type = bp.handle_right_type = "AUTO"


def rotate_towards(direction, max_angle):
    """Random direction within max_angle of `direction`, biased upwards."""
    axis = direction.orthogonal().normalized()
    axis.rotate(Matrix.Rotation(random.uniform(0, 2 * math.pi), 3, direction))
    d = direction.copy()
    d.rotate(Matrix.Rotation(random.uniform(0.4, 1.0) * max_angle, 3, axis))
    d.z += 0.25                                  # branches tend to grow up
    return d.normalized()


def grow(start, direction, length, radius, depth):
    n = 4
    points, radii = [start.copy()], [radius]
    p, d = start.copy(), direction.copy()
    for i in range(1, n):
        d = (d + Vector((random.uniform(-.25, .25), random.uniform(-.25, .25), random.uniform(-.05, .15)))).normalized()
        p = p + d * (length / (n - 1))
        points.append(p.copy())
        radii.append(radius * (1 - 0.45 * i / (n - 1)))
    add_spline(points, radii)
    if depth == 0:
        tips.append((p, d))
        return
    for k in range(random.randint(2, 3)):
        i = random.randint(1, n - 1)
        child_dir = rotate_towards(d, math.radians(random.uniform(30, 55)))
        grow(points[i], child_dir, length * random.uniform(0.55, 0.75), radii[i] * 0.6, depth - 1)


TRUNK_H = random.uniform(1.6, 2.0)
# Trunk with a root flare: thick first point, then the recursive crown starts at the trunk top.
add_spline([Vector((0, 0, 0.0)), Vector((0, 0, 0.3)), Vector((0.03, 0, TRUNK_H * 0.6)),
            Vector((0.05, 0.02, TRUNK_H))], [0.4, 0.27, 0.23, 0.2])
for k in range(4):
    ang = k * 2 * math.pi / 4 + random.uniform(-0.3, 0.3)
    d = Vector((math.cos(ang) * 0.8, math.sin(ang) * 0.8, 1.0)).normalized()
    grow(Vector((0.05, 0.02, TRUNK_H * random.uniform(0.85, 1.0))), d, random.uniform(1.2, 1.5), 0.15, depth=2)

wood = bpy.data.objects.new("Tree_Wood", curve)
bpy.context.scene.collection.objects.link(wood)
bpy.context.view_layer.objects.active = wood
wood.select_set(True)
bpy.ops.object.convert(target="MESH")
bpy.ops.object.shade_smooth()
wood.select_set(False)
wood.parent = root

# Leaf clusters: a few small flattened noisy blobs around every branch tip.
leaves = []
for t, (tip, d) in enumerate(tips):
    for j in range(3):
        r = random.uniform(0.35, 0.55)
        off = Vector((random.uniform(-.35, .35), random.uniform(-.35, .35), random.uniform(0, .3)))
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=r, location=tip + d * 0.1 + off)
        leaf = bpy.context.active_object
        leaf.scale = (1.0, 1.0, 0.7)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        seed_off = Vector((t * 1.7 + j, SEED * 0.3, j * 2.1))
        for v in leaf.data.vertices:
            v.co += v.normal * noise.noise(v.co * 5 + seed_off) * r * 0.25
        leaves.append(leaf)
# Join all leaf blobs into one object (fewer objects = easier to use as an asset).
bpy.ops.object.select_all(action="DESELECT")
for o in leaves:
    o.select_set(True)
bpy.context.view_layer.objects.active = leaves[0]
bpy.ops.object.join()
canopy = bpy.context.active_object
canopy.name = "Tree_Leaves"
bpy.ops.object.shade_smooth()
canopy.parent = root

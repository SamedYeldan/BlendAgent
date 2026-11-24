"""TITLE: Pine / fir tree with many drooping star-shaped needle tiers on a tapered trunk
TAGS: pine, fir, spruce, conifer, christmas tree, evergreen, tree, nature, cone, tiers, star, droop, seed, variation, game asset
NOTES: A conifer is a tapered trunk plus 6-9 overlapping tiers. Each tier is a cone with many vertices
whose bottom ring alternates between a long and a short radius (a star = branch tips) and whose long
tips are pulled down (drooping branches). Tiers get smaller towards the top and each one overlaps the
one below, so nothing floats. Small random rotations and size jitter per tier make it look natural.
All parts parented to an Empty at the base centre; change SEED for variation.
"""
import bpy
import math
import random

SEED = 7
random.seed(SEED)

root = bpy.data.objects.new("Pine_Tree", None)
bpy.context.scene.collection.objects.link(root)

H = random.uniform(4.0, 5.0)
bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=0.16, radius2=0.04, depth=H * 0.9, location=(0, 0, H * 0.45))
trunk = bpy.context.active_object
trunk.name = "Pine_Trunk"
bpy.ops.object.shade_smooth()
trunk.parent = root

TIERS = random.randint(7, 9)
z = H * 0.18                                   # first branches start above the visible trunk base
for i in range(TIERS):
    f = i / (TIERS - 1)                        # 0 bottom .. 1 top
    radius = (1.0 - 0.85 * f) * H * 0.24 * random.uniform(0.9, 1.1)
    depth = radius * 1.1 + 0.15
    points = 20
    bpy.ops.mesh.primitive_cone_add(vertices=points, radius1=radius, radius2=0.0, depth=depth,
                                    location=(0, 0, z + depth / 2))
    tier = bpy.context.active_object
    tier.name = f"Pine_Tier_{i}"
    ring = [v for v in tier.data.vertices if v.co.z < -depth / 2 + 1e-4 and v.co.xy.length > 1e-4]
    ring.sort(key=lambda v: math.atan2(v.co.y, v.co.x))
    for k, v in enumerate(ring):
        long = k % 2 == 0
        s = random.uniform(1.0, 1.15) if long else random.uniform(0.55, 0.7)
        v.co.x *= s
        v.co.y *= s
        if long:
            v.co.z -= random.uniform(0.15, 0.3) * depth      # droop
    tier.rotation_euler.z = random.uniform(0, 2 * math.pi)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(50))
    tier.parent = root
    z += (H - H * 0.18) / TIERS * 0.95

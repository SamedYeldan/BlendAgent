"""TITLE: Pine / fir tree from stacked jagged cones on a thin trunk
TAGS: pine, fir, spruce, conifer, christmas tree, tree, nature, cone, stacked, seed, variation, game asset
NOTES: Conifers are a trunk cylinder plus 3-5 cones stacked upwards, each smaller than the one below
and overlapping it (bottom of each cone sits inside the cone below, so nothing floats). Few cone vertices
(10-12) plus small random offsets on the bottom ring make the needles look jagged. All parts are parented
to an Empty at the origin (base centre); SEED gives variation.
"""
import bpy
import random

SEED = 7
random.seed(SEED)

root = bpy.data.objects.new("Pine_Tree", None)
bpy.context.scene.collection.objects.link(root)

H = random.uniform(3.0, 4.5)
TRUNK_H = H * 0.3
bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.09, depth=TRUNK_H, location=(0, 0, TRUNK_H / 2))
trunk = bpy.context.active_object
trunk.name = "Pine_Trunk"
trunk.parent = root

layers = random.randint(3, 5)
z = TRUNK_H * 0.7
crown = H - z
for i in range(layers):
    frac = i / layers
    radius = (1.0 - frac * 0.75) * H * 0.25
    depth = crown / layers * 1.8
    bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=radius, radius2=0.0, depth=depth,
                                    location=(0, 0, z + depth / 2))
    cone = bpy.context.active_object
    cone.name = f"Pine_Layer_{i}"
    for v in cone.data.vertices:
        if v.co.z < 0:                                  # jag the bottom ring only
            v.co.x *= random.uniform(0.85, 1.1)
            v.co.y *= random.uniform(0.85, 1.1)
            v.co.z += random.uniform(-0.08, 0.04) * depth
    cone.rotation_euler.z = random.uniform(0, 6.28)
    cone.parent = root
    z += crown / layers * 0.85

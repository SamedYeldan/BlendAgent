"""TITLE: Garden stepping-stone path: irregular flat stones laid along a gentle curve
TAGS: stone path, stepping stones, pavers, flagstones, garden path, walkway, cobble, ground, curve, irregular, random, seed, game asset
NOTES: Stones are placed along a curve x(t), y(t) = (t * L - L/2, A * sin(t * pi * 1.5)) with even spacing.
Each stone is an irregular polygon: a cylinder with 7-9 vertices whose outer vertices get random
radius jitter, then a bevel to soften edges; random size and rotation per stone, thin and lying on
the ground (bottom at z = 0) so it can be dropped on terrain.
"""
import bpy
import math

def asset_root(name):
    """Empty at the origin = asset pivot at the base centre; parent every part to it."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    return root


import random
random.seed(12)
L, N, A = 4.0, 9, 0.5
root = asset_root("Stone_Path")
for i in range(N):
    t = i / (N - 1)
    x, y = t * L - L / 2, A * math.sin(t * math.pi * 1.5)
    r = random.uniform(0.18, 0.26)
    bpy.ops.mesh.primitive_cylinder_add(vertices=random.randint(7, 9), radius=r, depth=0.05, location=(x, y, 0.025))
    st = bpy.context.active_object
    st.name = f"Stone_{i}"
    for v in st.data.vertices:
        k = random.uniform(0.8, 1.15)
        v.co.x *= k
        v.co.y *= k
    st.rotation_euler.z = random.uniform(0, math.pi)
    m = st.modifiers.new("Soft", "BEVEL")
    m.width, m.segments = 0.012, 2
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    st.parent = root

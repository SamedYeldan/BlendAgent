"""TITLE: Campfire: ring of stones, crossed logs in a teepee and flame shapes
TAGS: campfire, bonfire, fire, fire pit, camp, logs, stones, flames, teepee, camping, outdoor, circular arrangement, radial, game asset
NOTES: Circular arrangement: N stones at angle i * 2*pi/N on a ring of radius R, each an irregular squashed
icosphere with random scale, resting on the ground. Logs lean inward in a teepee: each is a cylinder
whose centre is placed halfway between its foot on the ground (on a small circle) and the apex above
the centre, and rotated with (apex - foot).to_track_quat("Z", "Y"). Flames are stretched, pointed
spheres (top vertices pulled up) of different heights in the middle.
"""
import bpy
import math

def asset_root(name):
    """Empty at the origin = asset pivot at the base centre; parent every part to it."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    return root


def cyl(name, radius, depth, center, rot=(0, 0, 0), verts=32, parent=None, radius2=None):
    """Cylinder (or cone/taper when radius2 is given) centred at `center`, smooth by angle."""
    if radius2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=center, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=radius, radius2=radius2, depth=depth,
                                        location=center, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    if parent:
        o.parent = parent
    return o


def sphere(name, center, scale, rot=(0, 0, 0), segs=24, parent=None):
    """UV sphere of radius 1 scaled to `scale` (half sizes) - good for blobs, petals, leaves, cushions."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=segs // 2, radius=1, location=center, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.object.shade_smooth()
    if parent:
        o.parent = parent
    return o


import random
from mathutils import Vector
random.seed(3)
R, N = 0.45, 11
root = asset_root("Campfire")
for i in range(N):
    a = i * 2 * math.pi / N
    s = random.uniform(0.07, 0.1)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1, location=(math.cos(a) * R, math.sin(a) * R, s * 0.6))
    st = bpy.context.active_object
    st.name = f"Campfire_Stone_{i}"
    st.scale = (s * random.uniform(1.0, 1.4), s, s * 0.65)
    st.rotation_euler.z = a + random.uniform(-0.3, 0.3)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    st.parent = root
apex = Vector((0, 0, 0.45))
for i in range(5):
    a = i * 2 * math.pi / 5 + 0.3
    foot = Vector((math.cos(a) * 0.28, math.sin(a) * 0.28, 0.04))
    d = apex - foot
    log = cyl(f"Campfire_Log_{i}", 0.04, d.length, (foot + apex) / 2, verts=12, parent=root)
    log.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
for k, (x, y, h) in enumerate([(0, 0, 0.35), (0.06, 0.03, 0.25), (-0.05, -0.04, 0.22), (0.02, -0.07, 0.18)]):
    fl = sphere(f"Campfire_Flame_{k}", (x, y, 0.08 + h * 0.4), (0.07, 0.07, h * 0.45), segs=16, parent=root)
    for v in fl.data.vertices:
        if v.co.z > 0:
            f = v.co.z / (h * 0.45)
            v.co.x *= 1 - 0.8 * f
            v.co.y *= 1 - 0.8 * f
            v.co.z *= 1 + 0.5 * f

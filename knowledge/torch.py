"""TITLE: Hand / wall torch: tapered wooden handle, wrapped cloth head and flames
TAGS: torch, wall torch, medieval torch, fire, flame, sconce, dungeon, castle, rpg, light, game prop, game asset
NOTES: Handle: a tapered cone (thin end down). Cloth wrap: a few tori around the top of the handle with
small random scale differences. Flames: 3 pointed blobs (spheres whose upper vertices are pulled up
and inwards: x,y *= 1 - f, z *= 1 + f) of different heights rising from the wrap. Built standing
upright on its bottom tip (z = 0); for a wall torch rotate around X about 20 deg and add a bracket.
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


root = asset_root("Torch")
L = 0.5
cyl("Torch_Handle", 0.015, L, (0, 0, L / 2), radius2=0.028, verts=12, parent=root)
for k in range(4):
    bpy.ops.mesh.primitive_torus_add(major_radius=0.03, minor_radius=0.012, location=(0, 0, L - 0.07 + k * 0.022),
                                     rotation=(math.radians(8 * (k % 2) - 4), 0, 0))
    w = bpy.context.active_object
    w.name = f"Torch_Wrap_{k}"
    bpy.ops.object.shade_smooth()
    w.parent = root
for k, (x, y, h) in enumerate([(0, 0, 0.18), (0.015, 0.01, 0.12), (-0.014, -0.008, 0.1)]):
    fl = sphere(f"Torch_Flame_{k}", (x, y, L + 0.02 + h * 0.35), (0.035, 0.035, h * 0.45), segs=16, parent=root)
    for v in fl.data.vertices:
        if v.co.z > 0:
            f = v.co.z / (h * 0.45)
            v.co.x *= 1 - 0.85 * f
            v.co.y *= 1 - 0.85 * f
            v.co.z *= 1 + 0.6 * f

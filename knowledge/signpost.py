"""TITLE: Wooden direction signpost with a post and arrow-shaped boards pointing different ways
TAGS: signpost, sign, direction sign, road sign, wooden sign, arrow, fingerpost, board, village, crossroads, rpg, game, from_pydata, game asset
NOTES: Arrow boards are custom flat shapes: a 2D outline (rectangle with a pointed end) extruded to a
thickness with from_pydata (front ring + back ring + side quads). Each board is mounted on the post
at a different height and rotated around Z to point in a different direction; one end overlaps the
post. A small pyramid cap (4-sided cone) tops the post.
"""
import bpy
import math

def asset_root(name):
    """Empty at the origin = asset pivot at the base centre; parent every part to it."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    return root


def box(name, size, center, bevel=0.0, rot=(0, 0, 0), parent=None):
    """Exact-size box (1 m cube + dimensions, scale applied) with optional rounded edges."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=center, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        m = o.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, 3, "ANGLE"
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    if parent:
        o.parent = parent
    return o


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


import random
random.seed(1)
root = asset_root("Signpost")
POST_H = 2.0
box("Signpost_Post", (0.1, 0.1, POST_H), (0, 0, POST_H / 2), bevel=0.01, parent=root)
cyl("Signpost_Cap", 0.1, 0.08, (0, 0, POST_H + 0.04), radius2=0.0, verts=4, rot=(0, 0, math.radians(45)), parent=root)
L, Hb, T = 0.75, 0.16, 0.03
outline = [(-0.05, -Hb / 2), (L - 0.12, -Hb / 2), (L, 0.0), (L - 0.12, Hb / 2), (-0.05, Hb / 2)]
for k, (z, ang) in enumerate([(1.75, 20), (1.5, 160), (1.27, -60)]):
    n = len(outline)
    verts = [(x, -T / 2, y) for x, y in outline] + [(x, T / 2, y) for x, y in outline]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    me = bpy.data.meshes.new(f"Signpost_Board_{k}")
    me.from_pydata(verts, [], faces)
    me.update()
    b = bpy.data.objects.new(f"Signpost_Board_{k}", me)
    bpy.context.scene.collection.objects.link(b)
    b.location = (0, 0, z)
    b.rotation_euler.z = math.radians(ang)
    b.parent = root

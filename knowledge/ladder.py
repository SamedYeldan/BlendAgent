"""TITLE: Wooden ladder leaning at an angle: two rails and evenly spaced rungs
TAGS: ladder, step ladder, wooden ladder, rungs, rails, climbing, construction, farm, barn, repeat, lean, rotation, game asset
NOTES: Build the ladder upright first (rails along Z, rungs as horizontal cylinders rotated 90 deg around
Y, evenly spaced by a fixed pitch), parent everything to an Empty at the foot, then tilt the Empty
around X (about 15 deg) so the whole ladder leans back (+Y) as if against a wall; the rail feet stay
on z = 0.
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


H, W, PITCH = 3.0, 0.45, 0.3
root = asset_root("Ladder")
for s in (-1, 1):
    box(f"Ladder_Rail_{s}", (0.05, 0.07, H), (s * W / 2, 0, H / 2), bevel=0.006, parent=root)
n = int((H - 0.2) / PITCH)
for i in range(n):
    cyl(f"Ladder_Rung_{i}", 0.018, W, (0, 0, 0.25 + i * PITCH), rot=(0, math.radians(90), 0), verts=12, parent=root)
root.rotation_euler.x = math.radians(-15)            # lean back towards +Y; foot stays at the origin

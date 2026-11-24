"""TITLE: Wooden treasure chest with curved lid, metal bands, corner caps and lock plate
TAGS: chest, treasure chest, trunk, loot box, crate, lid, metal bands, lock, pirate, fantasy, rpg, game, prop, game asset
NOTES: Box body plus a curved lid made from a half cylinder (cylinder rotated 90 deg around Y, vertices
with z below its axis removed by clamping them to the axis height) sitting on the body top. Metal
bands are thin slightly larger copies: boxes around the body and half-tori around the lid at fixed X
positions. A lock plate and keyhole sit on the front (-Y) where lid and body meet.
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


W, D, H = 0.8, 0.5, 0.42
root = asset_root("Treasure_Chest")
box("Chest_Body", (W, D, H), (0, 0, H / 2), bevel=0.01, parent=root)
lid = cyl("Chest_Lid", D / 2, W, (0, 0, H), rot=(0, math.radians(90), 0), verts=32, parent=root)
for v in lid.data.vertices:                       # local X is world -Z after the Y rotation
    if v.co.x > 0:
        v.co.x = 0.0                              # flatten the lower half: keep only the dome
for i, x in enumerate((-W / 2 + 0.1, 0, W / 2 - 0.1)):
    box(f"Chest_BandBody_{i}", (0.05, D + 0.012, H + 0.004), (x, 0, H / 2), parent=root)
    bpy.ops.mesh.primitive_torus_add(major_radius=D / 2 + 0.004, minor_radius=0.008, major_segments=32,
                                     location=(x, 0, H), rotation=(0, math.radians(90), 0))
    band = bpy.context.active_object
    band.name = f"Chest_BandLid_{i}"
    for v in band.data.vertices:
        if v.co.x > 0.0:
            v.co.x = 0.0
    band.parent = root
box("Chest_LockPlate", (0.1, 0.02, 0.14), (0, -D / 2 - 0.01, H - 0.02), bevel=0.005, parent=root)
box("Chest_Keyhole", (0.015, 0.01, 0.035), (0, -D / 2 - 0.022, H - 0.04), parent=root)

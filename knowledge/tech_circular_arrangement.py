"""TITLE: TECHNIQUE: arrange objects evenly in a circle facing the centre (round table with chairs)
TAGS: technique, circular arrangement, radial array, around a circle, facing centre, polar, angle, ring, round table, chairs, place around, pillars, gazebo
NOTES: To place N objects evenly around a centre: angle a_i = i * 2*pi / N, position = (cos a * R, sin a *
R, z). To make each object FACE the centre, rotate it around Z by a - pi/2 (if its front is -Y):
that turns the local -Y axis into (-cos a, -sin a), which points from the object back to the centre.
Here: a round pedestal table with N chairs whose fronts (-Y in their own frame) face the table. The
same pattern is used for pillars around a gazebo, stones around a campfire, petals around a flower,
spokes in a wheel.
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


N, R = 6, 0.85
root = asset_root("Round_Table_Set")
cyl("Table_Foot", 0.3, 0.03, (0, 0, 0.015), parent=root)
cyl("Table_Column", 0.06, 0.7, (0, 0, 0.38), parent=root)
cyl("Table_Top", 0.6, 0.04, (0, 0, 0.75), verts=64, parent=root)


def make_chair(i, a):
    chair = bpy.data.objects.new(f"Chair_{i}", None)       # each chair is its own little asset
    bpy.context.scene.collection.objects.link(chair)
    chair.parent = root
    box(f"Chair_{i}_Seat", (0.42, 0.42, 0.04), (0, 0, 0.45), bevel=0.01, parent=chair)
    for sx, sy in [(-1, -1), (1, -1), (-1, 1), (1, 1)]:
        h = 0.43 if sy < 0 else 0.9
        box(f"Chair_{i}_Leg_{sx}_{sy}", (0.035, 0.035, h), (sx * 0.18, sy * 0.18, h / 2), parent=chair)
    box(f"Chair_{i}_Back", (0.36, 0.02, 0.25), (0, 0.18, 0.75), parent=chair)
    chair.location = (math.cos(a) * R, math.sin(a) * R, 0)
    chair.rotation_euler.z = a - math.pi / 2               # local -Y (front) -> (-cos a, -sin a): towards the centre


for i in range(N):
    make_chair(i, i * 2 * math.pi / N)

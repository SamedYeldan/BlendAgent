"""TITLE: Office swivel chair with five-star wheeled base, gas lift, padded seat, backrest and armrests
TAGS: office chair, desk chair, swivel chair, computer chair, gaming chair, wheels, casters, five star base, gas lift, armrests, office, radial, household, game asset
NOTES: Radial base: 5 legs at angle a = i * 72 deg, each a box from the centre outwards rotated around Z,
with a caster wheel (small cylinder rotated 90 deg around X, then around Z with the leg) under its
end; the wheels touch z = 0. A gas-lift cylinder rises from the hub to the seat. Seat and backrest
are softened bevelled boxes; the backrest tilts back (rotation around X) and is held by a support
bar; armrests are L shapes (post + pad) on both sides. Front faces -Y.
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


def soften(o, levels=2):
    """Puffy look (cushions, mattresses, bags): subdivision surface applied on a bevelled box."""
    m = o.modifiers.new("Soft", "SUBSURF")
    m.levels = levels
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth()
    return o


root = asset_root("Office_Chair")
WR = 0.03
hub_z = 2 * WR + 0.04
cyl("Chair_Hub", 0.04, 0.05, (0, 0, hub_z), parent=root)
for i in range(5):
    a = i * 2 * math.pi / 5
    c, s = math.cos(a), math.sin(a)
    box(f"Chair_BaseLeg_{i}", (0.3, 0.04, 0.03), (c * 0.15, s * 0.15, hub_z - 0.01), bevel=0.008, rot=(0, 0, a), parent=root)
    box(f"Chair_CasterFork_{i}", (0.025, 0.025, 0.05), (c * 0.28, s * 0.28, 2 * WR), parent=root)
    cyl(f"Chair_Wheel_{i}", WR, 0.025, (c * 0.28, s * 0.28, WR), rot=(math.radians(90), 0, a + math.pi / 2), verts=20, parent=root)
cyl("Chair_GasLift", 0.022, 0.32, (0, 0, hub_z + 0.16), verts=20, parent=root)
seat_z = hub_z + 0.32 + 0.04
seat = box("Chair_Seat", (0.5, 0.48, 0.08), (0, 0, seat_z), bevel=0.03)
soften(seat, 1)
seat.parent = root
box("Chair_BackSupport", (0.06, 0.03, 0.35), (0, 0.25, seat_z + 0.12), bevel=0.008, parent=root)
back = box("Chair_Backrest", (0.46, 0.07, 0.55), (0, 0.27, seat_z + 0.4), bevel=0.03, rot=(math.radians(-8), 0, 0))
soften(back, 1)
back.parent = root
for s in (-1, 1):
    box(f"Chair_ArmPost_{s}", (0.03, 0.04, 0.2), (s * 0.27, 0.02, seat_z + 0.1), bevel=0.006, parent=root)
    box(f"Chair_ArmPad_{s}", (0.06, 0.26, 0.03), (s * 0.27, 0.0, seat_z + 0.21), bevel=0.01, parent=root)

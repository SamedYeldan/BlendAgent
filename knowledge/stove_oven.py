"""TITLE: Kitchen stove with oven door, glass window, handle, control knobs and four burners
TAGS: stove, cooker, oven, range, hob, burners, knobs, kitchen, appliance, household, game asset
NOTES: Body box on the floor; the oven door is a thin box on the front (-Y) with an inset dark glass box
and a horizontal bar handle on two stand-offs. A control strip at the top front carries a row of
knob cylinders rotated 90 deg around X so they stick out of the front. The hob has four burners:
each a short cylinder plus a thinner cap, laid out in a 2x2 grid on the top surface.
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


W, D, H = 0.6, 0.6, 0.85
root = asset_root("Stove")
box("Stove_Body", (W, D, H), (0, 0, H / 2), bevel=0.01, parent=root)
front = -D / 2
box("Stove_OvenDoor", (W - 0.04, 0.03, 0.5), (0, front - 0.015, 0.33), bevel=0.008, parent=root)
box("Stove_OvenGlass", (W - 0.16, 0.005, 0.28), (0, front - 0.032, 0.32), parent=root)
box("Stove_Handle", (W - 0.12, 0.02, 0.02), (0, front - 0.07, 0.55), bevel=0.006, parent=root)
for s in (-1, 1):
    box(f"Stove_HandleMount_{s}", (0.02, 0.04, 0.02), (s * (W / 2 - 0.08), front - 0.045, 0.55), parent=root)
box("Stove_ControlStrip", (W, 0.04, 0.1), (0, front - 0.02, H - 0.07), bevel=0.006, parent=root)
for k in range(5):
    cyl(f"Stove_Knob_{k}", 0.018, 0.025, (-0.2 + k * 0.1, front - 0.05, H - 0.07),
        rot=(math.radians(90), 0, 0), parent=root)
for i, (bx, by) in enumerate([(-0.14, -0.13), (0.14, -0.13), (-0.14, 0.13), (0.14, 0.13)]):
    r = 0.07 if i % 3 == 0 else 0.055
    cyl(f"Stove_Burner_{i}", r, 0.012, (bx, by, H + 0.006), parent=root)
    cyl(f"Stove_BurnerCap_{i}", r * 0.45, 0.01, (bx, by, H + 0.017), parent=root)

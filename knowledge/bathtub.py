"""TITLE: Bathtub with hollow rounded basin, rim, feet and faucet
TAGS: bathtub, bath, tub, clawfoot, bathroom, basin, hollow, boolean, faucet, household, game asset
NOTES: The tub is a bevelled box with a big bevel (rounded corners) hollowed by a boolean DIFFERENCE with a
slightly smaller, also bevelled box that starts above the tub floor and pokes out of the top. Four
short tapered feet at the corners lift it off the floor; a curve-tube faucet stands at one end (+X)
and leans over the rim. Length along X.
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


def tube(name, points, radius, parent=None, cyclic=False):
    """Round pipe along a smooth bezier through `points`; radius may be a number or one value per point."""
    radii = radius if isinstance(radius, (list, tuple)) else [radius] * len(points)
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", 1.0, 4, True
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, co, r in zip(sp.bezier_points, points, radii):
        bp.co, bp.radius = co, r
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    sp.use_cyclic_u = cyclic
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.shade_smooth()
    o.select_set(False)
    if parent:
        o.parent = parent
    return o


L, W, H, FEET = 1.6, 0.75, 0.55, 0.1
root = asset_root("Bathtub")
tub = box("Bathtub_Body", (L, W, H), (0, 0, FEET + H / 2), bevel=0.12, parent=root)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, FEET + 0.08 + H / 2))
inner = bpy.context.active_object
inner.dimensions = (L - 0.1, W - 0.1, H)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
bm = inner.modifiers.new("Round", "BEVEL")
bm.width, bm.segments = 0.1, 4
bpy.ops.object.modifier_apply(modifier=bm.name)
m = tub.modifiers.new("Hollow", "BOOLEAN")
m.operation, m.object = "DIFFERENCE", inner
bpy.context.view_layer.objects.active = tub
bpy.ops.object.modifier_apply(modifier=m.name)
bpy.data.objects.remove(inner, do_unlink=True)
bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
for i, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
    cyl(f"Bathtub_Foot_{i}", 0.03, FEET + 0.02, (sx * (L / 2 - 0.15), sy * (W / 2 - 0.12), (FEET + 0.02) / 2),
        radius2=0.045, parent=root)
top = FEET + H
tube("Bathtub_Faucet", [(L / 2 + 0.02, 0, top - 0.1), (L / 2 + 0.03, 0, top + 0.15), (L / 2 - 0.1, 0, top + 0.18),
                        (L / 2 - 0.15, 0, top + 0.08)], 0.015, parent=root)

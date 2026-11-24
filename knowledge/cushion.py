"""TITLE: Square throw pillow / cushion with puffy body, pinched corners and piping edge
TAGS: cushion, pillow, throw pillow, sofa cushion, soft, fabric, puffy, subdivision, living room, bedroom, household, game asset
NOTES: A soft cushion: a box subdivided (bevel + SUBSURF via soften()) then shaped by moving vertices: the
thickness is scaled down towards the edges (z *= 1 - edge^2) so the middle is puffy and the edges
thin; corners are pulled slightly outwards. A torus-like piping is a curve tube around the border.
Lies flat on the floor; rotate around X to lean it against a sofa back.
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


def soften(o, levels=2):
    """Puffy look (cushions, mattresses, bags): subdivision surface applied on a bevelled box."""
    m = o.modifiers.new("Soft", "SUBSURF")
    m.levels = levels
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth()
    return o


S, T = 0.45, 0.16
root = asset_root("Cushion")
c = box("Cushion_Body", (S, S, T), (0, 0, T / 2), bevel=0.04)
soften(c, levels=3)
for v in c.data.vertices:
    ex = abs(v.co.x) / (S / 2)
    ey = abs(v.co.y) / (S / 2)
    edge = max(ex, ey)
    v.co.z = T / 2 + (v.co.z - T / 2) * (1 - 0.75 * edge ** 2)
    if ex > 0.8 and ey > 0.8:                     # pinched corners poke out
        v.co.x *= 1.06
        v.co.y *= 1.06
c.parent = root
# Piping along the square border: a POLY spline (straight segments, sharp corners), not bezier AUTO
# (AUTO handles on a closed 4-point loop would round it into a circle).
cu = bpy.data.curves.new("Cushion_Piping", "CURVE")
cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", 0.007, 3
sp = cu.splines.new("POLY")
border = [(S / 2, S / 2), (-S / 2, S / 2), (-S / 2, -S / 2), (S / 2, -S / 2)]
sp.points.add(len(border) - 1)
for p, (x, y) in zip(sp.points, border):
    p.co = (x * 0.97, y * 0.97, T / 2, 1.0)       # on the thin seam where top and bottom meet
sp.use_cyclic_u = True
pip = bpy.data.objects.new("Cushion_Piping", cu)
bpy.context.scene.collection.objects.link(pip)
bpy.context.view_layer.objects.active = pip
pip.select_set(True)
bpy.ops.object.convert(target="MESH")
pip.parent = root

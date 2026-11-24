"""TITLE: Kitchen sink cabinet with recessed basin, faucet and doors
TAGS: sink, kitchen sink, basin, faucet, tap, cabinet, countertop, kitchen, bathroom, boolean, household, game asset
NOTES: A cabinet box with a countertop slab; the basin is cut INTO the countertop with a boolean DIFFERENCE
(a smaller box from above), so it is a real hollow. The faucet is a curve tube that rises from the
back of the counter and arches over the basin, with a cylinder base and a small lever. Two cabinet
doors with bar handles on the front (-Y).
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


W, D, H, TOP_T = 0.8, 0.6, 0.86, 0.04
root = asset_root("Kitchen_Sink")
box("Sink_Cabinet", (W - 0.02, D - 0.04, H - TOP_T), (0, 0.01, (H - TOP_T) / 2), bevel=0.005, parent=root)
top = box("Sink_Countertop", (W, D, TOP_T), (0, 0, H - TOP_T / 2), bevel=0.006, parent=root)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.02, H - 0.1))
cutter = bpy.context.active_object
cutter.dimensions = (0.5, 0.38, 0.2)
m = top.modifiers.new("Basin", "BOOLEAN")
m.operation, m.object = "DIFFERENCE", cutter
bpy.context.view_layer.objects.active = top
bpy.ops.object.modifier_apply(modifier=m.name)
bpy.data.objects.remove(cutter, do_unlink=True)
box("Sink_Basin", (0.5, 0.38, 0.005), (0, -0.02, H - 0.18), parent=root)       # basin bottom
for s in (-1, 1):
    box(f"Sink_BasinWall_X{s}", (0.005, 0.38, 0.16), (s * 0.25, -0.02, H - 0.1), parent=root)
    box(f"Sink_BasinWall_Y{s}", (0.5, 0.005, 0.16), (0, -0.02 + s * 0.19, H - 0.1), parent=root)
cyl("Sink_FaucetBase", 0.025, 0.03, (0, 0.22, H + 0.015), parent=root)
tube("Sink_Faucet", [(0, 0.22, H + 0.02), (0, 0.22, H + 0.28), (0, 0.1, H + 0.3), (0, 0.02, H + 0.2)], 0.012, parent=root)
box("Sink_FaucetLever", (0.06, 0.015, 0.012), (0.045, 0.22, H + 0.06), parent=root)   # starts inside the faucet
for i, sx in enumerate((-1, 1)):
    box(f"Sink_Door_{i}", (W / 2 - 0.02, 0.02, H - TOP_T - 0.06), (sx * W / 4, -D / 2 + 0.02, (H - TOP_T) / 2),
        bevel=0.004, parent=root)
    box(f"Sink_DoorHandle_{i}", (0.015, 0.02, 0.12), (sx * 0.05, -D / 2, H - 0.2), bevel=0.004, parent=root)

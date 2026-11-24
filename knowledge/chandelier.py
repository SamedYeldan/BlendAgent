"""TITLE: Chandelier with ceiling chain, central body, curved arms in a circle and candle bulbs
TAGS: chandelier, ceiling light, pendant, candelabra, lighting, arms, candles, circular arrangement, radial, curve, living room, dining, household, game asset
NOTES: Radial (circular) arrangement: N arms at angle a = i * 2*pi/N; each arm is a curve tube that leaves
the central body, dips down and curls up at radius R, ending in a candle (cylinder) with a flame-
shaped bulb (stretched sphere). The body is a lathe profile hanging from a chain of small torus
links stacked in Z with alternating 90 deg rotations. Built standing on the floor for easy
placement: the lowest point is at z = 0 (move it up to the ceiling).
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


def lathe(name, profile, steps=48, thickness=0.0, parent=None, location=(0, 0, 0)):
    """Revolve (x, z) profile points around Z. thickness > 0 adds a SOLIDIFY wall (open hollow shapes)."""
    verts = [(x, 0.0, z) for x, z in profile]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [(i, i + 1) for i in range(len(verts) - 1)], [])
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new("Lathe", "SCREW")
    m.axis, m.angle, m.steps, m.render_steps = "Z", math.radians(360), steps, steps
    m.use_merge_vertices, m.merge_threshold = True, 0.0001
    m.use_normal_calculate = True
    if thickness:
        o.modifiers.new("Wall", "SOLIDIFY").thickness = thickness
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    for mod in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    o.select_set(False)
    o.location = location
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


N, R = 6, 0.32
root = asset_root("Chandelier")
body_z = 0.12
lathe("Chandelier_Body", [(0.0, 0.0), (0.05, 0.02), (0.07, 0.08), (0.04, 0.16), (0.02, 0.3), (0.0, 0.32)], parent=root)
for i in range(N):
    a = i * 2 * math.pi / N
    c, s = math.cos(a), math.sin(a)
    tube(f"Chandelier_Arm_{i}", [(c * 0.05, s * 0.05, body_z), (c * 0.2, s * 0.2, body_z - 0.06),
                                 (c * R, s * R, body_z + 0.02), (c * R, s * R, body_z + 0.06)], 0.008, parent=root)
    cyl(f"Chandelier_CandleCup_{i}", 0.025, 0.015, (c * R, s * R, body_z + 0.065), parent=root)
    cyl(f"Chandelier_Candle_{i}", 0.01, 0.08, (c * R, s * R, body_z + 0.11), verts=12, parent=root)
    sphere(f"Chandelier_Flame_{i}", (c * R, s * R, body_z + 0.165), (0.012, 0.012, 0.025), segs=12, parent=root)
for k in range(6):
    bpy.ops.mesh.primitive_torus_add(major_radius=0.02, minor_radius=0.004, location=(0, 0, 0.33 + k * 0.03),
                                     rotation=(math.radians(90), 0, math.radians(90 * (k % 2))))
    link = bpy.context.active_object
    link.name = f"Chandelier_ChainLink_{k}"
    link.parent = root

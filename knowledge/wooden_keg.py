"""TITLE: Wooden barrel / keg (fıçı) with bulging staves, iron hoops and a tap
TAGS: keg, wooden barrel, cask, fıçı, wine barrel, beer keg, staves, hoops, tavern, medieval, rpg, game prop, lathe, bulge, game asset
NOTES: The bulge comes from a lathe profile whose radius follows a sine: r(z) = R_end + (R_mid - R_end) *
sin(pi * z / H). Staves are suggested by thin curve tubes that follow r(z) on the surface, placed
around the circumference - a radial arrangement (angle i * 2*pi/N). Iron hoops are tori at the
radius r(z) for their height. A small tap (cylinder + handle box) sticks out of the front near the
bottom.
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


R_END, R_MID, H = 0.24, 0.29, 0.8
root = asset_root("Wooden_Keg")
r = lambda z: R_END + (R_MID - R_END) * math.sin(math.pi * z / H)
prof = [(0.0, 0.0)] + [(r(H * k / 16), H * k / 16) for k in range(17)] + [(0.0, H)]
lathe("Keg_Body", prof, steps=48, parent=root)
for k, z in enumerate((0.06, 0.22, H - 0.22, H - 0.06)):
    bpy.ops.mesh.primitive_torus_add(major_radius=r(z) + 0.004, minor_radius=0.012, major_segments=48,
                                     location=(0, 0, z))
    hoop = bpy.context.active_object
    hoop.name = f"Keg_Hoop_{k}"
    hoop.scale.z = 1.6
    bpy.ops.object.shade_smooth()
    hoop.parent = root
N = 20
for i in range(N):
    a = i * 2 * math.pi / N
    # stave seam follows the bulge: a thin tube through points on the barrel surface r(z)
    pts = [(math.cos(a) * r(z), math.sin(a) * r(z), z) for z in [0.02 + (H - 0.04) * k / 8 for k in range(9)]]
    tube(f"Keg_StaveSeam_{i}", pts, 0.0025, parent=root)
cyl("Keg_Tap", 0.018, 0.08, (0, -r(0.15) - 0.03, 0.15), rot=(math.radians(90), 0, 0), verts=16, parent=root)
box("Keg_TapHandle", (0.012, 0.012, 0.05), (0, -r(0.15) - 0.06, 0.18), parent=root)

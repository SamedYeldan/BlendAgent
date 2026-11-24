"""TITLE: Toilet with pedestal, bowl, seat, lid and cistern tank
TAGS: toilet, wc, lavatory, bathroom, bowl, seat, lid, cistern, tank, flush button, lathe, household, game asset
NOTES: The pedestal is a lathe profile (wide foot narrowing upwards), the bowl another lathe profile
(opening outward) stretched in Y with object scale so it is oval, and hollowed by SOLIDIFY on an
open profile. The seat is a flattened torus scaled to the same oval and resting on the bowl rim; the
lid is a thin flattened sphere/box on the seat. The cistern is a bevelled box at the back (+Y) with
a flush button cylinder on top. Front faces -Y.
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


root = asset_root("Toilet")
lathe("Toilet_Pedestal", [(0.0, 0.0), (0.13, 0.0), (0.12, 0.02), (0.09, 0.2), (0.1, 0.3), (0.0, 0.3)], parent=root)
bowl = lathe("Toilet_Bowl", [(0.0, 0.22), (0.08, 0.24), (0.17, 0.37), (0.18, 0.4)], thickness=0.012, parent=root)
bowl.scale = (1.0, 1.25, 1.0)
bpy.ops.mesh.primitive_torus_add(major_radius=0.165, minor_radius=0.02, location=(0, 0, 0.405))
seat = bpy.context.active_object
seat.name = "Toilet_Seat"
seat.scale = (1.0, 1.25, 0.45)
bpy.ops.object.shade_smooth()
seat.parent = root
lid = sphere("Toilet_Lid", (0, -0.01, 0.42), (0.18, 0.225, 0.012), parent=root)
box("Toilet_Cistern", (0.4, 0.17, 0.38), (0, 0.27, 0.4 + 0.19), bevel=0.02, parent=root)
box("Toilet_CisternLid", (0.42, 0.19, 0.03), (0, 0.27, 0.8), bevel=0.01, parent=root)
cyl("Toilet_FlushButton", 0.025, 0.012, (0, 0.27, 0.82), parent=root)

"""TITLE: Stone water well with round wall, wooden roof frame, crank axle, rope and bucket
TAGS: well, water well, wishing well, stone well, bucket, rope, crank, roof, village, medieval, farm, lathe, game asset
NOTES: The round stone wall is an open lathe ring (outer and inner radius, closed top) - i.e. a thick
hollow cylinder; stone rows are suggested by thin tori around it. Two posts stand on the wall rim, a
horizontal axle (cylinder rotated 90 deg around Y) between them with a crank handle, and a gabled
roof of two sloped boards on top. A rope (thin cylinder) hangs from the axle to a bucket (open lathe
+ SOLIDIFY).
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


R, WALL, H = 0.7, 0.18, 0.75
root = asset_root("Well")
lathe("Well_Wall", [(R - WALL, 0.0), (R, 0.0), (R, H), (R - WALL, H), (R - WALL, 0.0)], steps=40, parent=root)
for k in range(1, 4):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=0.015, location=(0, 0, k * H / 4))
    ring = bpy.context.active_object
    ring.name = f"Well_StoneRow_{k}"
    ring.parent = root
POST_H = 1.3
for s in (-1, 1):
    box(f"Well_Post_{s}", (0.1, 0.1, POST_H), (s * (R - WALL / 2), 0, H + POST_H / 2), bevel=0.01, parent=root)
axle_z = H + 0.8
cyl("Well_Axle", 0.05, 2 * R + 0.26, (0.1, 0, axle_z), rot=(0, math.radians(90), 0), verts=16, parent=root)
box("Well_CrankArm", (0.04, 0.04, 0.25), (R + 0.06, 0, axle_z - 0.1), parent=root)
cyl("Well_CrankGrip", 0.02, 0.15, (R + 0.12, 0, axle_z - 0.22), rot=(0, math.radians(90), 0), verts=12, parent=root)
cyl("Well_Rope", 0.01, 0.6, (0, -0.05, axle_z - 0.3), verts=8, parent=root)
lathe("Well_Bucket", [(0.0, 0.0), (0.1, 0.0), (0.12, 0.2)], thickness=0.008, parent=root, location=(0, -0.05, axle_z - 0.82))
top = H + POST_H
for s in (-1, 1):
    box(f"Well_Roof_{s}", (2 * R + 0.3, 0.75, 0.04), (0, s * 0.3, top + 0.2), bevel=0.01,
        rot=(-s * math.radians(35), 0, 0), parent=root)
box("Well_RoofBeam", (2 * R + 0.1, 0.1, 0.1), (0, 0, top + 0.02), parent=root)

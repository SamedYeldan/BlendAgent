"""TITLE: Frying pan / skillet with shallow flared hollow body and long handle
TAGS: frying pan, skillet, pan, wok, kitchen, cookware, handle, lathe, solidify, household, game asset
NOTES: A shallow flared open profile (flat bottom, wall leaning outwards) revolved and SOLIDIFIED: hollow
pan. The long handle is a slightly tapered, slightly upward-angled box (rotated around Y) whose
inner end overlaps the pan wall, with a hanging hole made by a boolean cylinder near its end. Handle
along +X.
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


R_BOT, R_TOP, H = 0.1, 0.13, 0.045
root = asset_root("Frying_Pan")
lathe("Pan_Body", [(0.0, 0.0), (R_BOT, 0.0), (R_BOT + 0.01, 0.008), (R_TOP, H)], thickness=-0.004, parent=root)
L = 0.2
ang = math.radians(12)
cx = R_TOP - 0.005 + math.cos(ang) * L / 2
cz = H - 0.012 + math.sin(ang) * L / 2
handle = box("Pan_Handle", (L, 0.03, 0.014), (cx, 0, cz), bevel=0.006, rot=(0, -ang, 0), parent=root)
bpy.ops.mesh.primitive_cylinder_add(radius=0.008, depth=0.1, location=(cx + math.cos(ang) * L * 0.38, 0,
                                                                    cz + math.sin(ang) * L * 0.38))
hole = bpy.context.active_object
m = handle.modifiers.new("Hole", "BOOLEAN")
m.operation, m.object = "DIFFERENCE", hole
bpy.context.view_layer.objects.active = handle
bpy.ops.object.modifier_apply(modifier=m.name)
bpy.data.objects.remove(hole, do_unlink=True)

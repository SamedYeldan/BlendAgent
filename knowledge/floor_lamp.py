"""TITLE: Floor lamp (standing lampshade / abajur) with round weighted base, thin pole and drum shade
TAGS: floor lamp, standing lamp, lampshade, abajur, reading lamp, drum shade, pole, living room, bedroom, lighting, lathe, household, game asset
NOTES: A tall version of the table lamp: lathe base (weighted disc), a thin pole with a small joint ring in
the middle, and an OPEN drum shade (lathe line + SOLIDIFY, hollow, open top and bottom) held above
the pole top; a bulb sphere sits inside the shade on the pole top so shade and pole are connected.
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


root = asset_root("Floor_Lamp")
lathe("FloorLamp_Base", [(0.0, 0.0), (0.16, 0.0), (0.16, 0.015), (0.12, 0.035), (0.0, 0.04)], parent=root)
cyl("FloorLamp_Pole", 0.012, 1.45, (0, 0, 0.04 + 0.725), verts=16, parent=root)
cyl("FloorLamp_Joint", 0.018, 0.04, (0, 0, 0.8), verts=16, parent=root)
sphere("FloorLamp_Bulb", (0, 0, 1.52), (0.035, 0.035, 0.045), parent=root)
lathe("FloorLamp_Shade", [(0.22, 1.38), (0.2, 1.68)], thickness=0.004, steps=64, parent=root)
for k in range(3):
    a = k * 2 * math.pi / 3
    box(f"FloorLamp_ShadeSpoke_{k}", (0.2, 0.006, 0.006), (math.cos(a) * 0.1, math.sin(a) * 0.1, 1.55),
        rot=(0, 0, a), parent=root)

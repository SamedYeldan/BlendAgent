"""TITLE: Articulated desk lamp with round base, two arm segments, joints and cone head
TAGS: desk lamp, task lamp, architect lamp, anglepoise, reading lamp, joints, arm, hinge, office, study, desk, lighting, household, game asset
NOTES: Chained parts: compute each joint position from the previous one with angles (p1 = p0 + L1 * (cos a1
* dir_x, sin a1)), then place each arm segment as a cylinder centred between its two joints and
rotated to point from one to the other (Vector.to_track_quat("Z", "Y")). Joints are small spheres/
cylinders; the head is an open cone (lathe + SOLIDIFY) aimed down and forward, attached at the last
joint.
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


from mathutils import Vector
root = asset_root("Desk_Lamp")
lathe("DeskLamp_Base", [(0.0, 0.0), (0.08, 0.0), (0.08, 0.012), (0.06, 0.025), (0.0, 0.03)], parent=root)
p0 = Vector((0, 0, 0.03))
p1 = p0 + Vector((math.cos(math.radians(70)), 0, math.sin(math.radians(70)))) * 0.3
p2 = p1 + Vector((math.cos(math.radians(-20)), 0, math.sin(math.radians(-20)))) * 0.28
for i, (a, b) in enumerate(((p0, p1), (p1, p2))):
    mid, d = (a + b) / 2, (b - a)
    seg = cyl(f"DeskLamp_Arm_{i}", 0.008, d.length, mid, verts=12, parent=root)
    seg.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
for i, p in enumerate((p0, p1, p2)):
    sphere(f"DeskLamp_Joint_{i}", p, (0.016, 0.016, 0.016), segs=16, parent=root)
head = lathe("DeskLamp_Head", [(0.012, 0.0), (0.03, -0.04), (0.07, -0.11)], thickness=0.003, parent=root)
head.location = p2
head.rotation_euler.y = math.radians(-35)

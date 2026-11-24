"""TITLE: Smooth coffee mug made by lathe (screw modifier) with a curved tube handle
TAGS: mug, cup, handle, lathe, screw, revolve, profile, curve, bevel, subdivision, smooth, hollow
NOTES: Round objects (mugs, vases, bottles, glasses, bowls) are best made by drawing the half
profile (outline from the centre axis outwards) as vertices in the XZ plane and revolving it 360 deg
around Z with a SCREW modifier; the profile includes the wall thickness so the mug is hollow.
The handle is a bezier CURVE in the XZ plane with bevel_depth (a round tube), converted to a mesh.
Subdivision surface + shade_smooth give a smooth look. Apply modifiers so the scene JSON is correct.
"""
import bpy
import math

H, R, WALL, BOTTOM = 0.10, 0.04, 0.005, 0.008


def apply_all(obj):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for m in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    obj.select_set(False)


# Half profile (x = distance from axis, z = height), going outside-up then inside-down.
profile = [(0.0, 0.0), (R - 0.004, 0.0), (R, 0.004), (R, H), (R - WALL, H),
           (R - WALL, BOTTOM), (0.0, BOTTOM)]
verts = [(x, 0.0, z) for x, z in profile]
edges = [(i, i + 1) for i in range(len(verts) - 1)]
mesh = bpy.data.meshes.new("Mug_Body")
mesh.from_pydata(verts, edges, [])
body = bpy.data.objects.new("Mug_Body", mesh)
bpy.context.scene.collection.objects.link(body)

screw = body.modifiers.new("Lathe", "SCREW")
screw.axis = "Z"
screw.angle = math.radians(360)
screw.steps = 64
screw.render_steps = 64
screw.use_merge_vertices = True
screw.merge_threshold = 0.0001   # default 1 cm would merge nearby profile points
screw.use_normal_calculate = True
sub = body.modifiers.new("Smooth", "SUBSURF")
sub.levels = 1
apply_all(body)
bpy.context.view_layer.objects.active = body
bpy.ops.object.shade_smooth()

# Handle: a C-shaped bezier curve on the +X side, in the XZ plane, made into a round tube.
curve = bpy.data.curves.new("Mug_Handle", "CURVE")
curve.dimensions = "3D"
curve.bevel_depth = 0.006          # tube radius
curve.bevel_resolution = 6
spline = curve.splines.new("BEZIER")
pts = [(R - 0.002, 0.0, H * 0.82), (R + 0.032, 0.0, H * 0.55), (R - 0.002, 0.0, H * 0.22)]
spline.bezier_points.add(len(pts) - 1)
for bp, co in zip(spline.bezier_points, pts):
    bp.co = co
    bp.handle_left_type = bp.handle_right_type = "AUTO"
handle = bpy.data.objects.new("Mug_Handle", curve)
bpy.context.scene.collection.objects.link(handle)
bpy.context.view_layer.objects.active = handle
handle.select_set(True)
bpy.ops.object.convert(target="MESH")
bpy.ops.object.shade_smooth()
handle.select_set(False)

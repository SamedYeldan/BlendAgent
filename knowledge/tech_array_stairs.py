"""TITLE: TECHNIQUE: ARRAY modifier - straight staircase from one step repeated with an offset, plus railing
TAGS: technique, array modifier, repeat, duplicate, stairs, staircase, steps, offset, relative offset, constant offset, pattern, railing, balusters
NOTES: An ARRAY modifier repeats one mesh N times: with use_relative_offset the offset is in multiples of
the object's own size; with use_constant_offset it is in metres (constant_offset_displace = (dx, dy,
dz)). For stairs: one step box (going x rise) and an array with constant offset (0, going, rise) ->
a full flight in one object. Balusters for the railing are a second array of a thin post with the
same offset. Apply the modifier (modifier_apply) if the mesh is needed as real geometry. Here every
step box reaches down to the floor so the stair is solid.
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


N, WIDTH, GOING, RISE = 12, 1.0, 0.28, 0.18
root = asset_root("Staircase")
# one step that reaches the floor; the array lifts each copy by RISE, so make it a thin tread on a riser
step = box("Stairs_Step", (WIDTH, GOING, RISE), (0, GOING / 2, RISE / 2), parent=root)
arr = step.modifiers.new("Flight", "ARRAY")
arr.count = N
arr.use_relative_offset, arr.use_constant_offset = False, True
arr.constant_offset_displace = (0, GOING, RISE)
bpy.context.view_layer.objects.active = step
bpy.ops.object.modifier_apply(modifier=arr.name)
length = math.hypot(N * GOING, N * RISE)
slope = math.atan2(RISE, GOING)
# sloped side board (stringer) along the step nosings, not a solid wall
stringer = box("Stairs_Stringer", (0.06, length, 0.3), (WIDTH / 2 + 0.03, N * GOING / 2, N * RISE / 2 + 0.15 * math.cos(slope)), parent=root)  # lowest corner on z = 0
stringer.rotation_euler.x = slope
post = box("Stairs_Baluster", (0.03, 0.03, 0.9), (WIDTH / 2 + 0.03, GOING / 2, RISE + 0.45), parent=root)
arr2 = post.modifiers.new("Balusters", "ARRAY")
arr2.count = N
arr2.use_relative_offset, arr2.use_constant_offset = False, True
arr2.constant_offset_displace = (0, GOING, RISE)
bpy.context.view_layer.objects.active = post
bpy.ops.object.modifier_apply(modifier=arr2.name)
rail = box("Stairs_Handrail", (0.06, length, 0.05), (WIDTH / 2 + 0.03, N * GOING / 2, N * RISE / 2 + RISE + 0.9), parent=root)
rail.rotation_euler.x = slope

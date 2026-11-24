"""TITLE: Rosette succulent (echeveria) in a small pot: spiral of thick pointed leaves
TAGS: succulent, echeveria, rosette, plant, houseplant, aloe, agave, leaves, spiral, golden angle, pot, desert, nature, game asset
NOTES: Phyllotaxis: leaf i is rotated by the golden angle (137.5 deg) around Z and pushed out with radius ~
sqrt(i); inner leaves are smaller and more upright, outer ones larger and flatter. Each leaf is a
sphere scaled into a thick pointed teardrop (one end tapered by moving vertices), tilted up by an
angle that grows towards the centre. Sits in a small lathe pot with soil.
"""
import bpy
import math

def asset_root(name):
    """Empty at the origin = asset pivot at the base centre; parent every part to it."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    return root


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


root = asset_root("Succulent")
lathe("Succulent_Pot", [(0.0, 0.0), (0.05, 0.0), (0.06, 0.07), (0.066, 0.07), (0.066, 0.065)], thickness=0.005, parent=root)
lathe("Succulent_Soil", [(0.0, 0.055), (0.055, 0.055), (0.055, 0.062), (0.0, 0.062)], parent=root)
N = 34
for i in range(N):
    f = 1 - i / N                                 # 1 = outer leaf
    ang = i * math.radians(137.5)
    size = 0.012 + 0.03 * f
    tilt = math.radians(15 + 60 * (1 - f))
    r = 0.004 + 0.035 * f
    leaf = sphere(f"Succulent_Leaf_{i}", (math.cos(ang) * r, math.sin(ang) * r, 0.065 + 0.012 * (1 - f)),
                  (size, size * 0.45, size * 0.25), segs=14)
    for v in leaf.data.vertices:
        if v.co.x > 0:
            v.co.y *= 1 - 0.8 * (v.co.x / size)     # taper to a point at +X
            v.co.z *= 1 - 0.5 * (v.co.x / size)
        v.co.x += size * 0.8                          # base of the leaf at the rosette centre
    leaf.rotation_euler = (0, -tilt, ang)
    leaf.parent = root

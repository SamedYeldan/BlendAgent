"""TITLE: Cooking pot / saucepan with hollow body, lid with knob and two side handles
TAGS: pot, cooking pot, saucepan, stock pot, casserole, lid, handles, kitchen, cookware, lathe, solidify, household, game asset
NOTES: The pot is an OPEN profile (bottom centre -> outer bottom edge -> up the wall) revolved with SCREW
and thickened with SOLIDIFY, so it is hollow and open. The lid is another lathe profile (shallow
dome) resting on the rim with a sphere knob. The two side handles are short curve tubes (U shapes)
whose ends touch the outer wall on +X and -X.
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


R, H = 0.11, 0.13
root = asset_root("Cooking_Pot")
lathe("Pot_Body", [(0.0, 0.0), (R - 0.01, 0.0), (R, 0.01), (R, H)], thickness=-0.004, parent=root)
lathe("Pot_Lid", [(0.0, H + 0.03), (0.04, H + 0.027), (R - 0.01, H + 0.01), (R + 0.006, H), (R + 0.006, H - 0.004)],
      thickness=0.003, parent=root)
sphere("Pot_LidKnob", (0, 0, H + 0.04), (0.018, 0.018, 0.012), parent=root)
for i, s in enumerate((-1, 1)):
    tube(f"Pot_Handle_{i}", [(s * (R - 0.002), -0.03, H - 0.025), (s * (R + 0.035), -0.025, H - 0.02),
                             (s * (R + 0.035), 0.025, H - 0.02), (s * (R - 0.002), 0.03, H - 0.025)], 0.006, parent=root)

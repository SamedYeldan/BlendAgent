"""TITLE: Round wooden shield with slightly domed face, plank lines, metal rim and central boss
TAGS: shield, round shield, viking shield, buckler, wooden shield, boss, rim, planks, weapon, armour, medieval, rpg, lathe, game asset
NOTES: The shield face is a lathe profile (a very shallow dome with thickness) rotated 90 deg around X so
it stands upright facing -Y. The rim is a torus with the same radius and rotation; the boss is a
half sphere in the centre; plank seams are thin boxes across the face. Stands on its rim at z = 0
(centre height = radius).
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


R = 0.42
root = asset_root("Round_Shield")
face = lathe("Shield_Face", [(0.0, 0.03), (R * 0.5, 0.025), (R, 0.0), (R, -0.012), (0.0, 0.01)], steps=48, parent=root)
face.rotation_euler.x = math.radians(90)          # dome bulges towards -Y
face.location = (0, 0, R + 0.012)
bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=0.014, major_segments=48, location=(0, 0, R + 0.012),
                                 rotation=(math.radians(90), 0, 0))
rim = bpy.context.active_object
rim.name = "Shield_Rim"
bpy.ops.object.shade_smooth()
rim.parent = root
boss = sphere("Shield_Boss", (0, -0.03, R + 0.012), (0.09, 0.05, 0.09), parent=root)
for k, x in enumerate((-0.24, -0.08, 0.08, 0.24)):
    half = math.sqrt(max(R * R - x * x, 0)) - 0.02
    box(f"Shield_PlankSeam_{k}", (0.006, 0.004, 2 * half), (x, -0.024 + abs(x) * 0.05, R + 0.012), parent=root)

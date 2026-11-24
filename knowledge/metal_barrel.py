"""TITLE: Metal oil drum / steel barrel with rolled ribs, top rim and bung caps
TAGS: barrel, drum, oil drum, steel barrel, metal barrel, varil, container, industrial, explosive barrel, game prop, ribs, torus, lathe, game asset
NOTES: A steel drum = lathe profile with rolled rims at top and bottom (small bumps in the profile) and two
rib bulges around the middle (tori around the body at 1/3 and 2/3 height). The top lid is recessed a
bit below the rim; two bung caps (short cylinders) sit on the lid.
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


R, H = 0.29, 0.88
root = asset_root("Metal_Barrel")
prof = [(0.0, 0.0), (R - 0.01, 0.0), (R + 0.006, 0.008), (R, 0.02), (R, H - 0.02), (R + 0.006, H - 0.008),
        (R - 0.01, H), (R - 0.014, H), (R - 0.014, H - 0.015), (0.0, H - 0.015)]
lathe("Barrel_Body", prof, steps=48, parent=root)
for k, z in enumerate((H / 3, 2 * H / 3)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=0.01, major_segments=48, location=(0, 0, z))
    rib = bpy.context.active_object
    rib.name = f"Barrel_Rib_{k}"
    bpy.ops.object.shade_smooth()
    rib.parent = root
cyl("Barrel_BungLarge", 0.035, 0.012, (0.15, 0, H - 0.01), parent=root)
cyl("Barrel_BungSmall", 0.02, 0.012, (-0.17, 0.05, H - 0.01), parent=root)

"""TITLE: Medieval sword with diamond-section tapered blade, crossguard, wrapped grip and pommel
TAGS: sword, longsword, blade, knight sword, weapon, crossguard, hilt, grip, pommel, medieval, fantasy, rpg, from_pydata, game asset
NOTES: The blade is built by hand with mesh.from_pydata: a diamond cross-section (4 points: edges at +-x,
ridge at +-y) at the base, the same section slightly narrower near the tip, and a single tip vertex;
faces connect the rings. The hilt: crossguard box with bevel, grip cylinder with spiral wrap (tori
stacked), and a spherical pommel. Built standing point-up on its pommel at z = 0 (rotate to lay
flat).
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


root = asset_root("Sword")
POMMEL_R, GRIP_L, GUARD_T, BLADE_L, W, T = 0.025, 0.18, 0.025, 0.8, 0.05, 0.008
sphere("Sword_Pommel", (0, 0, POMMEL_R), (POMMEL_R, POMMEL_R, POMMEL_R), parent=root)
grip_z0 = 2 * POMMEL_R - 0.005
cyl("Sword_Grip", 0.015, GRIP_L, (0, 0, grip_z0 + GRIP_L / 2), verts=16, parent=root)
for k in range(8):
    bpy.ops.mesh.primitive_torus_add(major_radius=0.016, minor_radius=0.003, location=(0, 0, grip_z0 + 0.012 + k * 0.021))
    w = bpy.context.active_object
    w.name = f"Sword_GripWrap_{k}"
    w.parent = root
guard_z = grip_z0 + GRIP_L + GUARD_T / 2
box("Sword_Crossguard", (0.22, 0.03, GUARD_T), (0, 0, guard_z), bevel=0.008, parent=root)
z0 = guard_z + GUARD_T / 2
ring = lambda z, s: [(W / 2 * s, 0, z), (0, T / 2 * s, z), (-W / 2 * s, 0, z), (0, -T / 2 * s, z)]
verts = ring(z0, 1.0) + ring(z0 + BLADE_L * 0.85, 0.85) + [(0, 0, z0 + BLADE_L)]
faces = [(0, 3, 2, 1)]                                 # base cap
for i in range(4):
    j = (i + 1) % 4
    faces.append((i, j, 4 + j, 4 + i))                # blade sides
    faces.append((4 + i, 4 + j, 8))                   # tip
me = bpy.data.meshes.new("Sword_Blade")
me.from_pydata(verts, [], faces)
me.update()
blade = bpy.data.objects.new("Sword_Blade", me)
bpy.context.scene.collection.objects.link(blade)
blade.parent = root

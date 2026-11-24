"""TITLE: Simple propeller airplane with lathe fuselage, wings, tail fins, propeller and landing gear
TAGS: airplane, plane, aeroplane, aircraft, propeller plane, cessna, wings, tail, fuselage, propeller, landing gear, transport, vehicle, lathe, game asset
NOTES: The fuselage is a lathe profile (round nose, widest just behind it, tapering tail) built along Z and
then rotated 90 deg around Y so it lies along X (nose = +X). Wings and stabilisers are flat bevelled
boxes whose tip vertices are pulled backwards and narrowed (taper + sweep) by editing vertices with
|y| large. The propeller = hub cone + 2 thin twisted blades; landing gear = struts (rods) to wheels
(cylinders, axis Y) touching z = 0.
"""
import bpy
import math
from mathutils import Vector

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


def rod(name, a, b, r, parent=None, verts=12):
    """Cylinder from point a to point b (frames, spokes, legs, struts)."""
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d.length, location=(a + b) / 2)
    o = bpy.context.active_object
    o.name = name
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    bpy.ops.object.shade_smooth()
    if parent:
        o.parent = parent
    return o


L, GEAR = 7.0, 0.9
root = asset_root("Airplane")
prof = [(0.0, 0.0), (0.35, 0.2), (0.6, 0.9), (0.62, 2.2), (0.45, 4.5), (0.15, L - 0.05), (0.0, L)]
fus = lathe("Plane_Fuselage", prof, steps=32)
fus.rotation_euler.y = math.radians(-90)              # Z axis -> -X: nose (z = 0) ends up at +X
fus.location = (L / 2, 0, GEAR + 0.62)
fus.parent = root
z = GEAR + 0.62
wing = box("Plane_Wing", (1.6, 10.0, 0.12), (0.8, 0, z + 0.25), bevel=0.04, parent=root)
for v in wing.data.vertices:
    f = abs(v.co.y) / 5.0
    v.co.x *= 1 - 0.45 * f
    v.co.x -= 0.4 * f
    v.co.z += 0.25 * f                                 # dihedral
stab = box("Plane_Stabilizer", (0.9, 3.4, 0.08), (-L / 2 + 0.45, 0, z + 0.2), bevel=0.03, parent=root)
for v in stab.data.vertices:
    v.co.x *= 1 - 0.4 * abs(v.co.y) / 1.7
fin = box("Plane_Fin", (1.1, 0.08, 1.3), (-L / 2 + 0.55, 0, z + 0.85), bevel=0.03, parent=root)
for v in fin.data.vertices:
    if v.co.z > 0:
        v.co.x -= 0.35
        v.co.x *= 0.6
cyl("Plane_Spinner", 0.2, 0.35, (L / 2 + 0.15, 0, z), radius2=0.0, rot=(0, math.radians(90), 0), parent=root)
for k in range(2):
    b = box(f"Plane_PropBlade_{k}", (0.05, 0.12, 1.0), (L / 2 + 0.08, 0, z), parent=root)
    b.rotation_euler = (math.radians(90 * k), math.radians(10), 0)
for i, (x, y) in enumerate([(0.9, -1.1), (0.9, 1.1), (-L / 2 + 0.6, 0)]):
    r = 0.22 if i < 2 else 0.12
    rod(f"Plane_GearStrut_{i}", (x, y * 0.4, z - 0.4), (x, y, r), 0.04, root)
    cyl(f"Plane_Wheel_{i}", r, 0.12, (x, y, r), rot=(math.radians(90), 0, 0), parent=root)

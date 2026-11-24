"""TITLE: Wooden rowboat with tapered hollow hull, pointed bow, bench seats and oars
TAGS: boat, rowboat, rowing boat, dinghy, skiff, canoe, hull, bow, stern, oars, seats, lake, river, transport, vehicle, game asset
NOTES: Hull: a UV sphere stretched along X, keep only the lower half (delete vertices above the centre),
then narrow the front: for vertices with x > 0, y *= 1 - (x / half_length)^2 * 0.9 so the bow comes
to a point, while the stern stays wide; SOLIDIFY gives the planks thickness. The lowest point is put
on z = 0. Bench seats are boxes spanning the inside width at that x; oars are rods with a flat blade
box.
"""
import bpy
import bmesh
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


L, W, D = 3.2, 1.2, 0.5
root = asset_root("Rowboat")
bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=20, radius=1, location=(0, 0, 0))
hull = bpy.context.active_object
hull.name = "Rowboat_Hull"
bm = bmesh.new()                                       # delete the upper half with bmesh (reliable)
bm.from_mesh(hull.data)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z > 1e-4], context="VERTS")
bm.to_mesh(hull.data)
bm.free()
for v in hull.data.vertices:
    v.co.x *= L / 2
    v.co.y *= W / 2
    v.co.z *= D
    if v.co.x > 0:
        v.co.y *= 1 - (v.co.x / (L / 2)) ** 2 * 0.9       # pointed bow
    v.co.z += D                                            # lowest point at z = 0
sol = hull.modifiers.new("Planks", "SOLIDIFY")
sol.thickness = 0.03
bpy.context.view_layer.objects.active = hull
bpy.ops.object.modifier_apply(modifier=sol.name)
bpy.ops.object.shade_smooth()
hull.parent = root
half_w = lambda x: (W / 2) * math.sqrt(max(0.0, 1 - (2 * x / L) ** 2)) * (1 - ((x / (L / 2)) ** 2 * 0.9 if x > 0 else 0))
for i, x in enumerate((-0.8, 0.0, 0.7)):
    z = D * 0.65
    wx = 2 * half_w(x) * math.sqrt(max(0.0, 1 - ((D - z) / D) ** 2)) - 0.06
    box(f"Rowboat_Seat_{i}", (0.25, wx, 0.04), (x, 0, z), bevel=0.008, parent=root)
for s in (-1, 1):
    a = Vector((0.0, s * 0.35, D + 0.05))
    b = Vector((-0.6, s * 1.3, 0.25))
    rod(f"Rowboat_Oar_{s}", a, b, 0.02, root)
    blade = box(f"Rowboat_OarBlade_{s}", (0.4, 0.14, 0.02), b + (b - a).normalized() * 0.18, parent=root)
    blade.rotation_euler = (b - a).to_track_quat("X", "Z").to_euler()

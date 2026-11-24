"""TITLE: Fireplace with stone surround, arched firebox opening, mantel shelf, hearth and logs
TAGS: fireplace, hearth, mantel, mantelpiece, chimney breast, firebox, logs, fire, stone, living room, boolean, arch, household, game asset
NOTES: A chimney-breast box with an arched opening cut by a boolean DIFFERENCE of a box + a horizontal
cylinder (rotated 90 deg around X) for the arch top. A protruding mantel shelf above, a hearth slab
on the floor in front (-Y), and two crossed logs (cylinders rotated around Z/Y) lying inside the
firebox.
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


W, D, H = 1.5, 0.45, 1.2
root = asset_root("Fireplace")
box("Fireplace_Hearth", (W + 0.2, 0.5, 0.05), (0, -0.1, 0.025), bevel=0.01, parent=root)
body = box("Fireplace_Surround", (W, D, H), (0, 0.1, 0.05 + H / 2), bevel=0.015, parent=root)
OW, OH = 0.7, 0.55
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.05 + OH / 2))
c1 = bpy.context.active_object
c1.dimensions = (OW, D, OH)
bpy.ops.mesh.primitive_cylinder_add(radius=OW / 2, depth=D, location=(0, 0, 0.05 + OH),
                                    rotation=(math.radians(90), 0, 0))
c2 = bpy.context.active_object
for c in (c1, c2):
    m = body.modifiers.new("Opening", "BOOLEAN")
    m.operation, m.object = "DIFFERENCE", c
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(c, do_unlink=True)
box("Fireplace_Back", (OW, 0.05, OH + OW / 2), (0, 0.3, 0.05 + (OH + OW / 2) / 2), parent=root)
box("Fireplace_Mantel", (W + 0.15, 0.28, 0.07), (0, 0.0, 0.05 + H + 0.035), bevel=0.012, parent=root)
for i, ang in enumerate((25, -25)):
    cyl(f"Fireplace_Log_{i}", 0.05, 0.5, (0, 0.12, 0.05 + 0.05 + i * 0.07),
        rot=(0, math.radians(90), math.radians(ang)), verts=16, parent=root)

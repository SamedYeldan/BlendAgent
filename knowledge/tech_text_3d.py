"""TITLE: TECHNIQUE: add 3D text (extruded letters) - e.g. a shop sign with a name on a board
TAGS: technique, text, 3d text, letters, font, words, title, label, sign, shop sign, name plate, extrude, font curve
NOTES: 3D text is a FONT curve: bpy.data.curves.new(name, type="FONT"), set .body to the string, .extrude
for depth, .size for letter height, .align_x = "CENTER" to centre it, then link an object and
optionally convert it to a mesh (bpy.ops.object.convert(target="MESH")). Text is created lying in
the XY plane; rotate 90 deg around X to stand it up so it reads from the front (-Y), and place it
just in front of the board it is written on. Here: a hanging shop sign on a post with an arm and two
chains.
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


TEXT = "BAKERY"
root = asset_root("Shop_Sign")
box("Sign_Post", (0.12, 0.12, 2.6), (-1.0, 0, 1.3), bevel=0.01, parent=root)
box("Sign_Arm", (1.3, 0.08, 0.08), (-0.4, 0, 2.45), bevel=0.01, parent=root)
board = box("Sign_Board", (1.2, 0.06, 0.5), (-0.3, 0, 1.95), bevel=0.02, parent=root)
for s in (-1, 1):
    box(f"Sign_Chain_{s}", (0.015, 0.015, 0.24), (-0.3 + s * 0.45, 0, 2.3), parent=root)   # overlaps arm and board
cu = bpy.data.curves.new("Sign_Text", type="FONT")
cu.body = TEXT
cu.size = 0.22
cu.extrude = 0.015
cu.align_x, cu.align_y = "CENTER", "CENTER"
txt = bpy.data.objects.new("Sign_Text", cu)
bpy.context.scene.collection.objects.link(txt)
txt.location = (-0.3, -0.045, 1.95)                     # just in front of the board face (-Y)
txt.rotation_euler.x = math.radians(90)                 # stand the text up, readable from -Y
bpy.context.view_layer.objects.active = txt
txt.select_set(True)
bpy.ops.object.convert(target="MESH")
txt.parent = root

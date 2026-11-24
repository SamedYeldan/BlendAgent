"""TITLE: Open laptop with base, keyboard area, touchpad and hinged screen lid
TAGS: laptop, notebook, computer, screen, lid, hinge, keyboard, touchpad, electronics, office, household, pivot, rotation, game asset
NOTES: A hinged part is easiest to rotate around its hinge if its ORIGIN is on the hinge line: build the
lid lying flat as if closed with its hinge edge at the world origin, apply the location
(transform_apply(location=True)) so the object origin IS the hinge, then move the object to the hinge
position and rotate around X by minus the opening angle (about -110 deg from closed). The base is a thin bevelled slab,
the keyboard area and touchpad are thin inset boxes on its top. Front faces -Y, hinge at the back (+Y).
"""
import bpy
import math

W, D, BASE_T, LID_T, OPEN = 0.34, 0.235, 0.016, 0.008, math.radians(110)
root = bpy.data.objects.new("Laptop", None)
bpy.context.scene.collection.objects.link(root)


def box(name, size, center, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    o = bpy.context.active_object
    o.name = name
    o.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        m = o.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, 3, "ANGLE"
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    o.parent = root
    return o


box("Laptop_Base", (W, D, BASE_T), (0, 0, BASE_T / 2), bevel=0.004)
box("Laptop_KeyboardArea", (W - 0.04, D * 0.45, 0.001), (0, 0.03, BASE_T + 0.0005))
box("Laptop_Touchpad", (0.1, 0.065, 0.001), (0, -D / 2 + 0.05, BASE_T + 0.0005))

# Lid built with its hinge edge at the object origin: the mesh extends along -Y from the origin
# when closed (lying on the base), so rotating around X opens it.
lid = box("Laptop_Lid", (W, D, LID_T), (0, -D / 2, LID_T / 2), bevel=0.003)
# the screen is on the UNDERSIDE of the closed lid (it faces the keyboard when closed, -Y when open)
screen = box("Laptop_Screen", (W - 0.025, D - 0.03, 0.001), (0, -D / 2, -0.0005))
for o in (lid, screen):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)  # origin -> hinge (0,0,0)
    o.location = (0, D / 2, BASE_T)            # hinge line at the back top edge of the base
    o.rotation_euler.x = -OPEN                 # closed lid points -Y; -110 deg swings it up and slightly back

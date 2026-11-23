"""TITLE: Table with four legs using an exact-size box helper
TAGS: table, desk, legs, tabletop, box, cube, dimensions, helper
NOTES: A small box(name, size, center) helper avoids the cube size/scale confusion: create a 1 m cube
and set obj.dimensions. Legs stand on the floor and end exactly at the underside of the top; they are
inset a little from the edges.
"""
import bpy


def box(name, size, center):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    obj = bpy.context.active_object
    obj.name = name
    obj.dimensions = size
    return obj


W, D, H, TOP_T, LEG, INSET = 1.2, 0.7, 0.75, 0.04, 0.05, 0.05
leg_h = H - TOP_T
box("Table_Top", (W, D, TOP_T), (0, 0, leg_h + TOP_T / 2))
for sx, sy, tag in [(-1, -1, "FL"), (1, -1, "FR"), (-1, 1, "BL"), (1, 1, "BR")]:
    x = sx * (W / 2 - INSET - LEG / 2)
    y = sy * (D / 2 - INSET - LEG / 2)
    box(f"Leg_{tag}", (LEG, LEG, leg_h), (x, y, leg_h / 2))

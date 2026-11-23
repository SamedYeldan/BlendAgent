"""TITLE: Chair with seat, four legs and a backrest
TAGS: chair, seat, backrest, back posts, legs, furniture
NOTES: Seat top at about 0.45 m. Front legs end at the seat underside; the two back legs continue
up as back posts to the top of the backrest; the backrest panel sits between the posts, above the seat.
Front of the chair faces -Y, so the backrest is at +Y.
"""
import bpy


def box(name, size, center):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    obj = bpy.context.active_object
    obj.name = name
    obj.dimensions = size
    return obj


SEAT_W, SEAT_D, SEAT_T, SEAT_TOP = 0.45, 0.45, 0.04, 0.45
LEG, BACK_TOP = 0.04, 0.90
under = SEAT_TOP - SEAT_T
box("Chair_Seat", (SEAT_W, SEAT_D, SEAT_T), (0, 0, under + SEAT_T / 2))
x, y = SEAT_W / 2 - LEG / 2, SEAT_D / 2 - LEG / 2
for sx, tag in [(-1, "L"), (1, "R")]:
    box(f"Leg_Front{tag}", (LEG, LEG, under), (sx * x, -y, under / 2))
    box(f"Leg_Back{tag}", (LEG, LEG, BACK_TOP), (sx * x, y, BACK_TOP / 2))  # also the back post
panel_h = 0.25
box("Chair_Backrest", (SEAT_W - 2 * LEG, 0.02, panel_h), (0, y, BACK_TOP - panel_h / 2 - 0.03))

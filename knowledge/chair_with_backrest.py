"""TITLE: Chair with rounded seat, four legs and a curved backrest
TAGS: chair, seat, backrest, back posts, legs, furniture, bevel, rounded, curved, bend, smooth
NOTES: Seat top at about 0.45 m with rounded edges (bevel). Front legs end at the seat underside; the
back legs continue up as back posts. The backrest is a thin box subdivided along X and bent backwards
by moving its vertices in Y with a parabola (y += k * x^2), so it curves around the sitter.
Front of the chair faces -Y, so the backrest is at +Y.
"""
import bpy
import math


def finish(obj, bevel=0.0, segments=3, subsurf=0):
    """Optional rounded edges (bevel) / subdivision, applied, then smooth shading by angle."""
    bpy.context.view_layer.objects.active = obj
    for o in bpy.context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    if bevel > 0:
        m = obj.modifiers.new("Bevel", "BEVEL")
        m.width = bevel
        m.segments = segments
        m.limit_method = "ANGLE"
        bpy.ops.object.modifier_apply(modifier=m.name)
    if subsurf > 0:
        m = obj.modifiers.new("Smooth", "SUBSURF")
        m.levels = subsurf
        bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    obj.select_set(False)
    return obj


def box(name, size, center, bevel=0.0):
    """Exact-size box: a 1 m cube resized with obj.dimensions, then optional rounded edges."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    obj = bpy.context.active_object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)  # bevel needs scale 1
    return finish(obj, bevel=bevel)


SEAT_W, SEAT_D, SEAT_T, SEAT_TOP = 0.45, 0.44, 0.04, 0.45
LEG, BACK_TOP = 0.035, 0.90
under = SEAT_TOP - SEAT_T
box("Chair_Seat", (SEAT_W, SEAT_D, SEAT_T), (0, 0, under + SEAT_T / 2), bevel=0.012)
x, y = SEAT_W / 2 - LEG / 2 - 0.01, SEAT_D / 2 - LEG / 2 - 0.01
for sx, tag in [(-1, "L"), (1, "R")]:
    box(f"Leg_Front{tag}", (LEG, LEG, under), (sx * x, -y, under / 2), bevel=0.006)
    box(f"Leg_Back{tag}", (LEG, LEG, BACK_TOP), (sx * x, y, BACK_TOP / 2), bevel=0.006)

# Curved backrest between the posts: subdivided plane-like box, vertices bent in Y.
panel_w, panel_h = 2 * x - LEG, 0.22
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, y, BACK_TOP - panel_h / 2 - 0.03))
back = bpy.context.active_object
back.name = "Chair_Backrest"
back.dimensions = (panel_w, 0.018, panel_h)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")        # subdivide only acts on selected geometry
bpy.ops.mesh.subdivide(number_cuts=12)
bpy.ops.object.mode_set(mode="OBJECT")
for v in back.data.vertices:
    v.co.y += 0.25 * (v.co.x ** 2)      # edges bend backwards (+Y), centre stays at the posts' line
finish(back, bevel=0.004, segments=2)

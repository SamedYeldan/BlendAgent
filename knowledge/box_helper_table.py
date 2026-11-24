"""TITLE: Table with rounded tabletop and four tapered round legs
TAGS: table, desk, legs, tabletop, box, bevel, rounded edges, taper, cone, smooth, helper
NOTES: box(name, size, center, bevel) makes an exact-size box (1 m cube + obj.dimensions), applies the
scale (bevel width is wrong on scaled objects) and rounds the edges with a BEVEL modifier.
Tapered legs are cones with radius1 (bottom) smaller than radius2 (top). Legs stand on the floor,
end exactly at the underside of the top and are inset from the edges. shade_smooth_by_angle keeps
flat faces flat while rounded edges look smooth.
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


W, D, H, TOP_T, INSET = 1.2, 0.7, 0.75, 0.035, 0.07
leg_h = H - TOP_T
box("Table_Top", (W, D, TOP_T), (0, 0, leg_h + TOP_T / 2), bevel=0.012)
for sx, sy, tag in [(-1, -1, "FL"), (1, -1, "FR"), (-1, 1, "BL"), (1, 1, "BR")]:
    x, y = sx * (W / 2 - INSET), sy * (D / 2 - INSET)
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.016, radius2=0.025, depth=leg_h,
                                    location=(x, y, leg_h / 2))
    leg = bpy.context.active_object
    leg.name = f"Leg_{tag}"
    finish(leg)

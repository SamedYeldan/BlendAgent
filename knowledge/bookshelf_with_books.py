"""TITLE: Bookshelf with side panels, shelves and standing books with rounded edges
TAGS: bookshelf, shelf, shelves, books, cabinet, side panels, back panel, rows, spacing, bevel
NOTES: Two side panels carry the shelves; shelves sit BETWEEN the panels. Books stand on top of each
shelf: book bottom z = shelf top z. Books are placed left-to-right with a running x so they never
overlap, and each book is shorter than the gap to the next shelf. Small bevels on every board and book
remove the hard CG look. Use random.seed for repeatable variation in book size.
"""
import bpy
import math
import random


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


random.seed(1)
W, D, H, T = 0.80, 0.30, 1.60, 0.02
N_SHELVES = 4
inner_w = W - 2 * T
for sx, tag in [(-1, "L"), (1, "R")]:
    box(f"Side_{tag}", (T, D, H), (sx * (W / 2 - T / 2), 0, H / 2), bevel=0.004)
box("Back_Panel", (W, 0.01, H), (0, D / 2 - 0.005, H / 2))
gap = (H - T) / N_SHELVES
for i in range(N_SHELVES + 1):
    z = T / 2 + i * gap
    box(f"Shelf_{i}", (inner_w, D - 0.01, T), (0, -0.005, z), bevel=0.003)
    if i == N_SHELVES:
        break
    shelf_top = z + T / 2
    x = -inner_w / 2 + 0.02
    b = 0
    while True:
        thick = random.uniform(0.025, 0.045)
        height = min(random.uniform(0.18, 0.28), gap - T - 0.03)
        if x + thick > inner_w / 2 - 0.02:
            break
        box(f"Book_{i}_{b}", (thick, 0.20, height), (x + thick / 2, -0.03, shelf_top + height / 2),
            bevel=0.003)
        x += thick + 0.003
        b += 1

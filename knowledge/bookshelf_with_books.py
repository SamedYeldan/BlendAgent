"""TITLE: Bookshelf with side panels, shelves and standing books
TAGS: bookshelf, shelf, shelves, books, cabinet, side panels, back panel, rows, spacing
NOTES: Two side panels carry the shelves; shelves sit BETWEEN the panels. Books stand on top of each
shelf: book bottom z = shelf top z. Books are placed left-to-right with a running x so they never
overlap, and each book is thinner than the gap to the next shelf.
"""
import bpy
import random


def box(name, size, center):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    obj = bpy.context.active_object
    obj.name = name
    obj.dimensions = size
    return obj


random.seed(1)
W, D, H, T = 0.80, 0.30, 1.60, 0.02
N_SHELVES = 4
inner_w = W - 2 * T
for sx, tag in [(-1, "L"), (1, "R")]:
    box(f"Side_{tag}", (T, D, H), (sx * (W / 2 - T / 2), 0, H / 2))
box("Back_Panel", (W, 0.01, H), (0, D / 2 - 0.005, H / 2))
gap = (H - T) / N_SHELVES                     # vertical spacing between shelf tops
for i in range(N_SHELVES + 1):
    z = T / 2 + i * gap                       # shelf centre; shelf 0 is the bottom board on the floor
    box(f"Shelf_{i}", (inner_w, D - 0.01, T), (0, -0.005, z))
    if i == N_SHELVES:
        break                                 # no books on top of the cabinet
    shelf_top = z + T / 2
    x = -inner_w / 2 + 0.02
    b = 0
    while True:
        thick = random.uniform(0.025, 0.045)
        height = min(random.uniform(0.18, 0.28), gap - T - 0.03)
        if x + thick > inner_w / 2 - 0.02:
            break
        box(f"Book_{i}_{b}", (thick, 0.20, height), (x + thick / 2, -0.03, shelf_top + height / 2))
        x += thick + 0.003
        b += 1

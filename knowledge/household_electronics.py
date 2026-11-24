"""TITLE: Flat-screen TV on a pedestal stand and a two-door refrigerator with handles
TAGS: tv, television, flat screen, stand, refrigerator, fridge, freezer, kitchen, living room, appliance, electronics, household, handles, game asset
NOTES: Two separate appliances in one example (placed side by side, each standing on z = 0):
- TV: very thin bevelled panel (front -Y) with an inset dark screen, a short neck and a wide flat base.
- Fridge: tall bevelled body with a freezer door on top and a larger fridge door below (doors are thin
  boxes on the front face with a small gap), long vertical bar handles (thin boxes standing off the
  doors on two short stand-offs each), and small feet.
The doors are separate objects so they can later be rotated around their hinge side.
"""
import bpy
import math

root = bpy.data.objects.new("Appliances", None)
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


# --- TV (55 inch ~ 1.23 x 0.71 m), centred at x = -0.9 ---
tx = -0.9
box("TV_Base", (0.45, 0.25, 0.02), (tx, 0, 0.01), bevel=0.006)
box("TV_Neck", (0.08, 0.04, 0.09), (tx, 0.02, 0.02 + 0.045), bevel=0.005)
panel_z = 0.11 + 0.71 / 2
box("TV_Panel", (1.23, 0.04, 0.71), (tx, 0.0, panel_z), bevel=0.008)
box("TV_Screen", (1.2, 0.004, 0.68), (tx, -0.021, panel_z))

# --- Fridge (0.7 x 0.68 x 1.85 m), centred at x = 0.6 ---
fx, FW, FD, FH, FEET = 0.6, 0.7, 0.68, 1.85, 0.03
for i, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
    box(f"Fridge_Foot_{i}", (0.04, 0.04, FEET), (fx + sx * (FW / 2 - 0.05), sy * (FD / 2 - 0.05), FEET / 2))
body_h = FH - FEET
box("Fridge_Body", (FW, FD, body_h), (fx, 0, FEET + body_h / 2), bevel=0.02)
front = -FD / 2
freezer_h = body_h * 0.32
gap = 0.006
fridge_h = body_h - freezer_h - 3 * gap
z_fridge = FEET + gap + fridge_h / 2
z_freezer = FEET + 2 * gap + fridge_h + freezer_h / 2
box("Fridge_DoorLower", (FW - 0.01, 0.04, fridge_h), (fx, front - 0.02, z_fridge), bevel=0.01)
box("Fridge_DoorUpper", (FW - 0.01, 0.04, freezer_h), (fx, front - 0.02, z_freezer), bevel=0.01)
for tag, zc, h in (("Lower", z_fridge + fridge_h * 0.25, 0.45), ("Upper", z_freezer - freezer_h * 0.2, 0.25)):
    hx = fx + FW / 2 - 0.06
    box(f"Fridge_Handle{tag}", (0.025, 0.025, h), (hx, front - 0.075, zc), bevel=0.006)
    for s in (-1, 1):
        box(f"Fridge_HandleMount{tag}_{s}", (0.02, 0.035, 0.02), (hx, front - 0.05, zc + s * (h / 2 - 0.02)))

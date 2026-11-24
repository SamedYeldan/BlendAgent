"""TITLE: Desktop computer set: flat monitor on a stand, keyboard with key grid, mouse
TAGS: computer, monitor, screen, display, pc, keyboard, keys, mouse, desk setup, office, electronics, household, grid, game asset
NOTES: Monitor = thin bevelled box (front faces -Y) with a slightly inset dark screen box on its front,
held by a neck (box) on a flat oval foot. The keyboard is a thin tilted slab with a GRID of small key
boxes computed from rows/cols and key pitch, each key resting on the slab top. The mouse is a UV sphere
scaled into a flat egg and cut flat at the bottom (vertices below the centre pushed to z = 0).
All items sit on z = 0 (put the Empty on a desk top to place the set). Sizes are real-world metres.
"""
import bpy
import math

root = bpy.data.objects.new("Computer_Set", None)
bpy.context.scene.collection.objects.link(root)


def box(name, size, center, bevel=0.0, rot=(0, 0, 0)):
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
    o.parent = root
    return o


# Monitor (24 inch ~ 0.54 x 0.32 m panel).
MW, MH, MD, PANEL_Z = 0.55, 0.33, 0.025, 0.30
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.11, depth=0.012, location=(0, 0.05, 0.006))
foot = bpy.context.active_object
foot.name = "Monitor_Foot"
foot.scale.x = 1.4
bpy.ops.object.shade_smooth_by_angle()
foot.parent = root
box("Monitor_Neck", (0.05, 0.03, PANEL_Z - 0.012), (0, 0.06, 0.012 + (PANEL_Z - 0.012) / 2), bevel=0.006)
box("Monitor_Panel", (MW, MD, MH), (0, 0.06 - MD, PANEL_Z), bevel=0.006)
box("Monitor_Screen", (MW - 0.02, 0.004, MH - 0.03), (0, 0.06 - 1.5 * MD - 0.001, PANEL_Z + 0.006))

# Keyboard: tilted slab + key grid.
KW, KD, KT, ROWS, COLS, PITCH = 0.44, 0.14, 0.018, 5, 15, 0.0275
kb_y = -0.25
box("Keyboard_Base", (KW, KD, KT), (0, kb_y, KT / 2), bevel=0.004)
x0 = -(COLS - 1) * PITCH / 2
y0 = kb_y - (ROWS - 1) * PITCH / 2
for r in range(ROWS):
    for c in range(COLS):
        box(f"Keyboard_Key_{r}_{c}", (PITCH - 0.004, PITCH - 0.004, 0.008),
            (x0 + c * PITCH, y0 + r * PITCH, KT + 0.004))
box("Keyboard_Spacebar", (PITCH * 6, PITCH - 0.004, 0.008), (0, y0 - PITCH, KT + 0.004))

# Mouse: flattened egg with a flat bottom.
bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1, location=(0.3, kb_y, 0))
mouse = bpy.context.active_object
mouse.name = "Mouse"
for v in mouse.data.vertices:
    v.co.z = max(v.co.z, 0.0)
mouse.scale = (0.03, 0.055, 0.035)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
bpy.ops.object.shade_smooth()
mouse.parent = root

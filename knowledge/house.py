"""TITLE: Detailed cottage: stone foundation, walls with recessed framed windows, door with frame and steps, thick overhanging gabled roof, chimney
TAGS: house, cottage, cabin, building, home, roof, gable, eaves, door, window, frame, mullion, steps, chimney, boolean, recess, game asset
NOTES: Detail comes from layering simple parts:
- foundation box slightly wider than the walls;
- window openings are cut INTO the walls with boolean DIFFERENCE (recess), then a frame (4 thin boxes),
  a cross mullion and a thin glass pane are placed inside the recess;
- the door gets a frame, a knob and two steps in front of it (front = -Y);
- the roof is two thick sloped boards (boxes rotated around X) meeting at the ridge, overhanging walls
  and gables, plus a ridge beam; two triangular gable walls (from_pydata) close the attic;
- the chimney is a box with a cap, standing through one roof slope.
Every part is parented to an Empty at the base centre.
"""
import bpy
import math


def box(name, size, center, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        m = o.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, 2, "ANGLE"
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    o.parent = root
    return o


def cut_hole(target, size, center):
    """Boolean recess/opening in `target`."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    c = bpy.context.active_object
    c.dimensions = size
    m = target.modifiers.new("Hole", "BOOLEAN")
    m.operation, m.object = "DIFFERENCE", c
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(c, do_unlink=True)


root = bpy.data.objects.new("House", None)
bpy.context.scene.collection.objects.link(root)

W, D, FOUND_H, WALL_H, PITCH, OVER, T = 5.0, 4.0, 0.3, 2.6, math.radians(38), 0.35, 0.12
base = FOUND_H
box("House_Foundation", (W + 0.15, D + 0.15, FOUND_H), (0, 0, FOUND_H / 2), bevel=0.03)
walls = box("House_Walls", (W, D, WALL_H), (0, 0, base + WALL_H / 2), bevel=0.02)
front = -D / 2

# Windows: recess, frame, mullion cross, glass.
WIN_W, WIN_H, WIN_Z = 0.9, 1.0, base + 1.5
for i, x in enumerate((-1.5, 1.5)):
    cut_hole(walls, (WIN_W, 0.2, WIN_H), (x, front, WIN_Z))
    fy = front - 0.02
    box(f"House_WindowFrameTop_{i}", (WIN_W + 0.16, 0.08, 0.08), (x, fy, WIN_Z + WIN_H / 2 + 0.04), 0.01)
    box(f"House_WindowSill_{i}", (WIN_W + 0.24, 0.14, 0.06), (x, fy - 0.03, WIN_Z - WIN_H / 2 - 0.03), 0.01)
    for sx in (-1, 1):
        box(f"House_WindowFrameSide_{i}_{sx}", (0.08, 0.08, WIN_H), (x + sx * (WIN_W / 2 + 0.04), fy, WIN_Z), 0.01)
    box(f"House_WindowMullionV_{i}", (0.04, 0.05, WIN_H), (x, front + 0.05, WIN_Z))
    box(f"House_WindowMullionH_{i}", (WIN_W, 0.05, 0.04), (x, front + 0.05, WIN_Z))
    box(f"House_WindowGlass_{i}", (WIN_W, 0.01, WIN_H), (x, front + 0.08, WIN_Z))

# Door: opening, door leaf set back, frame, knob, steps.
DOOR_W, DOOR_H = 1.0, 2.1
cut_hole(walls, (DOOR_W, 0.2, DOOR_H), (0, front, base + DOOR_H / 2))
box("House_Door", (DOOR_W - 0.02, 0.05, DOOR_H - 0.01), (0, front + 0.06, base + DOOR_H / 2), 0.01)
box("House_DoorFrameTop", (DOOR_W + 0.2, 0.1, 0.1), (0, front - 0.03, base + DOOR_H + 0.05), 0.01)
for sx in (-1, 1):
    box(f"House_DoorFrame_{sx}", (0.1, 0.1, DOOR_H), (sx * (DOOR_W / 2 + 0.05), front - 0.03, base + DOOR_H / 2), 0.01)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.04, location=(DOOR_W * 0.35, front + 0.01, base + 1.0))
knob = bpy.context.active_object
knob.name = "House_DoorKnob"
knob.parent = root
for k in range(2):
    h = FOUND_H * (2 - k) / 2
    box(f"House_Step_{k}", (DOOR_W + 0.6, 0.35, h), (0, front - 0.25 - k * 0.3, h / 2), 0.02)

# Roof: two thick sloped boards meeting at the ridge.
top = base + WALL_H
half = D / 2 + OVER
slope_len = half / math.cos(PITCH)
ridge_h = half * math.tan(PITCH)
for side, sy in (("Front", -1), ("Back", 1)):
    cy = sy * half / 2
    cz = top + ridge_h / 2 - OVER * math.tan(PITCH) + T / 2
    box(f"House_Roof{side}", (W + 2 * OVER, slope_len + 0.05, T), (0, cy, cz), 0.02,
        rot=(-sy * PITCH, 0, 0))
box("House_RidgeBeam", (W + 2 * OVER, 0.16, 0.16), (0, 0, top + ridge_h - OVER * math.tan(PITCH) + T), 0.02)

# Gable walls (triangles above the walls at both ends).
gh = (D / 2) * math.tan(PITCH)
for i, x in enumerate((-W / 2, W / 2)):
    t = 0.1
    verts = [(x - t / 2, -D / 2, top), (x - t / 2, D / 2, top), (x - t / 2, 0, top + gh),
             (x + t / 2, -D / 2, top), (x + t / 2, D / 2, top), (x + t / 2, 0, top + gh)]
    faces = [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (0, 3, 5, 2), (1, 2, 5, 4)]
    me = bpy.data.meshes.new(f"House_Gable_{i}")
    me.from_pydata(verts, [], faces)
    me.update()
    g = bpy.data.objects.new(f"House_Gable_{i}", me)
    bpy.context.scene.collection.objects.link(g)
    g.parent = root

# Chimney through the back slope, with a cap.
cx, cyy = 1.4, D / 4
roof_z_here = top + gh * (1 - cyy / (D / 2))
ch_h = roof_z_here - top + 0.9
box("House_Chimney", (0.5, 0.5, ch_h), (cx, cyy, top + ch_h / 2), 0.02)
box("House_ChimneyCap", (0.62, 0.62, 0.08), (cx, cyy, top + ch_h + 0.04), 0.01)

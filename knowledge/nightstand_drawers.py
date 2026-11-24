"""TITLE: Nightstand / chest of drawers with stacked drawer fronts and knobs on tapered legs
TAGS: nightstand, bedside table, chest of drawers, dresser, commode, drawers, knobs, legs, furniture, game asset
NOTES: Drawers are N equal fronts stacked vertically with small gaps, computed from the body height:
front_h = (body_h - (N + 1) * gap) / N. Each front gets a round knob (UV sphere) centred on it.
The body sits on four short tapered cone legs (radius1 < radius2 puts the thin end on the floor).
"""
import bpy
import math

def box(name, size, center, bevel=0.0, parent=None):
    """Exact-size box (1 m cube + dimensions, scale applied) with optional rounded edges."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    obj = bpy.context.active_object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        m = obj.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, 2, "ANGLE"
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    if parent:
        obj.parent = parent
    return obj


def asset_root(name):
    """Empty at the origin = the asset pivot at its base centre; parent all parts to it."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    return root


W, D, BODY_H, LEG_H, N, GAP = 0.5, 0.4, 0.45, 0.12, 3, 0.012
root = asset_root("Nightstand")
box("Nightstand_Body", (W, D, BODY_H), (0, 0, LEG_H + BODY_H / 2), bevel=0.008, parent=root)
for i, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.012, radius2=0.02, depth=LEG_H,
                                    location=(sx * (W / 2 - 0.04), sy * (D / 2 - 0.04), LEG_H / 2))
    leg = bpy.context.active_object
    leg.name = f"Nightstand_Leg_{i}"
    bpy.ops.object.shade_smooth()
    leg.parent = root
front_h = (BODY_H - (N + 1) * GAP) / N
for i in range(N):
    zc = LEG_H + GAP + front_h / 2 + i * (front_h + GAP)
    box(f"Nightstand_Drawer_{i}", (W - 2 * GAP, 0.015, front_h), (0, -D / 2 - 0.0075, zc),
        bevel=0.004, parent=root)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.014,
                                         location=(0, -D / 2 - 0.025, zc))
    k = bpy.context.active_object
    k.name = f"Nightstand_Knob_{i}"
    bpy.ops.object.shade_smooth()
    k.parent = root

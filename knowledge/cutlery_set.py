"""TITLE: Cutlery set: fork, spoon and knife lying flat side by side
TAGS: cutlery, flatware, silverware, fork, spoon, knife, tableware, kitchen, dining, utensils, household, game asset
NOTES: Small flat objects are built lying on the table (z = 0): a SPOON = handle (thin box) + bowl
(flattened half sphere: a sphere with vertices below its centre pushed up, so it is a shallow cup);
a FORK = handle + a neck plate + 4 thin tine boxes; a KNIFE = handle + a blade box whose tip
vertices are moved to make a rounded point. Items are parallel along Y, spaced in X.
"""
import bpy
import math

def asset_root(name):
    """Empty at the origin = asset pivot at the base centre; parent every part to it."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    return root


def box(name, size, center, bevel=0.0, rot=(0, 0, 0), parent=None):
    """Exact-size box (1 m cube + dimensions, scale applied) with optional rounded edges."""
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
    if parent:
        o.parent = parent
    return o


def sphere(name, center, scale, rot=(0, 0, 0), segs=24, parent=None):
    """UV sphere of radius 1 scaled to `scale` (half sizes) - good for blobs, petals, leaves, cushions."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=segs // 2, radius=1, location=center, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.object.shade_smooth()
    if parent:
        o.parent = parent
    return o


root = asset_root("Cutlery_Set")
T = 0.003
# Spoon (x = -0.04)
box("Spoon_Handle", (0.012, 0.13, T), (-0.04, -0.03, T / 2), bevel=0.001, parent=root)
bowl = sphere("Spoon_Bowl", (-0.04, 0.065, 0.008), (0.02, 0.03, 0.008), parent=root)
for v in bowl.data.vertices:
    if v.co.z < 0:
        v.co.z = -v.co.z * 0.2 - 0.0075                      # shallow underside resting near z = 0
# Fork (x = 0)
box("Fork_Handle", (0.012, 0.13, T), (0, -0.03, T / 2), bevel=0.001, parent=root)
box("Fork_Neck", (0.024, 0.03, T), (0, 0.05, T / 2), bevel=0.001, parent=root)
for k in range(4):
    box(f"Fork_Tine_{k}", (0.003, 0.04, T), (-0.009 + k * 0.006, 0.085, T / 2), parent=root)
# Knife (x = 0.04)
box("Knife_Handle", (0.014, 0.1, 0.006), (0.04, -0.045, 0.003), bevel=0.002, parent=root)
blade = box("Knife_Blade", (0.018, 0.12, 0.002), (0.04, 0.065, 0.001), parent=root)
for v in blade.data.vertices:
    if v.co.y > 0 and v.co.x > 0:
        v.co.x -= 0.012                                     # angled tip

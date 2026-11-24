"""TITLE: Small house with walls, gabled roof, door, windows and chimney
TAGS: house, cottage, cabin, building, hut, roof, gable, door, window, chimney, prism, from_pydata, game asset
NOTES: Walls are one box. The gabled roof is a custom triangular prism built from vertices and faces with
mesh.from_pydata (no primitive has that shape); it overhangs the walls a little. Door and windows are thin
boxes placed on the wall surface, sticking out 1-2 cm so they are visible (front = -Y). The chimney stands
on the roof slope and pokes through it. All parts parented to an Empty at the base centre.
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


W, D, WALL_H, ROOF_H, OVER = 4.0, 3.0, 2.6, 1.4, 0.25
root = asset_root("House")
box("House_Walls", (W, D, WALL_H), (0, 0, WALL_H / 2), bevel=0.02, parent=root)

# Gabled roof: triangle cross-section in the YZ plane, extruded along X.
hw, hd, z0 = W / 2 + OVER, D / 2 + OVER, WALL_H
verts = [(-hw, -hd, z0), (-hw, hd, z0), (-hw, 0, z0 + ROOF_H),
         (hw, -hd, z0), (hw, hd, z0), (hw, 0, z0 + ROOF_H)]
faces = [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (0, 2, 5, 3), (1, 4, 5, 2)]
mesh = bpy.data.meshes.new("House_Roof")
mesh.from_pydata(verts, [], faces)
mesh.update()
roof = bpy.data.objects.new("House_Roof", mesh)
bpy.context.scene.collection.objects.link(roof)
roof.parent = root

box("House_Door", (0.9, 0.06, 2.0), (0, -D / 2 - 0.01, 1.0), bevel=0.01, parent=root)
for i, x in enumerate((-1.3, 1.3)):
    box(f"House_Window_{i}", (0.8, 0.05, 0.7), (x, -D / 2 - 0.01, 1.5), bevel=0.01, parent=root)
box("House_Chimney", (0.4, 0.4, 1.2), (1.1, 0.5, WALL_H + 0.9), bevel=0.01, parent=root)

"""Helper functions that are predefined inside every script run by execute_script.

blender_side.py exec()s this file into the script's globals before the generated code runs, so
LLM-written code can call box(), lathe() and tube() directly. They wrap the bpy recipes that the
20B model most often gets wrong (exact sizes, revolve profiles, bent pipes).

This file runs inside Blender's Python: only bpy / mathutils / math.
"""

import math

import bpy
from mathutils import Vector


def _link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _activate(obj):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


def box(name, size, center, bevel=0.0, rotation=(0.0, 0.0, 0.0)):
    """Box with EXACT size (x, y, z) in metres centred at `center`; optional rounded edges (bevel width)."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=center, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        m = obj.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, 3, "ANGLE"
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    return obj


def lathe(name, profile, location=(0.0, 0.0, 0.0), thickness=0.0, steps=48):
    """Revolve a profile around the vertical axis (like a potter's wheel).

    profile: list of (radius, z) points, radius = distance from the axis, z = height (added to location z).
      - SOLID shape (vase body, bottle, lamp base): start AND end on the axis (radius 0), e.g.
        [(0, 0), (0.08, 0), (0.1, 0.15), (0.05, 0.3), (0, 0.3)].
      - OPEN hollow vessel (cup, bowl, vase with an opening): give only the outer wall line, starting on
        the axis at the bottom and ending at the rim, and set thickness (wall, metres), e.g.
        [(0, 0), (0.05, 0), (0.06, 0.12)] with thickness=0.004.
    location: (x, y, z) of the axis bottom.
    Use 6-12 points along curved parts of the outline (e.g. a belly or a neck) for a smooth silhouette.
    """
    profile = [(float(r), float(z)) for r, z in profile]
    if thickness:
        # An open vessel must not be closed at the top: drop trailing points that return to the axis.
        while len(profile) > 2 and profile[-1][0] < 1e-6:
            profile.pop()
    verts = [(r, 0.0, z) for r, z in profile]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [(i, i + 1) for i in range(len(verts) - 1)], [])
    obj = _link(bpy.data.objects.new(name, mesh))
    m = obj.modifiers.new("Lathe", "SCREW")
    m.axis, m.angle, m.steps, m.render_steps = "Z", math.radians(360), steps, steps
    m.use_merge_vertices, m.merge_threshold = True, 0.0001
    m.use_normal_calculate = True
    if thickness:
        obj.modifiers.new("Wall", "SOLIDIFY").thickness = -abs(thickness)     # wall grows inwards
    _activate(obj)
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    obj.location = location
    return obj


def tube(name, points, radius):
    """Round pipe through 3D `points` (world coordinates) on a smooth curve: handles, pipes, bent stems,
    arms, rails, hoses. radius: one number, or one value per point for a tapered tube."""
    radii = list(radius) if isinstance(radius, (list, tuple)) else [radius] * len(points)
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", 1.0, 4, True
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, co, r in zip(sp.bezier_points, points, radii):
        bp.co, bp.radius = Vector(co), r
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    obj = _link(bpy.data.objects.new(name, cu))
    _activate(obj)
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.shade_smooth()
    return bpy.context.active_object


HELPER_NAMES = ("box", "lathe", "tube", "soft_box", "taper")


def soft_box(name, size, center, roundness=0.25, rotation=(0.0, 0.0, 0.0)):
    """Puffy rounded box (cushions, mattresses, padded armrests, upholstered seats): bevel + subdivision,
    keeps roughly the given size. roundness 0.1 (firm) .. 0.4 (very puffy)."""
    obj = box(name, size, center, bevel=max(min(size) * roundness, 0.002), rotation=rotation)
    m = obj.modifiers.new("Soft", "SUBSURF")
    m.levels = 2
    _activate(obj)
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth()
    return obj


def taper(name, bottom_radius, top_radius, height, location, vertices=32):
    """Round tapered post standing on `location` (x, y, bottom z): table/chair/sofa legs, lamp stems,
    pedestals. Bevelled ends so it does not look like a raw cylinder."""
    x, y, z = location
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=bottom_radius, radius2=top_radius, depth=height,
                                    location=(x, y, z + height / 2))
    obj = bpy.context.active_object
    obj.name = name
    m = obj.modifiers.new("Bevel", "BEVEL")
    m.width, m.segments, m.limit_method = min(bottom_radius, top_radius) * 0.3, 2, "ANGLE"
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    return obj

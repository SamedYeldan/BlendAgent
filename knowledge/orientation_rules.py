"""TITLE: Primitive default orientations and how to rotate them
TAGS: rotation, orientation, cylinder, torus, cone, horizontal, vertical, axis, rotation_euler, handle, rod, wheel
NOTES:
- primitive_cylinder_add / primitive_cone_add: axis along Z (standing up).
  Horizontal along X: rotation=(0, radians(90), 0). Horizontal along Y: rotation=(radians(90), 0, 0).
- primitive_torus_add: ring flat in the XY plane, hole along Z (like a donut on a table).
  Standing ring facing the front (hole along Y), e.g. a mug handle or a wheel seen from the front:
  rotation=(radians(90), 0, 0). Hole along X (wheel of a car driving along Y): rotation=(0, radians(90), 0).
- After rotating, obj.dimensions is still in LOCAL axes; set sizes through the primitive's own
  parameters (radius, depth, major_radius) instead of obj.dimensions for rotated parts.
- location is always the centre of the object in world space.
This file builds a small demo: a horizontal rod and a standing ring on the floor.
"""
import bpy
import math

bpy.ops.mesh.primitive_cylinder_add(radius=0.02, depth=0.6, location=(0, 0, 0.02),
                                    rotation=(0, math.radians(90), 0))
bpy.context.active_object.name = "Rod_AlongX"
bpy.ops.mesh.primitive_torus_add(major_radius=0.15, minor_radius=0.02, location=(0, 0.3, 0.17),
                                 rotation=(math.radians(90), 0, 0))
bpy.context.active_object.name = "Ring_Standing"

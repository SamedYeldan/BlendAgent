"""TITLE: Coffee mug with hollow body and vertical handle
TAGS: mug, cup, handle, torus, hollow, boolean, cavity, rotation
NOTES: Torus lies flat in XY by default; rotate 90 deg around X so the ring stands up in the XZ plane
(hole along Y) and place it on the +X side so it overlaps the wall slightly. Scale the handle in Z to
make it taller than wide. The cavity is a boolean DIFFERENCE with a slightly smaller cylinder that
starts above the floor (keeps a bottom) and pokes out of the top (opens the mug).
"""
import bpy
import math

H, R, WALL, BOTTOM = 0.10, 0.04, 0.005, 0.006

bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=R, depth=H, location=(0, 0, H / 2))
body = bpy.context.active_object
body.name = "Mug_Body"

cut_depth = H - BOTTOM + 0.01
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=R - WALL, depth=cut_depth,
                                    location=(0, 0, BOTTOM + cut_depth / 2))
cutter = bpy.context.active_object
mod = body.modifiers.new("Cavity", "BOOLEAN")
mod.operation = "DIFFERENCE"
mod.object = cutter
bpy.context.view_layer.objects.active = body
bpy.ops.object.modifier_apply(modifier=mod.name)
bpy.data.objects.remove(cutter, do_unlink=True)

MAJOR, MINOR = 0.025, 0.006
bpy.ops.mesh.primitive_torus_add(major_radius=MAJOR, minor_radius=MINOR,
                                 location=(R + MAJOR * 0.55, 0, H * 0.55),
                                 rotation=(math.radians(90), 0, 0))
handle = bpy.context.active_object
handle.name = "Mug_Handle"
handle.scale = (1.0, 1.3, 1.0)   # local Y points up (world Z) after the X rotation: taller loop

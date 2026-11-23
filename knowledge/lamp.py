"""TITLE: Table lamp with round base, pole and cone shade
TAGS: lamp, light, shade, cone, pole, base, cylinder, stacking
NOTES: Stack parts along Z: each part's bottom z equals the top z of the part below. A cone with
radius1 (bottom) larger than radius2 (top) makes an open-looking lamp shade.
"""
import bpy

BASE_R, BASE_H = 0.09, 0.03
POLE_R, POLE_H = 0.012, 0.35
SHADE_H = 0.18
bpy.ops.mesh.primitive_cylinder_add(radius=BASE_R, depth=BASE_H, location=(0, 0, BASE_H / 2))
bpy.context.active_object.name = "Lamp_Base"
bpy.ops.mesh.primitive_cylinder_add(radius=POLE_R, depth=POLE_H, location=(0, 0, BASE_H + POLE_H / 2))
bpy.context.active_object.name = "Lamp_Pole"
bpy.ops.mesh.primitive_cone_add(radius1=0.14, radius2=0.07, depth=SHADE_H,
                                location=(0, 0, BASE_H + POLE_H + SHADE_H / 2 - 0.04))
bpy.context.active_object.name = "Lamp_Shade"

"""TITLE: Camping dome tent with curved poles, fabric shell, door flap and guy lines
TAGS: tent, camping tent, dome tent, camp, outdoor, poles, fabric, door, guy ropes, pegs, camping, nature, game asset
NOTES: The shell is a UV sphere cut to its upper half (vertices below the centre removed) and squashed to a
dome on the ground; two crossing poles are curve tubes following arcs over the dome (x = R cos t, z
= H sin t) rotated 45 deg apart; the door is a darker half-ellipse flap slightly in front of the
shell (-Y); guy lines are thin tubes from the dome sides to small pegs on the ground.
"""
import bpy
import math

def asset_root(name):
    """Empty at the origin = asset pivot at the base centre; parent every part to it."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    return root


def cyl(name, radius, depth, center, rot=(0, 0, 0), verts=32, parent=None, radius2=None):
    """Cylinder (or cone/taper when radius2 is given) centred at `center`, smooth by angle."""
    if radius2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=center, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=radius, radius2=radius2, depth=depth,
                                        location=center, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    if parent:
        o.parent = parent
    return o


def tube(name, points, radius, parent=None, cyclic=False):
    """Round pipe along a smooth bezier through `points`; radius may be a number or one value per point."""
    radii = radius if isinstance(radius, (list, tuple)) else [radius] * len(points)
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", 1.0, 4, True
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, co, r in zip(sp.bezier_points, points, radii):
        bp.co, bp.radius = co, r
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    sp.use_cyclic_u = cyclic
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.shade_smooth()
    o.select_set(False)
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


R, H = 1.1, 1.2
root = asset_root("Tent")
bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1)
shell = bpy.context.active_object
shell.name = "Tent_Shell"
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="DESELECT")
bpy.ops.object.mode_set(mode="OBJECT")
for v in shell.data.vertices:
    v.select = v.co.z < -1e-4
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.delete(type="VERT")
bpy.ops.object.mode_set(mode="OBJECT")
shell.scale = (R, R * 0.9, H)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
sol = shell.modifiers.new("Fabric", "SOLIDIFY")
sol.thickness = 0.01
bpy.ops.object.modifier_apply(modifier=sol.name)
bpy.ops.object.shade_smooth()
shell.parent = root
for k, rz in enumerate((45, -45)):
    a = math.radians(rz)
    pts = [(math.cos(t) * R * 1.01 * math.cos(a), math.cos(t) * R * 0.91 * math.sin(a), math.sin(t) * H * 1.01)
           for t in [math.pi * j / 8 for j in range(9)]]
    tube(f"Tent_Pole_{k}", pts, 0.012, parent=root)
door = sphere("Tent_Door", (0, -R * 0.9 + 0.005, 0.0), (0.4, 0.02, 0.85), segs=24, parent=root)
for v in door.data.vertices:
    v.co.z = max(v.co.z, 0.0)
for i, (x, y) in enumerate([(R * 1.5, 0), (-R * 1.5, 0), (0, R * 1.4)]):
    tube(f"Tent_GuyLine_{i}", [(x * 0.62, y * 0.62, H * 0.6), (x, y, 0.02)], 0.004, parent=root)
    cyl(f"Tent_Peg_{i}", 0.01, 0.06, (x, y, 0.03), verts=8, parent=root)

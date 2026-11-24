"""TITLE: Fallen wooden log lying on the ground with bark bumps, cut end rings and a broken branch stub
TAGS: log, fallen log, timber, firewood, trunk, wood, bark, tree rings, forest floor, nature, cylinder, noise, seed, game asset
NOTES: A horizontal log = cylinder rotated 90 deg around Y (axis along X) lying with its bottom at z = 0
(centre z = radius). Bark: every side vertex is pushed along its radial direction by mathutils.noise
(end-cap vertices are left flat so the cut faces stay clean). Tree rings are thin flat tori pressed
onto each cut end. A short tapered branch stub sticks out of the side.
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


from mathutils import Vector, noise
SEED, L, R = 2, 1.4, 0.16
root = asset_root("Log")
bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=R, depth=L, location=(0, 0, R), rotation=(0, math.radians(90), 0))
log = bpy.context.active_object
log.name = "Log_Body"
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.subdivide(number_cuts=3)
bpy.ops.object.mode_set(mode="OBJECT")
off = Vector((SEED * 2.0, 1.0, 0.5))
for v in log.data.vertices:
    radial = Vector((v.co.x, v.co.y, 0))                    # local axis is Z before the rotation
    if radial.length > R * 0.95:
        v.co += radial.normalized() * noise.noise(v.co * 9 + off) * R * 0.12
bpy.ops.object.shade_smooth_by_angle(angle=math.radians(50))
log.parent = root
for i, sx in enumerate((-1, 1)):
    for k, rr in enumerate((R * 0.75, R * 0.45, R * 0.2)):
        bpy.ops.mesh.primitive_torus_add(major_radius=rr, minor_radius=0.004, location=(sx * L / 2, 0, R),
                                         rotation=(0, math.radians(90), 0))
        ring = bpy.context.active_object
        ring.name = f"Log_Ring_{i}_{k}"
        ring.parent = root
cyl("Log_BranchStub", 0.04, 0.2, (0.2, -R - 0.05, R + 0.05), rot=(math.radians(70), 0, 0), radius2=0.02, parent=root)

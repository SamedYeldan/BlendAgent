"""TITLE: Small arched wooden footbridge with planks, curved stringers, posts and handrails
TAGS: bridge, footbridge, arched bridge, wooden bridge, garden bridge, creek, river, planks, arch, curve, handrail, posts, park, game asset
NOTES: Everything follows one arch function z(x) = RISE * sin(pi * t), t = (x + L/2) / L, so the ends
touch the ground and the middle is highest. Deck planks are boxes placed along x, each lifted to z(x)
and rotated around Y by the arch slope (atan of the derivative) so they lie on the curve. Two curved
stringers (beams under the deck edges) and two handrails are bezier curves through points of the
same arch, turned into tubes. Posts stand on the stringers and reach the handrails. Length along X.
"""
import bpy
import math

L, WIDTH, RISE, PLANK_W, RAIL_H = 4.0, 1.2, 0.6, 0.12, 0.9
root = bpy.data.objects.new("Bridge", None)
bpy.context.scene.collection.objects.link(root)


def arch_z(x):
    return RISE * math.sin(math.pi * (x + L / 2) / L)


def arch_slope(x):
    return RISE * math.pi / L * math.cos(math.pi * (x + L / 2) / L)


def tube(name, points, radius):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", radius, 3
    cu.use_fill_caps = True
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, co in zip(sp.bezier_points, points):
        bp.co = co
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.shade_smooth()
    o.select_set(False)
    o.parent = root
    return o


STRINGER_R, DECK_T = 0.07, 0.04
xs = [-L / 2 + L * i / 16 for i in range(17)]
for side, y in (("L", -WIDTH / 2 + 0.08), ("R", WIDTH / 2 - 0.08)):
    tube(f"Bridge_Stringer_{side}", [(x, y, arch_z(x) + STRINGER_R) for x in xs], STRINGER_R)

n = int(L / (PLANK_W + 0.015))
for i in range(n):
    x = -L / 2 + (i + 0.5) * L / n
    z = arch_z(x) + 2 * STRINGER_R + DECK_T / 2
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, z))
    p = bpy.context.active_object
    p.name = f"Bridge_Plank_{i}"
    p.dimensions = (PLANK_W, WIDTH, DECK_T)
    p.rotation_euler.y = -math.atan(arch_slope(x))
    p.parent = root

for side, y in (("L", -WIDTH / 2 + 0.05), ("R", WIDTH / 2 - 0.05)):
    tube(f"Bridge_Handrail_{side}", [(x, y, arch_z(x) + 2 * STRINGER_R + RAIL_H) for x in xs[1:-1]], 0.035)
    for k, x in enumerate([-L / 2 + L * f for f in (0.08, 0.3, 0.5, 0.7, 0.92)]):
        base_z = arch_z(x) + 2 * STRINGER_R
        h = RAIL_H + 0.02
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, base_z + h / 2))
        post = bpy.context.active_object
        post.name = f"Bridge_Post_{side}_{k}"
        post.dimensions = (0.07, 0.07, h)
        post.parent = root

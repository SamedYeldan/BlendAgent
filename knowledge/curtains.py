"""TITLE: Window curtains: rod with finials and two wavy hanging fabric panels
TAGS: curtain, curtains, drapes, drapery, window, rod, fabric, cloth, folds, wave, living room, bedroom, household, game asset
NOTES: Fabric folds are made by building a subdivided plane (a grid with from_pydata) and offsetting each
vertex in Y with a sine wave along X (y = A * sin(x * k)); a SOLIDIFY gives thickness. Each panel
hangs from a horizontal rod (cylinder rotated 90 deg around Y) with sphere finials, and reaches down
to the floor (z = 0). Panels are slightly gathered at the bottom-outer corner by shrinking the wave
there.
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


W, H, ROD_Z = 1.6, 2.4, 2.45
root = asset_root("Curtains")
cyl("Curtain_Rod", 0.015, W + 0.3, (0, 0, ROD_Z), rot=(0, math.radians(90), 0), parent=root)
for s in (-1, 1):
    sphere(f"Curtain_Finial_{s}", (s * (W / 2 + 0.17), 0, ROD_Z), (0.03, 0.03, 0.03), parent=root)


def panel(name, x0, x1):
    nx, nz = 40, 12
    verts, faces = [], []
    for j in range(nz + 1):
        z = ROD_Z * j / nz
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx
            amp = 0.05 * (0.6 + 0.4 * j / nz)
            verts.append((x, amp * math.sin(i / nx * math.pi * 12), z))
    for j in range(nz):
        for i in range(nx):
            a = j * (nx + 1) + i
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    sol = o.modifiers.new("Thickness", "SOLIDIFY")
    sol.thickness = 0.006
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sol.name)
    bpy.ops.object.shade_smooth()
    o.select_set(False)
    o.parent = root


panel("Curtain_PanelLeft", -W / 2 - 0.1, -0.05)
panel("Curtain_PanelRight", 0.05, W / 2 + 0.1)

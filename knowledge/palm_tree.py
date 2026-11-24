"""TITLE: Palm tree with curved segmented trunk and a crown of drooping fronds
TAGS: palm tree, palm, coconut tree, tropical, beach, island, fronds, leaves, curved trunk, segments, nature, radial, curve, game asset
NOTES: The trunk follows a curve: positions p(t) = (bend * t^2, 0, H * t). It is built from stacked short
tapered segments (cones) placed along p(t) and rotated to follow the tangent, which gives the ringed
palm look. The crown: N fronds at angle i * 2*pi/N; each frond is a curve tube (rachis) arching out
and down, carrying pairs of leaflets (thin flattened spheres) along it. A few coconuts (spheres)
hang under the crown.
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


from mathutils import Vector
H, BEND, N = 4.0, 0.9, 8
root = asset_root("Palm_Tree")
p = lambda t: Vector((BEND * t * t, 0, H * t + 0.02))   # +2 cm: tilted base segments must not dip below z = 0
SEG = 14
for i in range(SEG):
    t0, t1 = i / SEG, (i + 1) / SEG
    a, b = p(t0), p(t1)
    seg = cyl(f"Palm_TrunkSeg_{i}", 0.17 - 0.07 * t0, (b - a).length * 1.08, (a + b) / 2, verts=14,
              radius2=0.15 - 0.07 * t1, parent=root)
    seg.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
top = p(1.0)
for i in range(N):
    ang = i * 2 * math.pi / N
    d = Vector((math.cos(ang), math.sin(ang), 0))
    pts = [top, top + d * 0.7 + Vector((0, 0, 0.35)), top + d * 1.5 + Vector((0, 0, 0.1)), top + d * 2.1 + Vector((0, 0, -0.5))]
    tube(f"Palm_Rachis_{i}", pts, [0.03, 0.02, 0.012, 0.004], parent=root)
    side = Vector((-d.y, d.x, 0))
    for k in range(1, 13):
        t = k / 13
        q = pts[0].lerp(pts[1], t * 2) if t < 0.5 else pts[1].lerp(pts[3], (t - 0.5) * 2)
        length = 0.45 * math.sin(math.pi * (0.15 + 0.85 * t))       # longest leaflets mid-frond
        for sgn in (-1, 1):
            # leaflet points sideways, swept towards the frond tip and drooping down
            ld = (side * sgn + d * 0.6 + Vector((0, 0, -0.5))).normalized()
            leaf = sphere(f"Palm_Leaflet_{i}_{k}_{sgn}", q + ld * length / 2, (length / 2, 0.035, 0.006),
                          segs=10, parent=root)
            leaf.rotation_euler = ld.to_track_quat("X", "Z").to_euler()
for k in range(3):
    a = k * 2 * math.pi / 3
    sphere(f"Palm_Coconut_{k}", top + Vector((math.cos(a) * 0.14, math.sin(a) * 0.14, -0.15)), (0.09, 0.09, 0.1), parent=root)

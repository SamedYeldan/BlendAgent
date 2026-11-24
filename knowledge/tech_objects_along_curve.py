"""TITLE: TECHNIQUE: place objects evenly along a curve (winding garden path with lamp posts and a fence)
TAGS: technique, along a curve, follow path, path, spline, bezier, evenly spaced, tangent, orientation, curve sampling, lamp posts, fence, route, road
NOTES: Sample a bezier curve into points with mathutils.geometry.interpolate_bezier(p0, h0, h1, p1, n) for
each segment, compute cumulative length, then pick positions at equal distances (every SPACING
metres) by interpolating along that polyline. Orientation: the tangent t = next - previous; rotate
each object around Z by atan2(t.y, t.x) so it follows the path. Here: a winding path ribbon (a thin
strip mesh built from the sampled points with a left/right offset along the normal), lamp posts
every 2.5 m on one side and fence posts every 0.8 m on the other side, all following the same curve.
"""
import bpy
import math

def asset_root(name):
    """Empty at the origin = asset pivot at the base centre; parent every part to it."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    return root


def box(name, size, center, bevel=0.0, rot=(0, 0, 0), parent=None):
    """Exact-size box (1 m cube + dimensions, scale applied) with optional rounded edges."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=center, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        m = o.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, 3, "ANGLE"
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    if parent:
        o.parent = parent
    return o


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


from mathutils import Vector, geometry
root = asset_root("Garden_Path")
ctrl = [Vector((-5, 0, 0)), Vector((-2, 2, 0)), Vector((1, -1.5, 0)), Vector((5, 1, 0))]
pts = []
for i in range(len(ctrl) - 1):
    a, b = ctrl[i], ctrl[i + 1]
    h0 = a + (b - (ctrl[i - 1] if i > 0 else a)) * 0.3
    h1 = b - ((ctrl[i + 2] if i + 2 < len(ctrl) else b) - a) * 0.3
    seg = geometry.interpolate_bezier(a, h0, h1, b, 24)
    pts += seg if i == 0 else seg[1:]
dist = [0.0]
for i in range(1, len(pts)):
    dist.append(dist[-1] + (pts[i] - pts[i - 1]).length)


def sample(d):
    """Point and tangent at distance d along the path."""
    for i in range(1, len(pts)):
        if dist[i] >= d:
            f = (d - dist[i - 1]) / max(dist[i] - dist[i - 1], 1e-9)
            return pts[i - 1].lerp(pts[i], f), (pts[i] - pts[i - 1]).normalized()
    return pts[-1], (pts[-1] - pts[-2]).normalized()


HALF = 0.6
verts, faces = [], []
for i, p in enumerate(pts):
    t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
    n = Vector((-t.y, t.x, 0))
    verts += [p - n * HALF + Vector((0, 0, 0.0)), p + n * HALF]
    if i:
        faces.append((2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i))
me = bpy.data.meshes.new("Path_Surface")
me.from_pydata([tuple(v) for v in verts], [], faces)
path = bpy.data.objects.new("Path_Surface", me)
bpy.context.scene.collection.objects.link(path)
sol = path.modifiers.new("Thick", "SOLIDIFY")
sol.thickness, sol.offset = 0.03, 1.0
bpy.context.view_layer.objects.active = path
path.select_set(True)
bpy.ops.object.modifier_apply(modifier=sol.name)
low = min(v.co.z for v in path.data.vertices)
for v in path.data.vertices:
    v.co.z -= low                                        # path surface rests on z = 0
path.select_set(False)
path.parent = root
total = dist[-1]
k = 0
d = 0.5
while d < total:
    p, t = sample(d)
    n = Vector((-t.y, t.x, 0))
    pos = p + n * (HALF + 0.3)
    post = cyl(f"Path_LampPost_{k}", 0.04, 2.2, (pos.x, pos.y, 1.1), verts=12, parent=root)
    sphere(f"Path_LampGlobe_{k}", (pos.x, pos.y, 2.3), (0.12, 0.12, 0.12), segs=16, parent=root)
    k += 1
    d += 2.5
k, d = 0, 0.2
while d < total:
    p, t = sample(d)
    n = Vector((-t.y, t.x, 0))
    pos = p - n * (HALF + 0.25)
    fp = box(f"Path_FencePost_{k}", (0.07, 0.07, 0.8), (pos.x, pos.y, 0.4), parent=root)
    fp.rotation_euler.z = math.atan2(t.y, t.x)         # follow the path direction
    k += 1
    d += 0.8

"""Shared low-level tools for the parts library (runs inside Blender, after bpy_helpers.py).

Every parts/*.py file is exec'd into the same globals as the generated script, in file-name order, so this
file (leading underscore) comes first. The helpers from bpy_helpers.py (box, lathe, tube, soft_box, taper,
paint, smooth_profile) are already defined.
"""

import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector, noise


def _sel(obj):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


def _mesh_obj(name, verts, faces, smooth_angle=40):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate()
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    if smooth_angle:
        _sel(obj)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(smooth_angle))
    return obj


def _apply_mods(obj):
    _sel(obj)
    for m in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def _bevel(obj, width, segments=3, angle=30):
    if width <= 0:
        return obj
    m = obj.modifiers.new("Bevel", "BEVEL")
    m.width, m.segments, m.limit_method = width, segments, "ANGLE"
    m.angle_limit = math.radians(angle)
    _apply_mods(obj)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    return obj


def _bake(obj, matrix):
    """Transform the mesh in WORLD space: the object's own location / rotation / scale is first moved into the
    mesh (object transform becomes identity), then `matrix` is applied to the vertices."""
    if obj.type == "MESH":
        obj.data.transform(matrix @ obj.matrix_basis)
        obj.matrix_basis = Matrix.Identity(4)
        obj.data.update()
    return obj


def _lift_to_floor(obj, location):
    """Move the mesh so its lowest point is at local z = 0, centred in x/y, then place it at location."""
    vs = [v.co for v in obj.data.vertices]
    zmin = min(v.z for v in vs)
    obj.data.transform(Matrix.Translation((0, 0, -zmin)))
    obj.data.update()
    obj.location = location
    return obj


def _flat(objs):
    out = []
    for o in objs if isinstance(objs, (list, tuple)) else [objs]:
        if isinstance(o, (list, tuple)):
            out.extend(_flat(o))
        elif o is not None:
            out.append(o)
    return out


def _offset_polygon(pts, d):
    """Move every edge of a closed polygon inwards by d (mitred corners)."""
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    sign = 1.0 if area > 0 else -1.0                   # counter-clockwise: inside is on the left
    out = []
    for i in range(n):
        p0, p1, p2 = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        e1, e2 = (p1 - p0).normalized(), (p2 - p1).normalized()
        n1, n2 = Vector((-e1.y, e1.x)) * sign, Vector((-e2.y, e2.x)) * sign
        bis = n1 + n2
        if bis.length < 1e-6:
            bis = n1
        bis.normalize()
        cos = max(bis.dot(n1), 0.3)
        q = p1 + bis * (d / cos)
        out.append((q.x, q.y))
    return out


def _extrude_outline(name, outlines, depth, bevel=0.0, plane="XZ", resolution=12):
    """Filled 2D shape (first outline = outer border, more outlines = holes) extruded `depth`.
    plane="XZ": stands upright facing -Y, extruded along Y (centred on y = 0). plane="XY": lies flat,
    extruded upwards from z = 0. Uses a POLY curve (sharp corners stay sharp)."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    bevel = min(bevel, depth / 2 * 0.9) if bevel else 0.0
    cu.extrude = max(depth / 2 - bevel, 1e-5)          # the bevel adds to the size: compensate
    cu.bevel_depth = bevel
    outlines = [_offset_polygon(o, bevel if i == 0 else -bevel) for i, o in enumerate(outlines)] if bevel else outlines  # holes grow
    cu.bevel_resolution = 2
    cu.resolution_u = resolution
    for pts in outlines:
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for p, (a, b) in zip(sp.points, pts):
            p.co = (a, b, 0.0, 1.0)
        sp.use_cyclic_u = True
    obj = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(obj)
    _sel(obj)
    bpy.ops.object.convert(target="MESH")
    obj = bpy.context.active_object
    if plane == "XZ":
        _bake(obj, Matrix.Rotation(math.radians(90), 4, "X"))
    else:
        _bake(obj, Matrix.Translation((0, 0, depth / 2)))
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    return obj


def _loop_tube(name, points, radius):
    """Closed round tube through 3D points (rings, piping, hoops)."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", radius, 3, False
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, co in zip(sp.bezier_points, points):
        bp.co = Vector(co)
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    sp.use_cyclic_u = True
    obj = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(obj)
    _sel(obj)
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.shade_smooth()
    return bpy.context.active_object


def _rounded_rect(w, d, r, seg=6):
    """Outline of a w x d rectangle with corner radius r, centred on the origin."""
    r = max(min(r, w / 2 - 1e-4, d / 2 - 1e-4), 0.0)
    if r <= 1e-5:
        return [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    pts = []
    for cx, cy, a0 in ((w / 2 - r, -d / 2 + r, -90), (w / 2 - r, d / 2 - r, 0),
                       (-w / 2 + r, d / 2 - r, 90), (-w / 2 + r, -d / 2 + r, 180)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def _revolve_loop(name, loop, steps=64):
    """Revolve a CLOSED (r, z) outline around Z: tyres, rings, hoops."""
    verts = [(r, 0.0, z) for r, z in loop]
    n = len(verts)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [(i, (i + 1) % n) for i in range(n)], [])
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    m = obj.modifiers.new("Lathe", "SCREW")
    m.axis, m.angle, m.steps, m.render_steps = "Z", math.radians(360), steps, steps
    m.use_merge_vertices, m.merge_threshold, m.use_normal_calculate = True, 0.0001, True
    _apply_mods(obj)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    return obj


def asset(name, parts):
    """Empty root named after the asset at (0, 0, 0); every given part (nested lists are fine) without a parent
    is parented to it. Call it once at the end: asset("Chair", [legs, seat, back]).
    TAGS: asset, root, empty, parent, group, pivot
    EXAMPLE:
        top = make_slab("Top", (0.6, 0.6, 0.03), (0, 0, 0.45), shape="round")
        legs = [make_square_leg(f"Leg_{i}", 0.45, 0.04, 0.03, (x, y, 0)) for i, (x, y) in
                enumerate(((-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)))]
        mat_wood([top] + legs, "oak")
        asset("Side_Table", [top, legs])
    """
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    for o in _flat(parts):
        if o.parent is None and o is not root:
            o.parent = root
    return root


def join(objs, name):
    """Merge several mesh objects (nested lists are fine) into one object named `name` (fewer objects, e.g. 40
    balusters -> one 'Balusters' mesh). Materials are kept per face. Returns the merged object.
    TAGS: join, merge, combine, single mesh
    EXAMPLE:
        bits = [box(f"Brick_{i}", (0.2, 0.1, 0.06), (0.21 * i - 0.21, 0, 0.03), bevel=0.005) for i in range(3)]
        row = join(bits, "Brick_Row")
        mat_stone(row, "brick")
    """
    objs = [o for o in _flat(objs) if o.type == "MESH"]
    if not objs:
        return None
    if len(objs) == 1:
        objs[0].name = name
        return objs[0]
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    obj = bpy.context.active_object
    obj.name = name
    return obj


def _pick(objs, pattern):
    """The objects whose name contains one of the |-separated words (case-insensitive), e.g. "Leg|Foot"."""
    words = [w.strip().lower() for w in str(pattern).split("|") if w.strip()]
    return [o for o in _flat(objs) if any(w in o.name.lower() for w in words)]


def _mats(objs):
    """The materials the objects have now."""
    return {o.active_material for o in _flat(objs) if getattr(o, "active_material", None)}


def _spread(objs, old, new):
    """Give `new` to every object still wearing one of the `old` materials: a material picked for the sofa's
    cushions also covers its base and back frame, which wore the same default fabric."""
    if not new or not old:
        return
    for o in _flat(objs):
        if getattr(o, "data", None) is not None and hasattr(o.data, "materials") and o.active_material in old:
            o.data.materials.clear()
            o.data.materials.append(new)


def _world_bounds(objs):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in _flat(objs) if o.type == "MESH" for c in o.bound_box]
    if not pts:
        return None
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))


def _shift(objs, d):
    for o in _flat(objs):
        if o.parent is None:
            o.location = Vector(o.location) + d


def place_on(objs, support, align="center", offset=(0.0, 0.0)):
    """Put objects ON TOP of a support so they really touch: a glass on its saucer, a lamp on a table, a lid on
    a pot, a vase on a shelf, a roof on walls. align "center": centred over the support (plus offset (dx, dy));
    "keep": keep their x / y. Works on the real built geometry, so no position maths is needed.
    TAGS: place, stack, on top, support, rest, snap, layout, constraint
    EXAMPLE:
        plate = make_plate("Saucer", radius=0.065, depth=0.012, well_radius=0.025)
        cup = make_vessel("Cup", height=0.08, max_radius=0.035, location=(0.3, 0, 0.2))
        place_on(cup, plate)
        mat_ceramic([plate, cup])
    """
    sb, ob = _world_bounds(support), _world_bounds(objs)
    if not sb or not ob:
        return objs
    if align == "center":
        c_s, c_o = (sb[0] + sb[1]) / 2, (ob[0] + ob[1]) / 2
        _shift(objs, Vector((c_s.x - c_o.x + offset[0], c_s.y - c_o.y + offset[1], 0)))
    top = sb[1].z
    if align == "center":            # sits in the support's dish / well: lowest support point under its centre
        top = _surface_z(support, (sb[0] + sb[1]) / 2 + Vector((offset[0], offset[1], 0)), sb[1].z)
    _shift(objs, Vector((0, 0, top - ob[0].z)))
    return objs


def _surface_z(support, xy, fallback, start=None):
    """Height of the support's upper surface at a point (ray cast down from `start`, default 1 m above
    `fallback`), e.g. the well of a saucer. Returns `fallback` when nothing is hit."""
    from mathutils.bvhtree import BVHTree
    best = None
    deps = bpy.context.evaluated_depsgraph_get()
    for o in _flat(support):
        if o.type != "MESH":
            continue
        bvh = BVHTree.FromObject(o, deps)
        inv = o.matrix_world.inverted()
        origin = inv @ Vector((xy.x, xy.y, (fallback + 1.0) if start is None else start))
        direction = (inv.to_3x3() @ Vector((0, 0, -1))).normalized()
        hit = bvh.ray_cast(origin, direction)
        if hit[0] is not None:
            z = (o.matrix_world @ hit[0]).z
            best = z if best is None else max(best, z)
    return best if best is not None else fallback


def settle(groups):
    """Drop every group (an object or a list of objects) straight down until it rests on the floor or on a group
    below it (by bounding boxes), so nothing floats and nothing sinks. Groups are settled bottom-up. Use it once
    after placing several independent items (a still life, things on a shelf).
    TAGS: settle, gravity, drop, floor, rest, snap, layout, constraint
    EXAMPLE:
        a = make_rock("Rock", (0.5, 0.4, 0.3), (0, 0, 0.6), seed=1)
        b = make_bowl("Bowl", location=(0, 0, 1.4))
        settle([a, b])
        mat_stone(a)
        mat_ceramic(b)
    """
    items = [(g, _world_bounds(g)) for g in groups]
    items = [(g, b) for g, b in items if b]
    items.sort(key=lambda gb: gb[1][0].z)
    placed = []
    for g, b in items:
        floor = 0.0
        if placed:       # real surfaces under the group's footprint (centre + inner points), not bounding boxes
            lo, hi = b[0], b[1]
            for fx in (0.5, 0.3, 0.7):
                for fy in (0.5, 0.3, 0.7):
                    xy = Vector((lo.x + (hi.x - lo.x) * fx, lo.y + (hi.y - lo.y) * fy, 0))
                    z = _surface_z(placed, xy, -1e9, start=b[0].z + 0.02)
                    if z <= b[0].z + 0.02:
                        floor = max(floor, z)
        _shift(g, Vector((0, 0, floor - b[0].z)))
        placed += _flat(g)
    return groups

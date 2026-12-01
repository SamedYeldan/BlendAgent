"""Mechanical parts: wheels with tyres, gears, bolts / screws, ridged dial knobs, hanging cables, bent pipes and
screwed access panels. Metric sizes; `location` = bottom centre unless the doc says otherwise.
"""


def _ring_loop(r_in, r_out, half_h, corner):
    """Closed (r, z) outline of a ring with a rounded rectangular section."""
    return [(r_in + (r_out - r_in) / 2 + a, b) for a, b in _rounded_rect(r_out - r_in, 2 * half_h, corner, 4)]


def make_wheel(name, radius=0.33, width=0.09, location=(0, 0, 0), spokes=0, rim_ratio=0.65, axis="X", tread=True):
    """Wheel with a rubber tyre (tread grooves), a rim and a hub; spokes > 0 gives a spoked wheel (bicycle:
    radius 0.34, width 0.035, spokes 24; cart / wagon: spokes 10-12), spokes = 0 a solid dished rim (car, trolley,
    toy). axis: direction of the axle ("X" = rolls along Y, "Y" = rolls along X). location = the point where the
    tyre touches the floor. Returns [tyre, rim, hub(+spokes)].
    TAGS: wheel, tyre, tire, rim, hub, spokes, car, bicycle, cart, wagon, vehicle, mechanical
    RANGES: radius 0.03-1.2, width 0.01-0.5, spokes 0-48, rim_ratio 0.3-0.95
    OPTIONS: axis=X|Y
    EXAMPLE:
        a = make_wheel("Car_Wheel", 0.33, 0.2, (-0.5, 0, 0))
        b = make_wheel("Bike_Wheel", 0.34, 0.04, (0.5, 0, 0), spokes=24, rim_ratio=0.9)
        mat_plastic([a[0], b[0]], (0.04, 0.04, 0.045), glossy=False)
        mat_metal(a[1:] + b[1:], "chrome")
    """
    R, w = radius, width
    rim_r = R * rim_ratio
    hw = w / 2
    tyre_corner = min(R - rim_r, w) * 0.45
    loop = [(rim_r + (R - rim_r) / 2 + a, b) for a, b in _rounded_rect(R - rim_r, w, tyre_corner, 6)]
    if tread:                                              # tread: rows of points with grooves across the face
        flat = [i for i, (r, z) in enumerate(loop) if r > R - 1e-6]
        if len(flat) >= 2:
            i0 = flat[0]
            z0, z1 = loop[flat[0]][1], loop[flat[-1]][1]
            k = 10
            tread_pts = []
            for j in range(k + 1):
                z = z0 + (z1 - z0) * j / k
                dip = 0.012 * R if j % 3 == 2 and 0 < j < k else 0.0
                tread_pts.append((R - dip, z))
            loop = loop[:i0] + tread_pts + loop[flat[-1] + 1:]
    tyre = _revolve_loop(f"{name}_Tyre", loop, steps=72)
    rim_parts = [_revolve_loop(f"{name}_Rim", _ring_loop(rim_r * 0.9, rim_r + 0.004, hw * 0.82, 0.004), steps=72)]
    if spokes:
        hub = lathe(f"{name}_Hub", [(0, -hw * 0.6), (R * 0.06, -hw * 0.6), (R * 0.05, 0), (R * 0.06, hw * 0.6),
                                     (0, hw * 0.6)], smooth=False)
        parts = [hub]
        for i in range(spokes):
            a = 2 * math.pi * i / spokes
            side = hw * 0.5 * (1 if i % 2 else -1)
            p1 = (R * 0.05 * math.cos(a), R * 0.05 * math.sin(a), side)
            p2 = (rim_r * 0.9 * math.cos(a + 0.15), rim_r * 0.9 * math.sin(a + 0.15), side * 0.1)
            parts.append(make_rail(f"{name}_Spoke_{i}", p1, p2, max(R * 0.006, 0.0015), round_rail=True))
        centre = join(parts, f"{name}_Hub")
    else:
        prof = [(0.0, -hw * 0.55), (rim_r * 0.3, -hw * 0.5), (rim_r * 0.6, -hw * 0.2), (rim_r * 0.92, -hw * 0.1),
                (rim_r * 0.92, hw * 0.1), (rim_r * 0.6, hw * 0.05), (rim_r * 0.3, -hw * 0.15), (rim_r * 0.12, -hw * 0.1),
                (rim_r * 0.1, -hw * 0.35), (0.0, -hw * 0.35)]
        centre = lathe(f"{name}_Hub", prof, smooth=False)
        nuts = [make_bolt(f"{name}_Nut_{i}", R * 0.018, (rim_r * 0.22 * math.cos(2 * math.pi * i / 5),
                                                          rim_r * 0.22 * math.sin(2 * math.pi * i / 5), -hw * 0.35),
                          facing="-Z") for i in range(5)]
        centre = join([centre] + nuts, f"{name}_Hub")
    rim = join(rim_parts, f"{name}_Rim")
    out = [tyre, rim, centre]
    rot = Matrix.Rotation(math.radians(90), 4, "Y" if axis == "X" else "X")
    for o in out:
        o.location = (0, 0, 0)
        _bake(o, rot)
        o.location = (location[0], location[1], location[2] + R)
    return out


def make_gear(name, radius=0.05, thickness=0.012, teeth=18, location=(0, 0, 0), hole_radius=0.01, upright=False,
              tooth_depth=None):
    """Spur gear / cog with trapezoid teeth and an axle hole (clockwork, machines, steampunk decoration, bike
    chainring, sprocket). Lies flat by default; upright=True stands it on its edge facing -Y.
    location = bottom centre.
    TAGS: gear, cog, sprocket, clockwork, machine, mechanical, steampunk, teeth
    RANGES: radius 0.005-1.0, thickness 0.002-0.2, teeth 6-120
    EXAMPLE:
        g = make_gear("Gear", 0.06, 0.012, 20, upright=True)
        mat_metal(g, "brass")
    """
    s = 2 * math.pi / teeth
    depth = tooth_depth or min(2.2 * 2 * radius / teeth, radius * 0.25)
    rr = radius - depth
    outline = []
    for i in range(teeth):
        a = i * s
        outline += [(rr * math.cos(a), rr * math.sin(a)), (radius * math.cos(a + 0.28 * s), radius * math.sin(a + 0.28 * s)),
                    (radius * math.cos(a + 0.5 * s), radius * math.sin(a + 0.5 * s)),
                    (rr * math.cos(a + 0.78 * s), rr * math.sin(a + 0.78 * s))]
    shapes = [outline]
    if hole_radius:
        shapes.append([(hole_radius * math.cos(2 * math.pi * k / 32), hole_radius * math.sin(2 * math.pi * k / 32))
                       for k in range(32)])
    obj = _extrude_outline(name, shapes, thickness, bevel=min(thickness * 0.12, 0.002), plane="XY")
    if upright:
        _bake(obj, Matrix.Translation((0, 0, -thickness / 2)))
        _bake(obj, Matrix.Rotation(math.radians(90), 4, "X"))
        _bake(obj, Matrix.Translation((0, 0, radius)))
    obj.location = location
    return obj


def make_bolt(name, radius=0.004, location=(0, 0, 0), kind="hex", length=0.0, facing="+Z", washer=False):
    """Bolt / screw / nut / rivet head sitting ON a surface at `location`, pointing along `facing`
    ("+Z" up from a top surface, "-Y" out of a front face, "-Z" down). kind: "hex" (bolt head / nut), "dome"
    (rivet, button-head screw), "slot" (slotted screw), "cross" (Phillips). length > 0 adds the threaded shaft
    going INTO the surface. radius = shaft radius (head is ~1.8x).
    TAGS: bolt, screw, nut, rivet, fastener, hardware, mechanical, metal, detail
    RANGES: radius 0.001-0.05, length 0.0-0.5
    OPTIONS: kind=hex|dome|slot|cross; facing=+Z|-Y|-Z
    EXAMPLE:
        heads = [make_bolt(f"Bolt_{k}", 0.006, (0.04 * i - 0.06, 0, 0), kind=k, washer=(k == "hex"))
                 for i, k in enumerate(("hex", "dome", "slot", "cross"))]
        mat_metal(heads, "steel")
    """
    hr = radius * 1.8
    parts = []
    z = 0.0
    if washer:
        parts.append(lathe(f"{name}_Washer", [(radius * 1.1, 0), (hr * 1.35, 0), (hr * 1.35, radius * 0.35),
                                              (radius * 1.1, radius * 0.35)], smooth=False))
        parts[-1].data.update()
        z = radius * 0.35
    if kind == "hex":
        hexo = [(hr * math.cos(math.pi / 3 * k), hr * math.sin(math.pi / 3 * k)) for k in range(6)]
        head = _extrude_outline(f"{name}_Head", [hexo], radius * 1.3, bevel=radius * 0.15, plane="XY")
        _bake(head, Matrix.Translation((0, 0, z)))
    else:
        h = radius * (1.1 if kind == "dome" else 0.9)
        head = lathe(f"{name}_Head", [(0, z), (hr, z), (hr * 0.95, z + h * 0.45), (hr * 0.6, z + h * 0.9), (0, z + h)])
        if kind in ("slot", "cross"):
            cuts = [box("_cut", (hr * 2.2, radius * 0.35, h), (0, 0, z + h))]
            if kind == "cross":
                cuts.append(box("_cut2", (radius * 0.35, hr * 2.2, h), (0, 0, z + h)))
            for c in cuts:
                carve(head, c)
    parts.append(head)
    if length > 0:
        parts.append(lathe(f"{name}_Shaft", [(0, -length), (radius * 0.85, -length), (radius, -length + radius),
                                             (radius, 0.0005), (0, 0.0005)], smooth=False))
    obj = join(parts, name)
    if facing == "-Y":
        _bake(obj, Matrix.Rotation(math.radians(90), 4, "X"))
    elif facing == "-Z":
        _bake(obj, Matrix.Rotation(math.radians(180), 4, "X"))
    obj.location = location
    return obj


def make_dial_knob(name, radius=0.02, height=0.018, location=(0, 0, 0), ridges=30, facing="+Z"):
    """Ridged control knob with an indicator line: stove / oven knobs, radio and amplifier dials, volume knobs,
    thermostat, safe dial. location = mounting point on the surface; facing "+Z" (on a top surface) or "-Y" (on a
    front panel).
    TAGS: knob, dial, control, stove, oven, radio, amplifier, button, mechanical, electronics
    RANGES: radius 0.005-0.08, height 0.005-0.06, ridges 8-60
    OPTIONS: facing=+Z|-Y
    EXAMPLE:
        k = make_dial_knob("Knob", 0.022, 0.02)
        mat_plastic(k, (0.08, 0.08, 0.09))
    """
    body = make_gear(f"{name}_Body", radius, height * 0.75, ridges, hole_radius=0, tooth_depth=radius * 0.06)
    cap = lathe(f"{name}_Cap", [(0, height * 0.7), (radius * 0.9, height * 0.7), (radius * 0.8, height * 0.92),
                                (radius * 0.5, height), (0, height)])
    mark = box(f"{name}_Mark", (radius * 0.12, radius * 0.7, 0.0012), (0, -radius * 0.45, height + 0.0003))
    obj = join([body, cap, mark], name)
    if facing == "-Y":
        _bake(obj, Matrix.Rotation(math.radians(90), 4, "X"))
    obj.location = location
    return obj


def make_cable(name, p1, p2, sag=0.15, radius=0.005):
    """Cable / wire / rope / chain-like line hanging between two world points with a natural sag (power lines,
    lamp cords, ropes between posts, hammock ropes, washing lines). sag = how far the middle hangs down.
    TAGS: cable, wire, rope, cord, power line, hanging, sag, catenary, mechanical
    RANGES: sag 0.0-3.0, radius 0.001-0.1
    EXAMPLE:
        posts = [box(f"Post_{i}", (0.06, 0.06, 1.2), (x, 0, 0.6)) for i, x in enumerate((-0.8, 0.8))]
        c = make_cable("Rope", (-0.8, 0, 1.15), (0.8, 0, 1.15), sag=0.25, radius=0.008)
        mat_wood(posts, "weathered")
        mat_fabric(c, (0.6, 0.5, 0.35))
    """
    a, b = Vector(p1), Vector(p2)
    pts = []
    for i in range(11):
        t = i / 10
        p = a.lerp(b, t)
        p.z -= 4 * sag * t * (1 - t)
        pts.append(tuple(p))
    return tube(name, pts, radius)


def make_pipe(name, points, radius=0.03, bend_radius=None, flanges=True):
    """Pipe through 3D world points with STRAIGHT runs and smooth bends at the corners, optional flanges at both
    ends (plumbing, industrial pipes, exhaust, railings with round bends, drain pipes, conduits, a handrail).
    TAGS: pipe, tube, plumbing, industrial, flange, elbow, conduit, exhaust, handrail, mechanical
    RANGES: radius 0.004-0.6
    EXAMPLE:
        p = make_pipe("Pipe", [(-0.6, 0, 0.0), (-0.6, 0, 0.6), (0.4, 0, 0.6), (0.4, 0.4, 0.6)], 0.04)
        mat_metal(p, "copper")
    """
    pts = [Vector(p) for p in points]
    br = bend_radius or radius * 2.5
    path = [pts[0]]
    for i in range(1, len(pts) - 1):
        p0, p, p2 = pts[i - 1], pts[i], pts[i + 1]
        d1, d2 = (p - p0), (p2 - p)
        f = min(br, d1.length * 0.45, d2.length * 0.45)
        pa, pb = p - d1.normalized() * f, p + d2.normalized() * f
        for k in range(9):
            t = k / 8
            path.append(pa * (1 - t) ** 2 + p * 2 * t * (1 - t) + pb * t * t)
    path.append(pts[-1])
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", radius, 5, True
    sp = cu.splines.new("POLY")
    sp.points.add(len(path) - 1)
    for sp_pt, co in zip(sp.points, path):
        sp_pt.co = (co.x, co.y, co.z, 1.0)
    obj = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(obj)
    _sel(obj)
    bpy.ops.object.convert(target="MESH")
    obj = bpy.context.active_object
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(50))
    if not flanges:
        return obj
    parts = [obj]
    for end, nxt in ((pts[0], pts[1]), (pts[-1], pts[-2])):
        d = (end - nxt).normalized()
        fl = lathe(f"{name}_Flange", [(radius * 0.9, 0), (radius * 1.6, 0), (radius * 1.6, radius * 0.4),
                                      (radius * 1.1, radius * 0.55), (radius * 0.9, radius * 0.55)], smooth=False)
        _bake(fl, d.to_track_quat("Z", "Y").to_matrix().to_4x4())
        fl.location = end - d * radius * 0.55
        parts.append(fl)
    return join(parts, name)


def make_panel(name, size=(0.4, 0.3), location=(0, 0, 0), depth=0.01, screws=True, vents=0, corner_radius=0.015):
    """Flat metal / plastic plate standing in the XZ plane facing -Y, with corner screws and optional vent
    louvres: access panels, control panels, machine covers, signs, name plates, electrical boxes, speaker grilles.
    location = bottom centre of its BACK face (put it on the front of a box at y = box front).
    TAGS: panel, plate, cover, access panel, control panel, vent, louvre, sign, machine, electronics, mechanical
    RANGES: depth 0.002-0.05, vents 0-20, corner_radius 0.0-0.1
    EXAMPLE:
        p = make_panel("Panel", (0.4, 0.3), (0, 0, 0), vents=5)
        mat_metal(p, "aluminium")
    """
    w, h = size
    x, y, z = location
    plate = _extrude_outline(name, [_rounded_rect(w, h, corner_radius)], depth, bevel=min(depth * 0.3, 0.003))
    _bake(plate, Matrix.Translation((0, -depth / 2, h / 2)))
    parts = [plate]
    if screws:
        m = max(corner_radius, 0.012)
        for sx in (-1, 1):
            for sz in (-1, 1):
                parts.append(make_bolt(f"{name}_Screw", 0.0025, (sx * (w / 2 - m), -depth, h / 2 + sz * (h / 2 - m)),
                                       kind="cross", facing="-Y"))
    for i in range(vents):
        vz = h * 0.25 + h * 0.5 * (i + 0.5) / vents
        slat = box(f"{name}_Vent_{i}", (w * 0.6, 0.006, h * 0.5 / vents * 0.55), (0, -depth - 0.002, vz),
                   rotation=(math.radians(-25), 0, 0))
        parts.append(slat)
    obj = join(parts, name)
    obj.location = (x, y, z)
    return obj

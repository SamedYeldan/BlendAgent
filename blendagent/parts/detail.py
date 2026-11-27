"""Surface detail: bevelled edges, carving (boolean cut), recessed panels, rim rings / hoops, plank boards and
stitch lines. Some act on objects you already built (bevel_edges, carve, inset_panel).
"""


def bevel_edges(obj, width=0.005, segments=3, angle=30):
    """Round off the sharp edges of an existing mesh object (anything boxy looks real with a small bevel:
    0.002-0.005 for furniture, 0.01-0.03 for big blocks). Returns the object.
    TAGS: bevel, chamfer, rounded edges, detail, smooth, modifier
    EXAMPLE:
        b = box("Block", (0.4, 0.3, 0.25), (0, 0, 0.125))
        bevel_edges(b, 0.02)
        mat_stone(b, "concrete")
    """
    return _bevel(obj, width, segments, angle)


def carve(target, cutter, keep_cutter=False):
    """Cut the shape of `cutter` out of `target` (boolean difference) and delete the cutter: holes, slots,
    notches, keyholes, engraved grooves, a sink basin in a counter, windows in a wall, a mouse hole.
    Make the cutter slightly longer than the cut so it goes all the way through. Returns the target.
    TAGS: boolean, cut, hole, carve, slot, notch, engrave, subtract, detail
    EXAMPLE:
        wall = box("Wall", (1.2, 0.15, 1.0), (0, 0, 0.5), bevel=0.004)
        carve(wall, box("Hole", (0.4, 0.3, 0.5), (0, 0, 0.55)))
        mat_stone(wall, "brick")
    """
    m = target.modifiers.new("Carve", "BOOLEAN")
    m.operation, m.object = "DIFFERENCE", cutter
    if hasattr(m, "solver"):
        m.solver = "EXACT"
    _apply_mods(target)
    if not keep_cutter:
        bpy.data.objects.remove(cutter, do_unlink=True)
    return target


def inset_panel(obj, normal=(0, -1, 0), inset=0.03, depth=0.006):
    """Recess a panel into every face of `obj` that points along `normal` (default the front, -Y): drawer and
    door fronts, raised / sunken panels on cabinets, machine casings, framed wall panels, picture frames.
    depth > 0 sinks the panel in, depth < 0 raises it. Returns the object.
    TAGS: inset, panel, recess, raised panel, frame, door, drawer, cabinet, detail
    EXAMPLE:
        d = box("Cabinet", (0.6, 0.45, 0.8), (0, 0, 0.4), bevel=0.003)
        inset_panel(d, (0, -1, 0), 0.05, 0.006)
        mat_wood(d, painted=(0.75, 0.72, 0.62))
    """
    n = Vector(normal).normalized()
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    faces = [f for f in bm.faces if f.normal.dot(n) > 0.95]
    if faces:
        bmesh.ops.inset_region(bm, faces=faces, thickness=inset, depth=-depth, use_even_offset=True)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return obj


def make_rim_ring(name, radius=0.05, location=(0, 0, 0.1), thickness=0.004, band=0.0):
    """Ring around something round, centred on `location` (its centre point, at the ring's height): rolled rim
    lip of a cup / pot / bucket, barrel hoops (band = hoop height, flat metal strip), pipe collars, lamp shade
    rings, bracelet. radius = distance from the axis to the ring centre line: the body's radius at that height
    plus about `thickness`, so the ring sits on the surface.
    TAGS: ring, rim, lip, hoop, band, barrel, collar, torus, detail
    EXAMPLE:
        body = make_vessel("Barrel", outline=[[0, 0.88], [0.5, 1], [1, 0.88]], height=0.4, max_radius=0.15, wall=0.01)
        hoops = [make_rim_ring(f"Hoop_{i}", r, (0, 0, h), 0.004, band=0.03)
                 for i, (h, r) in enumerate(((0.06, 0.141), (0.2, 0.153), (0.34, 0.141)))]
        mat_wood(body, "pine")
        mat_metal(hoops, "iron")
    """
    if band:
        loop = [(radius + a, b) for a, b in _rounded_rect(thickness * 2, band, thickness * 0.8, 3)]
    else:
        loop = [(radius + thickness * math.cos(2 * math.pi * k / 12), thickness * math.sin(2 * math.pi * k / 12))
                for k in range(12)]
    obj = _revolve_loop(name, loop, steps=64)
    obj.location = location
    return obj


def make_planks(name, size=(1.0, 1.2), location=(0, 0, 0), plank_width=0.12, thickness=0.02, gap=0.003,
                orientation="wall", seed=0):
    """Boards laid side by side with small gaps and slight irregularity: wooden walls, fences, crates, floors,
    decks, doors of sheds, table tops of rustic tables, pallets. orientation "wall": vertical boards in the XZ
    plane facing -Y, size = (width, height); "floor": boards lying flat along Y, size = (width x, length y).
    location = bottom centre (wall: of the back face). One mesh object.
    TAGS: planks, boards, wood, fence, floor, deck, crate, wall, rustic, shed, detail
    EXAMPLE:
        w = make_planks("Plank_Wall", (1.0, 1.2), seed=1)
        mat_wood(w, "weathered")
    """
    rnd = random.Random(seed)
    W, L = size
    n = max(1, round(W / (plank_width + gap)))
    pw = (W - gap * (n - 1)) / n
    x, y, z = location
    parts = []
    for i in range(n):
        cx = x - W / 2 + pw / 2 + i * (pw + gap)
        dl = rnd.uniform(-0.012, 0.012)
        if orientation == "floor":
            b = box(f"{name}_{i}", (pw, L + dl, thickness), (cx, y, z + thickness / 2), bevel=0.002)
        else:
            b = box(f"{name}_{i}", (pw, thickness, L + dl), (cx, y - thickness / 2, z + (L + dl) / 2), bevel=0.002)
            b.rotation_euler.y = rnd.uniform(-0.004, 0.004)
        parts.append(b)
    bpy.context.view_layer.update()
    for b in parts:
        _sel(b)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    return join(parts, name)


def make_stitch_line(name, points, spacing=0.012, size=0.004):
    """Row of small stitches along a path of world points (seams on leather sofas, bags, saddles, balls, shoes,
    quilts; sewn hems). Put the points ON the surface. One mesh object.
    TAGS: stitch, seam, sewing, leather, upholstery, quilt, bag, detail
    EXAMPLE:
        pad = soft_box("Pad", (0.5, 0.35, 0.06), (0, 0, 0.03), roundness=0.2)
        s = make_stitch_line("Seam", [(-0.21, -0.13, 0.061), (0.21, -0.13, 0.061), (0.21, 0.13, 0.061),
                                      (-0.21, 0.13, 0.061), (-0.21, -0.13, 0.061)])
        mat_fabric(pad, (0.35, 0.2, 0.12), "leather")
        mat_fabric(s, (0.9, 0.85, 0.7))
    """
    pts = [Vector(p) for p in points]
    parts = []
    for a, b in zip(pts, pts[1:]):
        d = b - a
        n = max(1, int(d.length / spacing))
        rot = d.to_track_quat("Y", "Z").to_matrix().to_4x4()
        for k in range(n):
            c = a + d * ((k + 0.5) / n)
            s = box(f"{name}_s", (size * 0.4, spacing * 0.55, size * 0.35), (0, 0, 0))
            _bake(s, rot)
            s.location = c
            parts.append(s)
    return join(parts, name)

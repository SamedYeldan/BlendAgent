"""Patterns / layout: repeat objects you already built. Linear and circular arrays, placement along a path,
random scatter and mirrored copies. They take one object or a list (a group of parts, e.g. a drawer) and
return a list with the original first. Copies share the mesh (light) and keep its material.
"""


def _dupe(objs, suffix):
    out = []
    for o in _flat(objs):
        c = o.copy()
        c.name = f"{o.name}_{suffix}"
        bpy.context.scene.collection.objects.link(c)
        out.append(c)
    return out


def _group(objs):
    g = _flat(objs)
    return g if isinstance(objs, (list, tuple)) else g[0]


def array_linear(objs, count=5, offset=(0.3, 0, 0)):
    """`count` copies in a row, each moved by `offset` (x, y, z) from the previous one: fence posts, shelves
    (offset in z), books on a shelf, steps, columns of an arcade, piano keys, slats, planks. Returns a list of
    `count` items (each an object, or a list when you passed a list).
    TAGS: array, repeat, row, linear, copies, fence, shelves, slats, pattern, layout
    EXAMPLE:
        post = box("Post", (0.08, 0.08, 1.0), (0, 0, 0.5), bevel=0.006)
        posts = array_linear(post, 6, (0.4, 0, 0))
        rail = make_rail("Rail", (0, -0.055, 0.85), (2.0, -0.055, 0.85), 0.05, 0.03)   # on the post fronts
        mat_wood(posts + [rail], "weathered")
    """
    out = [_group(objs)]
    off = Vector(offset)
    for i in range(1, count):
        cs = _dupe(objs, i)
        for c in cs:
            c.location = Vector(c.location) + off * i
        out.append(cs if isinstance(objs, (list, tuple)) else cs[0])
    return out


def array_circular(objs, count=8, center=(0, 0, 0), face_out=True):
    """`count` copies evenly around a vertical axis through `center`, keeping each copy's distance to it (build
    the first one at its place, e.g. in front of the centre at -Y): chairs around a round table, petals, spokes,
    columns of a round temple, candles on a cake, clock marks, stones around a fire, legs of a round stool.
    face_out=True turns each copy with the circle. Returns a list of `count` items.
    TAGS: circular array, radial, around, ring, petals, chairs around table, pattern, layout
    EXAMPLE:
        stone = make_rock("Stone", (0.22, 0.16, 0.14), (0, -0.45, 0), seed=1)
        ring = array_circular(stone, 9)
        logs = [make_rail(f"Log_{i}", (math.cos(a) * 0.3, math.sin(a) * 0.3, 0.035), (0, 0, 0.3), 0.07, round_rail=True)
                for i, a in enumerate((0.3, 2.4, 4.5))]
        mat_stone(ring, "granite")
        mat_wood(logs, "dark")
    """
    c = Vector(center)
    out = [_group(objs)]
    for i in range(1, count):
        a = 2 * math.pi * i / count
        rot = Matrix.Rotation(a, 3, "Z")
        cs = _dupe(objs, i)
        for o in cs:
            o.location = c + rot @ (Vector(o.location) - c)
            if face_out:
                o.rotation_euler.z += a
        out.append(cs if isinstance(objs, (list, tuple)) else cs[0])
    return out


def along_path(objs, points, count=10, align=True):
    """Place `count` copies at equal distances along a smooth path through world points (the object is moved
    onto the path; build it at the origin): stepping stones, lamp posts along a road, fence posts on a curve,
    beads on a string, train of carriages, trees along an avenue. align=True turns each copy along the path.
    Returns a list of `count` items.
    TAGS: path, curve, along, follow, road, avenue, stepping stones, beads, pattern, layout
    EXAMPLE:
        s = make_rock("Step", (0.4, 0.3, 0.06), seed=4, roughness=0.15, flat_base=0.8)
        stones = along_path(s, [(-1.2, -0.6, 0), (-0.3, 0.2, 0), (0.6, -0.1, 0), (1.3, 0.6, 0)], 7)
        mat_stone(stones, "slate")
    """
    pts = [Vector(p) for p in points]
    dense = []
    ext = [pts[0]] + pts + [pts[-1]]
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for k in range(16):
            t = k / 16
            dense.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                                + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    dense.append(pts[-1])
    lens = [0.0]
    for a, b in zip(dense, dense[1:]):
        lens.append(lens[-1] + (b - a).length)
    total = lens[-1] or 1.0
    base = [(Vector(o.location), o.rotation_euler.z) for o in _flat(objs)]
    out = []
    j = 0
    for i in range(count):
        target = total * i / max(count - 1, 1)
        while j < len(lens) - 2 and lens[j + 1] < target:
            j += 1
        seg = (lens[j + 1] - lens[j]) or 1.0
        t = min(max((target - lens[j]) / seg, 0.0), 1.0)
        pos = dense[j].lerp(dense[j + 1], t)
        tan = dense[j + 1] - dense[j]
        ang = math.atan2(tan.y, tan.x) - math.pi / 2 if align else 0.0
        rot = Matrix.Rotation(ang, 3, "Z")
        group = _flat(objs) if i == 0 else _dupe(objs, i)
        for o, (off, rz) in zip(group, base):
            o.location = pos + rot @ off
            o.rotation_euler.z = rz + ang
        out.append(group if isinstance(objs, (list, tuple)) else group[0])
    return out


def scatter(objs, count=20, area=(2.0, 2.0), center=(0, 0, 0), seed=0, scale=(0.8, 1.2), rotate=True,
            min_distance=0.0):
    """Randomly spread `count` copies on the ground: rocks, grass clumps, flowers, mushrooms, trees in a forest,
    leaves on the floor, coins. area = (width, depth) of a rectangle, or one number = radius of a circle.
    Each copy gets a random size factor in `scale` and (rotate=True) a random turn. min_distance keeps copies
    apart. Build the object at the origin; the original is moved too. Returns a list of `count` items.
    TAGS: scatter, random, distribute, forest, grass, flowers, rocks, nature, pattern, layout
    EXAMPLE:
        m = make_blob_body("Mushroom", [(0, 0, 0.012, 0.012), (0, 0, 0.04, 0.012), (0, 0, 0.075, 0.035)])
        shrooms = scatter(m, 12, 0.6, seed=3)
        mat_plastic(shrooms, (0.75, 0.2, 0.15), glossy=False)
    """
    rnd = random.Random(seed)
    c = Vector(center)
    base = [(Vector(o.location), o.rotation_euler.z) for o in _flat(objs)]
    placed = []
    out = []
    for i in range(count):
        for _ in range(40):
            if isinstance(area, (int, float)):
                a, r = rnd.uniform(0, 2 * math.pi), area * math.sqrt(rnd.random())
                p = Vector((math.cos(a) * r, math.sin(a) * r, 0))
            else:
                p = Vector((rnd.uniform(-area[0] / 2, area[0] / 2), rnd.uniform(-area[1] / 2, area[1] / 2), 0))
            if all((p - q).length >= min_distance for q in placed):
                break
        placed.append(p)
        group = _flat(objs) if i == 0 else _dupe(objs, i)
        s = rnd.uniform(*scale)
        turn = rnd.uniform(0, 2 * math.pi) if rotate else 0.0
        rot = Matrix.Rotation(turn, 3, "Z")
        for o, (off, rz) in zip(group, base):
            o.location = c + p + rot @ (off * s)
            o.scale = (s, s, s)
            o.rotation_euler.z = rz + turn
        out.append(group if isinstance(objs, (list, tuple)) else group[0])
    return out


def mirror_copy(objs, axis="X", center=0.0):
    """Mirrored copy across the plane axis = center (x = 0 by default): build the left half of a symmetric
    object (a chair's left legs, a car's left wheels, a left wing, a left armrest), then mirror it. The copy has
    its own mesh (safe to edit). Returns the copies (object, or list when you passed a list).
    TAGS: mirror, symmetry, symmetric, copy, left right, pattern, layout
    EXAMPLE:
        arm = make_upholstered_arm("Arm_L", 0.8, 0.2, 0.6, (-0.5, 0, 0))
        arm_r = mirror_copy(arm, "X")
        seat = make_cushion("Seat", (0.8, 0.8, 0.4), puff=0.1)
        mat_fabric(arm + arm_r + [seat], (0.5, 0.36, 0.28), "leather")
    """
    k = "XYZ".index(axis.upper())
    out = []
    for o in _flat(objs):
        c = o.copy()
        if o.data is not None:
            c.data = o.data.copy()
        c.name = f"{o.name}_Mirror"
        bpy.context.scene.collection.objects.link(c)
        if c.type == "MESH":
            sc = [1.0, 1.0, 1.0]
            sc[k] = -1.0
            m = Matrix.Translation(Vector([center if i == k else 0 for i in range(3)])) @ \
                Matrix.Diagonal((*sc, 1.0)) @ Matrix.Translation(Vector([-center if i == k else 0 for i in range(3)]))
            _bake(c, m)
            c.data.flip_normals()
        out.append(c)
    return out if isinstance(objs, (list, tuple)) else out[0]

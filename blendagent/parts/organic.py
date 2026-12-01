"""Organic shapes: trunks with branches, leaf clusters, single leaves, rocks and smooth blob bodies (metaballs)
for animals, mushrooms, snowmen, fruit, toys. Random shapes take a `seed` (same seed = same shape).
"""


def make_trunk(name, height=3.0, radius=0.16, location=(0, 0, 0), branches=4, seed=1, bend=0.12,
               branch_length=1.0):
    """Tree trunk with a flared base, gently bending and tapering, plus `branches` side branches that grow up
    and out from its upper half (deciduous tree, dead tree, bonsai: small values, coat rack, antlers).
    Returns [trunk, branch...]; every object has a "tip" property = world (x, y, z) of its end, e.g. to put
    make_leaf_cluster(...) on each tip.
    TAGS: tree, trunk, branch, bark, wood, plant, organic, nature, dead tree, forest
    RANGES: height 0.2-20, radius 0.01-1.5, branches 0-12, bend 0.0-0.4, branch_length 0.05-8
    EXAMPLE:
        parts = make_trunk("Tree", 2.6, 0.13, branches=4, seed=3)
        mat_plant(parts, "bark")
        leaves = [make_leaf_cluster(f"Leaves_{i}", 0.55, tuple(p["tip"]), count=70, seed=i) for i, p in enumerate(parts)]
        mat_plant(leaves, "leaf")
    """
    rnd = random.Random(seed)
    x0, y0, z0 = location
    n = 7
    pts, radii = [], []
    dx, dy = rnd.uniform(-1, 1), rnd.uniform(-1, 1)
    for i in range(n):
        t = i / (n - 1)
        off = bend * height * (t ** 1.6)
        pts.append((x0 + dx * off + rnd.uniform(-0.02, 0.02) * t, y0 + dy * off + rnd.uniform(-0.02, 0.02) * t,
                    z0 + t * height))
        radii.append(radius * (1.45 if i == 0 else 1.0) * (1 - 0.62 * t))
    trunk = tube(name, pts, radii)
    trunk["tip"] = list(pts[-1])
    out = [trunk]
    for b in range(branches):
        t = 0.45 + 0.45 * (b + rnd.random() * 0.6) / max(branches, 1)
        k = min(int(t * (n - 1)), n - 2)
        f = t * (n - 1) - k
        start = Vector(pts[k]).lerp(Vector(pts[k + 1]), f)
        r0 = (radii[k] * (1 - f) + radii[k + 1] * f) * 0.6
        az = 2 * math.pi * (b / max(branches, 1)) + rnd.uniform(-0.5, 0.5)
        up = math.radians(rnd.uniform(30, 55))
        L = branch_length * (1.15 - 0.5 * t) * rnd.uniform(0.85, 1.1)
        d = Vector((math.cos(az) * math.cos(up), math.sin(az) * math.cos(up), math.sin(up)))
        bp = [start - d * r0 * 0.5]
        for s in range(1, 4):
            p = start + d * (L * s / 3)
            p.z += 0.15 * L * (s / 3) ** 2                 # curves upwards towards the light
            bp.append(p)
        br = tube(f"{name}_Branch_{b}", [tuple(p) for p in bp], [r0, r0 * 0.75, r0 * 0.5, r0 * 0.25])
        br["tip"] = list(bp[-1])
        out.append(br)
    return out


def _leaf_geo(length, width, kind):
    if kind == "needle":
        return [(0, 0, 0), (-width * 0.06, length * 0.5, 0.0), (0, length, 0), (width * 0.06, length * 0.5, 0.0)]
    return [(0, 0, 0), (-width / 2, length * 0.42, width * 0.12), (0, length, 0), (width / 2, length * 0.42,
                                                                                      width * 0.12)]


def make_leaf_cluster(name, radius=0.8, location=(0, 0, 1.5), count=120, leaf_size=0.12, seed=0, squash=0.8,
                      kind="broad", ground=False, core=True):
    """A clump of foliage: many small leaves on the shell of an (ellipsoid) ball, pointing outwards. location =
    CENTRE of the clump. Tree crowns (several clumps on branch tips), bushes, hedges, shrubs, houseplants,
    flower bushes. kind: "broad" (leaf trees, bushes) or "needle" (pine-like). squash < 1 flattens it vertically.
    A few leaves start at the centre, so a branch tip there really carries the clump. ground=True: a bush
    standing on the floor (leaves below z = 0 are laid flat on it). core=True fills the inside with a lumpy
    foliage mass so the clump reads as dense (False: airy, see-through). One mesh object.
    TAGS: leaves, foliage, crown, bush, shrub, hedge, tree, plant, organic, nature, canopy
    RANGES: radius 0.05-4, count 10-600, leaf_size 0.01-0.5, squash 0.3-1.5
    OPTIONS: kind=broad|needle
    EXAMPLE:
        l = make_leaf_cluster("Bush", 0.5, (0, 0, 0.36), count=160, leaf_size=0.09, seed=2, ground=True)
        mat_plant(l, "leaf")
    """
    rnd = random.Random(seed)
    c = Vector(location)
    verts, faces = [], []
    for i in range(count):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        r = 0.0 if i < 6 else radius * (0.72 + 0.33 * rnd.random() ** 0.5)
        pos = c + Vector((d.x * r, d.y * r, d.z * r * squash))
        s = leaf_size * rnd.uniform(0.75, 1.25)
        geo = _leaf_geo(s, s * 0.55, kind)
        out_dir = (d + Vector((rnd.uniform(-0.4, 0.4), rnd.uniform(-0.4, 0.4), 0.35))).normalized()
        rot = out_dir.to_track_quat("Y", "Z").to_matrix() @ Matrix.Rotation(rnd.uniform(-0.6, 0.6), 3, "Y")
        base = len(verts)
        verts += [tuple(pos + rot @ Vector(g)) for g in geo]
        faces += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
    if core:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
        off = Vector((seed * 7.1, seed * 3.3, seed * 5.7))
        base = len(verts)
        for v in bm.verts:
            p = v.co * (1 + 0.22 * noise.noise(v.co * 2.2 + off))
            verts.append(tuple(c + Vector((p.x * radius * 0.78, p.y * radius * 0.78, p.z * radius * 0.78 * squash))))
        faces += [tuple(base + v.index for v in f.verts) for f in bm.faces]
        bm.free()
    if ground:
        verts = [(x, y, max(z, 0.0)) for x, y, z in verts]
    obj = _mesh_obj(name, verts, faces, smooth_angle=0)
    _sel(obj)
    bpy.ops.object.shade_smooth()
    return obj


def make_leaf(name, length=0.14, width=0.06, location=(0, 0, 0), direction=(0, 1, 0.4), curl=0.25, kind="oval"):
    """One detailed leaf with a folded midrib, curling along its length (houseplant leaves, a leaf on a stem,
    lily pad: kind "round", palm frond leaflets: kind "long", petals: kind "petal"). location = where the leaf
    starts (its stem end); it grows along `direction`.
    TAGS: leaf, petal, plant, houseplant, flower, frond, foliage, organic
    RANGES: length 0.02-1.5, width 0.005-0.8, curl -0.6-0.6
    OPTIONS: kind=oval|round|long|petal
    EXAMPLE:
        leaves = [make_leaf(f"Leaf_{i}", 0.16, 0.07, (0, 0, 0), (math.cos(a), math.sin(a), 0.5))
                  for i, a in enumerate([k * math.pi / 3 for k in range(6)])]
        mat_plant(leaves, "leaf")
    """
    nl, nw = 12, 4
    shape = {"oval": 0.8, "round": 0.45, "long": 1.4, "petal": 0.6}.get(kind, 0.8)
    verts, faces = [], []
    for i in range(nl + 1):
        t = i / nl
        half = width / 2 * (math.sin(math.pi * min(t, 0.999)) ** shape if kind != "petal" else
                            math.sin(math.pi * t * 0.85) ** shape)
        for j in range(-nw, nw + 1):
            s = j / nw
            verts.append((s * half, t * length, curl * length * t * t + abs(s) * half * 0.35))
    row = 2 * nw + 1
    for i in range(nl):
        for j in range(row - 1):
            a = i * row + j
            faces.append((a, a + 1, a + row + 1, a + row))
    obj = _mesh_obj(name, verts, faces, smooth_angle=0)
    obj.modifiers.new("Thick", "SOLIDIFY").thickness = 0.0015
    _apply_mods(obj)
    bpy.ops.object.shade_smooth()
    dvec = Vector(direction).normalized()
    _bake(obj, dvec.to_track_quat("Y", "Z").to_matrix().to_4x4())
    obj.location = location
    return obj


def make_rock(name, size=(0.6, 0.5, 0.4), location=(0, 0, 0), seed=0, roughness=0.35, flat_base=0.3):
    """Natural rock / boulder / stone with an irregular surface and a flat-ish base so it sits on the ground.
    Small stones (size ~0.1), boulders (1-2 m), cliff chunks; scatter several with different seeds.
    TAGS: rock, stone, boulder, pebble, cliff, nature, terrain, organic
    RANGES: roughness 0.0-0.8, flat_base 0.0-0.9
    EXAMPLE:
        rocks = [make_rock(f"Rock_{i}", (0.5 - 0.12 * i, 0.4 - 0.1 * i, 0.3 - 0.06 * i), (0.5 * i - 0.5, 0, 0), seed=i)
                 for i in range(3)]
        mat_stone(rocks, "granite")
    """
    rnd = random.Random(seed)
    off = Vector((rnd.uniform(0, 100), rnd.uniform(0, 100), rnd.uniform(0, 100)))
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    for v in bm.verts:
        p = v.co.copy()
        n1 = noise.noise(p * 1.3 + off)
        n2 = noise.noise(p * 3.5 + off * 1.7)
        v.co = p * (1 + roughness * (0.8 * n1 + 0.25 * n2))
        v.co.z = max(v.co.z, -1 + flat_base)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0] / 2, v.co.y * size[1] / 2, v.co.z * size[2] / 2))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    _sel(obj)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(50))
    return _lift_to_floor(obj, location)


_BLOB_SURFACE = {1.0: 0.394, 2.0: 0.574, 4.0: 0.684}   # measured: surface radius of a metaball of radius 1


def make_blob_body(name, spheres=((0, 0, 0.2, 0.2),), location=(0, 0, 0), resolution=0.012, stiffness=2.0):
    """Smooth organic body that melts several spheres together (metaballs): animal bodies (body + head + legs +
    tail as spheres along their shapes), mushroom caps, snowmen, fruit, toys, clouds, character blobs.
    spheres: (x, y, z, radius) relative to location; a sphere touching the floor has z = radius.
    Chains of small spheres make limbs, necks and tails. One mesh object.
    TAGS: blob, metaball, body, animal, creature, character, snowman, mushroom, cloud, organic, soft, smooth
    EXAMPLE:
        body = [(0, 0, 0.28, 0.17), (0.14, 0, 0.3, 0.15), (0.3, 0, 0.42, 0.11)]
        legs = [(x, y, z, 0.05) for x in (-0.05, 0.17) for y in (-0.07, 0.07) for z in (0.05, 0.13)]
        b = make_blob_body("Creature", body + legs)
        mat_plastic(b, (0.8, 0.55, 0.3), glossy=False)
    """
    mb = bpy.data.metaballs.new(name)
    mb.resolution = mb.render_resolution = resolution
    ks = sorted(_BLOB_SURFACE)
    k = _BLOB_SURFACE[min(ks, key=lambda s: abs(s - stiffness))]
    for x, y, z, r in spheres:
        el = mb.elements.new()
        el.co = (x, y, z)
        el.radius = r / k
        el.stiffness = stiffness
    obj = bpy.data.objects.new(name, mb)
    bpy.context.scene.collection.objects.link(obj)
    _sel(obj)
    bpy.context.view_layer.update()
    bpy.ops.object.convert(target="MESH")
    obj = bpy.context.active_object
    obj.name = name
    bpy.ops.object.shade_smooth()
    zmin = min(v.co.z for v in obj.data.vertices)
    if zmin < 0 or zmin < 0.3 * min(sp[3] for sp in spheres):      # melted spheres: snap the lowest onto the floor
        _bake(obj, Matrix.Translation((0, 0, -zmin)))
    obj.location = location
    return obj

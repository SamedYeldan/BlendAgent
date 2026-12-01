"""Soft bodies: seat / back cushions, throw pillows, bolsters, upholstered arms, curtains.

Shapes are built from dense grids and smoothed, so they bulge and pinch like real fabric.
`location` = bottom centre (curtain: bottom centre of the hem).
"""


def _grid_box(name, size, cuts=8):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def make_cushion(name, size=(0.55, 0.55, 0.14), location=(0, 0, 0), puff=0.25, piping=True, roundness=0.3):
    """Box cushion with a puffy top (sofa / armchair seat and back cushions, bench pad, mattress: puff 0.1,
    dog bed, ottoman top). size = (x, y, z) at the edges; the middle of the top rises by puff * z.
    piping=True adds a piped seam around the top edge. Back cushion: build it flat, then tilt the object
    (rotation_euler x) to lean it against the back.
    TAGS: cushion, seat cushion, back cushion, sofa, armchair, mattress, pad, ottoman, upholstery, soft
    RANGES: puff 0.0-0.5, roundness 0.05-0.45
    EXAMPLE:
        c = make_cushion("Seat_Cushion", (0.6, 0.6, 0.15))
        mat_fabric(c, (0.42, 0.45, 0.5), "linen")
    """
    w, d, t = size
    obj = _grid_box(name, size, cuts=10)
    for v in obj.data.vertices:
        if v.co.z > 0:
            u, s = v.co.x / (w / 2), v.co.y / (d / 2)
            v.co.z += puff * t * max(0.0, (1 - u * u) * (1 - s * s))
    obj.data.update()
    m = obj.modifiers.new("Bevel", "BEVEL")
    m.width, m.segments, m.limit_method = min(w, d, t) * roundness, 3, "ANGLE"
    obj.modifiers.new("Soft", "SUBSURF").levels = 1
    _apply_mods(obj)
    bpy.ops.object.shade_smooth()
    _lift_to_floor(obj, location)
    out = obj
    if piping:
        x, y, z = location
        r = min(w, d, t) * roundness
        ring = [(x + a, y + b, z + t - r * 0.35) for a, b in _rounded_rect(w - r * 0.25, d - r * 0.25, r * 1.2, 3)]
        pipe = _loop_tube(f"{name}_Piping", ring, min(0.006, t * 0.05))
        out = join([obj, pipe], name)
    return out


def make_throw_pillow(name, size=0.45, thickness=0.15, location=(0, 0, 0), pinch=0.55, upright=False):
    """Square throw / decorative pillow: full in the middle, thin seams and pointed corners like a real stuffed
    pillow (bed pillow: size 0.5-0.7, rectangular look by scaling the object in x). upright=True stands it up,
    leaning back (+Y) as on a sofa. location = bottom centre.
    TAGS: pillow, throw pillow, cushion, bed pillow, decorative, sofa, bed, soft, fabric
    RANGES: size 0.25-0.8, thickness 0.06-0.3, pinch 0.2-0.9
    EXAMPLE:
        p = make_throw_pillow("Pillow", 0.45, 0.16)
        mat_fabric(p, (0.75, 0.55, 0.3), "velvet")
    """
    n = 24
    half = size / 2
    verts, faces = [], []
    idx = {}
    for side in (1, -1):
        for i in range(n + 1):
            for j in range(n + 1):
                u, v = -1 + 2 * i / n, -1 + 2 * j / n
                border = i in (0, n) or j in (0, n)
                key = (i, j) if border else (side, i, j)
                if key in idx:
                    continue
                f = max((1 - u * u) * (1 - v * v), 0.0) ** pinch
                x = u * half * (1 + 0.07 * v * v)
                y = v * half * (1 + 0.07 * u * u)
                idx[key] = len(verts)
                verts.append((x, y, side * thickness / 2 * f))
        for i in range(n):
            for j in range(n):
                def k(a, b):
                    return idx[(a, b)] if a in (0, n) or b in (0, n) else idx[(side, a, b)]
                q = (k(i, j), k(i + 1, j), k(i + 1, j + 1), k(i, j + 1))
                faces.append(q if side > 0 else q[::-1])
    obj = _mesh_obj(name, verts, faces, smooth_angle=0)
    obj.modifiers.new("Soft", "SUBSURF").levels = 1
    _apply_mods(obj)
    bpy.ops.object.shade_smooth()
    if upright:
        _bake(obj, Matrix.Rotation(math.radians(-72), 4, "X"))
    return _lift_to_floor(obj, location)


def make_bolster(name, length=0.5, radius=0.09, location=(0, 0, 0), axis="X"):
    """Round bolster / roll pillow with gathered ends, lying along `axis` ("X" or "Y"): neck rolls, sofa arm
    rolls, rolled towels, sausage pillows. location = bottom centre.
    TAGS: bolster, roll, neck roll, round pillow, sofa arm, soft, fabric, cylinder
    RANGES: length 0.15-2.0, radius 0.03-0.25
    OPTIONS: axis=X|Y
    EXAMPLE:
        b = make_bolster("Bolster", 0.5, 0.09)
        mat_fabric(b, (0.8, 0.78, 0.7), "linen")
    """
    L, r = length, radius
    prof = [(0.0, 0.0), (r * 0.5, 0.008), (r * 0.9, 0.05 * L), (r, 0.13 * L), (r, 0.87 * L), (r * 0.9, 0.95 * L),
            (r * 0.5, L - 0.008), (0.0, L)]
    obj = lathe(name, prof)
    _bake(obj, Matrix.Translation((0, 0, -L / 2)))
    _bake(obj, Matrix.Rotation(math.radians(90), 4, "Y" if axis == "X" else "X"))
    return _lift_to_floor(obj, location)


def make_upholstered_arm(name, length=0.85, width=0.22, height=0.6, location=(0, 0, 0), roll=True):
    """Upholstered sofa / armchair arm running along Y: padded block with a rolled (round) top, or a straight
    track arm (roll=False). location = bottom centre. Returns [body, roll].
    TAGS: sofa arm, armrest, armchair, upholstered, rolled arm, padded, sofa, couch, soft
    RANGES: length 0.4-1.2, width 0.08-0.4, height 0.3-0.9
    EXAMPLE:
        parts = make_upholstered_arm("Arm", 0.85, 0.22, 0.62)
        mat_fabric(parts, (0.3, 0.33, 0.38), "linen")
    """
    x, y, z = location
    if not roll:
        return [make_cushion(name, (width, length, height), location, puff=0.05, piping=False, roundness=0.25)]
    rr = width * 0.6
    body = soft_box(f"{name}_Body", (width, length, height - rr), (x, y, z + (height - rr) / 2), roundness=0.12)
    top = make_bolster(f"{name}_Roll", length, rr, (x + width * 0.08, y, z + height - 2 * rr), axis="Y")
    return [body, top]


def make_curtain(name, width=1.4, height=2.4, location=(0, 0, 0), folds=7, depth=0.07, rod=True):
    """Hanging curtain / drape with vertical folds that flare a little at the hem, plus a rod on top
    (rod=True). Hangs in the XZ plane facing -Y; location = bottom centre of the hem. Also: shower curtain,
    stage curtain, tent flap, banner (folds=2, depth=0.01). Returns [panel, rod].
    TAGS: curtain, drape, cloth, fabric, folds, window, rod, banner, textile, soft
    RANGES: width 0.3-4.0, height 0.5-3.5, folds 1-20, depth 0.0-0.2
    EXAMPLE:
        parts = make_curtain("Curtain", 1.2, 2.2)
        mat_fabric(parts[0], (0.7, 0.62, 0.5), "linen")
        mat_metal(parts[1:], "brass")
    """
    x, y, z = location
    nu, nv = folds * 10, 16
    verts, faces = [], []
    for j in range(nv + 1):
        v = j / nv                                       # 0 = hem, 1 = top
        flare = 1 + 0.35 * (1 - v)
        for i in range(nu + 1):
            u = i / nu
            px = (u - 0.5) * width * (1 + 0.04 * (1 - v))
            py = depth / 2 * flare * math.sin(2 * math.pi * folds * u + 0.6 * (1 - v))
            verts.append((x + px, y + py, z + v * height))
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            faces.append((a, a + 1, a + nu + 2, a + nu + 1))
    obj = _mesh_obj(name, verts, faces, smooth_angle=0)
    obj.modifiers.new("Cloth", "SOLIDIFY").thickness = 0.004
    obj.modifiers.new("Soft", "SUBSURF").levels = 1
    _apply_mods(obj)
    bpy.ops.object.shade_smooth()
    out = [obj]
    if rod:
        rz = z + height + 0.008
        out.append(tube(f"{name}_Rod", [(x - width / 2 - 0.1, y, rz), (x + width / 2 + 0.1, y, rz)], 0.012))
    return out

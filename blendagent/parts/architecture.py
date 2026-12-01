"""Architecture parts: classical columns, arches, gable roofs with shingles, windows, stairs and railings.
Building scale (metres). `location` = bottom centre unless the doc says otherwise.
"""


def make_column(name, height=2.6, radius=0.16, location=(0, 0, 0), style="doric", flutes=0):
    """Column / pillar: square plinth, moulded base, shaft with a slight swell (entasis) and a capital with an
    abacus slab. style "doric" (classical), "plain" (round shaft, simple base and top: porch posts, pergolas),
    "square" (square pillar). flutes = number of vertical grooves on a round shaft (classical: 16-24).
    Returns [plinth, base, shaft, capital].
    TAGS: column, pillar, post, classical, greek, roman, temple, porch, architecture, doric, fluted
    RANGES: height 0.5-12, radius 0.04-1.5, flutes 0-32
    OPTIONS: style=doric|plain|square
    EXAMPLE:
        a = make_column("Column_A", 2.4, 0.15, (-0.5, 0, 0), flutes=18)
        b = make_column("Column_B", 2.4, 0.15, (0.5, 0, 0), style="plain")
        mat_stone(a + b, "marble")
    """
    x, y, z = location
    H, r = height, radius
    ph, bh, ch = 0.05 * H, 0.05 * H, 0.08 * H
    plinth = box(f"{name}_Plinth", (2.5 * r, 2.5 * r, ph), (x, y, z + ph / 2), bevel=0.006)
    base = lathe(f"{name}_Base", [(0, 0), (1.12 * r, 0), (1.15 * r, bh * 0.35), (1.0 * r, bh * 0.55),
                                  (1.08 * r, bh * 0.8), (r, bh), (0, bh)], location=(x, y, z + ph))
    sh = H - ph - bh - ch
    z0 = z + ph + bh
    if style == "square":
        shaft = box(f"{name}_Shaft", (1.9 * r, 1.9 * r, sh), (x, y, z0 + sh / 2), bevel=0.01)
    elif flutes:
        nu, nv = flutes * 8, 24
        verts, faces = [], []
        for j in range(nv + 1):
            t = j / nv
            rr = r * (1 + 0.04 * math.sin(math.pi * t * 0.9) - 0.12 * t)
            for i in range(nu):
                a = 2 * math.pi * i / nu
                g = 1 - 0.06 * max(0.0, math.cos(flutes * a)) ** 0.5
                verts.append((rr * g * math.cos(a), rr * g * math.sin(a), sh * t))
        for j in range(nv):
            for i in range(nu):
                a, b = j * nu + i, j * nu + (i + 1) % nu
                faces.append((a, b, b + nu, a + nu))
        faces += [tuple(range(nu))[::-1], tuple(range(nv * nu, nv * nu + nu))]
        shaft = _mesh_obj(f"{name}_Shaft", verts, faces, smooth_angle=50)
        shaft.location = (x, y, z0)
    else:
        prof = [(0, 0)] + [(r * (1 + 0.04 * math.sin(math.pi * t * 0.9) - 0.12 * t), sh * t)
                           for t in (0, 0.25, 0.5, 0.75, 1.0)] + [(0, sh)]
        shaft = lathe(f"{name}_Shaft", prof, location=(x, y, z0))
    rt = r * 0.88
    ech = lathe(f"{name}_Echinus", [(0, 0), (rt, 0), (rt * 1.05, ch * 0.15), (r * 1.25, ch * 0.55), (r * 1.3, ch * 0.6),
                                    (0, ch * 0.6)], location=(x, y, z0 + sh))
    aba = box(f"{name}_Abacus", (2.7 * r, 2.7 * r, ch * 0.4), (x, y, z0 + sh + ch * 0.8), bevel=0.006)
    cap = join([ech, aba], f"{name}_Capital")
    return [plinth, base, shaft, cap]


def make_arch(name, width=1.2, height=2.2, depth=0.4, thickness=0.25, location=(0, 0, 0), keystone=True):
    """Round (semicircular) arch: two piers and a curved top around an opening `width` wide and `height` tall
    (to the top of the opening). Doorways, gates, bridges (wide + low), arcades (repeat with array_linear),
    garden arches, fireplaces. Stands in the XZ plane, `depth` thick along Y. Returns [arch, keystone].
    TAGS: arch, archway, doorway, gate, bridge, arcade, stone, roman, architecture, opening
    RANGES: width 0.3-12, height 0.4-15, depth 0.05-3, thickness 0.05-2
    EXAMPLE:
        parts = make_arch("Arch", 1.2, 2.2, 0.4, 0.3)
        mat_stone(parts, "sandstone")
    """
    x, y, z = location
    hw, t = width / 2, thickness
    spring = height - hw
    top = height + t
    outline = [(-hw - t, 0), (-hw, 0), (-hw, spring)]
    outline += [(-hw * math.cos(math.pi * k / 32), spring + hw * math.sin(math.pi * k / 32)) for k in range(1, 32)]
    outline += [(hw, spring), (hw, 0), (hw + t, 0), (hw + t, top), (-hw - t, top)]
    arch = _extrude_outline(name, [outline], depth, bevel=0.01)
    arch.location = (x, y, z)
    out = [arch]
    if keystone:
        k = box(f"{name}_Keystone", (t * 0.55, depth + 0.008, t * 1.0), (x, y, z + height + t * 0.5), bevel=0.003)
        out.append(k)
    return out


def make_gable_roof(name, width=4.0, depth=5.0, location=(0, 0, 2.5), pitch=35, overhang=0.3, thickness=0.12,
                    shingles=True, ridge="Y"):
    """Gable (pitched) roof: two sloping slabs with overlapping shingle rows and a ridge cap. width x depth =
    the walls it covers; location = centre of the wall tops (z = wall height), the slopes start there and overhang
    by `overhang`. ridge "Y": the ridge runs along Y (slopes face +-X); "X": slopes face +-Y. Houses, sheds,
    kiosks, bird houses (small sizes), well roofs, dog houses. Returns [slope_left, slope_right, ridge_cap].
    TAGS: roof, gable, pitched roof, shingles, tiles, house, shed, cabin, hut, architecture
    RANGES: width 0.3-20, depth 0.3-30, pitch 10-60, overhang 0.0-1.5, thickness 0.02-0.4
    OPTIONS: ridge=X|Y
    EXAMPLE:
        walls = box("Walls", (3.0, 3.6, 2.4), (0, 0, 1.2), bevel=0.02)
        roof = make_gable_roof("Roof", 3.0, 3.6, (0, 0, 2.4), pitch=38)
        mat_stone(walls, "concrete")
        mat_wood(roof, "dark")
    """
    x, y, z = location
    p = math.radians(pitch)
    hw = width / 2 + overhang
    L = hw / math.cos(p)
    rise = width / 2 * math.tan(p)
    D = depth + 2 * overhang
    out = []
    for side in (-1, 1):
        pieces = [box(f"{name}_Slope", (L, D, thickness), (side * L / 2, 0, thickness / 2), bevel=0.01)]
        if shingles:
            rows = max(2, int(L / 0.22))
            for k in range(rows):
                c = side * (L - (k + 0.5) * L / rows)
                pieces.append(box(f"{name}_Row", (L / rows * 1.25, D, 0.025), (c, 0, thickness + 0.012),
                                  rotation=(0, side * math.radians(4), 0), bevel=0.004))
        s = join(pieces, f"{name}_{'Left' if side < 0 else 'Right'}")
        _bake(s, Matrix.Rotation(side * p, 4, "Y"))
        _bake(s, Matrix.Translation((0, 0, rise)))
        pw = 0.1                                           # wall plate: carries the slope on the wall top
        plate = box(f"{name}_Plate", (pw, depth, pw * math.tan(p)), (side * (width / 2 - pw / 2), 0,
                                                                     pw * math.tan(p) / 2))
        out.append(join([s, plate], s.name))
    cap = box(f"{name}_Ridge", (0.16, D + 0.04, 0.16), (0, 0, rise + thickness + 0.02),
              rotation=(0, math.radians(45), 0), bevel=0.01)
    out.append(cap)
    for o in out:
        _bake(o, Matrix.Rotation(math.radians(90 if ridge == "X" else 0), 4, "Z"))
        o.location = (x, y, z)
    return out


def make_window(name, width=1.0, height=1.2, location=(0, 0, 0.9), depth=0.1, frame=0.06, cols=2, rows=2,
                sill=True):
    """Window: frame, glazing bars (cols x rows panes), glass and a sill. Stands in the XZ plane facing -Y;
    location = bottom centre of the frame (in a wall: carve() the wall with a box of the same size first, then
    put the window in the hole). Also: cabinet glass doors, greenhouse panels, shop windows (cols 3-4).
    Returns [frame, bars, glass, sill].
    TAGS: window, frame, glass, pane, mullion, sill, house, wall, architecture
    RANGES: width 0.2-4, height 0.2-4, depth 0.03-0.4, frame 0.02-0.2, cols 1-8, rows 1-8
    EXAMPLE:
        parts = make_window("Window", 1.0, 1.2, (0, 0, 0.04))
        mat_wood(parts[0:2] + parts[3:], painted=(0.92, 0.92, 0.9))
        mat_glass(parts[2])
    """
    x, y, z = location
    W, H, f = width, height, frame
    outer = [(-W / 2, 0), (W / 2, 0), (W / 2, H), (-W / 2, H)]
    hole = [(-W / 2 + f, f), (W / 2 - f, f), (W / 2 - f, H - f), (-W / 2 + f, H - f)]
    fr = _extrude_outline(f"{name}_Frame", [outer, hole], depth, bevel=0.006)
    fr.location = (x, y, z)
    bars = []
    iw, ih = W - 2 * f, H - 2 * f
    for i in range(1, cols):
        bars.append(box(f"{name}_Bar", (0.03, depth * 0.5, ih), (x - iw / 2 + iw * i / cols, y, z + f + ih / 2),
                        bevel=0.004))
    for j in range(1, rows):
        bars.append(box(f"{name}_Bar", (iw, depth * 0.5, 0.03), (x, y, z + f + ih * j / rows), bevel=0.004))
    bars = join(bars, f"{name}_Bars") if bars else None
    glass = box(f"{name}_Glass", (iw + 0.004, 0.006, ih + 0.004), (x, y, z + f + ih / 2))
    out = [fr, bars, glass]
    if sill:
        out.append(box(f"{name}_Sill", (W + 0.1, depth + 0.08, 0.04), (x, y - 0.04, z - 0.02), bevel=0.006))
    return [o for o in out if o is not None]


def make_stairs(name, width=1.0, steps=8, rise=0.18, run=0.28, location=(0, 0, 0), style="solid", nosing=0.025):
    """Staircase climbing towards +Y from location (bottom centre of the first step's front edge).
    style "solid" (stone / concrete block steps with overhanging treads), "open" (wooden treads on two side
    stringers: loft stairs, garden steps, ladders with big steps). Returns [body, treads].
    TAGS: stairs, staircase, steps, treads, stringer, house, porch, architecture
    RANGES: width 0.4-4, steps 1-30, rise 0.1-0.25, run 0.2-0.4, nosing 0.0-0.05
    OPTIONS: style=solid|open
    EXAMPLE:
        parts = make_stairs("Stairs", 1.0, 6)
        mat_stone(parts[0], "concrete")
        mat_wood(parts[1], "oak")
    """
    x, y, z = location
    treads, body = [], []
    tt = 0.035
    for i in range(steps):
        top = (i + 1) * rise
        treads.append(box(f"{name}_Tread", (width, run + nosing, tt), (x, y + i * run + run / 2 - nosing / 2,
                                                                          z + top - tt / 2), bevel=0.006))
        if style == "solid":
            body.append(box(f"{name}_Step", (width - 0.02, run, top - tt), (x, y + i * run + run / 2,
                                                                             z + (top - tt) / 2)))
    if style != "solid":
        L = math.hypot(steps * run, steps * rise)
        ang = math.atan2(steps * rise, steps * run)
        for s in (-1, 1):
            st = box(f"{name}_Stringer", (0.05, L + 0.1, 0.24), (0, 0, 0), bevel=0.005)
            _bake(st, Matrix.Rotation(ang, 4, "X"))
            st.location = (x + s * (width / 2 + 0.025), y + steps * run / 2, z + steps * rise / 2 - 0.06)
            body.append(st)
    out = [join(body, f"{name}_Body"), join(treads, f"{name}_Treads")]
    if style != "solid":                                   # stringers: cut off flat at the floor
        _bake(out[0], Matrix.Identity(4))
        for v in out[0].data.vertices:
            v.co.z = max(v.co.z, z)
        out[0].data.update()
    return out


def make_railing(name, length=2.0, height=0.9, location=(0, 0, 0), direction=(1, 0, 0), spacing=0.12,
                 post_every=1.0, style="turned"):
    """Railing / balustrade / fence line from location along `direction` (horizontal): posts, top and bottom
    rails and balusters. style "turned" (wooden turned balusters, porches, stair landings), "square" (simple
    wooden), "metal" (thin iron bars and round rails: balconies, bridges, garden fences).
    Returns [posts, rails, balusters] (three mesh objects).
    TAGS: railing, balustrade, baluster, fence, banister, balcony, porch, bridge, handrail, architecture
    RANGES: length 0.3-30, height 0.3-1.4, spacing 0.06-0.3, post_every 0.5-4
    OPTIONS: style=turned|square|metal
    EXAMPLE:
        parts = make_railing("Railing", 2.0, 0.9)
        mat_wood(parts, painted=(0.95, 0.95, 0.93))
    """
    metal = style == "metal"
    pr = 0.025 if metal else 0.045
    nposts = max(2, round(length / post_every) + 1)
    posts, bal = [], []
    for i in range(nposts):
        px = length * i / (nposts - 1)
        if metal:
            posts.append(taper(f"{name}_Post", pr, pr, height, (px, 0, 0)))
        else:
            posts.append(box(f"{name}_Post", (2 * pr, 2 * pr, height + 0.04), (px, 0, (height + 0.04) / 2), bevel=0.004))
    rt = 0.05
    if metal:
        rails = [make_rail(f"{name}_Top", (0, 0, height), (length, 0, height), 0.035, round_rail=True),
                 make_rail(f"{name}_Bottom", (0, 0, 0.1), (length, 0, 0.1), 0.02, round_rail=True)]
    else:
        rails = [box(f"{name}_Top", (length + 0.06, 0.09, rt), (length / 2, 0, height - rt / 2), bevel=0.008),
                 box(f"{name}_Bottom", (length, 0.06, 0.05), (length / 2, 0, 0.1), bevel=0.004)]
    nb = int(length / spacing)
    bh = height - rt - 0.125 + (0.01 if metal else 0)
    for k in range(1, nb):
        bx = length * k / nb
        if any(abs(bx - length * i / (nposts - 1)) < pr + 0.03 for i in range(nposts)):
            continue
        if metal:
            bal.append(taper(f"{name}_Bar", 0.007, 0.007, height - 0.1, (bx, 0, 0.1)))
        elif style == "square":
            bal.append(box(f"{name}_Bal", (0.035, 0.035, bh), (bx, 0, 0.125 + bh / 2), bevel=0.003))
        else:
            bal.append(make_turned_leg(f"{name}_Bal", bh, 0.02, (bx, 0, 0.125), beads=2, foot_ratio=0.8))
    out = [join(posts, f"{name}_Posts"), join(rails, f"{name}_Rails"), join(bal, f"{name}_Balusters")]
    d = Vector(direction)
    d.z = 0
    rot = Matrix.Rotation(math.atan2(d.y, d.x), 4, "Z")
    for o in out:
        if o is None:
            continue
        _bake(o, rot)
        o.location = location
    return [o for o in out if o is not None]

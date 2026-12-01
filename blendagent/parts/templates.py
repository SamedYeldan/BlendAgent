"""Structure templates: whole furniture skeletons built from the small parts, with the joinery right by
construction (a chair's back legs continue up as the backrest posts, rails run between the legs' inner faces,
the seat rests on the legs). The agent chooses the style options and the real sizes; the template guarantees the
structure. Front faces -Y; `location` = bottom centre on the floor. Each returns a flat list of objects.
"""


def _about(objs, pivot, matrix):
    p = Vector(pivot)
    m = Matrix.Translation(p) @ matrix @ Matrix.Translation(-p)
    for o in _flat(objs):
        _bake(o, m)


def _leg(name, kind, height, size, x, y, z):
    if kind == "turned":
        return make_turned_leg(name, height, size * 0.55, (x, y, z), beads=2)
    if kind == "tapered":
        return make_square_leg(name, height, size, size * 0.65, (x, y, z), bevel=0.003)
    if kind == "round":
        return taper(name, size / 2, size / 2, height, (x, y, z))
    return box(name, (size, size, height), (x, y, z + height / 2), bevel=0.003)


def make_chair_frame(name, seat_width=0.44, seat_depth=0.44, seat_height=0.46, back_height=0.92,
                     location=(0, 0, 0), leg="square", leg_size=0.038, back="slats", back_count=4, rake=8,
                     stretchers="box", seat="slab", apron=True, back_rail_height=0.2):
    """Complete chair: four legs, the BACK legs continue up (raked back by `rake` degrees) as the backrest posts,
    aprons under the seat, stretchers, a seat and a backrest between the posts.
    Dining / kitchen / cafe / school / desk chairs (without arms). Sizes: seat_width / seat_depth = the SEAT
    only, 0.40-0.48 (not the overall width); seat_height 0.43-0.47; back_height = TOTAL height of the chair from
    the floor to the top of the back, 0.80-1.00 (not the height above the seat); bar chair: seat_height 0.75.
    leg: "square" (straight), "tapered", "turned", "round". back: "slats" (flat vertical boards), "spindles"
    (round dowels), "ladder" (horizontal rails), "panel" (one curved board), "cushion" (upholstered pad).
    stretchers: "box" (all four sides), "H" (two sides + a middle cross rail), "front" (front and sides), "none".
    seat: "slab" (solid board), "planks" (boards side by side), "cushion" (board + upholstered cushion).
    Returns a flat list; parts are named <name>_Front_Leg_L, <name>_Back_Leg_R, <name>_Seat, <name>_Back_Slat_0 ...
    TAGS: chair, dining chair, kitchen chair, cafe chair, wooden chair, bar chair, seat, backrest, furniture, template
    RANGES: seat_width 0.36-0.56, seat_depth 0.36-0.56, seat_height 0.38-0.82, back_height 0.7-1.15, leg_size 0.025-0.06, rake 0-15, back_count 2-9, back_rail_height 0.08-0.3
    OPTIONS: leg=square|tapered|turned|round; back=slats|spindles|ladder|panel|cushion; stretchers=box|H|front|none; seat=slab|planks|cushion
    EXAMPLE:
        parts = make_chair_frame("Chair", back="slats", back_count=4, stretchers="box", seat="planks")
        mat_wood(parts, "pine")
    """
    x0, y0, z0 = location
    if back_height < seat_height + 0.15:        # given as the height ABOVE the seat: make it the total height
        back_height = seat_height + max(back_height, 0.3)
    W, D, H, BH, s = seat_width, seat_depth, seat_height, back_height, leg_size
    back_rail_height = min(back_rail_height, (back_height - seat_height) * 0.3)   # slats keep most of the back
    st = 0.025                                            # seat thickness
    leg_top = H - st
    xs = (-W / 2 + s / 2, W / 2 - s / 2)
    yf, yb = -D / 2 + s / 2, D / 2 - s / 2
    out = []
    for side, x in zip("LR", xs):
        out.append(_leg(f"{name}_Front_Leg_{side}", leg, leg_top, s, x, yf, 0))
    # back legs: vertical up to the seat, then raked backwards up to the top of the back (one joined piece)
    upper = []
    for side, x in zip("LR", xs):
        if leg == "square":
            low = box(f"{name}_Back_Leg_{side}", (s, s, H + 0.02), (x, yb, (H + 0.02) / 2), bevel=0.003)
        else:      # below the seat the back legs match the front legs (turned / tapered / round), above it a post
            low = _leg(f"{name}_Back_Leg_{side}", leg, leg_top, s, x, yb, 0)
            low = join([low, box(f"{name}_Back_Leg_{side}_Block", (s, s, H + 0.02 - leg_top + 0.03),
                                 (x, yb, leg_top - 0.03 + (H + 0.02 - leg_top + 0.03) / 2), bevel=0.003)],
                       f"{name}_Back_Leg_{side}")
        up = box(f"{name}_Back_Post_{side}", (s, s, BH - H), (x, yb, H + (BH - H) / 2), bevel=0.003)
        upper.append(up)
        out.append((low, up))
    # backrest between the posts (built upright, then raked with the posts)
    inner = W - 2 * s
    top_h = 0.07
    rail_z = H + back_rail_height
    back_parts = [box(f"{name}_Back_Top_Rail", (inner + 0.004, 0.022, top_h), (0, yb, BH - 0.015 - top_h / 2),
                      bevel=0.004)]
    top_bottom = BH - 0.015 - top_h
    if back in ("slats", "spindles"):
        back_parts.append(box(f"{name}_Back_Low_Rail", (inner + 0.004, 0.02, 0.045), (0, yb, rail_z), bevel=0.003))
        lo = rail_z + 0.0225
        for i in range(back_count):
            sx = -inner / 2 + inner * (i + 0.5) / back_count
            if back == "slats":
                sw = min(0.06, inner / back_count * 0.55)
                back_parts.append(box(f"{name}_Back_Slat_{i}", (sw, 0.014, top_bottom - lo), (sx, yb, (lo + top_bottom) / 2),
                                      bevel=0.002))
            else:
                back_parts.append(taper(f"{name}_Back_Spindle_{i}", 0.009, 0.008, top_bottom - lo, (sx, yb, lo)))
    elif back == "ladder":
        for i in range(2):
            z = top_bottom - (i + 1) * (top_bottom - H) / 3.2
            back_parts.append(box(f"{name}_Back_Rail_{i}", (inner + 0.004, 0.02, 0.05), (0, yb, z), bevel=0.004))
    elif back in ("panel", "cushion"):
        ph = (top_bottom - H) * 0.75
        if back == "panel":
            p = box(f"{name}_Back_Panel", (inner + 0.004, 0.016, ph), (0, yb, top_bottom - ph / 2), bevel=0.004)
        else:
            p = soft_box(f"{name}_Back_Cushion", (inner, 0.06, ph), (0, yb - s / 2 - 0.028, top_bottom - ph / 2),
                         roundness=0.3)
        back_parts.append(p)
    _about(upper + back_parts, (0, yb, H), Matrix.Rotation(math.radians(-rake), 4, "X"))
    out += back_parts
    flat = []
    for o in out:                                         # join each back leg with its raked post
        if isinstance(o, tuple):
            flat.append(join(list(o), o[0].name))
        else:
            flat.append(o)
    out = flat
    # aprons under the seat, between the legs' inner faces
    ah = 0.07
    rails = []
    if apron:
        rails += [box(f"{name}_Apron_Front", (inner, 0.02, ah), (0, yf - s / 2 + 0.012, leg_top - ah / 2), bevel=0.002),
                  box(f"{name}_Apron_Back", (inner, 0.02, ah), (0, yb + s / 2 - 0.012, leg_top - ah / 2), bevel=0.002)]
        for side, x in zip("LR", xs):
            rails.append(box(f"{name}_Apron_{side}", (0.02, D - 2 * s, ah), (x + (0.012 - s / 2 if side == "L" else s / 2 - 0.012),
                                                                             0, leg_top - ah / 2), bevel=0.002))
    sz, sy = 0.16 if H < 0.6 else 0.3, D - 2 * s
    if stretchers in ("box", "front"):
        rails.append(box(f"{name}_Stretcher_Front", (inner, 0.022, 0.03), (0, yf, sz + 0.06), bevel=0.002))
        if stretchers == "box":
            rails.append(box(f"{name}_Stretcher_Back", (inner, 0.022, 0.03), (0, yb, sz + 0.06), bevel=0.002))
    if stretchers in ("box", "front", "H"):
        for side, x in zip("LR", xs):
            rails.append(box(f"{name}_Stretcher_{side}", (0.022, sy, 0.03), (x, 0, sz), bevel=0.002))
    if stretchers == "H":
        rails.append(box(f"{name}_Stretcher_Middle", (inner, 0.022, 0.03), (0, 0, sz), bevel=0.002))
    out += rails
    # seat
    if seat == "planks":
        boards = make_planks(f"{name}_Seat", (D + 0.012, W + 0.012), (0, 0, leg_top), plank_width=0.09,
                             thickness=st, gap=0.003, orientation="floor")
        _about(boards, (0, 0, 0), Matrix.Rotation(math.radians(90), 4, "Z"))     # boards run left-right
        out.append(boards)
    else:
        out.append(make_slab(f"{name}_Seat", (W + 0.012, D + 0.012, st), (0, 0, leg_top), corner_radius=0.02,
                             edge_bevel=0.006))
        if seat == "cushion":
            out.append(make_cushion(f"{name}_Seat_Cushion", (W - 0.02, D - 0.06, 0.05), (0, -0.015, H), puff=0.2,
                                    piping=True))
    for o in out:
        o.location = Vector(o.location) + Vector((x0, y0, z0))
    return out


def make_table_frame(name, width=1.2, depth=0.75, height=0.75, location=(0, 0, 0), top="rect", leg="square",
                     leg_size=0.06, leg_inset=0.05, apron=True, stretchers="none", top_thickness=0.03,
                     corner_radius=0.02):
    """Complete table: top, four legs set in from the edge, aprons under the top between the legs, optional
    stretchers; or a central pedestal (leg="pedestal"). Dining table (1.6 x 0.9 x 0.75), desk (1.2 x 0.6 x 0.75),
    coffee table (1.1 x 0.6 x 0.42), side table (0.5 x 0.5 x 0.55), console (1.2 x 0.35 x 0.8), bench (1.4 x 0.35
    x 0.45). top: "rect", "round" (diameter = width), "oval". leg: "square", "tapered", "turned", "round",
    "pedestal". stretchers: "none", "box", "H". Returns a flat list (<name>_Top, <name>_Leg_*, <name>_Apron_* ...).
    TAGS: table, dining table, desk, coffee table, side table, console, bench, pedestal, furniture, template
    RANGES: width 0.35-3.0, depth 0.3-1.4, height 0.3-1.1, leg_size 0.03-0.12, leg_inset 0.0-0.2, top_thickness 0.015-0.08, corner_radius 0.0-0.3
    OPTIONS: top=rect|round|oval; leg=square|tapered|turned|round|pedestal; stretchers=none|box|H
    EXAMPLE:
        parts = make_table_frame("Table", 1.4, 0.8, 0.75, leg="tapered", stretchers="none")
        mat_wood(parts, "walnut")
    """
    x0, y0, z0 = location
    W, D, H, s, t = width, depth, height, leg_size, top_thickness
    under = H - t
    out = []
    if leg == "pedestal":
        r = min(W, D) * 0.12
        col = make_turned_solid(f"{name}_Pedestal", [[0, 0.6], [0.05, 0.45], [0.5, 0.35], [0.9, 0.4], [1, 0.5]],
                                under - 0.04, max(r, 0.05), (0, 0, 0.04))
        foot = make_slab(f"{name}_Base", (min(W, D) * 0.55, min(W, D) * 0.55, 0.04), (0, 0, 0), shape="round")
        out += [foot, col]
    else:
        if top == "round" or top == "oval":
            rx, ry = W / 2 * 0.62, D / 2 * 0.62 if top == "oval" else W / 2 * 0.62
            pos = [(-rx, -ry), (rx, -ry), (rx, ry), (-rx, ry)]
        else:
            pos = [(sx * (W / 2 - leg_inset - s / 2), sy * (D / 2 - leg_inset - s / 2))
                   for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i, (x, y) in enumerate(pos):
            out.append(_leg(f"{name}_Leg_{i}", leg, under, s, x, y, 0))
        xa, ya = abs(pos[0][0]), abs(pos[0][1])
        ah = min(0.1, under * 0.15)
        if apron:
            for sy in (-1, 1):
                out.append(box(f"{name}_Apron_{'Front' if sy < 0 else 'Back'}", (2 * xa - s, 0.022, ah),
                               (0, sy * ya, under - ah / 2), bevel=0.002))
            for sx in (-1, 1):
                out.append(box(f"{name}_Apron_{'L' if sx < 0 else 'R'}", (0.022, 2 * ya - s, ah),
                               (sx * xa, 0, under - ah / 2), bevel=0.002))
        sz = min(0.15, under * 0.25)
        if stretchers in ("box", "H"):
            for sx in (-1, 1):
                out.append(box(f"{name}_Stretcher_{'L' if sx < 0 else 'R'}", (0.03, 2 * ya - s, 0.03), (sx * xa, 0, sz),
                               bevel=0.002))
            if stretchers == "box":
                for sy in (-1, 1):
                    out.append(box(f"{name}_Stretcher_{'F' if sy < 0 else 'B'}", (2 * xa - s, 0.03, 0.03),
                                   (0, sy * ya, sz + 0.04), bevel=0.002))
            else:
                out.append(box(f"{name}_Stretcher_Middle", (2 * xa - s, 0.03, 0.03), (0, 0, sz), bevel=0.002))
    out.append(make_slab(f"{name}_Top", (W, D, t), (0, 0, under), corner_radius=corner_radius,
                         edge_bevel=min(0.008, t * 0.3), shape=top))
    for o in out:
        o.location = Vector(o.location) + Vector((x0, y0, z0))
    return out


def make_cabinet(name, width=0.8, depth=0.45, height=0.9, location=(0, 0, 0), fronts="doors", rows=3,
                 shelves=2, base="plinth", handle="bar", thickness=0.018):
    """Complete case furniture: a carcass (sides, top, bottom, back) with fronts. fronts: "doors" (two doors,
    one if narrow), "drawers" (`rows` drawers stacked), "drawer_doors" (a drawer row above doors), "open"
    (open shelves, `shelves` boards: bookcase / shelf unit), "glass" (glass doors: display cabinet).
    base: "plinth" (recessed base), "legs" (short tapered legs), "none". Nightstand (0.45 x 0.4 x 0.55,
    drawers rows 2), dresser (1.0 x 0.5 x 0.85, drawers 4), wardrobe (1.0 x 0.6 x 2.0, doors), bookcase
    (0.8 x 0.3 x 1.8, open, shelves 4), kitchen cabinet, TV unit (1.6 x 0.4 x 0.5, drawer_doors).
    Returns a flat list (<name>_Side_L, <name>_Top, <name>_Door_*, <name>_Drawer_* ...).
    TAGS: cabinet, cupboard, dresser, nightstand, wardrobe, bookcase, bookshelf, shelf, shelving unit, sideboard, chest of drawers, TV unit,
    furniture, template
    RANGES: width 0.3-3.0, depth 0.25-0.8, height 0.3-2.4, rows 1-8, shelves 0-8, thickness 0.012-0.03
    OPTIONS: fronts=doors|drawers|drawer_doors|open|glass; base=plinth|legs|none; handle=bar|knob|none
    EXAMPLE:
        parts = make_cabinet("Dresser", 1.0, 0.5, 0.85, fronts="drawers", rows=4, base="legs")
        mat_wood(parts, "oak")
    """
    x0, y0, z0 = location
    W, D, H, t = width, depth, height, thickness
    out = []
    bh = {"plinth": 0.08, "legs": 0.12, "none": 0.0}.get(base, 0.0)
    if base == "plinth":
        out.append(box(f"{name}_Plinth", (W - 0.04, D - 0.05, bh), (0, 0.01, bh / 2), bevel=0.002))
    elif base == "legs":
        for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
            out.append(make_square_leg(f"{name}_Leg_{i}", bh, 0.04, 0.028, (sx * (W / 2 - 0.04), sy * (D / 2 - 0.04), 0)))
    ch = H - bh                                         # carcass height
    out += [box(f"{name}_Side_L", (t, D, ch), (-W / 2 + t / 2, 0, bh + ch / 2), bevel=0.002),
            box(f"{name}_Side_R", (t, D, ch), (W / 2 - t / 2, 0, bh + ch / 2), bevel=0.002),
            box(f"{name}_Top", (W + 0.01, D + 0.01, t), (0, 0, H - t / 2), bevel=0.003),
            box(f"{name}_Bottom", (W - 2 * t, D, t), (0, 0, bh + t / 2), bevel=0.001),
            box(f"{name}_Back", (W - 2 * t, 0.006, ch - 2 * t), (0, D / 2 - 0.003, bh + ch / 2))]
    iw, ih = W - 2 * t, ch - 2 * t                      # opening
    zb, yf = bh + t, -D / 2
    gap = 0.003
    if fronts in ("open",):
        for i in range(shelves):
            z = zb + ih * (i + 1) / (shelves + 1)
            out.append(box(f"{name}_Shelf_{i}", (iw, D - 0.02, t), (0, 0.004, z), bevel=0.001))
    else:
        dz = 0.0
        if fronts in ("drawers", "drawer_doors"):
            n = rows if fronts == "drawers" else 1
            dh = (ih if fronts == "drawers" else min(0.18, ih * 0.25)) / n
            for i in range(n):
                z = zb + ih - (i + 1) * dh
                out += make_drawer(f"{name}_Drawer_{i}", iw - gap, dh - gap, D - 0.03, (0, yf, z + gap / 2),
                                   handle=handle, front_thickness=t)
            dz = n * dh
            if fronts == "drawer_doors":
                out.append(box(f"{name}_Divider", (iw, D - 0.02, t), (0, 0.004, zb + ih - dz - t / 2)))
                dz += t
        if fronts in ("doors", "drawer_doors", "glass"):
            dh = ih - dz
            n = 1 if iw < 0.5 else 2
            dw = iw / n
            if fronts != "drawer_doors" and shelves:
                for i in range(shelves):
                    out.append(box(f"{name}_Shelf_{i}", (iw, D - 0.05, t), (0, 0.02, zb + dh * (i + 1) / (shelves + 1))))
            for i in range(n):
                cx = -iw / 2 + dw * (i + 0.5)
                parts = make_panel_door(f"{name}_Door_{i}", dw - gap, dh - gap, (cx, yf, zb + gap / 2), thickness=t,
                                        handle=None, glass=fronts == "glass")
                hx = cx + (dw / 2 - 0.04) * (1 if i == 0 and n == 2 else -1 if n == 2 else 1)
                if handle == "bar":
                    parts.append(make_bar_handle(f"{name}_Door_{i}_Handle", min(0.14, dh * 0.3), (hx, yf, zb + dh * 0.5),
                                                 vertical=True))
                elif handle == "knob":
                    parts.append(make_knob(f"{name}_Door_{i}_Knob", 0.015, (hx, yf, zb + dh * 0.5)))
                out += parts
    for o in out:
        o.location = Vector(o.location) + Vector((x0, y0, z0))
    return out


def _mirror_x(obj):
    """Mirror a mesh object across x = 0 (world), keeping the normals pointing out."""
    _bake(obj, Matrix.Scale(-1, 4, (1, 0, 0)))
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return obj


def _ball(name, radius, location):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=location, segments=24, ring_count=12)
    obj = bpy.context.active_object
    obj.name = name
    bpy.ops.object.shade_smooth()
    return obj


def _offset_all(out, location):
    d = Vector(location)
    for o in _flat(out):
        o.location = Vector(o.location) + d
    return out


def make_sofa(name, width=2.0, depth=0.9, height=0.85, seat_height=0.44, location=(0, 0, 0), seats=3,
              arms="rolled", arm_height=0.62, arm_width=0.2, back="cushions", legs="tapered", leg_height=0.12,
              pillows=2):
    """Complete upholstered sofa / armchair: legs, an upholstered base, two arms, a back frame, `seats` seat
    cushions on the deck, back cushions leaning on the back frame (back="cushions") or a tight padded back, and
    throw pillows. Armchair: width 0.8-1.0, seats 1; loveseat: width 1.5, seats 2; 3-seat sofa: width 2.0-2.3.
    width = overall width including the arms; seat_height = top of the seat cushions; height = top of the back.
    arms: "rolled" (round rolled top), "track" (straight padded block), "none" (armless). legs: "tapered" (wood),
    "block", "bun" (round turned feet), "metal" (thin round), "none" (base on the floor). Default materials:
    fabric body, wood legs; override per part with a material call and "select" (e.g. "Leg", "Pillow", "Cushion").
    Front faces -Y. Returns a flat list (<name>_Base, <name>_Arm_L, <name>_Seat_Cushion_0, <name>_Leg_0 ...).
    TAGS: sofa, couch, armchair, loveseat, settee, upholstered, cushions, living room, lounge chair, furniture, template
    RANGES: width 0.6-4.0, depth 0.6-1.2, height 0.6-1.1, seat_height 0.32-0.55, seats 1-5, arm_height 0.45-0.85, arm_width 0.08-0.4, leg_height 0.0-0.3, pillows 0-6
    OPTIONS: arms=rolled|track|none; back=cushions|tight; legs=tapered|block|bun|metal|none
    EXAMPLE:
        parts = make_sofa("Sofa", 2.1, 0.92, 0.86, seats=3, arms="rolled", legs="bun", pillows=2)
    """
    W, D, H = width, depth, height
    aw = arm_width if arms != "none" else 0.0
    lh = leg_height if legs != "none" else 0.0
    seat_height = max(seat_height, lh + 0.2)
    H = max(H, seat_height + 0.25)
    ct = min(0.16, max(0.09, (seat_height - lh) * 0.45))      # seat cushion thickness
    deck = seat_height - ct
    inner = W - 2 * aw
    bt = min(0.2, D * 0.24) + (0.06 if back == "tight" else 0.0)
    bct = 0.17 if back == "cushions" else 0.0                   # back cushion thickness
    body, cushions, pillow_objs, leg_objs = [], [], [], []
    body.append(soft_box(f"{name}_Base", (inner + 0.004, D, deck - lh), (0, 0, lh + (deck - lh) / 2), roundness=0.08))
    fh = H - (0.06 if back == "cushions" else 0.0)
    body.append(soft_box(f"{name}_Back_Frame", (inner + 0.004, bt, fh - deck), (0, D / 2 - bt / 2, deck + (fh - deck) / 2),
                         roundness=0.25 if back == "tight" else 0.1))
    if arms != "none":
        ah = max(arm_height, seat_height + 0.08) - lh
        bw = aw / 1.18 if arms == "rolled" else aw            # the roll overhangs the body by 0.18 x its width
        xa = W / 2 - aw + bw / 2
        for side in "LR":
            a = make_upholstered_arm(f"{name}_Arm_{side}", D, bw, ah, (xa, 0, lh), roll=arms == "rolled")
            if side == "L":
                for o in _flat(a):
                    _mirror_x(o)
            body += _flat(a)
    sd = D - bt - bct + 0.01
    cw = inner / seats
    for i in range(seats):
        cx = -inner / 2 + cw * (i + 0.5)
        cushions.append(make_cushion(f"{name}_Seat_Cushion_{i}", (cw - 0.006, sd, ct), (cx, -D / 2 + sd / 2, deck),
                                     puff=0.12, piping=True, roundness=0.3))
    if back == "cushions":
        lean = 9
        seat_top = deck + ct
        for i in range(seats):
            cx = -inner / 2 + cw * (i + 0.5)
            bch = (H - seat_top + 0.01) / math.cos(math.radians(lean))
            b = make_cushion(f"{name}_Back_Cushion_{i}", (cw - 0.006, bch, bct), (0, 0, 0), puff=0.2, piping=True,
                             roundness=0.3)
            _bake(b, Matrix.Rotation(math.radians(90 - lean), 4, "X"))
            lo, hi = _world_bounds(b)
            zs = _surface_z(cushions, Vector((cx, D / 2 - bt - bct * 0.5, 0)), seat_top)
            _shift(b, Vector((cx - (lo.x + hi.x) / 2, D / 2 - bt + 0.004 - hi.y, zs - 0.012 - lo.z)))
            cushions.append(b)
    seat_back_y = D / 2 - bt - bct
    seat_mid_y = (-D / 2 + seat_back_y) / 2
    for i in range(min(pillows, 2 * seats)):
        side = -1 if i % 2 == 0 else 1
        px = side * max(inner / 2 - 0.25 - 0.36 * (i // 2), 0.0)
        p = make_throw_pillow(f"{name}_Pillow_{i}", 0.42, 0.15, (0, 0, 0), upright=True)
        lo, hi = _world_bounds(p)
        dy = seat_back_y - (hi.y - lo.y) / 2 - seat_mid_y
        place_on(p, cushions[:seats], align="center", offset=(px, dy))
        pillow_objs.append(p)
    if lh > 0:
        lx, ly = W / 2 - 0.07, D / 2 - 0.07
        spots = [(-lx, -ly), (lx, -ly), (lx, ly), (-lx, ly)]
        if seats >= 4 or W > 2.4:
            spots += [(0, -ly), (0, ly)]
        for i, (x, y) in enumerate(spots):
            n = f"{name}_Leg_{i}"
            if legs == "tapered":
                leg_objs.append(make_square_leg(n, lh, 0.045, 0.028, (x, y, 0)))
            elif legs == "block":
                leg_objs.append(box(n, (0.06, 0.06, lh), (x, y, lh / 2), bevel=0.004))
            elif legs == "bun":
                leg_objs.append(make_turned_solid(n, [[0, 0.6], [0.3, 1], [0.7, 0.95], [1, 0.7]], lh, 0.04, (x, y, 0)))
            else:
                leg_objs.append(taper(n, 0.009, 0.013, lh, (x, y, 0)))
    mat_fabric(body + cushions, (0.42, 0.45, 0.5), "linen")
    mat_fabric(pillow_objs, (0.72, 0.55, 0.32), "velvet")
    if legs == "metal":
        mat_metal(leg_objs, "black")
    else:
        mat_wood(leg_objs, "walnut")
    return _offset_all(body + cushions + pillow_objs + leg_objs, location)


def _drape(e, r, clear=0.0):
    """Cloth that runs `e` metres past a rounded edge of radius r: (horizontal reach past the edge, drop). The
    hanging part moves out by `clear` (to clear a frame under the edge)."""
    if e <= 0:
        return 0.0, 0.0
    arc = math.pi * r / 2
    if e < arc:
        a = e / r
        return r * math.sin(a), -r * (1 - math.cos(a))
    k = min(1.0, (e - arc) / 0.06)
    return r + clear * k * k * (3 - 2 * k), -r - (e - arc)


def _blanket(name, cx, cy, half_w, half_l, top, y_end, drop, r=0.05, puff=0.0, clear=0.0, foot=True):
    """Blanket over a box (centre cx, cy, half sizes, top z): flat on top up to y_end (head side), hanging `drop`
    over the two sides and the foot (-Y), with soft folds on the hanging parts."""
    hw, hl = half_w - r, half_l - r
    arc = math.pi * r / 2
    s_max, t_min, t_max = hw + arc + drop, -(hl + arc + drop) if foot else -half_l, y_end - cy
    nu, nv = 56, 64
    verts, faces = [], []
    for j in range(nv + 1):
        t = t_min + (t_max - t_min) * j / nv
        for i in range(nu + 1):
            s = -s_max + 2 * s_max * i / nu
            qx, qy = max(-hw, min(hw, s)), max(-hl, t)
            dx, dy = s - qx, t - qy
            e = math.hypot(dx, dy)
            h, dz = _drape(e, r, clear)
            x, y = qx + (dx / e * h if e > 0 else 0), qy + (dy / e * h if e > 0 else 0)
            hang = max(0.0, e - arc) / max(drop, 1e-6)
            if hang > 0:                                      # soft folds on the hanging cloth
                along = t if abs(dx) >= abs(dy) else s
                wave = 0.009 * hang * (1 + math.sin(along * 15 + 0.7))       # outwards only
                x += wave * (dx / e)
                y += wave * (dy / e)
            u, w = x / half_w, y / half_l
            bulge = puff * max(0.0, (1 - u * u) * (1 - w * w)) if e <= 0 else 0.0
            verts.append((cx + x, cy + y, top + 0.004 + dz + bulge))
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            faces.append((a, a + 1, a + nu + 2, a + nu + 1))
    obj = _mesh_obj(name, verts, faces, smooth_angle=0)
    obj.modifiers.new("Cloth", "SOLIDIFY").thickness = 0.008
    obj.modifiers.new("Soft", "SUBSURF").levels = 1
    _apply_mods(obj)
    bpy.ops.object.shade_smooth()
    return obj


def make_bed(name, width=1.6, length=2.05, height=0.55, location=(0, 0, 0), headboard="panel", headboard_height=1.05,
             footboard=False, pillows=2, blanket=True, leg_size=0.07):
    """Complete bed: corner posts / legs, side / head / foot rails, a mattress on the rails, a headboard between
    the head posts, an optional footboard, pillows at the head and a blanket draped over the foot end.
    Single 0.9 x 2.0, double 1.4 x 2.0, queen 1.6 x 2.05, king 1.8-2.0 x 2.1; bunk / day bed / crib: smaller.
    height = top of the mattress (0.45-0.65); headboard_height = from the floor. Head at +Y, foot at -Y.
    headboard: "panel" (wood board), "upholstered" (padded fabric), "slats" (vertical slats), "none".
    Default materials: oak frame, white mattress and pillows, coloured blanket; override with "select"
    ("Frame|Leg|Rail|Head", "Mattress", "Pillow", "Blanket").
    Returns a flat list (<name>_Leg_0, <name>_Rail_L, <name>_Mattress, <name>_Headboard, <name>_Pillow_0 ...).
    TAGS: bed, double bed, single bed, queen bed, king bed, mattress, headboard, bedroom, pillows, blanket, furniture, template
    RANGES: width 0.7-2.2, length 1.2-2.3, height 0.3-0.8, headboard_height 0.5-1.7, pillows 0-4, leg_size 0.04-0.12
    OPTIONS: headboard=panel|upholstered|slats|none
    EXAMPLE:
        parts = make_bed("Bed", 1.6, 2.05, 0.55, headboard="upholstered", pillows=2, blanket=True)
    """
    W, L, s = width, length, leg_size
    mt = min(0.22, height * 0.45)                               # mattress thickness
    ft = height - mt                                            # frame top
    rh = max(0.06, min(0.2, ft - 0.05))
    rt = 0.03
    head_top = max(headboard_height, height + 0.2) if headboard != "none" else ft
    foot_top = ft + 0.22 if footboard else ft
    frame, soft = [], []
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        top = head_top if sy > 0 else foot_top
        frame.append(box(f"{name}_Leg_{i}", (s, s, top), (sx * (W / 2 - s / 2), sy * (L / 2 - s / 2), top / 2), bevel=0.004))
    for sx in (-1, 1):
        frame.append(box(f"{name}_Rail_{'L' if sx < 0 else 'R'}", (rt, L - 2 * s, rh),
                         (sx * (W / 2 - rt / 2), 0, ft - rh / 2), bevel=0.003))
    for sy in (-1, 1):
        frame.append(box(f"{name}_Rail_{'Foot' if sy < 0 else 'Head'}", (W - 2 * s, rt, rh),
                         (0, sy * (L / 2 - rt / 2), ft - rh / 2), bevel=0.003))
    inner = W - 2 * s + 0.004
    yh = L / 2 - s / 2
    hb_low = ft - rh
    if headboard == "panel":
        frame.append(box(f"{name}_Headboard", (inner, 0.03, head_top - 0.04 - hb_low), (0, yh, hb_low + (head_top - 0.04 - hb_low) / 2),
                         bevel=0.004))
    elif headboard == "upholstered":
        hz0 = ft + 0.05
        soft.append(soft_box(f"{name}_Headboard", (inner, 0.09, head_top - 0.02 - hz0),
                             (0, L / 2 - s - 0.045 + 0.004, hz0 + (head_top - 0.02 - hz0) / 2), roundness=0.35))
        frame.append(box(f"{name}_Head_Board_Back", (inner, 0.02, head_top - 0.02 - hb_low), (0, yh + 0.012, hb_low + (head_top - 0.02 - hb_low) / 2),
                         bevel=0.002))
    elif headboard == "slats":
        frame.append(box(f"{name}_Head_Top_Rail", (inner, 0.035, 0.08), (0, yh, head_top - 0.04), bevel=0.004))
        n = max(3, int(W / 0.14))
        z0, z1 = ft, head_top - 0.08
        for i in range(n):
            x = -inner / 2 + inner * (i + 0.5) / n
            frame.append(box(f"{name}_Head_Slat_{i}", (0.045, 0.02, z1 - z0), (x, yh, (z0 + z1) / 2), bevel=0.002))
    if footboard:
        frame.append(box(f"{name}_Footboard", (inner, 0.03, foot_top - 0.03 - hb_low), (0, -yh, hb_low + (foot_top - 0.03 - hb_low) / 2),
                         bevel=0.004))
    ys0 = -L / 2 + (s if footboard else 0.005)
    ys1 = L / 2 - s - (0.09 if headboard == "upholstered" else 0.005)
    mw, ml, my = W - 0.02, ys1 - ys0, (ys0 + ys1) / 2
    mattress = make_cushion(f"{name}_Mattress", (mw, ml, mt), (0, my, ft), puff=0.05, piping=True, roundness=0.18)
    soft.append(mattress)
    n = max(1, min(2, int(pillows))) if pillows else 0
    for i in range(int(pillows)):
        row = i // 2
        per_row = min(2, int(pillows) - row * 2) if W > 1.2 else 1
        if row and W <= 1.2:
            break
        k = i % 2 if per_row == 2 else 0
        p = make_throw_pillow(f"{name}_Pillow_{i}", 0.5, 0.14 + 0.02 * row, (0, 0, 0), pinch=0.45, upright=bool(row))
        sx = min(1.45, (mw / per_row - 0.06) / 0.5)
        _bake(p, Matrix.Diagonal((sx, 1, 1, 1)))
        lo, hi = _world_bounds(p)
        px = 0.0 if per_row == 1 else (-1 if k == 0 else 1) * mw / 4
        dy = ml / 2 - (hi.y - lo.y) / 2 - (0.06 if row == 0 else 0.0)
        place_on(p, mattress, align="center", offset=(px, dy))
        soft.append(p)
    if blanket:
        top = ft + mt
        drop = min(mt + 0.12, ft + mt - 0.08)
        bl = _blanket(f"{name}_Blanket", 0, my, mw / 2, ml / 2, top, ys0 + ml * 0.66, drop, r=mt * 0.18,
                      puff=0.05 * mt, clear=0.035, foot=not footboard)
        fold = make_bolster(f"{name}_Blanket_Fold", mw - 0.08, 0.028, (0, ys0 + ml * 0.66, top + 0.004), axis="X")
        soft += [bl, fold]
        mat_fabric([bl, fold], (0.25, 0.36, 0.5), "wool")
    mat_wood(frame, "oak")
    mat_fabric([o for o in soft if "Blanket" not in o.name and "Headboard" not in o.name], (0.92, 0.91, 0.88), "cotton")
    mat_fabric([o for o in soft if "Headboard" in o.name], (0.55, 0.5, 0.45), "linen")
    return _offset_all(frame + soft, location)


def _shade(name, kind, R, h, z):
    profiles = {"drum": [(R, 0), (R, h)], "cone": [(R, 0), (R * 0.62, h)],
                "bell": [(R, 0), (R * 0.93, 0.12 * h), (R * 0.7, 0.5 * h), (R * 0.56, 0.85 * h), (R * 0.53, h)],
                "dome": [(R, 0), (R * 0.95, 0.3 * h), (R * 0.72, 0.75 * h), (R * 0.32, h)]}
    prof = profiles.get(kind, profiles["drum"])
    sh = lathe(name, prof, (0, 0, z), thickness=0.003, smooth=kind in ("bell", "dome"))
    return sh, prof[-1][0]


def make_lamp(name, kind="table", height=0.6, location=(0, 0, 0), shade="drum", base="jar", shade_radius=0.0,
              bulb=True):
    """Complete lamp. kind "table": a base body, stem, socket + bulb, harp and a fabric shade; "floor": a round
    disk or tripod base, a tall pole and the shade; "desk": a disk base, a two-part angled arm and a metal dome
    head facing down-front. height = overall (table 0.45-0.75, floor 1.4-1.8, desk 0.35-0.6).
    shade: "drum" (straight cylinder), "cone" (tapered), "bell" (curved), "dome". base (table): "jar" (round
    ceramic body), "column" (slim column on a disk), "block" (square body); (floor): "disk" or "tripod".
    shade_radius 0 = automatic. The bulb glows (emission). Default materials: linen shade, ceramic / metal base;
    override with "select" ("Shade", "Base", "Stem|Pole|Arm"). Returns a flat list.
    TAGS: lamp, table lamp, floor lamp, desk lamp, reading lamp, bedside lamp, lampshade, light, lighting, template
    RANGES: height 0.25-2.0, shade_radius 0.0-0.35
    OPTIONS: kind=table|floor|desk; shade=drum|cone|bell|dome; base=jar|column|block|disk|tripod
    EXAMPLE:
        parts = make_lamp("Lamp", "table", 0.62, shade="drum", base="jar")
    """
    H = height
    metal, ceramic, shade_objs, glow = [], [], [], []
    if kind == "desk":
        R = shade_radius or 0.07
        disk = make_slab(f"{name}_Base", (0.17, 0.17, 0.025), (0, 0, 0), shape="round", corner_radius=0.0, edge_bevel=0.006)
        j0 = Vector((0, 0.03, 0.025))
        j1 = Vector((0, 0.07, H * 0.62))
        j2 = Vector((0, -H * 0.42, H * 0.88))
        arm1 = tube(f"{name}_Arm_Lower", [tuple(j0), tuple(j0.lerp(j1, 0.5)), tuple(j1)], 0.008)
        arm2 = tube(f"{name}_Arm_Upper", [tuple(j1), tuple(j1.lerp(j2, 0.5)), tuple(j2)], 0.007)
        joints = [_ball(f"{name}_Joint_{i}", r, tuple(p)) for i, (r, p) in enumerate(((0.016, j0 + Vector((0, 0, 0.006))),
                                                                                    (0.014, j1), (0.013, j2)))]
        hh = R * 1.2
        head = lathe(f"{name}_Shade", [(0, hh), (R * 0.3, hh), (R * 0.72, 0.75 * hh), (R * 0.95, 0.3 * hh), (R, 0)],
                     thickness=0.002)
        piv = Matrix.Translation((0, 0, -hh))
        _bake(head, Matrix.Translation(j2 + Vector((0, 0, -0.004))) @ Matrix.Rotation(math.radians(-28), 4, "X") @ piv)
        metal += [disk, arm1, arm2, head] + joints
        if bulb:
            rb = min(0.022, R * 0.35)                       # hangs from the inside of the dome's top
            c = j2 + Matrix.Rotation(math.radians(-28), 3, "X") @ Vector((0, 0, -(0.004 + 0.002 + rb - 0.0015)))
            glow.append(_ball(f"{name}_Bulb", rb, tuple(c)))
        mat_metal(metal, "black")
    else:
        R = shade_radius or (H * 0.3 if kind == "table" else 0.22)
        sh = R * 1.25 if kind == "table" else R * 1.3
        zb = H - sh
        zsock = zb + sh * 0.3
        if kind == "table":
            if base == "column":
                ceramic.append(make_slab(f"{name}_Base", (R * 1.1, R * 1.1, 0.03), (0, 0, 0), shape="round",
                                         corner_radius=0.0, edge_bevel=0.006))
                metal.append(taper(f"{name}_Stem", 0.016, 0.012, zsock - 0.03, (0, 0, 0.028)))
            else:
                bh = H * 0.48
                if base == "block":
                    ceramic.append(box(f"{name}_Base", (R * 0.85, R * 0.85, bh), (0, 0, bh / 2), bevel=0.01))
                else:
                    ceramic.append(make_turned_solid(f"{name}_Base", [[0, 0.55], [0.08, 0.8], [0.35, 1], [0.7, 0.82],
                                                                      [0.9, 0.38], [1, 0.3]], bh, R * 0.6, (0, 0, 0)))
                metal.append(taper(f"{name}_Stem", 0.01, 0.01, zsock - bh + 0.005, (0, 0, bh - 0.005)))
        else:
            if base == "tripod":
                zj = H * 0.42
                hub = _ball(f"{name}_Hub", 0.02, (0, 0, zj))
                metal.append(hub)
                for i in range(3):
                    a = math.radians(90 + 120 * i)
                    foot = (math.cos(a) * R * 1.3, math.sin(a) * R * 1.3, 0.012)
                    metal.append(tube(f"{name}_Leg_{i}", [(0, 0, zj), tuple((Vector(foot) + Vector((0, 0, zj))) / 2),
                                                          foot], [0.012, 0.011, 0.01]))
                metal.append(taper(f"{name}_Pole", 0.011, 0.01, zsock - zj, (0, 0, zj)))
            else:
                metal.append(make_slab(f"{name}_Base", (R * 1.3, R * 1.3, 0.03), (0, 0, 0), shape="round",
                                       corner_radius=0.0, edge_bevel=0.008))
                metal.append(taper(f"{name}_Pole", 0.013, 0.011, zsock - 0.028, (0, 0, 0.028)))
        metal.append(taper(f"{name}_Socket", 0.016, 0.016, 0.045, (0, 0, zsock)))
        if bulb:
            glow.append(_ball(f"{name}_Bulb", 0.03, (0, 0, zsock + 0.045 + 0.028)))
        s, rt = _shade(f"{name}_Shade", shade if shade in ("drum", "cone", "bell", "dome") else "drum", R, sh, zb)
        shade_objs.append(s)
        ztop = H - 0.006
        harp = tube(f"{name}_Harp", [(-0.016, 0, zsock + 0.03), (-0.05, 0, (zsock + ztop) / 2 + 0.01), (0, 0, ztop),
                                     (0.05, 0, (zsock + ztop) / 2 + 0.01), (0.016, 0, zsock + 0.03)], 0.0025)
        spider = [tube(f"{name}_Spider_{i}", [(0, 0, ztop), ((rt - 0.0035) * math.cos(a), (rt - 0.0035) * math.sin(a),
                                                               ztop)], 0.002)
                  for i, a in enumerate(math.radians(30 + 120 * k) for k in range(3))]
        fin = _ball(f"{name}_Finial", 0.012, (0, 0, ztop + 0.008))
        metal += [harp, fin] + spider
        mat_fabric(shade_objs, (0.93, 0.88, 0.78), "linen")
        mat_metal(metal, "brass")
        if ceramic:
            mat_ceramic(ceramic, (0.32, 0.45, 0.52)) if base != "column" else mat_metal(ceramic, "brass")
    if glow:
        mat_light(glow)
    return _offset_all(metal + ceramic + shade_objs + glow, location)


def make_tree(name, kind="broadleaf", height=5.0, location=(0, 0, 0), seed=0, crown=1.0, trunk_radius=0.0,
              density=1.0):
    """Complete tree with bark and foliage materials. kind: "broadleaf" (oak / maple / apple-like: branching
    trunk, leaf clumps on every branch tip), "conifer" (pine / spruce / fir: straight trunk with stacked needle
    tiers, cone shaped), "palm" (curved ringed trunk, long drooping fronds), "dead" (bare branches).
    height = total height (m); crown scales the foliage size; trunk_radius 0 = automatic; density scales the
    number of leaves. Same seed = same tree. Returns a flat list (<name>_Trunk, <name>_Trunk_Branch_0,
    <name>_Leaves_0 ...).
    TAGS: tree, oak, maple, pine, spruce, fir, conifer, palm, dead tree, forest, nature, vegetation, plant, template
    RANGES: height 0.5-30, crown 0.4-2.0, trunk_radius 0.0-1.5, density 0.3-2.0, seed 0-999
    OPTIONS: kind=broadleaf|conifer|palm|dead
    EXAMPLE:
        parts = make_tree("Tree", "broadleaf", 5.0, seed=3)
    """
    Ht, rnd = height, random.Random(seed)
    bark, leaves = [], []
    if kind == "conifer":
        tr = trunk_radius or Ht * 0.022
        bark += make_trunk(f"{name}_Trunk", Ht * 0.97, tr, branches=0, seed=seed, bend=0.02)
        tiers = 10
        for i in range(tiers):
            t = i / (tiers - 1)
            z = Ht * (0.2 + 0.72 * t)
            r = Ht * crown * (0.21 - 0.175 * t) * rnd.uniform(0.9, 1.1)
            leaves.append(make_leaf_cluster(f"{name}_Leaves_{i}", r, (0, 0, z), count=int(min(600, 150 * density * (1 - 0.5 * t))),
                                            leaf_size=Ht * 0.02, seed=seed * 31 + i, squash=0.6, kind="needle"))
        mat_plant(leaves, "leaf", (0.07, 0.2, 0.09))
    elif kind == "palm":
        tr = trunk_radius or Ht * 0.022
        bark += make_trunk(f"{name}_Trunk", Ht * 0.92, tr, branches=0, seed=seed, bend=0.22)
        tip = Vector(bark[0]["tip"])
        n = 12
        for i in range(n):
            a = 2 * math.pi * i / n + rnd.uniform(-0.2, 0.2)
            up = 0.9 if i % 4 == 0 else rnd.uniform(0.3, 0.55)          # rise first, then droop (curl < 0)
            leaves.append(make_leaf(f"{name}_Frond_{i}", Ht * 0.32 * crown, Ht * 0.09 * crown, tuple(tip),
                                    (math.cos(a), math.sin(a), up), curl=-0.6, kind="long"))
        mat_plant(leaves, "leaf", (0.16, 0.4, 0.12))
    else:
        tr = trunk_radius or Ht * 0.03
        nb = 0 if kind == "dead" else 5
        bark += make_trunk(f"{name}_Trunk", Ht * (0.85 if kind == "dead" else 0.62), tr, branches=6 if kind == "dead" else nb,
                           seed=seed, bend=0.12, branch_length=Ht * 0.28)
        if kind != "dead":
            for i, p in enumerate(bark):
                r = Ht * (0.2 if i == 0 else 0.16) * crown
                leaves.append(make_leaf_cluster(f"{name}_Leaves_{i}", r, tuple(p["tip"]), count=int(min(600, 130 * density)),
                                                leaf_size=Ht * 0.024, seed=seed * 17 + i, squash=0.8))
            mat_plant(leaves, "leaf")
    mat_plant(bark, "bark")
    lo = _world_bounds(bark + leaves)[0]
    if lo.z < 0:                                            # a strongly bent trunk can dip its flared base
        _shift(bark + leaves, Vector((0, 0, -lo.z)))
    return _offset_all(bark + leaves, location)

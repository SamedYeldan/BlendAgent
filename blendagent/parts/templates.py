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
        low = box(f"{name}_Back_Leg_{side}", (s, s, H + 0.02), (x, yb, (H + 0.02) / 2), bevel=0.003)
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
    TAGS: cabinet, cupboard, dresser, nightstand, wardrobe, bookcase, shelf, sideboard, chest of drawers, TV unit,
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

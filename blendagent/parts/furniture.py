"""Furniture parts: turned and square legs, rails / stretchers / aprons, slabs (seats, tops, shelves), drawers,
panel doors, bar handles, knobs and a spindle chair back.

Conventions: metres, front faces -Y, `location` = bottom centre unless the doc says otherwise.
"""


def make_turned_leg(name, height=0.45, radius=0.02, location=(0, 0, 0), beads=2, foot_ratio=0.7):
    """Lathe-turned furniture leg (chair, table, stool, bench, bed, cabinet): round column at the top, decorative
    beads and coves, tapering to a small foot. beads: 0-3 decorative rings. Stands on location (bottom of leg).
    TAGS: leg, turned leg, spindle, furniture, chair, table, stool, lathe, wood
    RANGES: height 0.08-1.2, radius 0.008-0.06, beads 0-3, foot_ratio 0.4-1.0
    EXAMPLE:
        legs = [make_turned_leg(f"Leg_{i}", 0.45, 0.022, (x, 0, 0), beads=i) for i, x in enumerate((-0.15, 0, 0.15))]
        mat_wood(legs, "walnut")
    """
    h, r, f = height, radius, radius * foot_ratio
    prof = [(0.0, 0.0), (f * 1.15, 0.0), (f * 1.2, 0.012 * h / 0.45), (f, 0.04 * h / 0.45 + 0.004)]
    prof += [(f + (r - f) * 0.5, 0.3 * h), (r * 0.95, 0.5 * h)]
    zs = [0.58, 0.68, 0.76][:beads]
    for z in zs:
        prof += [(r * 0.9, (z - 0.03) * h), (r * 1.3, z * h), (r * 0.85, (z + 0.035) * h)]
    prof += [(r, min(max(zs or [0.5]) + 0.07, 0.9) * h), (r, 0.985 * h), (r * 0.92, h), (0.0, h)]
    return lathe(name, prof, location=location)


def make_square_leg(name, height=0.72, top_size=0.045, bottom_size=0.03, location=(0, 0, 0), bevel=0.003):
    """Square leg that tapers towards the floor (modern / mid-century tables, desks, cabinets, beds).
    top_size / bottom_size: side length at the top and the foot.
    TAGS: leg, square leg, tapered leg, table, desk, cabinet, furniture, wood
    RANGES: height 0.05-1.2, top_size 0.015-0.12, bottom_size 0.01-0.12
    EXAMPLE:
        l = make_square_leg("Leg", 0.72, 0.05, 0.03)
        mat_wood(l, "oak")
    """
    t, b = top_size / 2, bottom_size / 2
    v = [(-b, -b, 0), (b, -b, 0), (b, b, 0), (-b, b, 0), (-t, -t, height), (t, -t, height), (t, t, height),
         (-t, t, height)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    obj = _mesh_obj(name, v, f, smooth_angle=0)
    _bevel(obj, bevel)
    obj.location = location
    return obj


def make_rail(name, p1, p2, thickness=0.02, depth=None, round_rail=False, bevel=0.002):
    """Straight rail between two world points: stretcher between legs, apron under a seat / table top, crossbar,
    rung, towel bar. Square section thickness (vertical) x depth (horizontal, default = thickness);
    round_rail=True for a round dowel of diameter thickness.
    TAGS: rail, stretcher, apron, rung, crossbar, dowel, beam, bar, furniture
    EXAMPLE:
        a = make_turned_leg("Leg_L", 0.45, 0.02, (-0.2, 0, 0), beads=1)
        b = make_turned_leg("Leg_R", 0.45, 0.02, (0.2, 0, 0), beads=1)
        r = make_rail("Stretcher", (-0.2, 0, 0.15), (0.2, 0, 0.15), 0.018, round_rail=True)
        mat_wood([a, b, r], "oak")
    """
    a, b = Vector(p1), Vector(p2)
    d = b - a
    if round_rail:
        return tube(name, [tuple(a), tuple((a + b) / 2), tuple(b)], thickness / 2)
    obj = box(name, (depth or thickness, thickness, d.length), (0, 0, 0), bevel=bevel)   # local y -> world up
    _bake(obj, d.to_track_quat("Z", "Y").to_matrix().to_4x4())
    obj.location = (a + b) / 2
    return obj


def make_slab(name, size=(1.2, 0.7, 0.03), location=(0, 0, 0), corner_radius=0.02, edge_bevel=0.004, shape="rect"):
    """Flat board with rounded corners and softened edges: table top, seat board, shelf, bench top, counter top,
    cabinet top, lid. size = (width x, depth y, thickness z); location = centre of its BOTTOM face.
    shape: "rect" (corner_radius rounds the corners), "round" (disc, diameter = width), "oval".
    TAGS: slab, table top, seat, shelf, board, top, counter, bench, round table, furniture
    RANGES: corner_radius 0.0-0.5, edge_bevel 0.0-0.03
    OPTIONS: shape=rect|round|oval
    EXAMPLE:
        top = make_slab("Top", (1.2, 0.7, 0.035), (0, 0, 0), corner_radius=0.05)
        mat_wood(top, "oak")
    """
    w, d, t = size
    if shape == "round":
        outline = [(w / 2 * math.cos(2 * math.pi * k / 64), w / 2 * math.sin(2 * math.pi * k / 64)) for k in range(64)]
    elif shape == "oval":
        outline = [(w / 2 * math.cos(2 * math.pi * k / 64), d / 2 * math.sin(2 * math.pi * k / 64)) for k in range(64)]
    else:
        outline = _rounded_rect(w, d, corner_radius)
    obj = _extrude_outline(name, [outline], t, bevel=edge_bevel, plane="XY")
    obj.location = location
    return obj


def make_drawer(name, width=0.4, height=0.15, depth=0.4, location=(0, 0, 0), handle="knob", front_thickness=0.018):
    """Drawer: front panel with a slightly raised centre panel, a box behind it (extends +Y) and a handle
    ("knob", "bar" or None). location = bottom centre of the FRONT face (front faces -Y). Returns [front, box,
    handle].
    TAGS: drawer, cabinet, dresser, nightstand, desk, chest of drawers, furniture, front, handle
    RANGES: width 0.15-1.5, height 0.06-0.5, depth 0.2-0.8
    OPTIONS: handle=knob|bar|none
    EXAMPLE:
        parts = make_drawer("Drawer", 0.45, 0.16, 0.4, handle="bar")
        mat_wood(parts[:2], "cherry")
        mat_metal(parts[2], "brass")
    """
    x, y, z = location
    ft = front_thickness
    front = box(f"{name}_Front", (width, ft, height), (x, y + ft / 2, z + height / 2), bevel=0.003)
    raised = box(f"{name}_Panel", (width * 0.8, 0.004, height * 0.62), (x, y - 0.0015, z + height / 2), bevel=0.0015)
    front = join([front, raised], f"{name}_Front")
    body = box(f"{name}_Box", (width - 0.03, depth - ft, height * 0.85),
               (x, y + ft + (depth - ft) / 2, z + height * 0.85 / 2 + 0.005), bevel=0.002)
    out = [front, body]
    if handle == "bar":
        out.append(make_bar_handle(f"{name}_Handle", min(0.16, width * 0.45), (x, y, z + height / 2)))
    elif handle == "knob":
        out.append(make_knob(f"{name}_Knob", min(0.016, height * 0.12), (x, y, z + height / 2)))
    return out


def make_panel_door(name, width=0.45, height=0.7, location=(0, 0, 0), thickness=0.02, frame=0.06, handle="bar",
                    glass=False):
    """Frame-and-panel door (shaker style): stiles and rails around a recessed centre panel (or a glass pane).
    For cabinets, wardrobes, cupboards, sideboards, room doors (height ~2.0). location = bottom centre of the
    front face (front faces -Y); the hinge is not modelled. Returns [frame, panel, handle].
    TAGS: door, cabinet door, wardrobe, cupboard, shaker, panel, frame, glass door, furniture
    RANGES: width 0.2-1.2, height 0.25-2.4, thickness 0.012-0.06, frame 0.03-0.15
    OPTIONS: handle=bar|knob|none
    EXAMPLE:
        parts = make_panel_door("Door", 0.45, 0.7)
        mat_wood(parts[0:2], painted=(0.32, 0.42, 0.38))
        mat_metal(parts[2], "brass")
    """
    x, y, z = location
    t, fw = thickness, frame
    outer = [(-width / 2, 0), (width / 2, 0), (width / 2, height), (-width / 2, height)]
    hole = [(-width / 2 + fw, fw), (width / 2 - fw, fw), (width / 2 - fw, height - fw), (-width / 2 + fw, height - fw)]
    fr = _extrude_outline(f"{name}_Frame", [outer, hole], t, bevel=0.003)
    fr.location = (x, y + t / 2, z)
    pw, ph = width - 2 * fw + 0.004, height - 2 * fw + 0.004
    panel = box(f"{name}_{'Glass' if glass else 'Panel'}", (pw, t * 0.35 if glass else t * 0.55, ph),
                (x, y + t * 0.6, z + height / 2), bevel=0.0 if glass else 0.006)
    out = [fr, panel]
    if handle == "bar":
        out.append(make_bar_handle(f"{name}_Handle", 0.12, (x + width / 2 - fw / 2, y, z + height * 0.5),
                                   vertical=True))
    elif handle == "knob":
        out.append(make_knob(f"{name}_Knob", 0.015, (x + width / 2 - fw / 2, y, z + height * 0.5)))
    return out


def make_bar_handle(name, length=0.12, location=(0, 0, 0), standoff=0.03, radius=0.006, vertical=False):
    """Bar / D pull handle mounted on a -Y facing surface (drawers, cabinet doors, appliances, ovens).
    location = middle point on the surface where it is mounted; it sticks out towards -Y by standoff.
    TAGS: handle, pull, bar handle, drawer handle, door handle, cabinet, kitchen, metal
    EXAMPLE:
        b = box("Front", (0.3, 0.02, 0.12), (0, 0.01, 0.06), bevel=0.002)
        h = make_bar_handle("Handle", 0.12, (0, 0, 0.06))
        mat_metal(h, "steel")
    """
    x, y, z = location
    hl = length / 2
    if vertical:
        pts = [(x, y, z - hl), (x, y - standoff, z - hl + 0.006), (x, y - standoff, z + hl - 0.006), (x, y, z + hl)]
    else:
        pts = [(x - hl, y, z), (x - hl + 0.006, y - standoff, z), (x + hl - 0.006, y - standoff, z), (x + hl, y, z)]
    return tube(name, pts, radius)


def make_knob(name, radius=0.015, location=(0, 0, 0), length=0.025):
    """Round mushroom knob mounted on a -Y facing surface (drawer knob, cabinet knob, door knob: radius 0.025).
    location = mounting point on the surface; the knob sticks out towards -Y.
    TAGS: knob, pull, drawer knob, cabinet knob, door knob, handle, furniture
    EXAMPLE:
        b = box("Front", (0.2, 0.02, 0.12), (0, 0.01, 0.06), bevel=0.002)
        k = make_knob("Knob", 0.016, (0, 0, 0.06))
        mat_wood([b, k], "walnut")
    """
    r, L = radius, length
    prof = [(0.0, 0.0), (r * 0.55, 0.0), (r * 0.4, L * 0.35), (r * 0.6, L * 0.55), (r, L * 0.75), (r * 0.9, L * 0.95),
            (0.0, L)]
    obj = lathe(name, prof)
    _bake(obj, Matrix.Rotation(math.radians(90), 4, "X"))
    obj.location = location
    return obj


def make_spindle_back(name, width=0.42, height=0.45, location=(0, 0, 0), spindles=5, curve=0.03, post_radius=0.018,
                      style="spindle"):
    """Chair / bench backrest: two side posts, a curved top rail and vertical spindles (style "spindle"),
    or a wide curved back panel (style "panel"), or horizontal slats ("ladder"). location = bottom centre of the
    back, i.e. on the seat's back edge; the top rail curves backwards (+Y) by `curve`. Returns a list.
    TAGS: chair back, backrest, spindle, ladder back, slats, bench, chair, windsor, furniture
    RANGES: width 0.25-1.6, height 0.15-0.8, spindles 2-14, curve 0.0-0.08
    OPTIONS: style=spindle|panel|ladder
    EXAMPLE:
        parts = make_spindle_back("Back", 0.42, 0.45, spindles=5)
        mat_wood(parts, "oak")
    """
    x, y, z = location
    hw = width / 2
    posts = [taper(f"{name}_Post_{s}", post_radius, post_radius * 0.85, height, (x + s * hw, y, z)) for s in (-1, 1)]
    rail_h = 0.06
    top = box(f"{name}_TopRail", (width, 0.022, rail_h), (x, y, z + height - rail_h / 2), bevel=0.006)
    me = top.data
    for v in me.vertices:                                 # bend it backwards (comfortable curved back)
        u = v.co.x / hw
        v.co.y += curve * (1 - u * u) * 1.0
    me.update()
    out = posts + [top]
    inner = width - 2 * post_radius
    if style == "panel":
        p = box(f"{name}_Panel", (inner, 0.016, height * 0.45), (x, y, z + height * 0.55), bevel=0.004)
        for v in p.data.vertices:
            v.co.y += curve * (1 - (v.co.x / hw) ** 2)
        p.data.update()
        out.append(p)
    elif style == "ladder":
        for i in range(3):
            zz = z + height * (0.35 + 0.18 * i)
            s = box(f"{name}_Slat_{i}", (inner, 0.016, 0.045), (x, y, zz), bevel=0.004)
            out.append(s)
    else:
        for i in range(spindles):
            sx = x - inner / 2 + inner * (i + 1) / (spindles + 1)
            u = (sx - x) / hw
            out.append(taper(f"{name}_Spindle_{i}", 0.008, 0.007, height - rail_h,
                             (sx, y + curve * (1 - u * u) * 0.5, z)))
    return out

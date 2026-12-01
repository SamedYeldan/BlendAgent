"""Turned (lathe) profiles: vessels, stemmed vessels, bottles, bowls, plates, lids and solid turned bodies.

Every builder returns the new object, standing with its base centre at `location` (x, y, bottom z).
Hollow vessels get a REAL wall (inner and outer surface, rounded rim lip, thicker base), so glass
looks right in renders. Outlines are smoothed (no facets).
"""


def _inward(prev, nxt):
    dr, dz = nxt[0] - prev[0], nxt[1] - prev[1]
    n = math.hypot(dr, dz) or 1.0
    return -dz / n, dr / n


def _vessel(outer, wall, base_t):
    """Closed cross-section of a hollow vessel from its outer line [(0, 0), ..., (rim_r, h)]."""
    rim_r, h = outer[-1]
    prof = list(outer) + [(rim_r - wall * 0.5, h + wall * 0.35), (rim_r - wall, h)]
    inner = []
    for i in range(len(outer) - 2, 0, -1):
        r, z = outer[i]
        if z <= base_t + wall:
            break
        nr, nz = _inward(outer[i - 1], outer[i + 1])
        inner.append((max(r + nr * wall, wall), max(z + nz * wall, base_t + wall)))
    last_r = inner[-1][0] if inner else rim_r - wall
    prof += inner + [(max(last_r - wall, wall * 0.5), base_t), (0.0, base_t)]
    return prof


def _outline_points(outline, height, max_radius):
    pts = sorted((float(h), float(w)) for h, w in outline)
    widest = max(w for _, w in pts) or 1.0
    if pts[0][0] > 0:
        pts.insert(0, (0.0, pts[0][1]))
    return [(max_radius * w / widest, height * h) for h, w in pts]


def make_vessel(name, outline=((0, 0.8), (0.5, 0.9), (1, 1)), height=0.1, max_radius=0.03, wall=0.002,
                base_thickness=0.006, location=(0, 0, 0)):
    """Open hollow turned vessel (glass, cup, tumbler, jar, pot, vase body, beaker) from a front-view outline.
    outline: [relative height 0..1, width as a fraction of the widest point] from the bottom (0) to the rim (1),
    e.g. a tulip beer glass [[0, 0.62], [0.1, 0.66], [0.55, 0.92], [0.8, 1], [1, 0.9]], a flower pot
    [[0, 0.7], [1, 1]], a vase body [[0, 0.5], [0.35, 1], [0.75, 0.45], [1, 0.6]].
    max_radius: radius at the widest point (m). wall: wall thickness. Thick base, rounded rim lip.
    TAGS: glass, cup, tumbler, jar, vase, pot, beaker, vessel, hollow, lathe, outline, silhouette
    RANGES: height 0.02-1.5, max_radius 0.01-0.6, wall 0.0008-0.03, base_thickness 0.001-0.05
    EXAMPLE:
        g = make_vessel("Beer_Glass", outline=[[0, 0.62], [0.1, 0.66], [0.55, 0.92], [0.8, 1], [1, 0.9]],
                        height=0.17, max_radius=0.042, wall=0.002, base_thickness=0.01)
        mat_glass(g)
    """
    outer = [(0.0, 0.0)] + _outline_points(outline, height, max_radius)
    return lathe(name, _vessel(outer, wall, base_thickness), location=location)


def make_turned_solid(name, outline=((0, 1), (0.3, 0.5), (0.7, 0.6), (1, 0.2)), height=0.3, max_radius=0.08,
                      location=(0, 0, 0)):
    """Solid turned body from a front-view outline (lamp base, finial, chess piece, baluster, knob, pedestal,
    bottle stopper). outline: [relative height 0..1, width fraction of the widest point], bottom to top;
    the top is closed on the axis.
    TAGS: solid, lathe, turned, finial, lamp base, pedestal, chess piece, baluster, outline, silhouette
    RANGES: height 0.01-2.5, max_radius 0.005-0.8
    EXAMPLE:
        s = make_turned_solid("Finial", outline=[[0, 1], [0.08, 1], [0.15, 0.55], [0.45, 0.4], [0.6, 0.75],
                              [0.8, 0.45], [1, 0.08]], height=0.25, max_radius=0.06)
        mat_wood(s, "walnut")
    """
    pts = _outline_points(outline, height, max_radius)
    return lathe(name, [(0.0, 0.0)] + pts + [(0.0, height)], location=location)


def make_stemmed_vessel(name, height=0.21, bowl_radius=0.043, bowl_height=0.11, rim_ratio=0.8, stem_radius=0.0045,
                        foot_radius=0.037, wall=0.0013, location=(0, 0, 0)):
    """Glass on a stem: a round foot disc, a thin stem and an open bowl (wine glass, goblet, chalice, champagne
    flute: tall bowl_height + small bowl_radius; cocktail coupe: low bowl_height + rim_ratio 1).
    rim_ratio: rim radius / widest bowl radius (< 1 = tulip that narrows at the top).
    TAGS: wine glass, goblet, chalice, flute, stem, foot, bowl, glass, lathe, hollow
    RANGES: height 0.08-0.35, bowl_radius 0.02-0.08, bowl_height 0.04-0.2, rim_ratio 0.5-1.1, stem_radius 0.002-0.012, foot_radius 0.02-0.06, wall 0.0008-0.004
    EXAMPLE:
        g = make_stemmed_vessel("Wine_Glass")
        mat_glass(g)
    """
    stem_top = height - bowl_height
    outer = [(0.0, 0.0), (foot_radius, 0.0), (foot_radius * 0.97, 0.003), (foot_radius * 0.45, 0.0055),
             (stem_radius * 2.2, 0.010), (stem_radius, 0.022), (stem_radius, stem_top - 0.010),
             (stem_radius * 1.5, stem_top - 0.002)]
    shape = [(0.0, 0.14), (0.08, 0.48), (0.2, 0.77), (0.35, 0.94), (0.5, 1.0), (0.68, 0.97), (0.85, 0.9),
             (1.0, rim_ratio)]
    outer += [(bowl_radius * w, stem_top + bowl_height * t) for t, w in shape]
    return lathe(name, _vessel(outer, wall, stem_top + 0.003), location=location)


def make_bottle(name, height=0.28, radius=0.036, shoulder_at=0.6, neck_radius=0.012, neck_at=0.82, wall=0.002,
                location=(0, 0, 0)):
    """Hollow bottle: straight body, rounded shoulder, neck and a lip ring at the mouth (wine / beer / oil /
    water bottle, flask, carafe with a wide neck).
    TAGS: bottle, flask, carafe, neck, shoulder, glass, lathe, hollow
    RANGES: height 0.08-0.6, radius 0.015-0.15, shoulder_at 0.3-0.85, neck_radius 0.006-0.05, neck_at 0.5-0.95, wall 0.001-0.008
    EXAMPLE:
        b = make_bottle("Bottle")
        mat_glass(b, tint=(0.25, 0.45, 0.25))
    """
    H, r, n = height, radius, neck_radius
    outer = [(0.0, 0.0), (r * 0.95, 0.0), (r, 0.025 * H), (r, shoulder_at * H),
             (r * 0.82, (shoulder_at + 0.08) * H), (n * 1.35, (neck_at - 0.03) * H), (n, neck_at * H),
             (n, 0.95 * H), (n * 1.18, 0.965 * H), (n * 1.18, 0.99 * H), (n * 1.05, H)]
    return lathe(name, _vessel(outer, wall, 0.006), location=location)


def make_bowl(name, radius=0.08, depth=0.065, foot_radius=0.035, foot_height=0.008, wall=0.004, location=(0, 0, 0)):
    """Hollow bowl on a small foot ring (soup / salad / fruit bowl, basin, mortar, planter dish).
    TAGS: bowl, basin, dish, planter, ceramic, foot, lathe, hollow
    RANGES: radius 0.03-0.4, depth 0.02-0.3, foot_radius 0.01-0.25, foot_height 0.0-0.05, wall 0.002-0.02
    EXAMPLE:
        b = make_bowl("Bowl")
        mat_ceramic(b, (0.85, 0.8, 0.72))
    """
    outer = [(0.0, 0.0), (foot_radius, 0.0), (foot_radius, foot_height), (foot_radius * 1.25, foot_height * 1.3),
             (radius * 0.62, depth * 0.38), (radius * 0.88, depth * 0.72), (radius, depth)]
    return lathe(name, _vessel(outer, wall, foot_height + wall), location=location)


def make_plate(name, radius=0.1, depth=0.016, well_radius=0.055, thickness=0.004, location=(0, 0, 0)):
    """Plate or saucer: flat well in the middle, raised sloping rim (dinner plate, saucer: radius 0.06-0.07,
    tray, dish).
    TAGS: plate, saucer, dish, tray, ceramic, lathe, tableware
    RANGES: radius 0.04-0.25, depth 0.005-0.05, well_radius 0.015-0.2, thickness 0.002-0.012
    EXAMPLE:
        p = make_plate("Saucer", radius=0.065, depth=0.012, well_radius=0.025)
        mat_ceramic(p)
    """
    outer = [(0.0, 0.0), (well_radius * 0.9, 0.0), (well_radius * 1.1, thickness * 0.9),
             (radius * 0.78, depth * 0.6), (radius, depth)]
    return lathe(name, _vessel(outer, thickness, thickness), location=location)


def make_lid(name, radius=0.06, height=0.025, knob_radius=0.012, location=(0, 0, 0)):
    """Domed lid with a knob on top (pot, kettle, jar, sugar bowl, teapot lid). location = where the lid sits.
    TAGS: lid, cover, knob, pot, kettle, jar, dome, lathe
    RANGES: radius 0.02-0.25, height 0.005-0.1, knob_radius 0.004-0.04
    EXAMPLE:
        l = make_lid("Lid")
        mat_metal(l, "steel")
    """
    k = knob_radius
    prof = [(0.0, 0.0), (radius, 0.0), (radius, 0.004), (radius * 0.82, height * 0.55), (radius * 0.4, height),
            (k * 0.5, height), (k * 0.5, height + 0.006), (k, height + 0.011), (k * 0.75, height + 0.019),
            (0.0, height + 0.02)]
    return lathe(name, prof, location=location)

"""Rule-based geometry validator.

Works only on the scene JSON produced by execute_script (no Blender needed),
so it is fast, free and deterministic. Uses axis-aligned bounding boxes,
which is coarse but catches the common LLM mistakes:
  - floating parts (not connected to the floor through other parts)
  - parts sunk below the floor
  - one part swallowed by another (duplicate / misplaced geometry)
  - too few parts for the requested object
  - unrealistic overall size

Plain Python with a clean signature so it can be wrapped as an MCP tool later.
"""

from __future__ import annotations

from collections import deque

GROUND_TOL = 0.01    # metres: counts as "on the floor"
CONTACT_TOL = 0.01   # metres: gap allowed between two touching parts
GEOMETRY_TYPES = {"MESH", "CURVE", "SURFACE", "META", "FONT"}

# keyword -> (min parts, (min height, max height) in metres)
KNOWN_OBJECTS = {
    "table": (5, (0.4, 1.2)),
    "desk": (3, (0.6, 1.2)),
    "chair": (5, (0.65, 1.3)),
    "stool": (3, (0.4, 0.9)),
    "mug": (2, (0.07, 0.16)),
    "cup": (1, (0.05, 0.16)),
    "lamp": (2, (0.2, 2.0)),
    "bookshelf": (3, (0.8, 2.5)),
    "bed": (3, (0.3, 1.5)),
    "sofa": (3, (0.6, 1.2)),
}


# Name-based part rules: (category, keyword in part name) -> (min z of part top, max z of part top).
# Catches "valid but wrong" layouts, e.g. a chair seat lying on the floor with legs on top of it.
PART_HEIGHTS = {
    ("chair", "seat"): (0.35, 0.6),
    ("stool", "seat"): (0.4, 0.9),
    ("table", "top"): (0.4, 1.2),
    ("desk", "top"): (0.6, 1.2),
}
LEG_KEYWORDS = ("leg",)


def _boxes_touch(a, b, tol):
    return all(a["bbox_min"][i] - tol <= b["bbox_max"][i] and
               b["bbox_min"][i] - tol <= a["bbox_max"][i] for i in range(3))


def _volume(o):
    return max(1e-9, (o["bbox_max"][0] - o["bbox_min"][0]) *
               (o["bbox_max"][1] - o["bbox_min"][1]) *
               (o["bbox_max"][2] - o["bbox_min"][2]))


def _overlap_volume(a, b):
    v = 1.0
    for i in range(3):
        lo = max(a["bbox_min"][i], b["bbox_min"][i])
        hi = min(a["bbox_max"][i], b["bbox_max"][i])
        if hi <= lo:
            return 0.0
        v *= hi - lo
    return v


def lookup_category(prompt: str | None):
    if not prompt:
        return None, None
    text = prompt.lower()
    for key, spec in KNOWN_OBJECTS.items():
        if key in text:
            return key, spec
    return None, None


def _match(name: str, parts: list[dict]):
    n = name.lower()
    for o in parts:
        base = o["name"].lower().split(".")[0]   # Blender may append .001
        if base == n:
            return o
    return None


def check_against_plan(parts: list[dict], plan: dict) -> list[dict]:
    """Compare built objects with the Planner's part list (names, sizes, centres)."""
    issues = []
    for pp in plan.get("parts", []):
        o = _match(pp["name"], parts)
        if o is None:
            issues.append({"severity": "error", "check": "missing_part",
                           "message": f"Planned part '{pp['name']}' was not found. Create an object "
                                      f"named exactly '{pp['name']}'."})
            continue
        size = [o["bbox_max"][i] - o["bbox_min"][i] for i in range(3)]
        center = [(o["bbox_max"][i] + o["bbox_min"][i]) / 2 for i in range(3)]
        want_size, want_loc = pp["dimensions"], pp["location"]
        # Compare sorted sizes: the plan may give a rotated part's size before rotation
        # (e.g. a torus handle), so the axis order is not reliable.
        got, want = sorted(size), sorted(want_size)
        if any(abs(got[i] - want[i]) > max(0.02, 0.25 * want[i]) for i in range(3)):
            issues.append({"severity": "error", "check": "plan_size",
                           "message": f"'{o['name']}' is {[round(v, 3) for v in size]} m but the plan says "
                                      f"{want_size} m."})
        tol = max(0.03, 0.1 * max(want_size))
        if any(abs(center[i] - want_loc[i]) > tol for i in range(3)):
            msg = f"'{o['name']}' is centred at {[round(v, 3) for v in center]} but the plan says {want_loc}."
            prim = pp.get("primitive")
            if prim == "lathe":
                bx, by = pp.get("base_xy", [0, 0])[:2]
                msg += (f" For lathe() the location is the BOTTOM of the axis, not the centre: use exactly "
                        f"location=({bx}, {by}, 0) and the profile z values as given; do not move the object.")
            elif prim == "curve":
                msg += (" tube() points are already world coordinates: call it with the plan's points and do NOT "
                        "change .location afterwards.")
            issues.append({"severity": "error", "check": "plan_position", "message": msg})
    return issues


def validate_scene(objects: list[dict], prompt: str | None = None, plan: dict | None = None) -> dict:
    """Check a scene summary for physical / structural problems.

    If a Planner plan is given, also check every planned part exists with the planned
    size and position.

    Returns {"ok": bool, "issues": [{"severity", "check", "message"}], "stats": {...}}.
    ok is False when there is at least one issue with severity "error".
    """
    parts = [o for o in objects if o.get("type") in GEOMETRY_TYPES and "bbox_min" in o]
    issues: list[dict] = []

    def add(sev, check, msg):
        issues.append({"severity": sev, "check": check, "message": msg})

    if not parts:
        add("error", "no_geometry", "The scene contains no geometry objects.")
        return {"ok": False, "issues": issues, "stats": {"parts": 0}}

    # 1. Below the floor
    for o in parts:
        if o["bbox_min"][2] < -GROUND_TOL:
            add("error", "below_floor",
                f"'{o['name']}' goes below the floor (lowest z = {o['bbox_min'][2]:.3f} m). "
                "The object must rest on z = 0.")

    # Contact tolerance scales with the object: 1 cm is a big gap for a 10 cm mug.
    overall = max(max(o["bbox_max"][k] for o in parts) - min(o["bbox_min"][k] for o in parts) for k in range(3))
    tol = min(CONTACT_TOL, 0.02 * overall)

    # 2. Floating parts: BFS from parts that touch the floor through touching parts.
    grounded = {i for i, o in enumerate(parts) if o["bbox_min"][2] <= GROUND_TOL}
    if not grounded:
        lowest = min(o["bbox_min"][2] for o in parts)
        add("error", "not_on_floor",
            f"Nothing touches the floor; the lowest point is z = {lowest:.3f} m. "
            "Move the object down so it rests on z = 0.")
    else:
        # Real surface contacts from Blender (mesh_contacts) when available, else bounding boxes.
        mesh_level = all("touches" in o for o in parts)
        if mesh_level:
            grounded = {i for i, o in enumerate(parts) if o.get("floor_contact")} or grounded
        index = {o["name"]: i for i, o in enumerate(parts)}
        seen, queue = set(grounded), deque(grounded)
        while queue:
            i = queue.popleft()
            if mesh_level:
                nxt = [index[n] for n in parts[i]["touches"] if n in index]
            else:
                nxt = [j for j, o in enumerate(parts) if _boxes_touch(parts[i], o, tol)]
            for j in nxt:
                if j not in seen:
                    seen.add(j)
                    queue.append(j)
        for j, o in enumerate(parts):
            if j not in seen:
                add("error", "floating",
                    f"'{o['name']}' is floating: its surface does not touch the floor or any part that "
                    f"is connected to the floor (its z range is {o['bbox_min'][2]:.3f}"
                    f"..{o['bbox_max'][2]:.3f} m). Connect it (e.g. posts, brackets, or move it onto its support).")

    # 3. One part swallowed by another (likely duplicate / misplaced).
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            a, b = parts[i], parts[j]
            small = min(_volume(a), _volume(b))
            if _overlap_volume(a, b) > 0.9 * small:
                inner, outer = (a, b) if _volume(a) <= _volume(b) else (b, a)
                add("warning", "inside_other",
                    f"'{inner['name']}' is almost entirely inside '{outer['name']}'. "
                    "Check that it is not a duplicate or placed at the wrong position.")

    # 4. Overall size and part count.
    mn = [min(o["bbox_min"][k] for o in parts) for k in range(3)]
    mx = [max(o["bbox_max"][k] for o in parts) for k in range(3)]
    size = [round(mx[k] - mn[k], 3) for k in range(3)]
    if max(size) > 50 or max(size) < 0.01:
        add("error", "scale", f"Overall size {size} m is unrealistic. Use metres.")

    key, spec = lookup_category(prompt)
    if spec:
        min_parts, (h_lo, h_hi) = spec
        if len(parts) < min_parts:
            # Warning only: a correct model may have joined its parts into one mesh.
            add("warning", "part_count",
                f"Only {len(parts)} separate object(s); a {key} usually has at least {min_parts} "
                "parts (e.g. legs, top, back, handle). Fine if the parts were joined on purpose.")
        if not (h_lo <= size[2] <= h_hi):
            add("error", "proportions",
                f"Height is {size[2]:.3f} m, but a real {key} is {h_lo}-{h_hi} m tall.")

        # Legs must stand on the floor; key parts must be at a realistic height.
        for o in parts:
            lname = o["name"].lower()
            if any(k in lname for k in LEG_KEYWORDS) and o["bbox_min"][2] > GROUND_TOL:
                add("error", "leg_not_on_floor",
                    f"'{o['name']}' looks like a leg but its bottom is at z = {o['bbox_min'][2]:.3f} m; "
                    "legs must stand on the floor (z = 0).")
            for (cat, kw), (lo, hi) in PART_HEIGHTS.items():
                if cat == key and kw in lname and not (lo <= o["bbox_max"][2] <= hi):
                    add("error", "part_height",
                        f"The top of '{o['name']}' is at z = {o['bbox_max'][2]:.3f} m; for a {key} "
                        f"the {kw} surface should be {lo}-{hi} m above the floor.")

    if plan:
        issues.extend(check_against_plan(parts, plan))

    stats = {"parts": len(parts), "size": size, "category": key}
    return {"ok": not any(i["severity"] == "error" for i in issues), "issues": issues, "stats": stats}


def format_issues(report: dict) -> str:
    """Human/LLM readable list of issues."""
    if not report["issues"]:
        return "No geometry issues found."
    return "\n".join(f"- [{i['severity'].upper()}] {i['check']}: {i['message']}" for i in report["issues"])

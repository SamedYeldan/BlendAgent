"""Planner agent: turns a text request into a JSON part plan.

The plan is used three ways:
  - the Coder builds exactly these parts (names, sizes, positions)
  - the Validator checks the built scene against it
  - the Visual Critic knows what it is supposed to see
"""

from __future__ import annotations

import json
import math
import re

from blendagent.llm import DEV_MODEL, chat
from blendagent.tools.validator import lookup_category

PLANNER_PROMPT = """You are a 3D modeling planner. Break the requested object into parts.

Part types ("primitive"):
- "cube", "cylinder", "sphere", "cone", "torus": give "dimensions" [x, y, z] (full size in metres) and the
  CENTER "location" [x, y, z], so bottom z = location.z - dimensions.z / 2.
- "cushion": a soft, puffy rounded box (seat/back cushions, mattresses, pillows, padded armrests, upholstered
  seats); same "dimensions" + CENTER "location" as a cube, optional "roundness" 0.1 (firm) .. 0.4 (puffy).
- "taper": a round post that narrows towards the top (legs of tables, chairs, sofas, stools; lamp stems,
  pedestals): "dimensions" [d, d, height] + CENTER "location", and "top_ratio" (top radius / bottom radius,
  e.g. 0.6). Prefer it over "cylinder" for furniture legs.
Use plain "cube" only for hard flat parts (table tops, shelves, panels, frames); they get bevelled edges.
- "lathe": a ROUND part made by revolving a side outline around a vertical axis (vases, bottles, cups,
  glasses, bowls, pots, lamp shades, vase-like bodies, table pedestals, knobs). Give "base_xy" [x, y] of the
  axis and "profile": a list of [radius, z] points in world z from the bottom up (6-12 points where the outline
  curves). Solid part: start and end the profile at radius 0. Open hollow vessel (cup, bowl, vase opening):
  give only the outer wall line starting at radius 0 at the bottom and ending at the rim, and add
  "thickness" (wall, e.g. 0.004). Prefer ONE lathe part over stacking cylinders/cones/spheres.
  A profile may narrow and widen again: a stemmed glass / goblet / candlestick goes up from a wide thin
  foot, through a narrow stem, to a wide bowl and its rim (radius small in the middle, large at both ends).
- "curve": a bent round pipe (handles, hooks, arms, bent stems, pipes, rails). Give "points" (3-5 world
  [x, y, z] points along it) and "radius". A handle's first and last points must touch/enter the body.

Coordinate rules: metres, Z is up, the floor is z = 0, the object is centred at x = 0, y = 0.
"front" of the object faces -Y. Use realistic real-world sizes. Parts that touch must really touch
(e.g. a leg top z equals the seat bottom z). Things resting on the floor have bottom z = 0.

The request may be in any language (e.g. Turkish "kadeh" = wine glass, "3'lü koltuk" = three-seat sofa):
first decide which real object it is. Put its English name in "english_name" and 3-6 short visual features
that make it recognisable in "defining_features", including what it must NOT have (e.g. a wine glass: wide
bowl, thin stem, round flat foot, no handle). The parts must show every defining feature.

Return ONLY a JSON object, no text around it, e.g. for a watering can:
{
  "object": "WateringCan",
  "english_name": "watering can",
  "defining_features": ["round tank", "long thin spout rising from the lower front", "arched handle over the top"],
  "overall_dimensions": [0.42, 0.2, 0.3],
  "parts": [
    {"name": "Body", "primitive": "lathe", "base_xy": [0, 0],
     "profile": [[0, 0], [0.09, 0], [0.1, 0.02], [0.1, 0.18], [0.085, 0.21], [0.05, 0.22], [0, 0.22]],
     "supported_by": "floor", "notes": "closed round tank"},
    {"name": "Spout", "primitive": "curve", "points": [[0.08, 0, 0.05], [0.18, 0, 0.12], [0.26, 0, 0.25]],
     "radius": [0.018, 0.012, 0.01], "supported_by": "Body", "notes": "starts inside the body wall"},
    {"name": "Handle", "primitive": "curve", "points": [[-0.06, 0, 0.21], [-0.02, 0, 0.3], [0.06, 0, 0.21]],
     "radius": 0.012, "supported_by": "Body", "notes": "arch over the top, ends inside the body"}
  ]
}
A leg that holds up a seat or top ends at that part's bottom; it does not pass through it
(a back rest is a separate part standing on the seat or attached to the back legs).
Rules: unique CamelCase or Snake_Case names; "supported_by" is the name of the part it rests on,
or "floor" (a mug handle or a back rest is supported_by the part it is attached to, never the floor);
2 to 25 parts; for repeated parts (legs, books) list each one separately."""


_ARITH = re.compile(r"(?<![\w.])(-?\d+(?:\.\d+)?)\s*([-+*/])\s*(\d+(?:\.\d+)?)(?![\w.])")


def _repair_json(text: str) -> str:
    """Common LLM JSON slips: // comments, trailing commas, .5 numbers, simple arithmetic like 0.12 + 0.01."""
    text = re.sub(r"//[^\n]*", "", text)
    text = re.sub(r",\s*([}\]])", r"\1", text)
    text = re.sub(r"(?<=[\[,:\s])(-?)\.(\d)", r"\g<1>0.\2", text)
    for _ in range(20):                       # evaluate a + b, a * b ... left to right
        m = _ARITH.search(text)
        if not m:
            break
        a, op, b = float(m.group(1)), m.group(2), float(m.group(3))
        v = {"+": a + b, "-": a - b, "*": a * b, "/": a / b if b else a}[op]
        text = text[:m.start()] + f"{round(v, 5)}" + text[m.end():]
    return text


def _extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        raise ValueError("Planner returned no JSON")
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return json.loads(_repair_json(m.group(0)))


def normalize_plan(plan: dict) -> dict:
    """Fill "dimensions" and centre "location" for lathe/curve parts from their profile/points, so every
    part can be checked the same way (support, overlap, validator plan match)."""
    for p in plan.get("parts", []):
        prim = p.get("primitive", "cube")
        try:
            if prim == "lathe" and p.get("profile"):
                bx, by = (p.get("base_xy") or p.get("location") or [0, 0])[:2]
                r = max(abs(float(q[0])) for q in p["profile"])
                zs = [float(q[1]) for q in p["profile"]]
                p["base_xy"] = [bx, by]
                p["dimensions"] = [2 * r, 2 * r, max(zs) - min(zs)]
                p["location"] = [bx, by, (max(zs) + min(zs)) / 2]
            elif prim == "curve" and p.get("points"):
                r0 = p.get("radius", 0.01)
                rad = max(float(x) for x in r0) if isinstance(r0, (list, tuple)) else float(r0)
                pts = [[float(c) for c in q] for q in p["points"]]
                mn = [min(q[i] for q in pts) - rad for i in range(3)]
                mx = [max(q[i] for q in pts) + rad for i in range(3)]
                p["dimensions"] = [mx[i] - mn[i] for i in range(3)]
                p["location"] = [(mx[i] + mn[i]) / 2 for i in range(3)]
        except (TypeError, ValueError, IndexError):
            pass                                  # check_plan reports the malformed part
    return plan


IDENTIFY_PROMPT = """The user wants a 3D model of: "{prompt}". The request may be in any language (e.g. Turkish).
Which real-world object is it? Return ONLY JSON:
{{"english_name": "short English name", "features": ["3-6 short visual features that make it recognisable,
including what it must NOT have"]}}
Example for "kadeh": {{"english_name": "wine glass", "features": ["wide rounded bowl", "thin tall stem",
"round flat foot", "no handle"]}}"""


def identify(prompt: str, model: str = DEV_MODEL) -> dict | None:
    """What object a (possibly non-English) request means: {"english_name", "features"} or None.
    Used for retrieval and as the reference the Planner and the Critic check against (one small call)."""
    try:
        data = _extract_json(chat([{"role": "user", "content": IDENTIFY_PROMPT.format(prompt=prompt)}],
                                  model=model, max_tokens=1500))
        name = str(data.get("english_name") or "").strip()
        feats = [str(f) for f in data.get("features") or []][:6]
        return {"english_name": name, "features": feats} if name else None
    except (ValueError, json.JSONDecodeError, AttributeError):
        return None


def subject_of(plan: dict | None, subject: dict | None = None) -> dict | None:
    """The object the user asked for: the identify() result, else what the Planner wrote into the plan."""
    if subject and subject.get("english_name"):
        return subject
    if plan and plan.get("english_name"):
        return {"english_name": plan["english_name"], "features": list(plan.get("defining_features") or [])}
    return None


def subject_text(subject: dict | None) -> str:
    if not subject:
        return ""
    feats = "; ".join(subject.get("features") or [])
    return f"The request means: {subject['english_name']}" + (f" (it must have: {feats})" if feats else "") + "."


def _shift_z(p: dict, dz: float) -> None:
    if p.get("primitive") == "lathe" and p.get("profile"):
        p["profile"] = [[q[0], round(float(q[1]) + dz, 4)] for q in p["profile"]]
    elif p.get("primitive") == "curve" and p.get("points"):
        p["points"] = [[q[0], q[1], round(float(q[2]) + dz, 4)] for q in p["points"]]
    p["location"] = [p["location"][0], p["location"][1], round(p["location"][2] + dz, 4)]


def snap_supports(plan: dict) -> list[str]:
    """Deterministic fix for common Planner mistakes in WHAT RESTS ON WHAT (no LLM):
    - a part placed at the wrong height on its support (a seat on the floor between its legs): it is put on the
      support's top when the support's footprint lies inside the part's footprint (the part is wider than what
      holds it up). Side-attached parts (drawers, armrests on a frame side, handles) are left alone;
    - a "floor" part with legs standing inside its footprint that pierce it (a sofa base on the floor while its
      legs stick up through it): it is lifted onto the legs;
    - every part resting on a moved part moves with it (cushions, backrest, handles), so nothing gets detached.
    Returns a note per moved part."""
    normalize_plan(plan)
    parts = {p["name"]: p for p in plan.get("parts", [])
             if len(p.get("location", [])) == 3 and len(p.get("dimensions", [])) == 3}
    notes, done, moved = [], set(), {}

    def inside(inner, outer):
        (imin, imax), (omin, omax) = _box(inner), _box(outer)
        return all(omin[i] - 0.01 <= imin[i] and imax[i] <= omax[i] + 0.01 for i in range(2))

    def shift(name, dz, why):
        _shift_z(parts[name], dz)
        moved[name] = moved.get(name, 0.0) + dz
        if why:
            notes.append(why)

    def place(name, depth=0):
        if name in done or depth > 30:
            return
        done.add(name)
        p = parts[name]
        sup = p.get("supported_by")
        if sup in (None, "", "floor") or sup not in parts:
            if p.get("primitive") == "curve":
                return
            bottom = _box(p)[0][2]
            legs = [q for n, q in parts.items() if n != name and q.get("supported_by") in (None, "", "floor")
                    and q.get("primitive") != "curve" and inside(q, p) and _box(q)[1][2] > bottom + 0.02]
            if len(legs) >= 2:
                top = max(_box(q)[1][2] for q in legs)
                shift(name, top - bottom, f"'{name}' lifted onto its legs (bottom z {bottom:.3f} -> {top:.3f})")
                p["supported_by"] = max(legs, key=lambda q: _box(q)[1][2])["name"]
            return
        place(sup, depth + 1)                        # supports first, so chains (top on seat on legs) work
        if moved.get(sup):
            shift(name, moved[sup], "")              # follow the support
        if p.get("primitive") == "curve":
            return
        s = parts[sup]
        bottom, s_top = _box(p)[0][2], _box(s)[1][2]
        if inside(s, p) and abs(bottom - s_top) > 0.03:
            shift(name, s_top - bottom, f"'{name}' moved onto '{sup}' (bottom z {bottom:.3f} -> {s_top:.3f})")

    for n in list(parts):
        place(n)
    return notes


HOLLOW_WORDS = ("mug", "cup", "glass", "vase", "bowl", "pot", "jar", "bucket", "planter", "basket")


def _profile_radius(part, z):
    """Outer radius of a lathe part at height z (linear interpolation over its profile), or None."""
    prof = sorted(((float(r), float(pz)) for r, pz in part.get("profile", [])), key=lambda q: q[1])
    best = None
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        if z0 - 1e-6 <= z <= z1 + 1e-6:
            r = r0 if z1 == z0 else r0 + (r1 - r0) * (z - z0) / (z1 - z0)
            best = r if best is None else max(best, r)
    return best


def check_shapes(plan: dict, prompt: str | None) -> list[str]:
    """Checks specific to lathe/curve parts - the mistakes the 20B planner makes most."""
    problems = []
    parts = {p["name"]: p for p in plan.get("parts", [])}
    lathes = [p for p in parts.values() if p.get("primitive") == "lathe" and p.get("profile")]
    # 1) Several lathe parts stacked on the same axis should be ONE profile (smooth silhouette).
    axes = {}
    for p in lathes:
        axes.setdefault(tuple(round(float(c), 3) for c in p.get("base_xy", [0, 0])), []).append(p["name"])
    for axis, names in axes.items():
        if len(names) > 1:
            problems.append(f"Parts {names} are lathe parts on the same axis {list(axis)}: merge them into ONE lathe "
                            "part with a single continuous profile (bottom to top).")
    # 2) Open vessels need a wall thickness (otherwise the top is a closed lid).
    text = (prompt or "").lower()
    if any(w in text for w in HOLLOW_WORDS):
        main = max(lathes, key=lambda p: p["dimensions"][0] * p["dimensions"][2], default=None)
        last = main["profile"][-1] if main is not None else None
        if main is not None and main.get("thickness") and float(last[0]) < 1e-6:
            problems.append(f"'{main['name']}' has a thickness but its profile goes back to the axis at the top, which "
                            "closes the opening: end the profile at the rim (last point = rim radius, rim height).")
        if main is not None and not main.get("thickness"):
            if float(last[0]) < 1e-6:
                problems.append(f"'{main['name']}' should be an OPEN hollow vessel: end its profile at the rim "
                                "(not back on the axis) and add \"thickness\": 0.004.")
            else:
                problems.append(f"'{main['name']}' is an open vessel: add \"thickness\" (e.g. 0.004) so it has a wall.")
    # 3) Curves attached to a lathe body: ends on the body surface, middle outside it.
    for p in parts.values():
        sup = parts.get(p.get("supported_by"))
        if p.get("primitive") != "curve" or not p.get("points") or not sup or sup.get("primitive") != "lathe":
            continue
        bx, by = sup.get("base_xy", [0, 0])
        def radial(q):
            return math.hypot(float(q[0]) - bx, float(q[1]) - by)
        def attached(q):
            r = _profile_radius(sup, float(q[2]))
            return r is not None and radial(q) <= r + max(0.01, 0.15 * r)    # on or just inside the wall
        ends = [p["points"][0], p["points"][-1]]
        both = "handle" in p["name"].lower()             # a handle is attached at both ends, a spout at one
        bad = [q for q in ends if not attached(q)]
        if (both and bad) or (not both and len(bad) == 2):
            for q in bad:
                r = _profile_radius(sup, float(q[2]))
                where = f"{r:.3f}" if r is not None else "outside the body's height range"
                problems.append(f"'{p['name']}' end point {q} is not attached to '{sup['name']}' (body radius "
                                f"there: {where}); move it onto or slightly into the body surface.")
        pts = [[float(c) for c in q] for q in p["points"]]
        seg = min(math.dist(a, b) for a, b in zip(pts, pts[1:]))
        r0 = p.get("radius", 0.01)
        rad = max(r0) if isinstance(r0, (list, tuple)) else float(r0)
        if rad > 0.35 * seg:
            problems.append(f"'{p['name']}' is too thick for its bends (radius {rad} vs point spacing {seg:.3f}): "
                            f"use radius <= {0.35 * seg:.3f} or spread the points, otherwise the tube folds into a knot.")
        mids = p["points"][1:-1]
        if mids and all((_profile_radius(sup, float(q[2])) or 0) > radial(q) for q in mids):
            problems.append(f"'{p['name']}' runs INSIDE '{sup['name']}': its middle points must stick out "
                            "beyond the body radius (e.g. a handle bulges 3-4 cm outwards on one side).")
    return problems


def _bottom_top(p):
    return p["location"][2] - p["dimensions"][2] / 2, p["location"][2] + p["dimensions"][2] / 2


def _box(p):
    return ([c - d / 2 for c, d in zip(p["location"], p["dimensions"])],
            [c + d / 2 for c, d in zip(p["location"], p["dimensions"])])


def _touch_xy(a, b, tol=0.01):
    (amin, amax), (bmin, bmax) = _box(a), _box(b)
    return all(amin[i] - tol <= bmax[i] and bmin[i] - tol <= amax[i] for i in range(2))


def _vol(p):
    return max(1e-9, p["dimensions"][0] * p["dimensions"][1] * p["dimensions"][2])


def _overlap(a, b):
    (amin, amax), (bmin, bmax) = _box(a), _box(b)
    v = 1.0
    for i in range(3):
        d = min(amax[i], bmax[i]) - max(amin[i], bmin[i])
        if d <= 0:
            return 0.0
        v *= d
    return v


def check_plan(plan: dict, prompt: str | None = None) -> list[str]:
    """Cheap consistency checks on the plan itself (before any code is written)."""
    problems = []
    normalize_plan(plan)
    # Overall height must match what the validator expects for known objects,
    # otherwise the Coder gets contradictory feedback later.
    key, spec = lookup_category(prompt)
    if spec and plan.get("parts"):
        try:
            top = max(p["location"][2] + p["dimensions"][2] / 2 for p in plan["parts"])
            lo, hi = spec[1]
            if not lo <= top <= hi:
                problems.append(f"The plan is {top:.3f} m tall, but a real {key} is {lo}-{hi} m tall. Rescale it.")
        except (KeyError, IndexError, TypeError):
            pass
    parts = {p["name"]: p for p in plan.get("parts", [])}
    if not parts:
        return ["The plan has no parts."]
    for p in parts.values():
        dims = p.get("dimensions", [])
        if len(dims) == 3 and any((not isinstance(d, (int, float))) or d <= 0 for d in dims):
            problems.append(f"Part '{p['name']}' has dimensions {dims}: every size (x, y, z) must be > 0 metres "
                            "(for a torus give its full outer size, e.g. [0.07, 0.07, 0.008]).")
            continue
        if len(p.get("dimensions", [])) != 3 or len(p.get("location", [])) != 3:
            problems.append(f"Part '{p['name']}' needs 3 dimensions and 3 location values "
                            "(or a valid profile for lathe / points for curve).")
            continue
        bottom, top = _bottom_top(p)
        sup = p.get("supported_by", "floor")
        if sup in (None, "", "floor"):
            if abs(bottom) > 0.01:
                problems.append(f"'{p['name']}' says it rests on the floor but its bottom is z={bottom:.3f}.")
        elif sup in parts and len(parts[sup].get("location", [])) == 3:
            s_bottom, s_top = _bottom_top(parts[sup])
            on_top = abs(bottom - s_top) <= 0.01
            side_attached = (s_bottom - 0.01 <= bottom <= s_top + 0.01) and _touch_xy(p, parts[sup])
            if not (on_top or side_attached):
                problems.append(f"'{p['name']}' (bottom z={bottom:.3f}) should rest on '{sup}' whose top is "
                                f"z={s_top:.3f}: set its center z to {s_top + p['dimensions'][2] / 2:.3f}.")
        elif sup not in parts:
            problems.append(f"'{p['name']}' is supported_by '{sup}', which is not a part name.")
    # Parts must not intersect a lot (e.g. books overlapping each other).
    names = [n for n, p in parts.items() if len(p.get("location", [])) == 3 and len(p.get("dimensions", [])) == 3]
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            pa, pb = parts[a], parts[b]
            if pa.get("supported_by") == b or pb.get("supported_by") == a:
                continue
            if "curve" in (pa.get("primitive"), pb.get("primitive")):
                continue                          # a curve's bounding box is mostly empty space
            ov, small = _overlap(pa, pb), min(_vol(pa), _vol(pb))
            if ov > 0.2 * small:
                problems.append(f"'{a}' and '{b}' overlap by {100 * ov / small:.0f}% of the smaller part; "
                                "move them apart.")
    problems += check_shapes(plan, prompt)
    # Orientation: the front faces -Y, so a backrest / headboard belongs on the +Y side.
    xs = [p for p in parts.values() if len(p.get("location", [])) == 3]
    if xs:
        y_mid = sum(p["location"][1] for p in xs) / len(xs)
        for p in xs:
            n = p["name"].lower().replace("_", "")
            if any(k in n for k in ("backrest", "headboard")) and p["location"][1] < y_mid - 0.02:
                problems.append(f"'{p['name']}' is on the FRONT side (y={p['location'][1]:.2f}); the front faces -Y, "
                                "so a back rest belongs at the back (+Y). Mirror its y position.")
    return problems


def make_plan(prompt: str, model: str = DEV_MODEL, max_attempts: int = 3,
              hints: str | None = None, subject: dict | None = None) -> dict:
    """Return {"plan": dict, "problems": [...], "llm_calls": n, "snapped": [...]}.

    hints: optional design notes from the RAG library (how similar objects are built).
    subject: optional identify() result (what the request means), so a non-English word is not misread.
    """
    user = f"Plan: {prompt}"
    if subject:
        user += "\n" + subject_text(subject)
    if hints:
        user += "\n\nDesign notes from tested models of similar objects:\n" + hints
    messages = [{"role": "system", "content": PLANNER_PROMPT},
                {"role": "user", "content": user}]
    plan, problems, calls, snapped = None, ["not planned yet"], 0, []
    for _ in range(max_attempts):
        reply = chat(messages, model=model, max_tokens=4000)
        calls += 1
        try:
            plan = _extract_json(reply)
            snapped = snap_supports(plan)
            problems = check_plan(plan, prompt)
        except (ValueError, json.JSONDecodeError, KeyError, TypeError) as e:
            problems = [f"Invalid JSON plan: {e}"]
        if not problems:
            break
        messages += [{"role": "assistant", "content": reply},
                     {"role": "user", "content": "Fix these problems and return the full JSON again:\n- "
                                                 + "\n- ".join(problems)}]
    return {"plan": plan, "problems": problems, "llm_calls": calls, "snapped": snapped}


def plan_to_text(plan: dict) -> str:
    """Compact plan description to put into the Coder's prompt."""
    lines = [f"Object: {plan.get('object')}  overall size {plan.get('overall_dimensions')} m"]
    if plan.get("english_name"):
        lines.append(subject_text(subject_of(plan)))
    for p in plan.get("parts", []):
        prim = p.get("primitive", "cube")
        sup, notes = p.get("supported_by", "floor"), p.get("notes", "")
        if prim == "lathe":
            lines.append(f"- {p['name']} (copy this call exactly, do not set .location afterwards): "
                         f"lathe(name='{p['name']}', profile={p.get('profile')}, "
                         f"location=({p.get('base_xy', [0, 0])[0]}, {p.get('base_xy', [0, 0])[1]}, 0), "
                         f"thickness={p.get('thickness', 0)}) | rests on {sup} | {notes}")
        elif prim == "curve":
            lines.append(f"- {p['name']} (copy this call exactly, do not set .location afterwards): "
                         f"tube(name='{p['name']}', points={p.get('points')}, "
                         f"radius={p.get('radius')}) | rests on {sup} | {notes}")
        else:
            lines.append(f"- {p['name']}: {prim}, dimensions {p.get('dimensions')}, center {p.get('location')} "
                         f"| rests on {sup} | {notes}")
    return "\n".join(lines)


def revise_plan(prompt: str, plan: dict, reviewer_issues: list[str], model: str = DEV_MODEL) -> dict:
    """Fix the plan after the visual critic rejected a model built from it.

    Without this, the Coder is stuck between the critic ("move the shelf") and the
    validator ("you must match the plan").
    Returns {"plan": dict, "problems": [...], "llm_calls": n}.
    """
    messages = [{"role": "system", "content": PLANNER_PROMPT},
                {"role": "user", "content": f"Plan: {prompt}"},
                {"role": "assistant", "content": json.dumps(plan)},
                {"role": "user", "content": "A model was built exactly from this plan and checked (a reviewer "
                                            "looked at renders, or geometry checks failed). Fix the PLAN so these "
                                            "problems go away, keep what was fine, and return the full JSON "
                                            "again:\n- "
                                            + "\n- ".join(reviewer_issues)}]
    calls, err = 0, None
    for _ in range(2):     # a second call only when the first answer was not valid JSON
        reply = chat(messages, model=model, max_tokens=4000)
        calls += 1
        try:
            new_plan = _extract_json(reply)
            snap_supports(new_plan)
            return {"plan": new_plan, "problems": check_plan(new_plan, prompt), "llm_calls": calls}
        except (ValueError, json.JSONDecodeError, KeyError, TypeError) as e:
            err = e
            messages += [{"role": "assistant", "content": reply},
                         {"role": "user", "content": f"That was not valid JSON ({e}). Return the full plan again as "
                                                     "plain JSON: numbers only (no arithmetic), no comments."}]
    return {"plan": plan, "problems": [f"Invalid revised plan: {err}"], "llm_calls": calls}


EDIT_OPS_PROMPT = """The user looked at a model built exactly from this plan and asks for a CHANGE:
"{edit}"
Do NOT rewrite the plan. Choose edit OPERATIONS; code applies them to every point of a part, so the
shape keeps its proportions. Return ONLY JSON: {{"ops": [...]}} with ops from:
- {{"op": "scale", "parts": [names], "factor": number or [sx, sy, sz], "anchor": "bottom"|"center"|"attach",
   "keep_size": [names]}}
  Scales the parts as one group around the anchor (bottom = bottom centre of the group, center = its centre,
  attach = for ONE handle/curve part: where it meets the body, so it grows outwards and stays attached).
  Parts listed in keep_size only move with the scaling (e.g. legs that must stay at the corners).
  Parts resting on the scaled parts move along automatically.
- {{"op": "move", "parts": [names], "offset": [dx, dy, dz]}} (metres)
- {{"op": "set", "part": name, "key": "thickness"|"radius"|"notes", "value": ...}}
- {{"op": "rewrite"}} ONLY if the change cannot be done with the ops above (adding/removing/re-shaping parts).
Examples: "make the vase taller" -> scale [VaseBody] [1, 1, 1.3] anchor bottom.
"make the handle bigger" -> scale [Handle] 1.3 anchor attach.
"make the table longer" -> scale [Top, Leg1, Leg2, Leg3, Leg4] [1.3, 1, 1] anchor center keep_size [Leg1..Leg4].
"make the table taller" -> scale [Leg1, Leg2, Leg3, Leg4] [1, 1, 1.2] anchor bottom (the top follows).
Use moderate factors (1.2-1.5 for "bigger/longer", 0.7-0.8 for "smaller") unless a number is given.
The request may be in any language (e.g. Turkish)."""


def edit_plan(prompt: str, plan: dict, edit_request: str, model: str = DEV_MODEL) -> dict:
    """Apply a user's edit request ("masayı uzat") to an existing plan.

    The Planner picks edit operations (scale/move/set); plan_edit.apply_ops applies them without an LLM,
    so shapes stay proportional. Falls back to a full rewrite only for changes ops cannot express.
    Returns {"plan": dict, "problems": [...], "llm_calls": n, "ops": [...]}.
    """
    from blendagent.agents.plan_edit import apply_ops
    messages = [{"role": "system", "content": PLANNER_PROMPT},
                {"role": "user", "content": f"Plan: {prompt}"},
                {"role": "assistant", "content": json.dumps(plan)},
                {"role": "user", "content": EDIT_OPS_PROMPT.format(edit=edit_request)}]
    reply = chat(messages, model=model, max_tokens=2000)
    try:
        ops = _extract_json(reply).get("ops") or []
    except (ValueError, json.JSONDecodeError, AttributeError) as e:
        return {"plan": plan, "problems": [f"Invalid edit ops: {e}"], "llm_calls": 1, "ops": []}
    if any(o.get("op") == "rewrite" for o in ops):
        out = rewrite_plan(prompt, plan, edit_request, model=model)
        return {**out, "llm_calls": out["llm_calls"] + 1, "ops": ops}
    new_plan, op_problems = apply_ops(plan, ops)
    return {"plan": new_plan, "problems": op_problems + check_plan(new_plan, prompt), "llm_calls": 1, "ops": ops}


REWRITE_INSTRUCTIONS = """The user looked at a model built exactly from this plan and asks for a CHANGE:
"{edit}"
Edit the PLAN to make this change. Rules:
- Change only what the request is about, plus parts that must follow so everything still touches.
- Keep every other part exactly as it is: same name, primitive, sizes and position.
- Keep part names stable; new parts get new unique names; remove a part only if the request asks for it.
- When a part gets bigger/smaller, scale ALL its points/profile together so its shape keeps its proportions.
- Update "overall_dimensions" if the size changes.
The request may be in any language (e.g. Turkish). Return the full JSON plan again."""


def rewrite_plan(prompt: str, plan: dict, edit_request: str, model: str = DEV_MODEL,
                 max_attempts: int = 2) -> dict:
    """Fallback edit: the Planner rewrites the whole plan (for adding/removing parts).

    Returns {"plan": dict, "problems": [...], "llm_calls": n}; on failure the old plan is returned.
    """
    messages = [{"role": "system", "content": PLANNER_PROMPT},
                {"role": "user", "content": f"Plan: {prompt}"},
                {"role": "assistant", "content": json.dumps(plan)},
                {"role": "user", "content": REWRITE_INSTRUCTIONS.format(edit=edit_request)}]
    new_plan, problems, calls = None, ["not edited yet"], 0
    for _ in range(max_attempts):
        reply = chat(messages, model=model, max_tokens=4000)
        calls += 1
        try:
            new_plan = _extract_json(reply)
            snap_supports(new_plan)
            problems = check_plan(new_plan, prompt)
        except (ValueError, json.JSONDecodeError, KeyError, TypeError) as e:
            new_plan, problems = None, [f"Invalid JSON plan: {e}"]
        if not problems:
            break
        messages += [{"role": "assistant", "content": reply},
                     {"role": "user", "content": "Fix these problems, keep the requested change, and return "
                                                 "the full JSON again:\n- " + "\n- ".join(problems)}]
    if not new_plan or not new_plan.get("parts"):
        return {"plan": plan, "problems": problems, "llm_calls": calls}
    return {"plan": new_plan, "problems": problems, "llm_calls": calls}


_GEOMETRY_KEYS = ("primitive", "dimensions", "location", "base_xy", "profile", "thickness", "points", "radius",
                  "supported_by")


def plan_diff(old: dict, new: dict) -> dict:
    """Which parts an edit added, removed or changed (no LLM; for reports and checks).

    Returns {"added": [names], "removed": [names], "changed": {name: [keys]}, "unchanged": [names]}.
    """
    a = {p["name"]: p for p in old.get("parts", [])}
    b = {p["name"]: p for p in new.get("parts", [])}
    changed, unchanged = {}, []
    for name in a.keys() & b.keys():
        keys = [k for k in _GEOMETRY_KEYS if a[name].get(k) != b[name].get(k)]
        (changed.__setitem__(name, keys) if keys else unchanged.append(name))
    return {"added": sorted(b.keys() - a.keys()), "removed": sorted(a.keys() - b.keys()),
            "changed": dict(sorted(changed.items())), "unchanged": sorted(unchanged)}

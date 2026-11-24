"""Deterministic plan edits (no LLM): scale / move / set operations on plan parts.

The Planner only CHOOSES operations ("scale VaseBody 1.3x in height from the bottom"); this
code applies them to every point of the part, so shapes keep their proportions (a free LLM
rewrite tended to move one profile point or just thicken a handle).

Operation format (a list of dicts):
  {"op": "scale", "parts": ["VaseBody"], "factor": 1.3 | [sx, sy, sz],
   "anchor": "bottom" | "center" | "attach", "keep_size": ["Leg1", ...]}
      Scales the parts' geometry around one anchor point of the whole group:
        bottom = bottom centre of the group, center = its centre,
        attach = for one curve part (handle): midpoint of its first and last point (where it meets
                 the body), so it grows outwards and stays attached.
      Parts in keep_size only move (their centre follows the scaling), e.g. table legs that must
      move to the corners of a longer top.
  {"op": "move", "parts": [...], "offset": [dx, dy, dz]}
  {"op": "set", "part": "Name", "key": "thickness", "value": 0.006}
Parts resting on an edited part ("supported_by", recursively) are moved along so they stay attached.
"""

from __future__ import annotations

import copy

from blendagent.agents.planner import normalize_plan


def _bbox(p: dict) -> tuple[list[float], list[float]]:
    d, c = p["dimensions"], p["location"]
    return [c[i] - d[i] / 2 for i in range(3)], [c[i] + d[i] / 2 for i in range(3)]


def _group_bbox(parts: list[dict]):
    boxes = [_bbox(p) for p in parts]
    return ([min(b[0][i] for b in boxes) for i in range(3)], [max(b[1][i] for b in boxes) for i in range(3)])


def _anchor(parts: list[dict], kind: str) -> list[float]:
    if kind == "attach" and len(parts) == 1 and parts[0].get("points"):
        a, b = parts[0]["points"][0], parts[0]["points"][-1]
        return [(a[i] + b[i]) / 2 for i in range(3)]
    mn, mx = _group_bbox(parts)
    ctr = [(mn[i] + mx[i]) / 2 for i in range(3)]
    return ctr if kind == "center" else [ctr[0], ctr[1], mn[2]]


def _map(pt, anchor, f):
    return [anchor[i] + (pt[i] - anchor[i]) * f[i] for i in range(len(pt))]


def _translate(p: dict, d: list[float]) -> None:
    if p.get("primitive") == "lathe":
        p["base_xy"] = [p["base_xy"][0] + d[0], p["base_xy"][1] + d[1]]
        p["profile"] = [[r, z + d[2]] for r, z in p["profile"]]
    elif p.get("primitive") == "curve":
        p["points"] = [[q[i] + d[i] for i in range(3)] for q in p["points"]]
    else:
        p["location"] = [p["location"][i] + d[i] for i in range(3)]


def _scale_part(p: dict, anchor: list[float], f: list[float]) -> None:
    prim = p.get("primitive", "cube")
    if prim == "lathe":
        bx, by = p["base_xy"]
        nb = _map([bx, by], anchor[:2], f[:2])
        fr = (f[0] + f[1]) / 2                     # a lathe stays round: one radius factor
        p["base_xy"] = nb
        p["profile"] = [[round(r * fr, 5), round(anchor[2] + (z - anchor[2]) * f[2], 5)] for r, z in p["profile"]]
    elif prim == "curve":
        p["points"] = [[round(c, 5) for c in _map(q, anchor, f)] for q in p["points"]]
        k = sum(f) / 3                              # a bigger handle is also a bit thicker, in proportion
        r = p.get("radius", 0.01)
        p["radius"] = [round(x * k, 5) for x in r] if isinstance(r, list) else round(r * k, 5)
    else:
        p["dimensions"] = [round(p["dimensions"][i] * f[i], 5) for i in range(3)]
        p["location"] = [round(c, 5) for c in _map(p["location"], anchor, f)]


def _followers(plan: dict, names: set[str]) -> list[dict]:
    """Parts resting (recursively) on any of `names`, not counting those parts themselves."""
    out, frontier = [], set(names)
    while frontier:
        nxt = {p["name"] for p in plan["parts"] if p.get("supported_by") in frontier
               and p["name"] not in names and p not in out}
        out += [p for p in plan["parts"] if p["name"] in nxt]
        names, frontier = names | nxt, nxt
    return out


def _clamp(pt, mn, mx):
    return [min(max(pt[i], mn[i]), mx[i]) for i in range(3)]


def apply_ops(plan: dict, ops: list[dict]) -> tuple[dict, list[str]]:
    """Apply edit operations; returns (new plan, problems). The input plan is not changed."""
    plan = normalize_plan(copy.deepcopy(plan))
    by_name = {p["name"]: p for p in plan["parts"]}
    problems = []
    for op in ops:
        kind = op.get("op")
        names = op.get("parts") or ([op["part"]] if op.get("part") else [])
        missing = [n for n in names if n not in by_name]
        if missing:
            problems.append(f"{kind}: unknown part(s) {missing}")
            names = [n for n in names if n in by_name]
        if not names:
            continue
        parts = [by_name[n] for n in names]
        if kind == "set":
            parts[0][op["key"]] = op["value"]
            normalize_plan(plan)
            continue
        if kind == "move":
            d = list(op.get("offset", [0, 0, 0]))
            for p in parts + _followers(plan, set(names)):
                _translate(p, d)
            normalize_plan(plan)
            continue
        if kind != "scale":
            problems.append(f"unknown op {kind!r}")
            continue
        f = op.get("factor", 1)
        f = [float(f)] * 3 if isinstance(f, (int, float)) else [float(x) for x in f]
        anchor = _anchor(parts, op.get("anchor", "bottom"))
        old_boxes = {p["name"]: _bbox(p) for p in parts}
        keep = set(op.get("keep_size") or [])
        for p in parts:
            if p["name"] in keep:          # only its centre follows the scaling
                _translate(p, [a - b for a, b in zip(_map(p["location"], anchor, f), p["location"])])
            else:
                _scale_part(p, anchor, f)
        # Parts resting on the edited ones move by the displacement of their contact point.
        for q in _followers(plan, set(names)):
            host = by_name.get(q.get("supported_by"))
            if host is None:
                continue
            if host["name"] in old_boxes:
                mn, mx = old_boxes[host["name"]]
                contact = _clamp(q["location"], mn, mx)
                d = [a - b for a, b in zip(_map(contact, anchor, f), contact)]
            else:                              # rests on a follower that already moved
                d = host.get("_moved", [0, 0, 0])
            _translate(q, d)
            q["_moved"] = d
            normalize_plan(plan)
        normalize_plan(plan)
    for p in plan["parts"]:
        p.pop("_moved", None)
    mn, mx = _group_bbox(plan["parts"])
    plan["overall_dimensions"] = [round(mx[i] - mn[i], 4) for i in range(3)]
    return plan, problems

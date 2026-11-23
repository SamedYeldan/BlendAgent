"""Planner agent: turns a text request into a JSON part plan.

The plan is used three ways:
  - the Coder builds exactly these parts (names, sizes, positions)
  - the Validator checks the built scene against it
  - the Visual Critic knows what it is supposed to see
"""

from __future__ import annotations

import json
import re

from blendagent.llm import DEV_MODEL, chat
from blendagent.tools.validator import lookup_category

PLANNER_PROMPT = """You are a 3D modeling planner. Break the requested object into simple parts
that can be built from Blender primitives (cube, cylinder, sphere, cone, torus).

Coordinate rules: metres, Z is up, the floor is z = 0, the object is centred at x = 0, y = 0.
"front" of the object faces -Y. Use realistic real-world sizes.
For every part give its CENTER location and its full dimensions (x, y, z size in metres),
so that bottom z = location.z - dimensions.z / 2. Parts that touch must really touch
(e.g. a leg top z equals the seat bottom z). Things resting on the floor have bottom z = 0.

Return ONLY a JSON object, no text around it:
{
  "object": "<short name>",
  "overall_dimensions": [x, y, z],
  "parts": [
    {"name": "Seat", "primitive": "cube", "dimensions": [0.45, 0.45, 0.04],
     "location": [0, 0, 0.43], "supported_by": "Leg_FL", "notes": "flat board"}
  ]
}
A leg that holds up a seat or top ends at that part's bottom; it does not pass through it
(a back rest is a separate part standing on the seat or attached to the back legs).
Rules: unique CamelCase or Snake_Case names; "supported_by" is the name of the part it rests on,
or "floor" (a mug handle or a back rest is supported_by the part it is attached to, never the floor);
2 to 25 parts; for repeated parts (legs, books) list each one separately."""


def _extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        raise ValueError("Planner returned no JSON")
    return json.loads(m.group(0))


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
        if len(p.get("dimensions", [])) != 3 or len(p.get("location", [])) != 3:
            problems.append(f"Part '{p['name']}' needs 3 dimensions and 3 location values.")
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
            ov, small = _overlap(pa, pb), min(_vol(pa), _vol(pb))
            if ov > 0.2 * small:
                problems.append(f"'{a}' and '{b}' overlap by {100 * ov / small:.0f}% of the smaller part; "
                                "move them apart.")
    return problems


def make_plan(prompt: str, model: str = DEV_MODEL, max_attempts: int = 3,
              hints: str | None = None) -> dict:
    """Return {"plan": dict, "problems": [...], "llm_calls": n}.

    hints: optional design notes from the RAG library (how similar objects are built).
    """
    user = f"Plan: {prompt}"
    if hints:
        user += "\n\nDesign notes from tested models of similar objects:\n" + hints
    messages = [{"role": "system", "content": PLANNER_PROMPT},
                {"role": "user", "content": user}]
    plan, problems, calls = None, ["not planned yet"], 0
    for _ in range(max_attempts):
        reply = chat(messages, model=model, max_tokens=4000)
        calls += 1
        try:
            plan = _extract_json(reply)
            problems = check_plan(plan, prompt)
        except (ValueError, json.JSONDecodeError, KeyError, TypeError) as e:
            problems = [f"Invalid JSON plan: {e}"]
        if not problems:
            break
        messages += [{"role": "assistant", "content": reply},
                     {"role": "user", "content": "Fix these problems and return the full JSON again:\n- "
                                                 + "\n- ".join(problems)}]
    return {"plan": plan, "problems": problems, "llm_calls": calls}


def plan_to_text(plan: dict) -> str:
    """Compact plan description to put into the Coder's prompt."""
    lines = [f"Object: {plan.get('object')}  overall size {plan.get('overall_dimensions')} m",
             "name | primitive | dimensions (x,y,z) | center location (x,y,z) | rests on | notes"]
    for p in plan.get("parts", []):
        lines.append(f"{p['name']} | {p.get('primitive', 'cube')} | {p['dimensions']} | {p['location']} | "
                     f"{p.get('supported_by', 'floor')} | {p.get('notes', '')}")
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
                {"role": "user", "content": "A model was built exactly from this plan and a reviewer looked at "
                                            "renders of it. Fix the PLAN so these problems go away, keep what "
                                            "was fine, and return the full JSON again:\n- "
                                            + "\n- ".join(reviewer_issues)}]
    reply = chat(messages, model=model, max_tokens=4000)
    try:
        new_plan = _extract_json(reply)
        problems = check_plan(new_plan, prompt)
    except (ValueError, json.JSONDecodeError, KeyError, TypeError) as e:
        return {"plan": plan, "problems": [f"Invalid revised plan: {e}"], "llm_calls": 1}
    return {"plan": new_plan, "problems": problems, "llm_calls": 1}

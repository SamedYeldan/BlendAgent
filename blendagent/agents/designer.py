"""Designer (Gemma 4, sees images): fills in a FORM of tested part / template calls; the system writes the code.

    design()   looks at real reference photos of the object and fills the form: which template / parts, their
               style options and real sizes, materials.
    refine()   looks at the render of the current form next to the photos (+ the reviewer's / checks' issues)
               and returns a corrected form.
    compile_form()  turns the form into a bpy script (no LLM): one call per entry, materials, asset root.
               An outline MEASURED from photos is injected into make_vessel / make_turned_solid as is.

Form (JSON):
    {"calls": [{"id": "chair", "fn": "make_chair_frame", "args": {"seat_width": 0.44, "back": "slats"}},
               {"id": "saucer", "fn": "make_plate", "args": {"radius": 0.065}},
               {"fn": "mat_wood", "on": ["chair"], "args": {"species": "pine"}}],
     "script": null}
"script" (rare): a few Python lines calling the parts, for objects no template / part combination fits.

Plain Python with clean signatures (MCP-ready like the other tools).
"""

from __future__ import annotations

import ast
import json
import re

from blendagent import parts as parts_lib
from blendagent.llm import GEMMA_MODEL, see

# Parts whose first parameter is the object(s) they act on ("on" in the form), not a new object's name.
_ON_PARAMS = {"objs", "obj", "target"}


def _params(fn: str) -> list[str]:
    sig = parts_lib.catalog()[fn]["signature"]
    args = ast.parse(f"def f{sig[len(fn):]}: pass").body[0].args
    return [a.arg for a in args.args]


def _var(i: int, call: dict) -> str:
    base = re.sub(r"[^a-zA-Z0-9_]", "_", str(call.get("id") or call.get("fn") or "part"))
    return f"p{i}_{base}"[:40]


def compile_form(form: dict, english_name: str, subject: dict | None = None) -> tuple[str, list[str]]:
    """Return (bpy script, notes about dropped / fixed entries). Deterministic, no LLM."""
    subject = subject or {}
    cat = parts_lib.catalog()
    asset_name = re.sub(r"[^A-Za-z0-9]+", "_", english_name or "Asset").strip("_") or "Asset"
    lines = ["import bpy", "import math", "", "_all = []"]
    notes, ids = [], {}
    for i, call in enumerate(form.get("calls") or []):
        fn = str(call.get("fn") or "").strip().rstrip("()")
        if fn not in cat or fn == "asset":
            notes.append(f"unknown part '{fn}' skipped")
            continue
        params = _params(fn)
        args = dict(call.get("args") or {})
        bad = [k for k in args if k not in params or k in ("name",) or k in _ON_PARAMS]
        for k in bad:
            args.pop(k)
        if bad:
            notes.append(f"{fn}: ignored unknown arguments {bad}")
        if fn in ("make_vessel", "make_turned_solid") and subject.get("silhouette_source") and subject.get("silhouette"):
            args["outline"] = subject["silhouette"]            # measured from photos: never guessed
            if subject.get("aspect") and args.get("height"):
                args["max_radius"] = round(float(args["height"]) / float(subject["aspect"]) / 2, 4)
        argtxt = ", ".join(f"{k}={v!r}" for k, v in args.items())
        if params and params[0] in _ON_PARAMS:
            targets = [ids[t] for t in (call.get("on") or []) if t in ids] or ["_all"]
            obj = f"_flat([{', '.join(targets)}])"
            lines.append(f"{_var(i, call)} = {fn}({obj}{', ' + argtxt if argtxt else ''})")
            if fn.startswith(("array_", "along_", "scatter", "mirror_")):
                lines.append(f"_all.append({_var(i, call)})")
        else:
            nm = f"{asset_name}_{call.get('id') or fn.replace('make_', '')}"
            lines.append(f"{_var(i, call)} = {fn}({nm!r}{', ' + argtxt if argtxt else ''})")
            lines.append(f"_all.append({_var(i, call)})")
        ids[str(call.get("id") or _var(i, call))] = _var(i, call)
    if form.get("script"):
        lines += ["", "# --- extra lines from the designer ---", str(form["script"]).strip(), ""]
        lines.append("_all += [o for o in bpy.context.scene.objects if o.parent is None and o.type != 'EMPTY' "
                     "and o not in _flat(_all)]")
    lines.append(f"asset({asset_name!r}, _flat(_all))")
    return "\n".join(lines) + "\n", notes


def _json(text: str) -> dict:
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not m:
        return {}
    raw = m.group(0)
    for attempt in (raw, re.sub(r",\s*([}\]])", r"\1", raw)):
        try:
            return json.loads(attempt)
        except json.JSONDecodeError:
            continue
    return {}


def _subject_text(prompt: str, subject: dict, facts: str = "") -> str:
    out = [f'The user asked for: "{prompt}" (may be Turkish).']
    if subject.get("english_name"):
        out.append(f"It is: {subject['english_name']}.")
    if subject.get("features"):
        out.append("Defining features (all must be visible): " + "; ".join(subject["features"]))
    if subject.get("size"):
        out.append(f"Typical real size [x, y, z] in metres: {subject['size']}")
    if subject.get("silhouette_source"):
        out.append(f"Its front outline was MEASURED from {subject['silhouette_source']} (the system puts it into "
                   f"make_vessel / make_turned_solid automatically); height / width = {subject.get('aspect')}.")
    if facts:
        out.append("Facts from a web search (may be noisy):\n" + facts)
    return "\n".join(out)


FORM_RULES = """Fill in a FORM: a list of calls to tested part functions. The system writes the code from it and
builds it in Blender. Rules:
- If a structure template fits (make_chair_frame, make_table_frame, make_cabinet), use ONE template call and set
  its style options to match the photos (leg shape, back type, stretchers, seat type, fronts ...). Start from the
  template's example values and change only what the photos / request show differently. Read what every size
  means (seat only vs overall, total height vs height above the seat). Sizes in metres.
- Turned objects (glasses, cups, vases, bottles, bowls, lamps): make_vessel / make_turned_solid /
  make_stemmed_vessel / make_bottle with height and wall; add separate items the object comes with (saucer =
  make_plate, lid = make_lid) only if the request implies them.
- Every part needs a material: {"fn": "mat_wood", "on": ["id1", ...], "args": {...}} (mat_fabric, mat_metal,
  mat_glass, mat_ceramic, mat_plastic, mat_stone, mat_plant). "on" lists the ids of the calls it applies to.
- Give each object call an "id". Use "location": [x, y, z] in args to place parts relative to each other
  (front faces -Y, the object stands on z = 0). Layout helpers (mirror_copy, array_circular ...) take "on" too.
- Only if NO template / part combination can make the object, add "script": a few Python lines that call the
  parts below (they are predefined; never redefine them; never use their names as variables).
Return ONLY JSON: {"calls": [...], "script": null, "why": "one short sentence"}"""


def design(prompt: str, subject: dict, parts: list[str], ref_images: list[str] | None = None, facts: str = "",
           model: str = GEMMA_MODEL) -> dict:
    """First form, made while looking at real photos. Returns {form, code, notes, raw}."""
    names = list(dict.fromkeys([p for p in parts if p in parts_lib.catalog()]
                               + ["make_chair_frame", "make_table_frame", "make_cabinet"]))
    text = (_subject_text(prompt, subject, facts) + "\n\n" + FORM_RULES + "\n\nParts you can use:\n"
            + parts_lib.catalog_text(names, with_examples=True))
    msg: list = [text]
    for i, p in enumerate((ref_images or [])[:3]):
        msg += [f"REAL PHOTO {i + 1} of the object (match its structure and proportions):", ("image", p)]
    raw = see(msg, model=model)
    form = _json(raw)
    code, notes = compile_form(form, subject.get("english_name") or prompt, subject)
    return {"form": form, "code": code, "notes": notes, "raw": raw}


def refine(prompt: str, subject: dict, form: dict, problems: list[str], renders: dict | None = None,
           ref_images: list[str] | None = None, parts: list[str] | None = None, request: str | None = None,
           model: str = GEMMA_MODEL) -> dict:
    """Corrected form after looking at the render of the current one next to the photos.
    request: a user's edit ("make the back taller") instead of problems. Returns {form, code, notes, raw}."""
    used = [c.get("fn") for c in form.get("calls") or []]
    names = list(dict.fromkeys([n for n in list(used) + list(parts or []) if n in parts_lib.catalog()]))
    ask = (f'The user asks for this CHANGE: "{request}" (may be Turkish). Change exactly that, keep the rest.'
           if request else "Problems found (by the checks and a reviewer):\n- " + "\n- ".join(problems or ["none"]))
    text = (_subject_text(prompt, subject) + "\n\nCURRENT FORM:\n" + json.dumps(form, indent=1) + "\n\n" + ask
            + "\n\nLook at the RENDERS of the current form and the REAL PHOTOS. Fix the form: change options, sizes and"
              " locations, add or remove calls. Keep what is already right.\n" + FORM_RULES
            + "\n\nParts you can use:\n" + parts_lib.catalog_text(names, with_examples=False))
    msg: list = [text]
    for i, p in enumerate((ref_images or [])[:2]):
        msg += [f"REAL PHOTO {i + 1}:", ("image", p)]
    for view in ("iso", "front", "side"):
        if renders and renders.get(view):
            msg += [f"RENDER of the current form, {view.upper()} view:", ("image", renders[view])]
    raw = see(msg, model=model)
    new = _json(raw) or form
    code, notes = compile_form(new, subject.get("english_name") or prompt, subject)
    return {"form": new, "code": code, "notes": notes, "raw": raw}

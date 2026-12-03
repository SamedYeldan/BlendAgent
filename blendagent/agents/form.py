"""Form mode: the LLM fills in a FORM of tested part / template calls; the system writes and checks the code.

The LLM never writes bpy code or raw coordinates for the main structure. It decides WHAT to build:

    {"calls": [{"id": "glass",  "fn": "make_vessel", "args": {"height": 0.1, "wall": 0.0015}},
               {"id": "saucer", "fn": "make_plate",  "args": {"radius": 0.065}},
               {"id": "glass_on_saucer", "fn": "place_on", "on": ["glass"], "support": "saucer"},
               {"fn": "mat_glass", "on": ["glass", "saucer"]}],
     "script": null}

compile_form() turns it into a bpy script deterministically:
  - unknown parts / arguments are dropped, numbers outside a part's RANGES are clamped, unknown OPTIONS fall
    back to the default (all reported as notes, which go back to the LLM on the next round),
  - an outline MEASURED from photos goes into make_vessel / make_turned_solid unchanged,
  - place_on / settle put items on their supports using the real built geometry (no position maths).

fill_form() / revise_form(): one LLM call each (Groq gpt-oss-120b by default).
Plain Python with clean signatures (MCP-ready like the other tools).
"""

from __future__ import annotations

import json
import re

from blendagent import parts as parts_lib
from blendagent.llm import FINAL_MODEL, chat

_ON_PARAMS = {"objs", "obj", "target"}               # first parameter = objects acted on ("on" in the form)
_GROUPING = ("array_", "along_", "scatter", "mirror_")
_UNPAINTED = ("make_chair_frame", "make_table_frame", "make_cabinet")   # templates without default materials


def templates() -> list[str]:
    """Every structure template (parts/templates.py)."""
    return [n for n, p in parts_lib.catalog().items() if p["category"] == "templates"]


def matching_templates(subject: dict | None) -> list[str]:
    """Templates whose TAGS name the object (e.g. 'armchair' -> make_sofa), so the LLM sees the full text of the
    ones that fit without every template filling the prompt."""
    text = " " + re.sub(r"[^a-z ]+", " ", " ".join([str((subject or {}).get("english_name") or "")]
                                                   + list((subject or {}).get("features") or [])).lower()) + " "
    out = []
    for n in templates():
        tags = [t.strip() for t in parts_lib.catalog()[n]["tags"].lower().split(",")]
        if any(t and t not in ("furniture", "template") and f" {t} " in text for t in tags):
            out.append(n)
    return out or list(_UNPAINTED)       # nothing named: the furniture skeletons, as before (e.g. a stool, a bench)


# Material functions an LLM invents (the real test asked for "mat_leather" and got grey linen): mapped to the real
# function + option instead of being dropped.
FN_ALIASES = {
    **{f"mat_{k}": ("mat_fabric", {"kind": k}) for k in ("leather", "velvet", "linen", "cotton", "wool")},
    "mat_cloth": ("mat_fabric", {}), "mat_upholstery": ("mat_fabric", {}),
    **{f"mat_{k}": ("mat_metal", {"kind": k}) for k in ("steel", "chrome", "brass", "copper", "gold", "iron",
                                                         "aluminium", "rusty")},
    "mat_aluminum": ("mat_metal", {"kind": "aluminium"}),
    **{f"mat_{k}": ("mat_wood", {"species": k}) for k in ("oak", "walnut", "pine", "cherry", "birch", "mahogany",
                                                           "teak")},
    **{f"mat_{k}": ("mat_stone", {"kind": k}) for k in ("marble", "granite", "concrete", "brick", "slate",
                                                         "sandstone")},
    "mat_porcelain": ("mat_ceramic", {}), "mat_clay": ("mat_ceramic", {"glazed": False}),
    "mat_terracotta": ("mat_ceramic", {"glazed": False}), "mat_rubber": ("mat_plastic", {"glossy": False}),
    "mat_leaf": ("mat_plant", {"kind": "leaf"}), "mat_bark": ("mat_plant", {"kind": "bark"}),
    "mat_emission": ("mat_light", {}), "mat_emissive": ("mat_light", {}),
}


def _var(i: int, call: dict) -> str:
    base = re.sub(r"[^a-zA-Z0-9_]", "_", str(call.get("id") or call.get("fn") or "part"))
    return f"p{i}_{base}"[:40]


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _normalise(fn: str, args: dict, notes: list[str]) -> None:
    """Common misreadings of a size, fixed BEFORE clamping (e.g. a chair's back height given above the seat)."""
    if fn == "make_chair_frame" and _num(args.get("back_height")) is not None:
        seat = _num(args.get("seat_height")) or parts_lib.catalog()[fn]["defaults"]["seat_height"]
        if _num(args["back_height"]) < seat + 0.15:
            args["back_height"] = round(seat + max(_num(args["back_height"]), 0.3), 3)
            notes.append(f"{fn}: back_height is the TOTAL height from the floor; read it as {args['back_height']}")


def check_args(fn: str, args: dict) -> tuple[dict, list[str]]:
    """Keep only real parameters, clamp numbers into the part's plausible RANGES, fix unknown OPTIONS."""
    p = parts_lib.catalog()[fn]
    out, notes = {}, []
    args = dict(args or {})
    _normalise(fn, args, notes)
    for k, v in (args or {}).items():
        if k not in p["params"] or k == "name" or k in _ON_PARAMS:
            notes.append(f"{fn}: '{k}' is not a parameter (ignored)")
            continue
        if k in p["ranges"] and _num(v) is not None and not isinstance(v, bool):
            lo, hi = p["ranges"][k]
            x = min(max(_num(v), lo), hi)
            if x != _num(v):
                notes.append(f"{fn}: {k}={v} is implausible, clamped to {x} (allowed {lo}-{hi})")
            v = int(round(x)) if isinstance(p["defaults"].get(k), int) and not isinstance(p["defaults"].get(k), bool) \
                else round(x, 4)
        if k in p["options"] and v not in p["options"][k]:
            if v is None or str(v).lower() == "none":
                v = None if "none" not in p["options"][k] else "none"
            else:
                notes.append(f"{fn}: {k}='{v}' is not an option ({' | '.join(p['options'][k])}); default used")
                v = p["defaults"].get(k)
        out[k] = v
    return out, notes


def compile_form(form: dict, english_name: str, subject: dict | None = None) -> tuple[str, list[str]]:
    """Return (bpy script, notes about dropped / fixed entries). Deterministic, no LLM."""
    subject = subject or {}
    cat = parts_lib.catalog()
    asset_name = re.sub(r"[^A-Za-z0-9]+", "_", english_name or "Asset").strip("_") or "Asset"
    lines = ["import bpy", "import math", "", "_all = []"]
    notes, ids = [], {}
    for i, call in enumerate(form.get("calls") or []):
        if not isinstance(call, dict):
            continue
        fn = str(call.get("fn") or "").strip().rstrip("()")
        if fn not in cat and fn in FN_ALIASES:
            real, preset = FN_ALIASES[fn]
            notes.append(f"'{fn}' does not exist: used {real}({', '.join(f'{k}={v!r}' for k, v in preset.items())})")
            call = {**call, "fn": real, "args": {**preset, **(call.get("args") or {})}}
            fn = real
        if fn not in cat or fn == "asset":
            notes.append(f"unknown part '{fn}' skipped")
            continue
        args, n = check_args(fn, dict(call.get("args") or {}))
        notes += n
        if fn in ("make_vessel", "make_turned_solid") and subject.get("silhouette_source") and subject.get("silhouette"):
            args["outline"] = subject["silhouette"]            # measured from photos: never guessed
            if subject.get("aspect") and args.get("height"):
                args["max_radius"] = round(float(args["height"]) / float(subject["aspect"]) / 2, 4)
        v = _var(i, call)
        params = cat[fn]["params"]
        if fn in ("place_on", "settle"):
            targets = [ids[t] for t in (call.get("on") or []) if t in ids]
            if fn == "place_on":
                sup = ids.get(str(call.get("support") or ""))
                if not targets or not sup:
                    notes.append("place_on needs 'on' (ids to move) and 'support' (an id): skipped")
                    continue
                lines.append(f"place_on(_flat([{', '.join(targets)}]), _flat([{sup}])"
                             f"{', ' + ', '.join(f'{k}={x!r}' for k, x in args.items()) if args else ''})")
            else:
                lines.append(f"settle([{', '.join(targets) or '*_all'}])")
            continue
        argtxt = ", ".join(f"{k}={x!r}" for k, x in args.items())
        if params and params[0] in _ON_PARAMS:
            targets = [ids[t] for t in (call.get("on") or []) if t in ids] or ["_all"]
            objs = f"_flat([{', '.join(targets)}])"
            sel = re.sub(r"[^A-Za-z0-9_| ]", "", str(call.get("select") or "")).strip("| ")
            if sel:                                     # only the parts whose name contains one of the words
                whole = objs
                lines.append(f"_sel = _pick({whole}, {sel!r})")
                lines.append("_old = _mats(_sel)")
                lines.append(f"{v} = {fn}(_sel{', ' + argtxt if argtxt else ''})")
                if fn.startswith("mat_"):               # same default material elsewhere -> same new one
                    lines.append(f"_spread({whole}, _old, {v})")
            else:
                lines.append(f"{v} = {fn}({objs}{', ' + argtxt if argtxt else ''})")
            if fn.startswith(_GROUPING):
                lines.append(f"_all.append({v})")
        else:
            nm = f"{asset_name}_{call.get('id') or fn.replace('make_', '')}"
            lines.append(f"{v} = {fn}({nm!r}{', ' + argtxt if argtxt else ''})")
            lines.append(f"_all.append({v})")
        ids[str(call.get("id") or v)] = v
    used = [str(c.get("fn", "")) for c in form.get("calls") or [] if isinstance(c, dict)]
    if not any(f.startswith("mat_") for f in used) and not any(cat.get(f, {}).get("category") == "templates"
                                                               and f not in _UNPAINTED for f in used):
        notes.append("no material was given: every part needs a mat_* entry")
    if form.get("script"):
        lines += ["", "# --- extra lines from the form ---", str(form["script"]).strip(), ""]
        lines.append("_all += [o for o in bpy.context.scene.objects if o.parent is None and o.type != 'EMPTY' "
                     "and o not in _flat(_all)]")
    lines.append(f"asset({asset_name!r}, _flat(_all))")
    return "\n".join(lines) + "\n", notes


def parse_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not m:
        return {}
    raw = m.group(0)
    for attempt in (raw, re.sub(r",\s*([}\]])", r"\1", raw), re.sub(r"//[^\n]*", "", raw)):
        try:
            data = json.loads(attempt)
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            continue
    return {}


def _subject_text(prompt: str, subject: dict, facts: str = "") -> str:
    out = [f'Build: "{prompt}" (the request may be Turkish).']
    if subject.get("english_name"):
        out.append(f"It is: {subject['english_name']}.")
    if subject.get("features"):
        out.append("Defining features (every one must be visible): " + "; ".join(subject["features"]))
    if subject.get("size"):
        out.append(f"Typical real size [x, y, z] in metres: {subject['size']}")
    if subject.get("materials"):
        out.append("Real materials: " + "; ".join(subject["materials"]))
    if subject.get("silhouette_source"):
        out.append(f"Its front outline was MEASURED from {subject['silhouette_source']}; the system puts it into "
                   "make_vessel / make_turned_solid automatically (do not give an outline).")
    if facts:
        out.append("Facts from a web search (may be noisy):\n" + facts)
    return "\n".join(out)


FORM_RULES = """Do NOT write code. Fill in a FORM: a list of calls to the tested part functions below; the system
writes the code, builds it in Blender and checks it. Rules:
- If a structure template fits (chair, table, cabinet / shelf, sofa / armchair, bed, lamp, tree), use ONE template
  call. Start from its default values and set only what this object needs (style options that make its defining
  features, sizes). Read what each size means (seat only vs overall width, TOTAL height vs height above the seat).
- Turned objects (glass, cup, vase, bottle, bowl, lamp base): make_vessel / make_turned_solid / make_stemmed_vessel /
  make_bottle with height and wall. Things it comes with (a saucer = make_plate, a lid = make_lid) as separate calls,
  only when the request implies them, then {"fn": "place_on", "on": ["glass"], "support": "saucer"}.
- Several parts that you build yourself: give "location": [x, y, z] in args (front faces -Y, the object stands on
  z = 0) and use place_on / settle so nothing floats; mirror_copy / array_* repeat parts ("on" = ids).
- Every object needs a material: {"fn": "mat_wood", "on": ["chair"], "args": {"species": "pine"}} (mat_fabric,
  mat_metal, mat_glass, mat_ceramic, mat_plastic, mat_stone, mat_plant, mat_light). "select" limits it to the
  parts whose name contains one of the words: {"fn": "mat_metal", "on": ["sofa"], "select": "Leg", "args": {...}}.
  Sofa / bed / lamp / tree templates already have fitting default materials: add one only to change a colour.
- Give every object call a short "id". Options must be one of the listed values; sizes in metres within the
  plausible ranges.
- Only when NO template / part combination can make the object, add "script": a few Python lines that call the
  parts (they are predefined; never redefine them or use their names as variables).
Return ONLY JSON: {"calls": [...], "script": null, "why": "one short sentence"}"""


def _names(parts: list[str] | None, form: dict | None = None, subject: dict | None = None) -> list[str]:
    used = [c.get("fn") for c in (form or {}).get("calls") or [] if isinstance(c, dict)]
    base = matching_templates(subject) + list(parts or []) + used + ["place_on", "settle"]
    return list(dict.fromkeys(n for n in base if n in parts_lib.catalog()))


def fill_form(prompt: str, subject: dict, parts: list[str], facts: str = "", model: str = FINAL_MODEL,
              recipe: dict | None = None) -> dict:
    """First form. recipe = an approved form of a similar object (self-growing library) to start from.
    Returns {form, code, notes, llm_calls}."""
    start = ""
    if recipe and recipe.get("form"):
        start = (f"\n\nAn APPROVED form of a similar object (\"{recipe.get('name')}\", reviewer score "
                 f"{recipe.get('score')}) - start from it and change only what differs for this request:\n"
                 + json.dumps(recipe["form"], indent=1))
    text = (_subject_text(prompt, subject, facts) + start + "\n\n" + FORM_RULES + "\n\nParts you can use:\n"
            + parts_lib.catalog_text(_names(parts, recipe.get("form") if recipe else None, subject),
                                     with_examples=True))
    reply = chat([{"role": "system", "content": "You design 3D assets for Blender by filling in a form of tested "
                                                "parts. Answer with JSON only."},
                  {"role": "user", "content": text}], model=model, max_tokens=4000)
    form = parse_json(reply)
    code, notes = compile_form(form, subject.get("english_name") or prompt, subject)
    return {"form": form, "code": code, "notes": notes, "llm_calls": 1}


def revise_form(prompt: str, subject: dict, form: dict, problems: list[str], parts: list[str] | None = None,
                facts: str = "", request: str | None = None, notes: list[str] | None = None,
                model: str = FINAL_MODEL) -> dict:
    """Corrected form after checks / a reviewer (or a user's edit request). Returns {form, code, notes, llm_calls}."""
    if request:
        ask = f'The user looked at the result and asks for this CHANGE: "{request}" (may be Turkish). Change exactly ' \
              "that in the form and keep everything else."
    else:
        ask = "The result was checked and has these problems:\n- " + "\n- ".join(problems or ["unknown"])
        ask += ("\nFix them by changing the form: other template options, sizes, extra parts, place_on. Keep what "
                "was fine.")
    if notes:
        ask += "\nThe system also corrected / ignored these entries of your form:\n- " + "\n- ".join(notes[:10])
    text = (_subject_text(prompt, subject, facts) + "\n\nCURRENT FORM:\n" + json.dumps(form, indent=1) + "\n\n" + ask
            + "\n\n" + FORM_RULES + "\n\nParts you can use:\n" + parts_lib.catalog_text(_names(parts, form, subject)))
    reply = chat([{"role": "system", "content": "You design 3D assets for Blender by filling in a form of tested "
                                                "parts. Answer with JSON only."},
                  {"role": "user", "content": text}], model=model, max_tokens=4000)
    new = parse_json(reply) or form
    code, n = compile_form(new, subject.get("english_name") or prompt, subject)
    return {"form": new, "code": code, "notes": n, "llm_calls": 1}


def merge_locks(locks: dict | None, changes: list | None) -> dict:
    """Add a reviewer's form_changes ({"id", "set": {...}} or {"add": call}) to the locked changes; a newer change
    of the same setting replaces the older one."""
    out = {"set": {k: dict(v) for k, v in ((locks or {}).get("set") or {}).items()},
           "add": list((locks or {}).get("add") or [])}
    for c in changes or []:
        if not isinstance(c, dict):
            continue
        if isinstance(c.get("set"), dict) and c.get("id"):
            out["set"].setdefault(str(c["id"]), {}).update(c["set"])
        elif isinstance(c.get("add"), dict) and c["add"].get("fn"):
            if c["add"].get("id") not in [a.get("id") for a in out["add"]]:
                out["add"].append(c["add"])
    return out


def _find_call(calls: list, cid: str) -> dict | None:
    for c in calls:
        if isinstance(c, dict) and str(c.get("id")) == cid:
            return c
    cat = parts_lib.catalog()
    tmpl = [c for c in calls if isinstance(c, dict) and cat.get(str(c.get("fn")), {}).get("category") == "templates"]
    return tmpl[0] if len(tmpl) == 1 else None          # a single template: the reviewer means that one


def apply_locks(form: dict, locks: dict | None) -> tuple[dict, list[str]]:
    """Put the reviewer's requested changes back if a revision dropped or reverted them (the Adaptor flip-flopped:
    stretchers box -> none -> box). Returns (form, notes)."""
    if not locks or not form:
        return form, []
    form = json.loads(json.dumps(form))
    calls = form.setdefault("calls", [])
    notes = []
    for cid, values in (locks.get("set") or {}).items():
        call = _find_call(calls, cid)
        if call is None:
            continue
        args = call.setdefault("args", {})
        for k, v in values.items():
            if k == "outline" or args.get(k) == v:
                continue                                 # a measured outline is set by the system anyway
            notes.append(f"kept the reviewer's change {call.get('id') or call.get('fn')}.{k}={v!r} "
                         f"(the revision had {args.get(k)!r})")
            args[k] = v
    ids = {str(c.get("id")) for c in calls if isinstance(c, dict)}
    for add in locks.get("add") or []:
        if str(add.get("id")) not in ids:
            calls.append(add)
            notes.append(f"kept the reviewer's added part {add.get('id') or add.get('fn')}")
    return form, notes


def form_to_text(form: dict | None) -> str:
    """Short human / reviewer readable summary of a form."""
    lines = []
    for c in (form or {}).get("calls") or []:
        if isinstance(c, dict):
            args = ", ".join(f"{k}={v}" for k, v in (c.get("args") or {}).items())
            tgt = f" on {c.get('on')}" if c.get("on") else ""
            lines.append(f"- {c.get('id') or ''} {c.get('fn')}({args}){tgt}".strip())
    return "\n".join(lines)


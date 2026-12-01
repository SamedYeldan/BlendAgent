r"""Full BlendAgent pipeline as one LangGraph graph.

    retrieve -> scout -> research --reference--> adapt --+
                                  \--no reference--> plan -> write_code (compile) --+
                                                                                  v
              execute -> validate --ok--> critic --approved--> END
                            | fail           | rejected
                            v                +--> adapt (revise) / replan
                          react (ReAct Coder) --stuck--> adapt (revise) / replan
    scout: names the object (English + defining features + size) and picks the closest TESTED library script;
    research: free web search for real sizes/shape facts; adapt: rewrites that tested script into the object.
    (replan: the Planner fixes the part plan using the critic's issues; without a
     planner the critic's issues go straight to write_code)

Switches make the same graph serve as all benchmark variants:
    use_planner=False, use_critic=False  -> "coder" (self-correcting coder only)
    use_planner=True,  use_critic=True   -> "full"  (whole system)
Loop limits: max_code_attempts (code generations in total) and max_critic_rounds.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Callable, TypedDict

from langgraph.graph import END, StateGraph

from blendagent.agents.critic import critique
from blendagent.agents.plan_compiler import compile_plan
from blendagent.agents.react_coder import describe_failure, react_fix
from blendagent.agents.form import (apply_locks, compile_form, fill_form, form_to_text, merge_locks,
                                    revise_form)
from blendagent.recipes import find_recipe, save_recipe
from blendagent.tools.shape_match import shape_score
from blendagent.agents.scout import adapt, compose, photo_outline, reference_photos, research, revise, scout
from blendagent.agents.planner import (edit_plan, identify, make_plan, plan_diff, plan_to_text, revise_plan,
                                       subject_of)
from blendagent.codegen import HELPERS_PROMPT, SYSTEM_PROMPT, extract_code
from blendagent.llm import DEV_MODEL, FINAL_MODEL, USAGE, chat
from blendagent.rag.store import retrieve
from blendagent.tools.executor import execute_script, render_beauty
from blendagent.tools.silhouette import check as silhouette_check
from blendagent.tools.validator import format_issues, validate_scene


class State(TypedDict, total=False):
    prompt: str
    model: str            # Coder model
    planner_model: str    # Planner model (may be stronger: planning is few calls, coding is many)
    allow_escalation: bool
    escalation_model: str
    escalations: int
    use_planner: bool
    use_critic: bool
    use_rag: bool
    examples: list[dict]
    max_code_attempts: int
    max_critic_rounds: int
    plan: dict | None
    plan_text: str | None
    code: str
    attempt: int
    result: dict
    validation: dict
    review: dict | None
    critic_rounds: int
    llm_calls: int
    history: list[dict]
    edit_request: str | None   # edit mode: change asked for on an existing plan
    base_plan: dict | None     # edit mode: the plan before the change
    base_renders: dict | None  # edit mode: renders of the version before the change (critic compares)
    subject: dict | None       # what the request means: {"english_name", "features"} (identify / plan)
    stuck: bool                # the ReAct Coder kept hitting the same failures -> fix the plan instead
    use_scout: bool            # scout + web research + adapt-from-example path
    use_web: bool
    reference: str | None      # library script the scout chose to adapt (None -> plan from scratch)
    use_parts: bool            # compose mode: the scout picks tested parts, the Adaptor composes them
    parts: list[str]           # part functions the scout picked (blendagent/parts)
    use_form: bool             # form mode: the LLM fills a FORM of part / template calls, the system writes the code
    use_recipes: bool          # start from an approved form of a similar object (self-growing library)
    form: dict                 # the current form
    form_notes: list[str]      # what the form compiler clamped / ignored (shown to the LLM next round)
    form_locks: dict           # the reviewer's requested form changes: kept in every later revision
    use_neural: bool           # organic objects ("build": "generate") may use the image-to-3D path
    neural: dict               # the current generated mesh (tools/neural.py) when the neural path is used
    neural_tries: int          # generations used in this run (free GPU quota is small)
    web_facts: str
    ref_images: list[str]      # web photos of the real object, shown to the critic
    adapted: bool              # the current code comes from adapting a library script (no part plan)
    code_edit: bool            # edit mode on an adapted run: change its script directly
    detailed: bool             # the post-approval detail pass ran
    detail_now: bool           # the next adapt call is the detail pass
    best: dict | None          # best reviewed version so far {code, result, validation, review, attempt}


# ---------- helpers ----------

def _scene_table(objects: list[dict]) -> str:
    rows = ["name | dimensions (x,y,z) | bbox_min (x,y,z) | bbox_max (x,y,z)"]
    for o in objects:
        if "bbox_min" in o:
            rows.append(f"{o['name']} | {o['dimensions']} | {o['bbox_min']} | {o['bbox_max']}")
    return "\n".join(rows)


def _feedback(state: State) -> str:
    r, v, rev = state["result"], state["validation"], state.get("review")
    parts = [f"Your previous script (attempt {state['attempt']}) has problems. Fix them and "
             "return the COMPLETE corrected script."]
    if not r["success"]:
        parts.append("It crashed with this error:\n" + (r.get("error") or "").strip()[-1500:])
    elif not v["ok"]:
        errors = [i for i in v["issues"] if i["severity"] == "error"]
        parts.append("Geometry check errors:\n" + format_issues({"issues": errors}))
    elif rev and not rev["approved"]:
        parts.append(f"The geometry checks passed, but a visual reviewer looked at renders and rejected "
                     f"it (score {rev['score']}/10):\n- " + "\n- ".join(rev["issues"]))
        if state.get("plan_text"):
            parts.append("The part plan has been updated to fix this. Rebuild following the NEW plan:\n"
                         + state["plan_text"])
    if r.get("objects"):
        parts.append("Objects as they ended up in the scene (metres). Compare these real "
                     "dimensions with the ones you intended:\n" + _scene_table(r["objects"]))
    return "\n\n".join(parts)


def _log(state: State, **entry) -> list[dict]:
    return state.get("history", []) + [entry]


def _examples_text(examples: list[dict], full_code: bool) -> str:
    """Top example with full code (if wanted), the rest as short notes, to keep tokens low."""
    parts = []
    for i, ex in enumerate(examples):
        if full_code and i == 0:
            parts.append(f"### Example: {ex['title']}\n```python\n{ex['code']}\n```")
        else:
            parts.append(f"### Tip: {ex['title']}\n{ex['notes']}")
    return "\n\n".join(parts)


# ---------- nodes ----------

TURKISH_CHARS = set("çğıöşüÇĞİÖŞÜ")


def retrieve_node(state: State) -> State:
    """RAG lookup. The library is indexed in English: when the request finds nothing (or is clearly Turkish),
    one small call names the object in English (+ its defining features) and the lookup uses that name."""
    prompt, out = state["prompt"], {}
    examples = retrieve(prompt, k=2)
    subject = None
    if not state.get("use_scout") and (not examples or TURKISH_CHARS & set(prompt)):
        subject = identify(prompt)
        out["llm_calls"] = state.get("llm_calls", 0) + 1
        if subject:
            examples = retrieve(subject["english_name"], k=2) or examples
            out["subject"] = subject
    out.update(examples=examples,
               history=_log(state, step="retrieve", hits=[(e["id"], e["distance"]) for e in examples],
                            subject=subject))
    return out


def scout_node(state: State) -> State:
    """Name the object and pick the closest tested library script to adapt (1 LLM call)."""
    model = state.get("planner_model") or FINAL_MODEL
    s = scout(state["prompt"], model=model, facts=state.get("web_facts", ""), use_parts=state.get("use_parts", True))
    calls = 1
    if not s.get("english_name"):       # unusable reply (cut off / not JSON): ask once more
        s = scout(state["prompt"], model=model, facts=state.get("web_facts", ""),
                  use_parts=state.get("use_parts", True))
        calls += 1
    if not s.get("english_name") and state.get("use_form"):
        # still nothing: keep the form path (never fall back to the old code-writing loop, it burns Groq calls)
        s = {"english_name": state["prompt"], "features": [], "parts": [], "build": "parts"}
    out = {"llm_calls": state.get("llm_calls", 0) + calls, "reference": s.get("reference"), "parts": s.get("parts") or []}
    if s.get("english_name"):
        out["subject"] = {k: s.get(k) for k in ("english_name", "features", "size", "materials", "silhouette",
                                                "build")}
        if state.get("use_web", True):
            out["ref_images"] = reference_photos(s["english_name"])
            if s.get("silhouette"):        # outline object: measure the real outline from product photos
                po = photo_outline(s["english_name"])
                if po:
                    out["subject"].update(silhouette=po["outline"], aspect=po["aspect"],
                                          silhouette_source=f"{po['photos']} real product photos",
                                          guessed_silhouette=s.get("silhouette"))
                    size = out["subject"].get("size")
                    if size and size[2] > 0:   # keep the real height, take the width from the photo proportions
                        w = round(size[2] / po["aspect"], 3)
                        out["subject"]["size"] = [w, w, size[2]]
        out["examples"] = retrieve(s["english_name"], k=2) or state.get("examples") or []
    sub = out.get("subject") or {}
    out["history"] = _log(state, step="scout", english_name=s.get("english_name"), features=s.get("features"),
                          outline_source=sub.get("silhouette_source"), measured_outline=sub.get("silhouette")
                          if sub.get("silhouette_source") else None,
                          size=s.get("size"), materials=s.get("materials"), silhouette=s.get("silhouette"),
                          reference=s.get("reference"), parts=s.get("parts"), reason=s.get("reason"),
                          build=s.get("build"))
    return out


def research_node(state: State) -> State:
    """Free web search for real-world facts (sizes, shape) - facts only, never code."""
    # Runs BEFORE the scout (search engines understand Turkish too), so the scout's description and target
    # outline are based on real measurements instead of the model's memory.
    name = (state.get("subject") or {}).get("english_name") or state["prompt"]
    r = research(name) if state.get("use_web", True) else {"facts": "", "sources": []}
    return {"web_facts": r["facts"],
            "history": _log(state, step="research", query=name, chars=len(r["facts"]), sources=r["sources"])}


def _problems(state: State) -> list[str]:
    rev = state.get("review")
    if rev and not rev.get("approved") and rev.get("issues"):
        out = list(rev["issues"])
        if rev.get("form_changes"):
            out.append("The reviewer (who sees the renders and the photos) suggests these form changes: "
                       + json.dumps(rev["form_changes"]))
        if rev.get("shape"):
            out.append(f"Silhouette match with the real photos: {rev['shape'].get('score')} (1 = identical).")
        return out
    errors = [i for i in (state.get("validation") or {}).get("issues", []) if i["severity"] == "error"]
    r = state.get("result") or {}
    if r and not r.get("success"):
        return ["The script crashed: " + (r.get("error") or "").strip()[-600:]]
    return [f"[{e['check']}] {e['message']}" for e in errors] or ["The model failed its checks."]


def adapt_node(state: State) -> State:
    """Adapt the chosen tested script into the object (first time), or revise the adapted script after a
    rejection / stuck repair, or apply a user's edit to it (code edit mode)."""
    model = state.get("planner_model") or FINAL_MODEL
    subject = state.get("subject") or {}
    parts = state.get("parts") or None
    if _wants_neural(state, subject):
        step = _neural_step(state, subject)
        if step:
            return step
        subject = {**subject, "build": "parts"}          # the free 3D Spaces failed: build it from parts
        state = {**state, "subject": subject}
    if state.get("use_form") and (state.get("form") or not state.get("code")):
        out = _form_step(state, subject, parts, model)
        if subject.get("build") == "parts" and (state.get("subject") or {}).get("build") != "parts":
            out["subject"] = subject
        return out
    if state.get("detail_now"):
        out = revise(state["prompt"], subject, state["code"], [], state.get("web_facts", ""), model=model, detail=True,
                     parts=parts)
        mode = "detail"
    elif state.get("code_edit") and not state.get("adapted"):
        out = revise(state["prompt"], subject, state["code"], [], model=model, edit_request=state.get("edit_request"))
        mode = "edit"
    elif state.get("adapted") and state.get("code"):
        out = revise(state["prompt"], subject, state["code"], _problems(state), state.get("web_facts", ""), model=model,
                     parts=parts)
        mode = "revise"
    elif parts:
        out = compose(state["prompt"], subject, parts, state.get("web_facts", ""), model=model)
        mode = "compose"
    else:
        out = adapt(state["prompt"], subject, state["reference"], state.get("web_facts", ""), model=model)
        mode = "adapt"
    attempt = state.get("attempt", 0) + 1
    return {"code": out["code"], "attempt": attempt, "adapted": True, "review": None, "stuck": False,
            "detail_now": False, "detailed": state.get("detailed") or mode == "detail",
            "llm_calls": state.get("llm_calls", 0) + out["llm_calls"],
            "history": _log(state, step="adapt", mode=mode, attempt=attempt, reference=state.get("reference"),
                            parts=parts,
                            request=state.get("edit_request") if mode == "edit" else None)}


MAX_NEURAL_TRIES = 2
OUTPUTS = str(Path(__file__).resolve().parents[2] / "outputs")


def _wants_neural(state: State, subject: dict) -> bool:
    return bool(state.get("use_neural") and state.get("use_form") and subject.get("build") == "generate"
                and not state.get("code_edit") and not state.get("detail_now")
                and state.get("neural_tries", 0) < MAX_NEURAL_TRIES
                and (state.get("neural") or not state.get("code")))


def _neural_step(state: State, subject: dict) -> State | None:
    """Neural path: image -> 3D mesh on free Hugging Face Spaces (tools/neural.py), then a script that imports it
    as a clean asset. A rejection makes a new image (other seed, the reviewer's issues in the prompt). Returns
    None when the Spaces fail (the caller falls back to parts)."""
    from blendagent.tools import neural
    tries = state.get("neural_tries", 0)
    rev = state.get("review") or {}
    extra = ""
    if tries and rev.get("issues"):
        extra = "It must look right: " + "; ".join(rev["issues"][:3])
    folder = f"{OUTPUTS}/_neural/{re.sub(r'[^a-z0-9]+', '_', (subject.get('english_name') or 'asset').lower())[:40]}" \
             f"_{int(time.time())}"
    try:
        gen = neural.generate(subject.get("english_name") or state["prompt"], subject.get("features"), folder,
                              seed=tries * 17, extra=extra)
    except Exception as e:  # noqa: BLE001 - quota / Space down
        return None if not state.get("neural") else {
            "neural_tries": MAX_NEURAL_TRIES, "history": _log(state, step="adapt", mode="neural_failed",
                                                              error=str(e)[:300])}
    code = neural.asset_code(subject.get("english_name") or "Asset", gen, subject.get("size"))
    attempt = state.get("attempt", 0) + 1
    return {"code": code, "neural": gen, "neural_tries": tries + 1, "attempt": attempt, "adapted": True,
            "detailed": True, "review": None, "stuck": False, "detail_now": False,
            "history": _log(state, step="adapt", mode="neural", attempt=attempt, model=gen.get("model"),
                            textured=gen.get("textured"), image=gen.get("image"), prompt=gen.get("prompt"),
                            seconds=gen.get("seconds"), errors=gen.get("errors"))}


DETAIL_PROBLEMS = ["The model was approved. Make it a finished, sellable asset: choose the template options and add the "
                   "parts that give the secondary details a real one has (trims, stretchers, rim, saucer, handles, "
                   "cushions ...). Keep everything that is right."]


def _form_step(state: State, subject: dict, parts: list[str] | None, model: str) -> State:
    """Form mode: first form, or a corrected form (after checks / the critic / a user's edit)."""
    facts = state.get("web_facts", "")
    recipe = None
    if not state.get("form"):
        recipe = find_recipe(subject, state["prompt"]) if state.get("use_recipes") else None
        out = fill_form(state["prompt"], subject, parts or [], facts, model=model, recipe=recipe)
        mode = "form"
    elif state.get("detail_now"):
        out = revise_form(state["prompt"], subject, state["form"], DETAIL_PROBLEMS, parts, facts, model=model)
        mode = "detail"
    elif state.get("code_edit") and not state.get("adapted"):
        out = revise_form(state["prompt"], subject, state["form"], [], parts, request=state.get("edit_request"),
                          model=model)
        mode = "edit"
    else:
        out = revise_form(state["prompt"], subject, state["form"], _problems(state), parts, facts,
                          notes=state.get("form_notes"), model=model)
        mode = "form_fix"
    if mode in ("form_fix", "detail") and state.get("form_locks"):
        locked, lock_notes = apply_locks(out["form"], state["form_locks"])
        if lock_notes:
            code, n = compile_form(locked, subject.get("english_name") or state["prompt"], subject)
            out = {**out, "form": locked, "code": code, "notes": n + lock_notes}
    attempt = state.get("attempt", 0) + 1
    return {"code": out["code"], "form": out["form"], "form_notes": out["notes"], "attempt": attempt, "adapted": True,
            "review": None, "stuck": False, "detail_now": False, "detailed": state.get("detailed") or mode == "detail",
            "llm_calls": state.get("llm_calls", 0) + out["llm_calls"],
            "history": _log(state, step="adapt", mode=mode, attempt=attempt, parts=parts, form=out["form"],
                            notes=out["notes"], request=state.get("edit_request") if mode == "edit" else None,
                            recipe=recipe.get("name") if recipe else None)}


def plan_node(state: State) -> State:
    hints = _examples_text(state.get("examples") or [], full_code=False) or None
    if state.get("web_facts"):
        hints = (hints + "\n\n" if hints else "") + "Facts from a web search (may be noisy):\n" + state["web_facts"]
    out = make_plan(state["prompt"], model=state.get("planner_model") or state.get("model", DEV_MODEL), hints=hints,
                    subject=state.get("subject"))
    plan = out["plan"] if out["plan"] and out["plan"].get("parts") else None
    return {"plan": plan, "plan_text": plan_to_text(plan) if plan else None,
            "subject": subject_of(plan, state.get("subject")),
            "llm_calls": state.get("llm_calls", 0) + out["llm_calls"],
            "history": _log(state, step="plan", parts=len(plan["parts"]) if plan else 0,
                            plan_problems=out["problems"], snapped=out.get("snapped"),
                            subject=subject_of(plan, state.get("subject")))}


def edit_node(state: State) -> State:
    """Edit mode: change the existing plan instead of planning from scratch."""
    out = edit_plan(state["prompt"], state["base_plan"], state["edit_request"],
                    model=state.get("planner_model") or state.get("model", DEV_MODEL))
    plan = out["plan"]
    return {"plan": plan, "plan_text": plan_to_text(plan),
            "llm_calls": state.get("llm_calls", 0) + out["llm_calls"],
            "history": _log(state, step="edit", request=state["edit_request"], parts=len(plan["parts"]),
                            ops=out.get("ops"), plan_problems=out["problems"],
                            diff=plan_diff(state["base_plan"], plan))}


def _failure_signature(entry: dict) -> tuple:
    return (entry.get("executed"), tuple(sorted(entry.get("issues") or [])), tuple(entry.get("error") or []))


def _should_escalate(state: State) -> bool:
    """Same failure twice in a row -> the cheap Coder is stuck: use the strong model for this turn."""
    codes = [h for h in state.get("history", []) if h.get("step") == "code"]
    return len(codes) >= 2 and _failure_signature(codes[-1]) == _failure_signature(codes[-2])


def write_code(state: State) -> State:
    if state.get("code") and not state.get("attempt"):
        return {"attempt": 1}   # repair mode: caller supplied the first script
    if state.get("plan") and not state.get("code"):
        # Deterministic first draft (and after every replan): compile the plan, no LLM call.
        return {"code": compile_plan(state["plan"]), "attempt": state.get("attempt", 0) + 1, "review": None,
                "history": _log(state, step="compile", attempt=state.get("attempt", 0) + 1)}
    request = f"Create: {state['prompt']}"
    if state.get("plan_text"):
        request += ("\n\nFollow this part plan exactly. Create one object per part, named exactly as in "
                    "the plan (for lathe/tube parts make exactly the given helper call):\n" + state["plan_text"])
    if state.get("examples"):
        request += ("\n\nReference material from a library of TESTED Blender scripts. Reuse the techniques "
                    "(helpers, rotations, boolean cavity, placement maths) but build what is asked:\n\n"
                    + _examples_text(state["examples"], full_code=not state.get("code")))
    # Agents get the helper-function tools (box/lathe/tube); the single-shot baseline does not.
    messages = [{"role": "system", "content": SYSTEM_PROMPT + HELPERS_PROMPT}, {"role": "user", "content": request}]
    if state.get("code"):
        # Keep context short: only the last attempt + its feedback, not the whole history.
        messages += [{"role": "assistant", "content": f"```python\n{state['code']}\n```"},
                     {"role": "user", "content": _feedback(state)}]
    model = state.get("model", DEV_MODEL)
    escalated = state.get("allow_escalation", True) and _should_escalate(state)
    if escalated:
        model = state.get("escalation_model") or FINAL_MODEL
    reply = chat(messages, model=model)
    out = {"code": extract_code(reply), "attempt": state.get("attempt", 0) + 1,
           "llm_calls": state.get("llm_calls", 0) + 1, "review": None}
    if escalated:
        out["escalations"] = state.get("escalations", 0) + 1
        out["history"] = _log(state, step="escalate", attempt=out["attempt"], model=model)
    return out


def react_node(state: State) -> State:
    """Compiled script failed a check: the ReAct Coder repairs it (its own run_code loop, max 6 steps)."""
    r, v = state["result"], state["validation"]
    errors = [i for i in v["issues"] if i["severity"] == "error"]
    out = react_fix(_check_name(state), state.get("plan_text"), state.get("plan"), state["code"],
                    describe_failure(r, errors), r["objects"], model=state.get("model", DEV_MODEL),
                    escalation_model=(state.get("escalation_model") or FINAL_MODEL)
                    if state.get("allow_escalation", True) else None)
    new = {"code": out["code"], "attempt": state["attempt"] + 1, "review": None, "stuck": bool(out.get("stuck")),
           "llm_calls": state.get("llm_calls", 0) + out["llm_calls"],
           "escalations": state.get("escalations", 0) + int(out["escalated"])}
    if out["result"] is not None:   # the agent ran code at least once
        new["result"], new["validation"] = out["result"], out["validation"]
    res, val = new.get("result", r), new.get("validation", v)
    new["history"] = _log(state, step="react", attempt=new["attempt"], fixed=out["fixed"], steps=out["steps"],
                          stuck=bool(out.get("stuck")),
                          trace=out["trace"], executed=res["success"], valid=val["ok"], out_dir=res["out_dir"],
                          issues=[i["check"] for i in val["issues"] if i["severity"] == "error"])
    return new


def execute(state: State) -> State:
    return {"result": execute_script(state["code"], run_name=f"{state['prompt']}_try{state['attempt']}")}


def _check_name(state: State) -> str:
    """Request text for the validator's object-category rules (English name when known, e.g. for Turkish)."""
    name = (state.get("subject") or {}).get("english_name")
    return f"{name} ({state['prompt']})" if name else state["prompt"]


_TURNED = ("make_vessel", "make_turned_solid", "make_stemmed_vessel", "make_bottle", "make_bowl")


def _outline_object(state: State) -> bool:
    """Is this object defined by its front outline (a glass, a vase, a bottle)? In form mode only when the form
    builds it with a turned part: a chair got an outline from the reviewer once and then failed an outline
    check meant for glasses."""
    if not (state.get("subject") or {}).get("silhouette") or state.get("neural"):
        return False
    form = state.get("form")
    if form is None:
        return True
    return any(isinstance(c, dict) and c.get("fn") in _TURNED for c in form.get("calls") or [])


def _best_key(validation: dict | None, review: dict) -> tuple:
    """Which reviewed version to deliver: valid first, then the score, then the shape match (ties keep the
    earlier version)."""
    shape = review.get("shape") if isinstance(review.get("shape"), dict) else {}
    return (bool((validation or {}).get("ok")), review.get("score") or 0, (shape or {}).get("score") or 0.0)


def validate(state: State) -> State:
    r = state["result"]
    v = validate_scene(r["objects"], _check_name(state), plan=state.get("plan"))
    sil = (state.get("subject") or {}).get("silhouette")
    if sil and _outline_object(state) and r.get("success") and not state.get("plan"):   # outline objects only
        extra = silhouette_check((r.get("renders") or {}).get("front"), sil)
        if extra:
            v = {**v, "ok": False, "issues": v["issues"] + extra}
    return {"validation": v,
            "history": _log(state, step="code", attempt=state["attempt"], executed=r["success"],
                            valid=v["ok"], out_dir=r["out_dir"],
                            error=(r.get("error") or "").strip().splitlines()[-1:] or None,
                            issues=[i["check"] for i in v["issues"] if i["severity"] == "error"])}


def critic_node(state: State) -> State:
    renders = state["result"]["renders"]
    sub = state.get("subject") or {}
    try:       # objective: silhouette vs the real photos (front view for turned objects, else the photo view)
        shape = shape_score(renders.get("front") if _outline_object(state) else renders.get("photo"),
                            state.get("ref_images") or [])
    except Exception:  # noqa: BLE001 - a metric must never break a run
        shape = None
    rev = critique(renders, state["prompt"], state.get("plan_text"),
                   edit_request=state.get("edit_request"), before_renders=state.get("base_renders"),
                   subject=subject_of(state.get("plan"), state.get("subject")),
                   reference_images=state.get("ref_images"),
                   form_text=form_to_text(state.get("form")) if state.get("form") else None, shape=shape)
    rev["shape"] = shape
    best = state.get("best")
    extra = {}
    ref_sil = rev.get("reference_silhouette")
    subject = state.get("subject") or {}
    if (subject.get("silhouette") is not None or ref_sil) and not subject.get("silhouette_source")             and (state.get("form") is None or _outline_object({**state, "subject": {"silhouette": [1]}})):
        # (an outline MEASURED from photos is better than one an LLM reads from them: keep it)
        try:   # the outline read from real photos replaces the scout's guess as the silhouette target
            pts = [[float(h), float(w)] for h, w in ref_sil] if isinstance(ref_sil, list) and len(ref_sil) >= 3 else None
        except (TypeError, ValueError):
            pts = None
        if pts:
            extra["subject"] = {**subject, "silhouette": pts}
    rev_key = _best_key(state.get("validation"), rev)
    if rev.get("model") and (best is None or rev_key > _best_key(best.get("validation"), best["review"])):
        best = {"code": state["code"], "result": state["result"], "validation": state["validation"],
                "review": rev, "attempt": state["attempt"], "form": state.get("form")}
    if not rev.get("approved") and rev.get("form_changes"):
        extra["form_locks"] = merge_locks(state.get("form_locks"), rev["form_changes"])
    return {**extra, "review": rev, "critic_rounds": state.get("critic_rounds", 0) + 1, "best": best,
            "history": _log(state, step="critic", attempt=state["attempt"], approved=rev["approved"],
                            score=rev["score"], issues=rev["issues"], model=rev.get("model"),
                            skipped=rev.get("skipped"), identified_as=rev.get("identified_as"),
                            matches_request=rev.get("matches_request"), shape=shape,
                            form_changes=rev.get("form_changes"), missing_features=rev.get("missing_features"))}


def replan_node(state: State) -> State:
    review = state.get("review")
    if review and not review.get("approved"):
        issues = review["issues"]
    else:   # the ReAct Coder got stuck: the geometry checks contradict the plan, so fix the plan
        errors = [i for i in state["validation"]["issues"] if i["severity"] == "error"]
        issues = [f"Geometry check '{e['check']}': {e['message']}" for e in errors] or ["The model failed its checks."]
        issues.append("Make every part rest on / attach to what supports it, with consistent sizes and positions.")
    if state.get("edit_request"):     # keep the requested change while fixing the critic's issues
        issues = issues + [f"Keep the user's requested change applied: {state['edit_request']}"]
    out = revise_plan(state["prompt"], state["plan"], issues,
                      model=state.get("planner_model") or state.get("model", DEV_MODEL))
    plan = out["plan"] if out["plan"] and out["plan"].get("parts") else state["plan"]
    return {"plan": plan, "plan_text": plan_to_text(plan), "code": "", "stuck": False,   # recompile the new plan
            "llm_calls": state.get("llm_calls", 0) + out["llm_calls"],
            "history": _log(state, step="replan", parts=len(plan["parts"]), plan_problems=out["problems"])}


# ---------- routing ----------

def _can_retry(state: State) -> bool:
    return state["attempt"] < state.get("max_code_attempts", 4)


def _neural_spent(state: State) -> bool:
    """The generated-mesh path used all its tries: deliver the best version instead of switching technique."""
    return bool(state.get("neural")) and state.get("neural_tries", 0) >= MAX_NEURAL_TRIES


def after_validate(state: State) -> str:
    if not (state["result"]["success"] and state["validation"]["ok"]):
        if not _can_retry(state) or _neural_spent(state):
            return END
        errors = {i["check"] for i in state["validation"]["issues"] if i["severity"] == "error"}
        if state.get("adapted") and state["result"]["success"] and errors == {"silhouette"}:
            codes = [h for h in state.get("history") or [] if h.get("step") == "code"]
            if len(codes) >= 3 and all(h.get("issues") == ["silhouette"] for h in codes[-3:]) and                     state.get("use_critic") and state.get("critic_rounds", 0) < state.get("max_critic_rounds", 2):
                return "critic"  # the outline check keeps failing: let the critic judge it with the photos
            return "adapt"       # a wrong outline is a design problem: the 120B Adaptör reshapes it
        if state.get("use_form") and state.get("form") is not None:
            return "adapt"       # the form is fixed (the LLM sees the error / issues); no code-writing LLM
        # Planned (compiled) and adapted scripts are repaired by the ReAct Coder; the plain "coder" method
        # keeps the old loop.
        return "react" if state.get("plan") or state.get("adapted") else "write_code"
    if state.get("use_critic") and state.get("critic_rounds", 0) < state.get("max_critic_rounds", 2):
        return "critic"
    return END


def after_react(state: State) -> str:
    if not (state["result"]["success"] and state["validation"]["ok"]):
        # Stuck on the same failures: the plan itself is probably inconsistent -> let the Planner fix it.
        if state.get("stuck") and _can_retry(state):
            if state.get("adapted"):
                return "adapt"
            if state.get("plan"):
                return "replan"
        return END     # the agent already used its step budget
    if state.get("use_critic") and state.get("critic_rounds", 0) < state.get("max_critic_rounds", 2):
        return "critic"
    return END


def after_critic(state: State) -> str:
    rounds_left = state.get("critic_rounds", 0) < state.get("max_critic_rounds", 2)
    if state["review"]["approved"]:
        # Approved adapted asset: one detail pass (it is reviewed again; a worse version is dropped at the end).
        if state.get("adapted") and not state.get("detailed") and rounds_left and _can_retry(state):
            return "detail"
        return END
    # Only revise when a critic round is left, so the last version is always reviewed.
    if not _can_retry(state) or not rounds_left or _neural_spent(state):
        return END
    if state.get("adapted"):
        return "adapt"
    return "replan" if state.get("plan") else "write_code"


def _instrument(name: str, fn, timings: list[dict], on_event: Callable[[dict], None] | None):
    """Wrap a node: measure wall time and Groq usage, and report start/end to an optional listener (UI)."""
    def node(state: State) -> State:
        before, t0 = dict(USAGE), time.time()
        if on_event:
            on_event({"node": name, "phase": "start", "time": t0})
        try:
            out = fn(state)
        except Exception as e:
            if on_event:
                on_event({"node": name, "phase": "error", "error": f"{type(e).__name__}: {e}",
                          "seconds": round(time.time() - t0, 2)})
            raise
        entry = {"node": name, "seconds": round(time.time() - t0, 2),
                 "groq": {k: USAGE[k] - before[k] for k in USAGE}}
        timings.append(entry)
        if on_event:
            on_event({**entry, "phase": "end", "update": out})
        return out
    return node


def after_research(state: State) -> str:
    if state.get("use_form") and state.get("subject"):
        return "adapt"
    return "adapt" if state.get("parts") or state.get("reference") else "plan"


def build_graph(use_planner: bool, use_rag: bool = False, edit: bool = False, use_scout: bool = False,
                code_edit: bool = False,
                timings: list[dict] | None = None, on_event: Callable[[dict], None] | None = None):
    g = StateGraph(State)
    timings = [] if timings is None else timings

    def add(name, fn):   # every node is timed (and reported to on_event, if given)
        g.add_node(name, _instrument(name, fn, timings, on_event))

    add("write_code", write_code)
    add("execute", execute)
    add("validate", validate)
    add("critic", critic_node)
    first = "plan" if use_planner else "write_code"
    adapting = use_scout or code_edit
    if code_edit:                     # edit an adapted run: change its script directly
        use_rag, use_scout, first = False, False, "adapt"
    elif edit:                        # edit mode: start from the existing plan, no retrieval
        use_planner, use_rag, use_scout, first = True, False, False, "edit"
        add("edit", edit_node)
        g.add_edge("edit", "write_code")
    if adapting:
        add("adapt", adapt_node)
        g.add_edge("adapt", "execute")
    if use_rag:
        add("retrieve", retrieve_node)
        g.set_entry_point("retrieve")
        if use_scout:
            add("scout", scout_node)
            add("research", research_node)
            g.add_edge("retrieve", "research")
            g.add_edge("research", "scout")
            g.add_conditional_edges("scout", after_research, {"adapt": "adapt", "plan": first})
        else:
            g.add_edge("retrieve", first)
    else:
        g.set_entry_point(first)
    if use_planner:
        add("plan", plan_node)
        g.add_edge("plan", "write_code")
        add("replan", replan_node)
        g.add_edge("replan", "write_code")
    g.add_edge("write_code", "execute")
    g.add_edge("execute", "validate")
    add("react", react_node)
    g.add_conditional_edges("validate", after_validate,
                            {"write_code": "write_code", "react": "react", "critic": "critic", END: END,
                             **({"adapt": "adapt"} if adapting else {})})
    extra = {**({"replan": "replan"} if use_planner else {}), **({"adapt": "adapt"} if adapting else {})}
    if adapting:
        add("detail", lambda state: {"detail_now": True})
        g.add_edge("detail", "adapt")
        routes_detail = {"detail": "detail"}
    else:
        routes_detail = {}
    g.add_conditional_edges("react", after_react, {"critic": "critic", END: END, **extra})
    routes = {"write_code": "write_code", END: END, **extra, **routes_detail}
    g.add_conditional_edges("critic", after_critic, routes)
    return g.compile()


def run_pipeline(prompt: str, model: str = DEV_MODEL, use_planner: bool = True, use_critic: bool = True,
                 planner_model: str | None = FINAL_MODEL,
                 use_rag: bool = True,
                 max_code_attempts: int = 6, max_critic_rounds: int = 3,
                 initial_code: str | None = None, method: str | None = None,
                 initial_plan: dict | None = None, edit_request: str | None = None,
                 initial_renders: dict | None = None,
                 on_event: Callable[[dict], None] | None = None,
                 use_scout: bool | None = None, use_web: bool = True, subject: dict | None = None,
                 beauty: bool = True, use_parts: bool = True, use_form: bool = True,
                 initial_form: dict | None = None, use_recipes: bool = True, use_neural: bool = True) -> dict:
    """Run the agent pipeline; returns the final attempt's execute result plus metadata.

    Edit mode (initial_plan + edit_request): the Planner changes the existing plan, then the usual
    compile -> execute -> validate -> (ReAct) -> critic loop runs on it.
    on_event (optional, used by the UI) gets {"node", "phase": start/end/error, "seconds", "groq"} per node;
    the same per-node timings are saved in result["timings"].
    """
    edit = bool(initial_plan and edit_request)
    code_edit = bool(edit_request and initial_code and not initial_plan)
    # Scout + adapt-from-example is part of the full system (it needs the library, i.e. RAG).
    use_scout = (use_rag and use_planner and not edit and not code_edit) if use_scout is None else use_scout
    state: State = {"prompt": prompt, "model": model, "use_planner": use_planner,
                    "use_critic": use_critic, "use_rag": use_rag, "planner_model": planner_model, "max_code_attempts": max_code_attempts,
                    "max_critic_rounds": max_critic_rounds, "use_scout": use_scout, "use_web": use_web,
                    "use_parts": use_parts, "use_form": use_form, "use_recipes": use_recipes,
                    "use_neural": use_neural}
    if initial_form:                  # edit a form run: the change is made in its form
        state["form"] = initial_form
    if subject:
        state["subject"] = subject
    if initial_code:
        state["code"] = initial_code
    if code_edit:
        state.update(edit_request=edit_request, base_renders=initial_renders, code_edit=True, attempt=0)
    if edit:
        state.update(edit_request=edit_request, base_plan=initial_plan, base_renders=initial_renders)
    timings: list[dict] = []
    final = build_graph(use_planner, use_rag, edit=edit, use_scout=use_scout, code_edit=code_edit, timings=timings,
                        on_event=on_event).invoke(state, {"recursion_limit": 60})
    best = final.get("best")
    final_ok = bool(final["result"].get("success") and final["validation"].get("ok"))
    if best and best["attempt"] != final.get("attempt") and (
            not final.get("review") or not final_ok
            or _best_key(final["validation"], final["review"]) < _best_key(best["validation"], best["review"])):
        # the last change made it worse (e.g. the detail pass): deliver the best reviewed version instead
        final = {**final, "result": best["result"], "validation": best["validation"], "review": best["review"],
                 "code": best["code"], "form": best.get("form") or final.get("form")}
        final["history"] = final["history"] + [{"step": "keep_best", "attempt": best["attempt"],
                                                 "score": best["review"]["score"]}]
    result = dict(final["result"])
    if beauty and result.get("success") and result.get("blend_path"):
        b = render_beauty(result["blend_path"])
        if b:
            result["renders"] = {**(result.get("renders") or {}), "beauty": b}
    result.update({
        "prompt": prompt, "model": model, "planner_model": planner_model if use_planner else None,
        "method": method or ("edit" if edit or code_edit else "full" if use_planner and use_critic else "coder"),
        "edit_request": edit_request if edit or code_edit else None,
        "plan_diff": plan_diff(initial_plan, final["plan"]) if edit and final.get("plan") else None,
        "plan": final.get("plan"), "examples": [e["id"] for e in final.get("examples") or []],
        "validation": final["validation"], "review": final.get("review"),
        "attempts": final["attempt"], "escalations": final.get("escalations", 0), "critic_rounds": final.get("critic_rounds", 0),
        "llm_calls": final.get("llm_calls", 0), "history": final["history"], "timings": timings,
        "subject": final.get("subject"), "reference": final.get("reference"), "adapted": bool(final.get("adapted")),
        "parts": final.get("parts") or [], "form": final.get("form"), "form_notes": final.get("form_notes"),
        "web_facts": final.get("web_facts"), "ref_images": final.get("ref_images"), "neural": final.get("neural"),
    })
    if use_recipes and use_form and result.get("success") and final["validation"].get("ok") and not edit_request:
        try:       # self-growing library: an approved form becomes a recipe for similar requests
            saved = save_recipe(prompt, final.get("subject") or {}, final.get("form"), final.get("review") or {},
                                result.get("out_dir"))
            result["recipe_saved"] = str(saved) if saved else None
        except Exception:  # noqa: BLE001 - the library must never break a run
            result["recipe_saved"] = None
    with open(f"{result['out_dir']}/result.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    return result

"""ReAct Coder: an error-fixing agent that runs only when the compiled script fails a check.

Loop (max MAX_STEPS model calls, Groq native tool calling):
    think -> call one tool -> observe -> ...  until run_code passes (Blender + validator)
Tools:
    run_code(code)          run a COMPLETE script in Blender, then the geometry validator
    search_examples(query)  RAG over the tested example library (knowledge/)
    inspect_scene(names)    real bounding boxes of objects from the latest run

Small context on purpose (free-tier token limit): every step is a fresh prompt with only
instructions, task, latest code and latest tool result; older steps are one-line summaries.
"""

from __future__ import annotations

import json

from groq import BadRequestError

from blendagent.codegen import HELPERS_PROMPT, SYSTEM_PROMPT
from blendagent.llm import DEV_MODEL, FINAL_MODEL, chat_tools
from blendagent.rag.store import retrieve
from blendagent.tools.executor import execute_script
from blendagent.tools.validator import validate_scene

MAX_STEPS = 6
ERROR_CHARS = 500

TOOLS = [
    {"type": "function", "function": {
        "name": "run_code",
        "description": "Run a COMPLETE Blender Python script (not a diff) in a fresh scene, then run the geometry "
                       "checks. Returns OK, or the error / failed checks and the problem objects' real boxes.",
        "parameters": {"type": "object", "properties": {
            "code": {"type": "string", "description": "The full corrected script."}}, "required": ["code"]}}},
    {"type": "function", "function": {
        "name": "search_examples",
        "description": "Search a library of TESTED Blender scripts. Returns the best example's title, notes and code. "
                       "Use it when you do not know how to build a shape or fix a bpy error.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "What you need, e.g. 'mug handle torus rotation'."}},
            "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "inspect_scene",
        "description": "Real bounding boxes (metres) of objects from the latest run_code. Empty names = all objects.",
        "parameters": {"type": "object", "properties": {
            "names": {"type": "array", "items": {"type": "string"}}}, "required": []}}},
]

INSTRUCTIONS = """You are the repair agent of a text-to-3D system. A Blender script was generated from a part
plan, but it fails. Fix it with the tools. Work step by step: read the latest tool result, decide what is wrong,
then call ONE tool. Prefer run_code with a COMPLETE corrected script; use search_examples or inspect_scene only
when you need information. Change only what is broken; keep part names and the plan's sizes.
You are done as soon as run_code returns OK."""


def _trunc(text: str, n: int = ERROR_CHARS) -> str:
    text = (text or "").strip()
    return text if len(text) <= n else "..." + text[-n:]


def _row(o: dict) -> str:
    return f"{o['name']} | {o['dimensions']} | {o['bbox_min']} | {o['bbox_max']}"


def _table(objects: list[dict]) -> str:
    rows = [_row(o) for o in objects if "bbox_min" in o]
    return "name | dimensions | bbox_min | bbox_max\n" + "\n".join(rows) if rows else "(no objects)"


def _problem_objects(objects: list[dict], errors: list[dict]) -> list[dict]:
    text = " ".join(e["message"] for e in errors)
    return [o for o in objects if o.get("name") and o["name"] in text]


def check(code: str, prompt: str, plan: dict | None, run_name: str) -> tuple[dict, dict, list[dict]]:
    """Execute + validate. Returns (result, validation, error issues)."""
    r = execute_script(code, run_name=run_name)
    v = validate_scene(r["objects"], prompt, plan=plan)
    errors = [i for i in v["issues"] if i["severity"] == "error"]
    return r, v, errors


def describe_failure(r: dict, errors: list[dict]) -> str:
    """Compact failure text: truncated traceback, or failed checks + only the problem objects."""
    if not r["success"]:
        return "CRASH:\n" + _trunc(r.get("error"))
    lines = ["Geometry checks failed:"] + [f"- [{e['check']}] {e['message']}" for e in errors]
    probs = _problem_objects(r["objects"], errors)
    if probs:
        lines.append("Problem objects (real boxes):\n" + _table(probs))
    return _trunc("\n".join(lines), 1500)


def _summary(step: int, name: str, args: dict, outcome: str) -> str:
    if name == "run_code":
        return f"step {step}: run_code -> {outcome}"
    if name == "search_examples":
        return f"step {step}: search_examples('{args.get('query', '')}') -> {outcome}"
    return f"step {step}: {name} -> {outcome}"


def react_fix(prompt: str, plan_text: str | None, plan: dict | None, code: str, failure: str,
              objects: list[dict], model: str = DEV_MODEL, escalation_model: str = FINAL_MODEL,
              max_steps: int = MAX_STEPS, run_name: str | None = None) -> dict:
    """Repair `code` (which produced `failure`). Returns
    {fixed, code, result, validation, steps, llm_calls, trace, escalated}."""
    run_name = run_name or prompt
    task = f"Create: {prompt}" + (f"\n\nPart plan:\n{plan_text}" if plan_text else "")
    latest = f"Initial check of the current code:\n{failure}"
    summaries: list[str] = []
    trace: list[dict] = []
    best = {"code": code, "result": None, "validation": None}
    last_fail, repeats, escalated = failure, 0, False
    seen: dict[tuple, int] = {}   # how often each set of failed checks came back (also when alternating)

    for step in range(1, max_steps + 1):
        use_model = escalation_model if repeats >= 1 and escalation_model else model
        escalated = escalated or use_model != model
        user = "\n\n".join(filter(None, [
            "TASK:\n" + task,
            "EARLIER STEPS:\n" + "\n".join(summaries) if summaries else "",
            f"CURRENT CODE:\n```python\n{best['code']}\n```",
            "LATEST TOOL RESULT:\n" + latest,
            f"Step {step} of {max_steps}. Call one tool.",
        ]))
        messages = [{"role": "system", "content": INSTRUCTIONS + "\n\n" + SYSTEM_PROMPT + HELPERS_PROMPT},
                    {"role": "user", "content": user}]
        try:
            msg = chat_tools(messages, TOOLS, model=use_model)
        except BadRequestError as e:   # Groq rejects malformed tool calls (tool_use_failed)
            latest = "Your last tool call was malformed. Call exactly one tool with valid JSON arguments."
            summaries.append(f"step {step}: malformed tool call")
            trace.append({"step": step, "model": use_model, "tool": None, "error": _trunc(str(e), 200)})
            continue
        call = (msg.tool_calls or [None])[0] if msg else None
        if call is None:
            latest = "You did not call a tool. Call exactly one tool."
            summaries.append(f"step {step}: no tool call")
            trace.append({"step": step, "model": use_model, "tool": None})
            continue
        name = call.function.name
        try:
            args = json.loads(call.function.arguments or "{}")
        except json.JSONDecodeError:
            args = {}
        entry = {"step": step, "model": use_model, "tool": name}

        if name == "run_code" and args.get("code"):
            new_code = args["code"]
            r, v, errors = check(new_code, prompt, plan, f"{run_name}_react{step}")
            best = {"code": new_code, "result": r, "validation": v}
            if r["success"] and v["ok"]:
                entry["outcome"] = "OK"
                trace.append(entry)
                return {"fixed": True, "code": new_code, "result": r, "validation": v, "steps": step,
                        "llm_calls": step, "trace": trace, "escalated": escalated}
            fail = describe_failure(r, errors)
            sig = ("crash",) if not r["success"] else tuple(sorted({e["check"] for e in errors}))
            seen[sig] = seen.get(sig, 0) + 1
            # Escalate when a failure repeats, also when two failures alternate (A, B, A).
            repeats = repeats + 1 if (fail == last_fail or seen[sig] >= 2) else 0
            last_fail, latest, objects = fail, fail, r["objects"]
            outcome = ("crash: " + (r.get("error") or "").strip().splitlines()[-1][:120]) if not r["success"] \
                else "checks failed: " + ", ".join(sig)
            if r["success"] and (seen[sig] >= 3 or (escalated and seen[sig] >= 2 and step >= 4)):
                # Even the strong model keeps landing on the same geometry failures: the plan itself is
                # likely inconsistent (e.g. a part placed where its supports cannot hold it). Stop; replan.
                entry["outcome"] = outcome + " (stuck)"
                trace.append(entry)
                return {"fixed": False, "code": best["code"], "result": best["result"],
                        "validation": best["validation"], "steps": step, "llm_calls": step, "trace": trace,
                        "escalated": escalated, "stuck": True}
        elif name == "search_examples":
            hits = retrieve(args.get("query") or prompt, k=1)
            if hits:
                h = hits[0]
                latest = f"Example '{h['title']}' (tested):\nNOTES: {h['notes']}\n```python\n{h['code']}\n```"
                outcome = f"found {h['id']}"
            else:
                latest, outcome = "No relevant example found.", "nothing found"
        elif name == "inspect_scene":
            names = args.get("names") or []
            objs = [o for o in objects if not names or o.get("name") in names]
            latest, outcome = "Scene objects:\n" + _table(objs), f"{len(objs)} objects"
        else:
            latest, outcome = f"Unknown tool or missing arguments: {name}.", "bad call"
        entry["outcome"] = outcome
        trace.append(entry)
        summaries.append(_summary(step, name, args, outcome))

    return {"fixed": False, "code": best["code"], "result": best["result"], "validation": best["validation"],
            "steps": max_steps, "llm_calls": max_steps, "trace": trace, "escalated": escalated,
            # out of steps on geometry failures (code runs): the plan may be the problem -> replan
            "stuck": bool(best["result"] and best["result"]["success"])}

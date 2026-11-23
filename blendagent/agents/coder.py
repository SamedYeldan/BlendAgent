"""Coder agent with a self-correction loop, built as a LangGraph graph.

    write_code -> execute -> validate --ok--> END
        ^                       |
        +------ feedback -------+   (until max_attempts)

Feedback to the LLM = Python traceback (if the script crashed) and/or the
geometry validator's errors, plus a compact table of every object's bbox so
the model can see *where* things ended up.
"""

from __future__ import annotations

import json
from typing import TypedDict

from langgraph.graph import END, StateGraph

from blendagent.codegen import SYSTEM_PROMPT, extract_code
from blendagent.llm import DEV_MODEL, chat
from blendagent.tools.executor import execute_script
from blendagent.tools.validator import format_issues, validate_scene


class CoderState(TypedDict, total=False):
    prompt: str
    model: str
    max_attempts: int
    attempt: int
    code: str
    result: dict
    validation: dict
    history: list[dict]   # one entry per attempt, for the benchmark/report


def _scene_table(objects: list[dict]) -> str:
    rows = ["name | dimensions (x,y,z) | bbox_min (x,y,z) | bbox_max (x,y,z)"]
    for o in objects:
        if "bbox_min" in o:
            rows.append(f"{o['name']} | {o['dimensions']} | {o['bbox_min']} | {o['bbox_max']}")
    return "\n".join(rows)


def _feedback(state: CoderState) -> str:
    r, v = state["result"], state["validation"]
    parts = [f"Your previous script (attempt {state['attempt']}) has problems. Fix them and "
             "return the COMPLETE corrected script."]
    if not r["success"]:
        parts.append("It crashed with this error:\n" + (r.get("error") or "").strip()[-1500:])
    issues = [i for i in v["issues"] if i["severity"] == "error"] if r["success"] else []
    if issues:
        parts.append("Geometry check errors:\n" + format_issues({"issues": issues}))
    if r.get("objects"):
        parts.append("Objects as they ended up in the scene (metres):\n" + _scene_table(r["objects"]))
    return "\n\n".join(parts)


def write_code(state: CoderState) -> CoderState:
    if state.get("code") and not state.get("attempt"):
        # Repair mode: caller supplied a first script (e.g. a failed baseline) -> run it as-is.
        return {"attempt": 1}
    messages = [{"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Create: {state['prompt']}"}]
    if state.get("code"):
        # Keep context short: only the last attempt + its feedback, not the whole history.
        messages += [{"role": "assistant", "content": f"```python\n{state['code']}\n```"},
                     {"role": "user", "content": _feedback(state)}]
    reply = chat(messages, model=state.get("model", DEV_MODEL))
    return {"code": extract_code(reply), "attempt": state.get("attempt", 0) + 1}


def execute(state: CoderState) -> CoderState:
    result = execute_script(state["code"], run_name=f"agent_{state['prompt']}_try{state['attempt']}")
    return {"result": result}


def validate(state: CoderState) -> CoderState:
    r = state["result"]
    v = validate_scene(r["objects"], state["prompt"])
    entry = {"attempt": state["attempt"], "executed": r["success"], "valid": v["ok"],
             "error": (r.get("error") or "").strip().splitlines()[-1:] or None,
             "issues": [i["check"] for i in v["issues"] if i["severity"] == "error"],
             "out_dir": r["out_dir"]}
    return {"validation": v, "history": state.get("history", []) + [entry]}


def route(state: CoderState) -> str:
    done = state["result"]["success"] and state["validation"]["ok"]
    if done or state["attempt"] >= state.get("max_attempts", 3):
        return END
    return "write_code"


def build_graph():
    g = StateGraph(CoderState)
    g.add_node("write_code", write_code)
    g.add_node("execute", execute)
    g.add_node("validate", validate)
    g.set_entry_point("write_code")
    g.add_edge("write_code", "execute")
    g.add_edge("execute", "validate")
    g.add_conditional_edges("validate", route, {"write_code": "write_code", END: END})
    return g.compile()


def run_coder(prompt: str, model: str = DEV_MODEL, max_attempts: int = 3,
              initial_code: str | None = None) -> dict:
    """Run the self-correcting coder. Returns the final attempt's result + history.

    initial_code: optional script to use as attempt 1 instead of asking the LLM
    (used to test the repair loop on a known-broken script).
    """
    state = {"prompt": prompt, "model": model, "max_attempts": max_attempts}
    if initial_code:
        state["code"] = initial_code
    final = build_graph().invoke(state)
    result = dict(final["result"])
    result.update({"prompt": prompt, "model": model, "method": "agent",
                   "validation": final["validation"], "attempts": final["attempt"],
                   "llm_calls": final["attempt"] - (1 if initial_code else 0), "history": final["history"]})
    with open(f"{result['out_dir']}/result.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    return result

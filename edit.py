r"""Edit an object the pipeline already made (human-in-the-loop refinement).

    .venv\Scripts\python.exe edit.py outputs\<run folder> "masayı uzat"

The Planner changes the existing plan (only what was asked), then the usual
compile -> execute -> validate -> ReAct -> critic loop runs on the edited plan.
Every edit is a new version folder; result.json keeps "parent", "version" and
"edit_history", so edits can be chained (run edit.py on the new folder) or undone
(run it again on an older folder).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from blendagent.agents.pipeline import run_pipeline
from blendagent.llm import USAGE, reset_usage


def load_result(path: str) -> dict:
    p = Path(path)
    p = p / "result.json" if p.is_dir() else p
    if not p.exists():
        raise SystemExit(f"No result.json in {path}")
    data = json.loads(p.read_text(encoding="utf-8"))
    data["_path"] = str(p.parent)
    script = p.parent / "script.py"
    data["_script"] = script.read_text(encoding="utf-8") if script.exists() else None
    if not data.get("plan") and not data["_script"]:
        raise SystemExit(f"{p} has neither a plan nor a script to edit")
    return data


def run_edit(source: str, request: str, no_critic: bool = False, on_event=None) -> dict:
    base = load_result(source)
    reset_usage()
    # Planned runs: the Planner edits the plan (ops). Adapted runs (no plan): the script itself is changed.
    code_edit = not base.get("plan")
    result = run_pipeline(base["prompt"], use_critic=not no_critic, initial_plan=base.get("plan"),
                          initial_code=base["_script"] if code_edit else None, subject=base.get("subject"),
                          edit_request=request, initial_renders=base.get("renders"), on_event=on_event,
                          initial_form=base.get("form"), ref_images=base.get("ref_images"),
                          **({"model": base["model"]} if base.get("model") else {}),
                          **({"planner_model": base["planner_model"]} if base.get("planner_model") else {}))
    result.update(parent=base["_path"], version=base.get("version", 1) + 1,
                  edit_history=(base.get("edit_history") or []) + [request], groq_usage=dict(USAGE))
    with open(f"{result['out_dir']}/result.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="run folder (or its result.json) to edit")
    ap.add_argument("request", help='the change, e.g. "make the table longer" / "masayı uzat"')
    ap.add_argument("--no-critic", action="store_true", help="skip the Gemini critic")
    args = ap.parse_args()
    r = run_edit(args.source, args.request, args.no_critic)
    d = r.get("plan_diff") or {}
    print(f"v{r['version']}: {r['out_dir']}")
    print(f"  ok={r.get('success')} valid={r['validation']['ok']} attempts={r['attempts']} "
          f"critic={(r.get('review') or {}).get('score')}")
    print(f"  changed={d.get('changed')} added={d.get('added')} removed={d.get('removed')}")
    print(f"  Groq: {r['groq_usage']}")


if __name__ == "__main__":
    main()

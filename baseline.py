"""Single-shot baseline: prompt -> LLM writes bpy code once -> run it in Blender.

Usage:
    python baseline.py "a table"
    python baseline.py "a table" "a mug" "a chair" --model openai/gpt-oss-120b
"""

from __future__ import annotations

import argparse
import json

from blendagent.codegen import SYSTEM_PROMPT, extract_code
from blendagent.llm import DEV_MODEL, chat
from blendagent.tools.executor import execute_script
from blendagent.tools.validator import validate_scene


def run_baseline(prompt: str, model: str = DEV_MODEL) -> dict:
    reply = chat([
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Create: {prompt}"},
    ], model=model)
    code = extract_code(reply)
    result = execute_script(code, run_name=f"baseline_{prompt}")
    # Validation is only measured here, never fed back: that is what makes it a baseline.
    result["validation"] = validate_scene(result["objects"], prompt)
    result.update({"prompt": prompt, "model": model, "method": "baseline", "llm_calls": 1})
    with open(f"{result['out_dir']}/result.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompts", nargs="+")
    ap.add_argument("--model", default=DEV_MODEL)
    args = ap.parse_args()

    for p in args.prompts:
        r = run_baseline(p, args.model)
        status = "PASS" if r["success"] else "FAIL"
        geo = "valid" if r["validation"]["ok"] else "INVALID"
        print(f"[{status}/{geo}] {p}  ({len(r['objects'])} objects, {r['seconds']}s)  -> {r['out_dir']}")
        if r["error"]:
            print("   " + r["error"].strip().splitlines()[-1])


if __name__ == "__main__":
    main()

"""Single-shot baseline: prompt -> LLM writes bpy code once -> run it in Blender.

Usage:
    python baseline.py "a table"
    python baseline.py "a table" "a mug" "a chair" --model openai/gpt-oss-120b
"""

from __future__ import annotations

import argparse
import json
import re

from blendagent.llm import DEV_MODEL, chat
from blendagent.tools.executor import execute_script

SYSTEM_PROMPT = """You are an expert Blender Python (bpy) programmer.
Write ONE complete Python script for Blender 5.x that builds the requested 3D object.
Rules:
- The scene starts empty. Do not add cameras or lights.
- Use only bpy and mathutils (and math). Units are meters; Z is up; the object rests on the floor (z=0).
- Use realistic real-world dimensions.
- Give every object a descriptive name.
- Return only the code in a single ```python block, no explanation."""


def extract_code(text: str) -> str:
    # Closing fence is optional: a long reply can be cut off before it.
    m = re.search(r"```(?:python)?[ \t]*\n(.*?)(?:```|\Z)", text, re.DOTALL)
    return (m.group(1) if m else text).strip()


def run_baseline(prompt: str, model: str = DEV_MODEL) -> dict:
    reply = chat([
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Create: {prompt}"},
    ], model=model)
    code = extract_code(reply)
    result = execute_script(code, run_name=f"baseline_{prompt}")
    result.update({"prompt": prompt, "model": model, "method": "baseline"})
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompts", nargs="+")
    ap.add_argument("--model", default=DEV_MODEL)
    args = ap.parse_args()

    for p in args.prompts:
        r = run_baseline(p, args.model)
        status = "PASS" if r["success"] else "FAIL"
        print(f"[{status}] {p}  ({len(r['objects'])} objects, {r['seconds']}s)  -> {r['out_dir']}")
        if r["error"]:
            print("   " + r["error"].strip().splitlines()[-1])
        with open(f"{r['out_dir']}/result.json", "w", encoding="utf-8") as f:
            json.dump(r, f, indent=2)


if __name__ == "__main__":
    main()

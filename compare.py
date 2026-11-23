"""Run baseline and self-correcting agent on the same prompts and print a table.

Usage:
    python compare.py "a table" "a mug" "a chair"
    python compare.py "a chair" --only agent
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

from baseline import run_baseline
from blendagent.agents.coder import run_coder
from blendagent.llm import DEV_MODEL


def row(r: dict) -> str:
    v = r["validation"]
    errors = ", ".join(i["check"] for i in v["issues"] if i["severity"] == "error") or "-"
    return (f"| {r['prompt']} | {r['method']} | {'yes' if r['success'] else 'no'} | "
            f"{'yes' if v['ok'] and r['success'] else 'no'} | {r['llm_calls']} | {errors} | "
            f"{Path(r['out_dir']).name} |")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompts", nargs="+")
    ap.add_argument("--model", default=DEV_MODEL)
    ap.add_argument("--max-attempts", type=int, default=3)
    ap.add_argument("--only", choices=["baseline", "agent"])
    args = ap.parse_args()

    results = []
    for p in args.prompts:
        if args.only != "agent":
            results.append(run_baseline(p, args.model))
            print(row(results[-1]), flush=True)
        if args.only != "baseline":
            results.append(run_coder(p, args.model, args.max_attempts))
            print(row(results[-1]), flush=True)
            for h in results[-1]["history"]:
                print(f"    try {h['attempt']}: executed={h['executed']} valid={h['valid']} "
                      f"issues={h['issues']} error={h['error']}")

    lines = ["| prompt | method | runs | valid geometry | LLM calls | remaining errors | output |",
             "|---|---|---|---|---|---|---|"] + [row(r) for r in results]
    out = Path("outputs") / f"compare_{datetime.now():%Y%m%d_%H%M%S}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "table.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("\n" + "\n".join(lines))
    print(f"\nSaved to {out}")


if __name__ == "__main__":
    main()

"""Benchmark: baseline vs self-correcting coder vs full system on the same prompts.

Usage:
    python compare.py "a table" "a mug" "a chair" "a bookshelf with books"
    python compare.py "a chair" --methods full
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

from baseline import run_baseline
from blendagent.agents.critic import critique
from blendagent.agents.pipeline import run_pipeline
from blendagent.llm import DEV_MODEL

METHODS = ["baseline", "coder", "full_norag", "full"]


def run(method: str, prompt: str, model: str) -> dict:
    if method == "baseline":
        r = run_baseline(prompt, model)
    elif method == "coder":
        r = run_pipeline(prompt, model, use_planner=False, use_critic=False, use_rag=False,
                         max_code_attempts=3, method="coder")
    else:   # "full" = planner + coder + validator + critic + RAG; "full_norag" = same without RAG
        r = run_pipeline(prompt, model, use_planner=True, use_critic=True, use_rag=(method == "full"),
                         max_code_attempts=4, max_critic_rounds=2, method=method,
                         use_recipes=False)          # fair benchmark: no approved forms from earlier runs
    # Neutral judge: the same critic call (no plan shown) on every method's final result.
    # This is only a measurement; it is never fed back.
    r["judge"] = critique(r["renders"], prompt) if r.get("renders") else None
    return r


def row(r: dict) -> str:
    v = r["validation"]
    checks = [i["check"] for i in v["issues"] if i["severity"] == "error"]
    errors = ", ".join(f"{c} x{checks.count(c)}" if checks.count(c) > 1 else c
                       for c in dict.fromkeys(checks)) or "-"
    rev = r.get("judge")
    critic = "no render" if not rev else (f"{'ok' if rev['approved'] else 'rejected'} {rev['score']}/10"
                                          if rev.get("model") else "unavailable")
    return (f"| {r['prompt']} | {r['method']} | {'yes' if r['success'] else 'no'} | "
            f"{'yes' if v['ok'] and r['success'] else 'no'} | {critic} | {r['llm_calls']} | "
            f"{errors} | {Path(r['out_dir']).name} |")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompts", nargs="+")
    ap.add_argument("--model", default=DEV_MODEL)
    ap.add_argument("--methods", nargs="+", choices=METHODS, default=METHODS)

    args = ap.parse_args()

    results = []
    for p in args.prompts:
        for m in args.methods:
            r = run(m, p, args.model)
            results.append(r)
            print(row(r), flush=True)
            for h in r.get("history", []):
                print("    ", {k: v for k, v in h.items() if k != "out_dir"}, flush=True)

    lines = ["| prompt | method | runs | valid geometry | judge (Gemini) | Groq calls | remaining errors | output |",
             "|---|---|---|---|---|---|---|---|"] + [row(r) for r in results]
    out = Path("outputs") / f"compare_{datetime.now():%Y%m%d_%H%M%S}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "table.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("\n" + "\n".join(lines))
    print(f"\nSaved to {out}")


if __name__ == "__main__":
    main()

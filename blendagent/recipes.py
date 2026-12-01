"""Self-growing library: every APPROVED form (critic score >= 8, geometry valid) is saved as a recipe, and a later
request for a similar object starts from it instead of an empty form.

    library/recipes/<slug>.json = {name, prompt, features, size, form, score, shape, run, saved}

Held-out benchmark objects are never saved (they must stay unseen), and the benchmark (compare.py) does not read
recipes, so its results are not helped by earlier runs. Plain Python, no Blender, no LLM.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECIPES = ROOT / "library" / "recipes"
HELD_OUT = ("vase", "stool", "tea glass", "teaglass", "cactus", "mailbox", "mail box")
_STOP = {"a", "an", "the", "with", "and", "of", "for", "in", "on", "style", "small", "large", "big", "modern"}


def _words(text: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"[a-z]+", (text or "").lower()) if w not in _STOP and len(w) > 1}


def is_held_out(*texts: str) -> bool:
    t = " ".join(texts).lower()
    return any(h in t for h in HELD_OUT)


def save_recipe(prompt: str, subject: dict, form: dict, review: dict, run_dir: str | None = None) -> Path | None:
    """Save an approved form. Returns the file, or None when it is not saved (not approved / held out / no form)."""
    name = (subject or {}).get("english_name") or prompt
    if not form or not form.get("calls") or not (review or {}).get("approved") or is_held_out(prompt, name):
        return None
    RECIPES.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:50] or "asset"
    path = RECIPES / f"{slug}.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    if old and (old.get("score") or 0) > (review.get("score") or 0):
        return None                                   # keep the better recipe
    data = {"name": name, "prompt": prompt, "features": subject.get("features") or [], "size": subject.get("size"),
            "form": {"calls": form["calls"], "script": form.get("script")}, "score": review.get("score"),
            "shape": (review.get("shape") or {}).get("score") if isinstance(review.get("shape"), dict) else None,
            "run": Path(run_dir).name if run_dir else None, "saved": time.strftime("%Y-%m-%d %H:%M")}
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    return path


def all_recipes() -> list[dict]:
    out = []
    for p in sorted(RECIPES.glob("*.json")):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return out


def find_recipe(subject: dict | None, prompt: str = "", min_overlap: float = 0.5) -> dict | None:
    """The approved recipe whose object name is most like this one (word overlap of the English names), or None."""
    want = _words((subject or {}).get("english_name") or prompt)
    if not want or is_held_out(prompt, (subject or {}).get("english_name") or ""):
        return None
    best, best_key = None, (0.0, 0)
    for r in all_recipes():
        have = _words(r.get("name", ""))
        if not have:
            continue
        overlap = len(want & have) / len(want | have)
        key = (overlap, r.get("score") or 0)
        if overlap >= min_overlap and key > best_key:
            best, best_key = r, key
    return best

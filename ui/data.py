"""Reading saved runs, benchmarks and the RAG library from disk (no Groq, no network)."""

from __future__ import annotations

import base64
import io
import json
import re
from datetime import datetime
from pathlib import Path

import streamlit as st
from PIL import Image, ImageChops, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
LIB_OUT = OUTPUTS / "_library"
KNOWLEDGE = ROOT / "knowledge"
VIEWS = ["iso", "front", "side", "top"]
VIEW_LABELS = {"iso": "3/4 görünüm", "front": "Ön", "side": "Yan", "top": "Üst", "beauty": "Vitrin"}


# ---------- runs ----------

def _stamp(folder: str) -> datetime | None:
    m = re.match(r"(\d{8}_\d{6})", folder)
    return datetime.strptime(m.group(1), "%Y%m%d_%H%M%S") if m else None


def _local(p: str | None, run_dir: Path) -> str | None:
    """Saved paths are absolute; fall back to the file of the same name in the run folder."""
    if not p:
        return None
    q = Path(p)
    if q.exists():
        return str(q)
    alt = run_dir / q.name
    return str(alt) if alt.exists() else None


def _summary(d: dict, run_dir: Path) -> dict:
    review = d.get("review") or {}
    validation = d.get("validation") or {}
    usage = d.get("groq_usage") or {}
    if not usage and d.get("timings"):
        usage = {k: sum(t["groq"].get(k, 0) for t in d["timings"]) for k in
                 ("calls", "prompt_tokens", "completion_tokens", "total_tokens")}
    renders = {k: _local(v, run_dir) for k, v in (d.get("renders") or {}).items()}
    errors = [i["check"] for i in validation.get("issues", []) if i.get("severity") == "error"]
    parent = d.get("parent")
    return {
        "id": run_dir.name, "path": str(run_dir), "time": _stamp(run_dir.name),
        "prompt": d.get("prompt", "?"), "method": d.get("method"),
        "success": bool(d.get("success")), "valid": bool(d.get("success")) and bool(validation.get("ok")),
        "score": review.get("score") if review.get("model") else None,
        "approved": review.get("approved") if review.get("model") else None,
        "critic_model": review.get("model"), "attempts": d.get("attempts"), "llm_calls": d.get("llm_calls") or 0,
        "escalations": d.get("escalations") or 0, "critic_rounds": d.get("critic_rounds") or 0,
        "version": d.get("version") or 1, "parent": Path(parent).name if parent else None,
        "edit_request": d.get("edit_request"), "seconds": d.get("seconds"),
        "groq_calls": usage.get("calls"), "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"), "total_tokens": usage.get("total_tokens"),
        "parts": len((d.get("plan") or {}).get("parts") or []) or len([o for o in d.get("objects", []) if o.get("type") == "MESH"]),
        "has_plan": bool(d.get("plan")), "has_timings": bool(d.get("timings")),
        "adapted": bool(d.get("adapted")), "reference": d.get("reference"),
        "english_name": (d.get("subject") or {}).get("english_name"),
        # editable = the Planner can edit its plan, or the Adaptör can edit its script
        "editable": bool(d.get("plan")) or bool(d.get("adapted")),
        "errors": errors, "renders": renders, "planner_model": d.get("planner_model"), "model": d.get("model"),
    }


@st.cache_data(ttl=20, show_spinner=False)
def load_runs() -> list[dict]:
    """Final results of pipeline/baseline runs (intermediate attempts have no 'method')."""
    rows = []
    for f in sorted(OUTPUTS.glob("2*/result.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if d.get("method"):
            rows.append(_summary(d, f.parent))
    rows.sort(key=lambda r: r["time"] or datetime.min, reverse=True)
    return rows


def run_by_id(run_id: str) -> dict | None:
    return next((r for r in load_runs() if r["id"] == run_id), None)


@st.cache_data(ttl=60, show_spinner=False)
def load_result(path: str) -> dict:
    p = Path(path)
    p = p / "result.json" if p.is_dir() else p
    d = json.loads(p.read_text(encoding="utf-8"))
    d["_dir"] = str(p.parent)
    d["renders"] = {k: _local(v, p.parent) for k, v in (d.get("renders") or {}).items()}
    return d


@st.cache_data(ttl=60, show_spinner=False)
def attempt_info(out_dir: str | None) -> dict:
    """Render paths + Blender seconds of one attempt folder (from the history's out_dir)."""
    if not out_dir:
        return {}
    d = Path(out_dir)
    if not d.exists():
        d = OUTPUTS / Path(out_dir).name
    f = d / "result.json"
    if not f.exists():
        return {}
    r = json.loads(f.read_text(encoding="utf-8"))
    return {"dir": str(d), "seconds": r.get("seconds"), "success": r.get("success"),
            "renders": {k: _local(v, d) for k, v in (r.get("renders") or {}).items()}}


def children_map(runs: list[dict]) -> dict[str, list[dict]]:
    kids: dict[str, list[dict]] = {}
    for r in runs:
        if r["parent"]:
            kids.setdefault(r["parent"], []).append(r)
    for v in kids.values():
        v.sort(key=lambda r: r["time"] or datetime.min)
    return kids


def chain(run_id: str, runs: list[dict]) -> list[dict]:
    """Versions from the root up to run_id."""
    by_id = {r["id"]: r for r in runs}
    out, cur = [], by_id.get(run_id)
    while cur:
        out.append(cur)
        cur = by_id.get(cur["parent"]) if cur["parent"] else None
    return out[::-1]


# ---------- benchmarks (compare.py) ----------

@st.cache_data(ttl=60, show_spinner=False)
def load_benchmarks() -> list[dict]:
    rows = []
    for f in sorted(OUTPUTS.glob("compare_*/results.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        for d in data:
            judge = d.get("judge") or {}
            v = d.get("validation") or {}
            rows.append({
                "bench": f.parent.name, "time": _stamp(f.parent.name.replace("compare_", "")),
                "prompt": d.get("prompt"), "method": d.get("method"),
                "success": bool(d.get("success")), "valid": bool(d.get("success")) and bool(v.get("ok")),
                "judge": judge.get("score") if judge.get("model") else None,
                "approved": judge.get("approved") if judge.get("model") else None,
                "llm_calls": d.get("llm_calls") or 0, "attempts": d.get("attempts") or 1,
                "errors": [i["check"] for i in v.get("issues", []) if i.get("severity") == "error"],
                "run": Path(d["out_dir"]).name if d.get("out_dir") else None,
            })
    return rows


# ---------- images ----------

@st.cache_data(show_spinner=False, max_entries=2000)
def img_uri(path: str | None, size: int | None = 360, fmt: str = "JPEG") -> str:
    if not path or not Path(path).exists():
        return ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 10 10'>"
                "<rect width='10' height='10' fill='%2316182a'/></svg>")
    im = Image.open(path).convert("RGB")
    if size:
        im.thumbnail((size, size), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, fmt, quality=88)
    return f"data:image/{fmt.lower()};base64," + base64.b64encode(buf.getvalue()).decode()


@st.cache_data(show_spinner=False, max_entries=200)
def diff_uri(before: str, after: str) -> str:
    """Neon highlight of what changed between two renders of the same view."""
    a = Image.open(before).convert("RGB")
    b = Image.open(after).convert("RGB").resize(a.size)
    d = ImageOps.autocontrast(ImageChops.difference(a, b).convert("L"))
    d = d.filter(ImageFilter.GaussianBlur(1.2)).point(lambda x: 255 if x > 40 else x * 3)
    base = ImageOps.grayscale(b).point(lambda x: int(x * .45)).convert("RGB")
    glow = Image.new("RGB", a.size, (34, 211, 238))
    out = Image.composite(glow, base, d)
    buf = io.BytesIO()
    out.save(buf, "JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


# ---------- RAG library ----------

CATEGORIES = [   # (label, emoji, keywords in id/tags) - first match wins
    ("Teknik", "🧩", ["tech_", "orientation", "box_helper"]),
    ("Ulaşım", "🚲", ["bicycle", "car", "boat", "airplane", "train", "wheel"]),
    ("Oyun eşyası", "⚔️", ["sword", "shield", "chest", "torch", "barrel", "keg", "ladder", "door", "signpost"]),
    ("Doğa", "🌲", ["tree", "pine", "palm", "rock", "bush", "grass", "flower", "mushroom", "log", "stump", "hedge", "succulent", "cactus", "plant"]),
    ("Dış mekân", "🏡", ["house", "fence", "bench", "street", "bridge", "well", "tent", "campfire", "stone_path"]),
    ("Mutfak & banyo", "☕", ["mug", "bowl", "bottle", "glass", "pot", "pan", "kettle", "cutlery", "sink", "stove", "toilet", "bathtub", "sink"]),
    ("Elektronik", "💻", ["laptop", "computer", "electronics", "tv", "lamp", "chandelier"]),
    ("Mobilya", "🛋️", ["chair", "table", "sofa", "bed", "wardrobe", "nightstand", "bookshelf", "desk", "rug", "curtain", "cushion", "mirror", "fireplace"]),
    ("Diğer", "📦", []),
]
CAT_COLORS = {c[0]: col for c, col in zip(CATEGORIES, ["#9085e9", "#3987e5", "#e66767", "#0ca30c", "#199e70",
                                                       "#c98500", "#d55181", "#d95926", "#7d8099"])}


def category(item_id: str, tags: str) -> tuple[str, str]:
    for text in (item_id.lower(), tags.lower()):   # the file name decides first, tags only as a fallback
        for label, emoji, keys in CATEGORIES:
            if any(k in text for k in keys):
                return label, emoji
    return "Diğer", "📦"


@st.cache_data(ttl=120, show_spinner=False)
def load_library() -> list[dict]:
    from blendagent.rag.store import _parse
    items = []
    for f in sorted(KNOWLEDGE.glob("*.py")):
        d = _parse(f)
        cat, emoji = category(d["id"], d["tags"])
        run = LIB_OUT / d["id"]
        res = {}
        if (run / "result.json").exists():
            res = json.loads((run / "result.json").read_text(encoding="utf-8"))
        meshes = [o for o in res.get("objects", []) if o.get("type") == "MESH"]
        items.append({**d, "category": cat, "emoji": emoji, "lines": d["code"].count("\n") + 1,
                      "thumb": str(run / "render_iso.png") if (run / "render_iso.png").exists() else None,
                      "renders": {v: str(run / f"render_{v}.png") for v in VIEWS if (run / f"render_{v}.png").exists()},
                      "blend": str(run / "scene.blend") if (run / "scene.blend").exists() else None,
                      "parts": len(meshes), "faces": sum(o.get("faces", 0) for o in meshes),
                      "size": [round(b - a, 2) for a, b in zip(res["scene_bounds"]["min"], res["scene_bounds"]["max"])]
                      if res.get("scene_bounds") else None})
    return items

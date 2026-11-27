"""Parts library: parametric, tested building blocks the agents compose objects from.

The parts/*.py files (except this one) run INSIDE Blender: blender_side.py exec()s them after bpy_helpers.py
into the generated script's globals, so a script can call make_turned_leg(...), make_vessel(...), mat_wood(...)
directly. This module only reads them (AST, no bpy): catalog for the Scout, signatures + docs + example for the
Adaptor, and the examples for the Blender test (python -m blendagent.parts.test_parts).

Docstring format of every public part function:
    One-paragraph summary (what it builds, which objects it fits, parameter hints).
    TAGS: comma separated search words
    EXAMPLE:
        <code that builds a demo of the part standing on z = 0>
"""

from __future__ import annotations

import ast
import re
import textwrap
from functools import lru_cache
from pathlib import Path

PARTS_DIR = Path(__file__).resolve().parent

CATEGORIES = {
    "lathe_profiles": "Turned profiles (vessels, glasses, bottles, bowls, plates, lids, turned solids)",
    "templates": "Structure templates (whole chair / table / cabinet skeletons with correct joinery: prefer these)",
    "furniture": "Furniture parts (legs, rails, slabs, drawers, doors, handles, knobs, chair backs)",
    "soft": "Soft bodies (cushions, pillows, bolsters, upholstered arms, curtains)",
    "organic": "Organic (trunks and branches, leaf clusters, leaves, rocks, blob bodies)",
    "mechanical": "Mechanical (wheels, gears, bolts, knobs, cables, pipes, panels)",
    "architecture": "Architecture (columns, arches, roofs, windows, stairs, railings)",
    "patterns": "Patterns / layout (linear and circular arrays, along a path, scatter, mirror)",
    "detail": "Surface detail (bevel, carve, inset panels, rim rings, planks, stitching)",
    "materials": "Materials (wood, fabric, metal, glass, ceramic, plastic, stone, plant)",
}


def part_files() -> list[Path]:
    """Files in the order Blender loads them (_core first)."""
    return sorted(p for p in PARTS_DIR.glob("*.py") if not p.name.startswith("__") and p.stem != "test_parts")


def _section(doc: str, key: str) -> str:
    m = re.search(rf"^\s*{key}:[ \t]*(.*?)(?=^\s*[A-Z]+:|\Z)", doc, re.DOTALL | re.MULTILINE)
    return m.group(1) if m else ""


@lru_cache(maxsize=1)
def catalog() -> dict[str, dict]:
    """{function name: {name, category, signature, summary, tags, example, doc}} for every public part."""
    out = {}
    for path in part_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef) or node.name.startswith("_"):
                continue
            doc = ast.get_docstring(node) or ""
            summary = doc.split("TAGS:")[0].strip()
            out[node.name] = {
                "name": node.name, "category": path.stem.lstrip("_"),
                "signature": f"{node.name}({ast.unparse(node.args)})",
                "summary": " ".join(summary.split()),
                "tags": " ".join(_section(doc, "TAGS").split()),
                "example": textwrap.dedent(_section(doc, "EXAMPLE")).strip(),
            }
    return out


def catalog_text(names: list[str] | None = None, with_examples: bool = False) -> str:
    """Compact text for an LLM prompt: one block per part (signature + summary [+ example])."""
    cat = catalog()
    lines = []
    for name in names or list(cat):
        p = cat.get(name)
        if not p:
            continue
        lines.append(f"- {p['signature']}\n  {p['summary']}")
        if with_examples and p["example"]:
            lines.append("  Example:\n" + textwrap.indent(p["example"], "    "))
    return "\n".join(lines)


def _short(summary: str, n: int = 110) -> str:
    first = summary.split(". ")[0]
    return first if len(first) <= n else first[:n].rsplit(" ", 1)[0] + " ..."


def index_text() -> str:
    """One short line per part, grouped by category (for the Scout to pick parts)."""
    cat = catalog()
    out = []
    for c, title in CATEGORIES.items():
        names = [p for p in cat.values() if p["category"] == c]
        if names:
            out.append(f"{title}:")
            out += [f"  {p['name']}: {_short(p['summary'])}" for p in names]
    return "\n".join(out)

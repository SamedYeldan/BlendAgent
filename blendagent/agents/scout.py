"""Scout + research + adapter: build a new object by adapting the closest TESTED library script.

    scout()    one LLM call: what the request means (English name, defining features, real size) and which
               library script is the best starting point (the same object or a close relative built with the
               same technique), or none.
    research() a free web search (DuckDuckGo, no key) for real-world sizes and shape descriptions of the object.
               Only FACTS go to the agents; no code is downloaded or run.
    adapt()    one LLM call: rewrite the chosen tested script into the requested object (keeps its working
               helpers and smooth techniques, changes sizes / shapes / parts). revise() repairs it after a
               reviewer or a failed check.

Plain Python with clean signatures (MCP-ready like the other tools).
"""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from functools import lru_cache
from pathlib import Path

from blendagent.codegen import SYSTEM_PROMPT, extract_code
from blendagent.llm import FINAL_MODEL, chat

KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "knowledge"


@lru_cache(maxsize=1)
def library() -> dict[str, dict]:
    from blendagent.rag.store import _parse
    return {f.stem: _parse(f) for f in sorted(KNOWLEDGE_DIR.glob("*.py")) if not f.stem.startswith("orientation")}


def catalog() -> str:
    return "\n".join(f"- {k}: {v['title']}" for k, v in library().items())


SCOUT_PROMPT = """You are the scout of a text-to-3D agent team (Blender). The user asked for: "{prompt}".
The request may be in any language (e.g. Turkish: "kadeh" = wine glass, "çay bardağı" = Turkish tea glass,
"3'lü koltuk" = three-seat sofa).

1. Which real object is it? Give its English name, 3-6 defining VISUAL features that make it recognisable
   (shape, proportions, characteristic parts; include what it must NOT have), and its typical real size in
   metres [width x, depth y, height z].
2. Our library holds TESTED Blender scripts that build these assets:
{catalog}
   Pick the ONE script whose code is the best starting point to adapt into the requested object: the same
   object, or a close relative built with the same technique (e.g. a tea glass from a glass set, a stool from
   a chair, a vase from a bottle, an armchair from a sofa, a cactus from a succulent). If no script is a
   reasonable start (e.g. an animal or a machine unlike anything listed), use null.

Return ONLY JSON:
{{"english_name": "...", "features": ["..."], "size": [x, y, z], "reference": "script id or null",
"reason": "one short sentence"}}"""


def scout(prompt: str, model: str = FINAL_MODEL) -> dict:
    """Return {english_name, features, size, reference (id or None), reason}; {} if the reply is unusable."""
    reply = chat([{"role": "user", "content": SCOUT_PROMPT.format(prompt=prompt, catalog=catalog())}],
                 model=model, max_tokens=2500)
    m = re.search(r"\{.*\}", reply, re.DOTALL)
    try:
        data = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        return {}
    ref = data.get("reference")
    ref = ref if isinstance(ref, str) and ref in library() else None
    size = data.get("size")
    size = [float(v) for v in size][:3] if isinstance(size, list) and len(size) >= 3 else None
    return {"english_name": str(data.get("english_name") or "").strip(),
            "features": [str(f) for f in data.get("features") or []][:6],
            "size": size, "reference": ref, "reason": str(data.get("reason") or "")[:200]}


def _search(query: str, n: int) -> list[dict]:
    from ddgs import DDGS
    return DDGS(timeout=8).text(query, max_results=n) or []


def research(english_name: str, max_chars: int = 900, timeout: float = 15.0) -> dict:
    """Free web search for real-world facts (sizes, shape). Returns {"facts": text, "sources": [urls]}.
    Never raises: no network / blocked search -> empty facts (the pipeline goes on without them)."""
    if not english_name:
        return {"facts": "", "sources": []}
    queries = [f"{english_name} dimensions size cm", f"{english_name} shape parts description"]
    results = []
    with ThreadPoolExecutor(max_workers=1) as pool:
        for q in queries:                     # one by one: parallel queries get rate-limited
            for _ in range(2):                # one retry: the search backends fail now and then
                try:
                    results.append(pool.submit(_search, q, 4).result(timeout=timeout))
                    break
                except (FutureTimeout, Exception):  # noqa: BLE001 - search is best-effort
                    continue
    seen, lines, sources = set(), [], []
    for res in results:
        for r in res:
            body = " ".join(str(r.get("body", "")).split())
            if not body or r.get("href") in seen:
                continue
            seen.add(r.get("href"))
            lines.append(f"- {body[:260]}")
            sources.append(r.get("href"))
    text = ""
    for line in lines:                      # keep it short: Groq counts these tokens per minute
        if len(text) + len(line) > max_chars:
            break
        text += line + "\n"
    return {"facts": text.strip(), "sources": sources[:6]}


ADAPT_RULES = """Adapt it into the requested object:
- Keep its working helper functions and techniques (bevel, subdivision, lathe/screw profiles, curves, arrays).
- Change sizes, proportions, shapes and parts so the result is clearly the requested object and shows EVERY
  defining feature, at its real-world size. Remove parts that do not belong; add the parts that are missing.
- Asset conventions: one Empty root named after the object at (0, 0, 0) with every part parented to it, the
  object stands on z = 0 (nothing below, nothing floating), front faces -Y, descriptive part names, parts that
  touch really touch, moderate polygon count.
- Smooth, believable shapes (bevelled edges, curved profiles), not raw boxes.
Return the COMPLETE script in ONE ```python block."""


def _subject_lines(prompt: str, subject: dict, facts: str) -> str:
    feats = "; ".join(subject.get("features") or [])
    lines = [f"Build: {prompt}"]
    if subject.get("english_name"):
        lines.append(f"This means: {subject['english_name']}" + (f" - it must have: {feats}" if feats else ""))
    if subject.get("size"):
        lines.append(f"Typical real size (x, y, z metres): {subject['size']}")
    if facts:
        lines.append("Facts from a web search (may be noisy, use what fits):\n" + facts)
    return "\n".join(lines)


def adapt(prompt: str, subject: dict, reference: str, facts: str = "", model: str = FINAL_MODEL) -> dict:
    """Rewrite the tested script `reference` into the requested object. Returns {code, messages, llm_calls}."""
    ex = library()[reference]
    user = (_subject_lines(prompt, subject, facts)
            + f"\n\nStarting point: this TESTED script builds '{ex['title']}'.\nNOTES: {ex['notes']}\n"
            + f"```python\n{ex['code']}\n```\n\n" + ADAPT_RULES)
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]
    reply = chat(messages, model=model, max_tokens=6000)
    return {"code": extract_code(reply), "messages": messages + [{"role": "assistant", "content": reply}],
            "llm_calls": 1}


def revise(prompt: str, subject: dict, code: str, problems: list[str], facts: str = "",
           model: str = FINAL_MODEL, edit_request: str | None = None) -> dict:
    """Fix (or, with edit_request, change) an adapted script. Returns {code, llm_calls}."""
    if edit_request:
        ask = (f"The user looked at the model this script builds and asks for a CHANGE: \"{edit_request}\" "
               "(may be Turkish). Make exactly that change; keep everything else as it is (same parts, sizes, "
               "names), and keep parts attached (things resting on a changed part move with it).")
    else:
        ask = "The model this script builds was checked and has these problems:\n- " + "\n- ".join(problems)
        ask += "\nFix them; keep what was fine."
    user = (_subject_lines(prompt, subject, facts) + f"\n\nCURRENT SCRIPT:\n```python\n{code}\n```\n\n{ask}\n"
            "Follow the asset conventions (Empty root, stands on z = 0, front -Y). "
            "Return the COMPLETE script in ONE ```python block.")
    reply = chat([{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}],
                 model=model, max_tokens=6000)
    return {"code": extract_code(reply), "llm_calls": 1}

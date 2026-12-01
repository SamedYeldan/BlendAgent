"""Scout + research + adapter: build a new object by adapting the closest TESTED library script.

    scout()    one LLM call: what the request means (English name, defining features, real size) and which
               tested PARTS (blendagent/parts: make_turned_leg, make_vessel, mat_wood ...) it is built from
               (compose mode, default), or which library script is the best starting point (adapt mode).
    research() a free web search (DuckDuckGo, no key) for real-world sizes and shape descriptions of the object.
               Only FACTS go to the agents; no code is downloaded or run.
    compose()  one LLM call: write the object by CALLING the chosen part functions (sizes, positions, repeats).
    adapt()    one LLM call: rewrite the chosen tested script into the requested object (keeps its working
               helpers and smooth techniques, changes sizes / shapes / parts). revise() repairs either one after
               a reviewer or a failed check.

Plain Python with clean signatures (MCP-ready like the other tools).
"""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from functools import lru_cache
from pathlib import Path

from blendagent import parts as parts_lib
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
{facts}

1. Which real object is it? Give its English name, 3-6 defining VISUAL features that make it recognisable
   (shape, proportions, characteristic parts; include what it must NOT have), and its typical real size in
   metres [width x, depth y, height z]. Features must be concrete and checkable in a picture: which parts
   there are, how they connect, where it is widest / narrowest (e.g. "the back legs continue up as the
   backrest posts", "narrow waist at about 45% of the height, widest at the rim"), not vague ("elegant"). Use the web facts above when they give real measurements.
   Also give "materials": what each main part is made of in reality (e.g. "body: clear glass",
   "frame: oak wood", "cushions: grey linen fabric").
   For objects whose OUTLINE defines them (glasses, vases, bottles, lamps, pots, cups, trees, lamp posts,
   chess pieces ...) give "silhouette": the front-view width at 5-7 heights as [relative height 0..1,
   width as a fraction of the widest point], from the bottom (0) to the top (1). Think about the real
   object carefully (e.g. a Turkish tea glass: [[0, 0.62], [0.15, 0.7], [0.33, 0.58], [0.6, 0.78],
   [0.85, 0.93], [1, 1]] - a small bulb at the bottom, the thin waist in the lower third, widest at the rim).
   For boxy objects (furniture, vehicles, buildings) use null.
   Also choose "build": "parts" when it can be built from the tested parts / structure templates below
   (furniture, beds, lamps, trees, glasses, vases, bottles, bowls, buildings, simple machines), or "generate" when
   its shape is organic, sculpted or irregular and no template fits: animals, characters, figurines, statues,
   food, shoes, fruit, complex creatures. Those are made by an image-to-3D model instead.
   Keep the literal meaning of the request: an animal is the real animal (not a toy, plush or figurine) unless
   the user asks for a toy.
{step2}

Return ONLY JSON:
{{"english_name": "...", "features": ["..."], "size": [x, y, z], "materials": ["..."],
"silhouette": [[h, w], ...] or null, "build": "parts" or "generate", {answer_key}, "reason": "one short sentence"}}"""

SCRIPT_STEP = """2. Our library holds TESTED Blender scripts that build these assets:
{catalog}
   Pick the ONE script whose code is the best starting point to adapt into the requested object: the same
   object, or a close relative built with the same technique (e.g. a tea glass from a glass set, a stool from
   a chair, a vase from a bottle, an armchair from a sofa, a cactus from a succulent). If no script is a
   reasonable start (e.g. an animal or a machine unlike anything listed), use null."""

PARTS_STEP = """2. We build objects by COMPOSING tested, parametric part functions (each one already looks good):
{catalog}
   Pick the parts this object is made of (usually 3-9): its main shapes, the details that make it look real and
   finished, a layout helper when parts repeat or are symmetric, and a material function for every material.
   Example: a dining chair = make_turned_leg, make_rail, make_slab, make_spindle_back, mirror_copy, mat_wood."""

SCRIPT_KEY = '"reference": "script id or null"'
PARTS_KEY = '"parts": ["function name", ...]'


def scout(prompt: str, model: str = FINAL_MODEL, facts: str = "", use_parts: bool = True) -> dict:
    """Return {english_name, features, size, materials, silhouette, parts (compose mode) / reference (adapt
    mode, id or None), reason}; {} if the reply is unusable. facts: web search snippets (real sizes / shape)."""
    facts_text = f"Facts from a web search about it (may be noisy):\n{facts}\n" if facts else ""
    step2 = (PARTS_STEP.format(catalog=parts_lib.index_text()) if use_parts
             else SCRIPT_STEP.format(catalog=catalog()))
    reply = chat([{"role": "user", "content": SCOUT_PROMPT.format(prompt=prompt, step2=step2, facts=facts_text,
                                                                   answer_key=PARTS_KEY if use_parts else SCRIPT_KEY)}],
                 model=model, max_tokens=3000)
    from blendagent.agents.form import parse_json      # tolerant: trailing commas, comments
    data = parse_json(reply)
    if not data:
        return {}
    ref = data.get("reference")
    ref = ref if isinstance(ref, str) and ref in library() else None
    size = data.get("size")
    size = [float(v) for v in size][:3] if isinstance(size, list) and len(size) >= 3 else None
    sil = data.get("silhouette")
    try:
        sil = [[float(h), float(w)] for h, w in sil][:8] if isinstance(sil, list) and len(sil) >= 3 else None
    except (TypeError, ValueError):
        sil = None
    known = parts_lib.catalog()
    picked = [str(p).strip().rstrip("()") for p in data.get("parts") or []] if use_parts else []
    picked = list(dict.fromkeys(p for p in picked if p in known))[:12]
    return {"english_name": str(data.get("english_name") or "").strip(), "parts": picked,
            "features": [str(f) for f in data.get("features") or []][:6],
            "size": size, "materials": [str(m) for m in data.get("materials") or []][:6], "silhouette": sil,
            "reference": None if use_parts else ref, "reason": str(data.get("reason") or "")[:200],
            "build": "generate" if str(data.get("build") or "").lower().startswith("gen") else "parts"}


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


REF_DIR = Path(__file__).resolve().parents[2] / "outputs" / "_refs"


def reference_photos(english_name: str, n: int = 3, timeout: float = 12.0) -> list[str]:
    """Download a few small web photos of the real object (search-engine thumbnails) for the visual critic,
    so it judges the shape against reality instead of its memory. Images are only shown to the critic, never
    executed. Cached per object name. Never raises: no photos -> []."""
    import hashlib
    import io
    import urllib.request

    from PIL import Image

    if not english_name:
        return []
    folder = REF_DIR / re.sub(r"[^a-z0-9]+", "_", english_name.lower()).strip("_")[:40]
    cached = sorted(folder.glob("ref_*.jpg"))
    if len(cached) >= n:
        return [str(p) for p in cached[:n]]
    try:
        from ddgs import DDGS
        hits = DDGS(timeout=8).images(f"{english_name} product photo", max_results=n * 3) or []
    except Exception:  # noqa: BLE001 - best effort
        return [str(p) for p in cached]
    folder.mkdir(parents=True, exist_ok=True)
    out = [str(p) for p in cached]
    for h in hits:
        if len(out) >= n:
            break
        url = h.get("thumbnail") or ""
        if not url.startswith("https://"):
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read(600_000)
            im = Image.open(io.BytesIO(data)).convert("RGB")      # must really be an image
            if min(im.size) < 120:
                continue
            im.thumbnail((512, 512))
            path = folder / f"ref_{hashlib.sha1(url.encode()).hexdigest()[:10]}.jpg"
            im.save(path, "JPEG", quality=88)
            out.append(str(path))
        except Exception:  # noqa: BLE001 - skip broken downloads
            continue
    return out[:n]


def photo_outline(english_name: str, max_photos: int = 30, timeout: float = 10.0) -> dict | None:
    """Real front-view outline measured from isolated product photos (blendagent/tools/photo_outline.py, no LLM).
    Downloads search thumbnails into outputs/_refs/<name>/outline/ (cached, result in outline.json).
    Returns {"outline", "aspect", "photos"} or None (too few clean photos that agree). Never raises."""
    import hashlib
    import io
    import urllib.request

    from PIL import Image

    from blendagent.tools.photo_outline import outline_from_photos

    if not english_name:
        return None
    folder = REF_DIR / re.sub(r"[^a-z0-9]+", "_", english_name.lower()).strip("_")[:40] / "outline"
    cache = folder / "outline_v2.json"          # v2: photos only (v1 caches could include drawings)
    if cache.exists():
        data = json.loads(cache.read_text(encoding="utf-8"))
        return data or None
    folder.mkdir(parents=True, exist_ok=True)
    hits = []
    try:
        from ddgs import DDGS
        for q in (f"{english_name} isolated on white background", f"{english_name} product photo white background"):
            try:      # photos only: a drawing / clipart has a stylised outline (one skewed the tea glass waist)
                hits += DDGS(timeout=8).images(q, max_results=max_photos // 2, type_image="photo") or []
            except Exception:  # noqa: BLE001 - the filter is not supported by every backend: search without it
                hits += DDGS(timeout=8).images(q, max_results=max_photos // 2) or []
    except Exception:  # noqa: BLE001 - best effort
        pass
    paths, seen = [], set()
    for h in hits:
        url = h.get("thumbnail") or ""
        if not url.startswith("https://") or url in seen:
            continue
        seen.add(url)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                im = Image.open(io.BytesIO(resp.read(600_000))).convert("RGB")
            if min(im.size) < 120:
                continue
            path = folder / f"p_{hashlib.sha1(url.encode()).hexdigest()[:10]}.jpg"
            im.save(path, "JPEG", quality=90)
            paths.append(str(path))
        except Exception:  # noqa: BLE001
            continue
    res = outline_from_photos(paths)
    cache.write_text(json.dumps(res or {}), encoding="utf-8")
    return res


ADAPT_RULES = """Adapt it into the requested object:
- Keep its working helper functions and techniques (bevel, subdivision, lathe/screw profiles, curves, arrays).
- Change sizes, proportions, shapes and parts so the result is clearly the requested object and shows EVERY
  defining feature, at its real-world size. Remove parts that do not belong; add the parts that are missing.
- Asset conventions: one Empty root named after the object at (0, 0, 0) with every part parented to it, the
  object stands on z = 0 (nothing below, nothing floating), front faces -Y, descriptive part names, parts that
  touch really touch, moderate polygon count.
- Smooth, believable shapes (bevelled edges, curved profiles), not raw boxes.
- Round turned parts (glasses, vases, bottles, bowls, lamp bodies, legs of round tables): use the PREDEFINED
  lathe(name, profile, location=(x, y, 0), thickness=0.0) helper - it draws a smooth curve through your
  (radius, z) points, so give 8-14 points that follow the real outline (bulges, waist, flared rim) instead of a
  few straight segments. If the example defines its own lathe(), delete that definition and use the predefined one.
- Realistic MATERIALS on every part with the predefined helper (do not define it yourself):
  paint(objects, name, color, roughness=0.5, metallic=0.0, glass=False, kind=None)
  kind="wood" (grain), "fabric" (weave), "metal" (brushed); glass=True for clear glass. Examples:
  paint(legs + [seat], "Oak", (0.45, 0.28, 0.15), 0.55, kind="wood"); paint(body, "TeaGlass", (0.95, 0.97, 1.0),
  glass=True); paint(cushions, "Linen", (0.33, 0.36, 0.42), 0.9, kind="fabric").
Return the COMPLETE script in ONE ```python block."""


def _subject_lines(prompt: str, subject: dict, facts: str) -> str:
    feats = "; ".join(subject.get("features") or [])
    lines = [f"Build: {prompt}"]
    if subject.get("english_name"):
        lines.append(f"This means: {subject['english_name']}" + (f" - it must have: {feats}" if feats else ""))
    if subject.get("size"):
        lines.append(f"Typical real size (x, y, z metres): {subject['size']}")
    if subject.get("materials"):
        lines.append("Real materials: " + "; ".join(subject["materials"]))
    if subject.get("silhouette"):
        src = subject.get("silhouette_source") or ""
        lines.append("Front-view outline it must have (relative height, width as a fraction of the widest point), "
                     f"bottom to top: {subject['silhouette']}"
                     + (f" - MEASURED from {src}: use these numbers unchanged (e.g. as outline= of make_vessel / "
                        "make_turned_solid)" if src else ""))
        if subject.get("aspect"):
            lines.append(f"Real height / widest width ratio (from photos): {subject['aspect']}")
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


COMPOSE_RULES = """Build it by COMPOSING the predefined part functions below. They are already defined in the script
(do NOT define, import or redefine them, and never use their names as variable names). Each part is tested and
looks good on its own: your job is to choose their parameters from the real sizes, to place the parts so they
really touch (legs under the seat, rails between legs, lid on the pot), to repeat them (mirror_copy,
array_linear, array_circular) and to give every part a material (mat_*). You may add small extra pieces with
box(name, size, center, bevel), lathe(name, profile, location, thickness), tube(name, points, radius),
soft_box(name, size, center, roundness) or taper(name, bottom_radius, top_radius, height, location).
Write it like this:
1. Size variables first (from the real size), then compute every position from them.
2. Build the parts bottom-up; keep the returned objects in lists.
3. Materials with mat_wood / mat_fabric / mat_metal / mat_glass / mat_ceramic / mat_plastic / mat_stone / mat_plant.
4. Last line: asset("<EnglishName>", [every part]) - one Empty root at (0, 0, 0); the object stands on z = 0,
   front faces -Y, real-world size, nothing floating.
When a structure template fits (make_chair_frame, make_table_frame, make_cabinet, make_sofa, make_bed, make_lamp,
make_tree), build the object with it and
choose its options to match the defining features; read what each size parameter means (seat only vs overall,
total height vs height above the seat).
Parts you can use (signature, what it does, a tested example call):
{parts}
Return the COMPLETE script in ONE ```python block (import bpy and math at the top)."""


def compose(prompt: str, subject: dict, parts: list[str], facts: str = "", model: str = FINAL_MODEL) -> dict:
    """Write the object as a script that calls the chosen tested parts. Returns {code, messages, llm_calls}."""
    names = list(dict.fromkeys(list(parts) + ["asset"]))
    user = (_subject_lines(prompt, subject, facts) + "\n\n"
            + COMPOSE_RULES.format(parts=parts_lib.catalog_text(names, with_examples=True)))
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]
    reply = chat(messages, model=model, max_tokens=6000)
    return {"code": extract_code(reply), "messages": messages + [{"role": "assistant", "content": reply}],
            "llm_calls": 1}


DETAIL_ASK = """The model this script builds was approved. Now make it look like a finished, sellable game asset:
add the secondary details a real one has (e.g. furniture: stretchers between legs, a slightly curved seat or
backrest, chamfers and trims; glasses / vases: a rounded rim lip, a thicker base; machines: screws, seams,
panels), refine proportions where they look crude, and make sure every part has a realistic material (paint()).
Keep the overall shape, size, part names and everything that was right. Do not add unrelated objects."""


def revise(prompt: str, subject: dict, code: str, problems: list[str], facts: str = "",
           model: str = FINAL_MODEL, edit_request: str | None = None, detail: bool = False,
           parts: list[str] | None = None) -> dict:
    """Fix (or, with edit_request, change) an adapted script. Returns {code, llm_calls}."""
    if detail:
        ask = DETAIL_ASK
    elif edit_request:
        ask = (f"The user looked at the model this script builds and asks for a CHANGE: \"{edit_request}\" "
               "(may be Turkish). Make exactly that change; keep everything else as it is (same parts, sizes, "
               "names), and keep parts attached (things resting on a changed part move with it).")
    else:
        ask = "The model this script builds was checked and has these problems:\n- " + "\n- ".join(problems)
        ask += "\nFix them; keep what was fine."
    if parts:      # composed script: remind the model which predefined parts it may use
        ask += ("\nThe script calls predefined, tested part functions. KEEP calling them and fix the problems by "
                "changing their arguments and options (sizes, style options such as leg / back / stretchers) or by "
                "adding parts; do NOT replace them with hand-made boxes and do not redefine them. Read each "
                "parameter's meaning in the docs below (e.g. total height vs height above the seat):\n"
                + parts_lib.catalog_text(list(dict.fromkeys(list(parts) + ["asset"]))))
    user = (_subject_lines(prompt, subject, facts) + f"\n\nCURRENT SCRIPT:\n```python\n{code}\n```\n\n{ask}\n"
            "Follow the asset conventions (Empty root, stands on z = 0, front -Y). Keep (or add) a realistic "
            "paint() material on every part (wood kind='wood', fabric kind='fabric', metal kind='metal', glass=True). "
            "Return the COMPLETE script in ONE ```python block.")
    reply = chat([{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}],
                 model=model, max_tokens=6000)
    return {"code": extract_code(reply), "llm_calls": 1}

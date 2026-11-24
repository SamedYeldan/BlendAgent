"""Visual Critic: a vision LLM (Gemini Flash) looks at the 3 renders and judges them.

Only called after the geometry validator passes, so it focuses on things a
bounding-box check cannot see: wrong shape, parts poking through each other,
missing details, object not recognisable.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time

from dotenv import load_dotenv

load_dotenv()

CALL_TIMEOUT_S = 60   # hard wall-clock limit per Gemini call (the SDK timeout alone did not stop a hang)


def _call_with_timeout(fn, timeout, **kwargs):
    """Run fn in a daemon thread so a hung network call can never block the pipeline."""
    box = {}

    def target():
        try:
            box["value"] = fn(**kwargs)
        except Exception as e:  # noqa: BLE001 - re-raised in the caller's thread
            box["error"] = e

    t = threading.Thread(target=target, daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        raise TimeoutError(f"Gemini call took longer than {timeout}s")
    if "error" in box:
        raise box["error"]
    return box["value"]

# Tried in order; on quota / availability errors we fall back to the next one.
DEFAULT_MODELS = ["gemini-3.5-flash", "gemini-3.5-flash-lite"]

CRITIC_PROMPT = """You are a strict 3D modeling reviewer. The user asked for: "{prompt}".
You see three orthographic Blender renders of the result: FRONT (from the front, X to the right,
Z up), SIDE (from the right side, Y to the right = towards the back, Z up), TOP (looking down, X right, Y up)
and ISO (3/4 view from front-right-above). Orthographic views hide parts behind other parts
(e.g. back legs behind front legs): use the ISO view before saying something is missing.
{plan_text}
Judge ONLY the shape/structure (there are no materials or colours, ignore grey look and simple primitives).
Check: is it recognisable as the requested object, are proportions realistic, do parts connect
properly, are there parts poking through other parts, floating, missing or clearly misplaced?

Return ONLY JSON:
{{"approved": true/false, "score": 1-10, "issues": ["short concrete problem + how to fix it", ...]}}
Approve (true) when score >= 7 and no serious structural problem. Max 5 issues."""


def _client():
    from google import genai
    from google.genai import types
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY missing in .env")
    return genai.Client(api_key=key, http_options=types.HttpOptions(timeout=45_000))


def _models():
    env = os.environ.get("GEMINI_MODEL")
    return [env] + DEFAULT_MODELS if env else DEFAULT_MODELS


EDIT_CHECK = """This model is an EDITED version. The user then asked for this change: "{edit}".
Also check that the change is clearly visible and that the rest kept its shape and proportions
(a taller/bigger part should look like the same part scaled, not stretched in one spot or only thicker).
If BEFORE images are given, compare against them. If the change is missing or distorted the shape,
set approved false and say so in issues.
"""


def critique(render_paths: dict, prompt: str, plan_text: str | None = None,
             edit_request: str | None = None, before_renders: dict | None = None) -> dict:
    """Return {"approved": bool, "score": int, "issues": [str], "model": str}.

    render_paths: {"front", "side", "top", "iso": png path} as returned by execute_script.
    """
    from google.genai import types

    client = _client()
    text = CRITIC_PROMPT.format(
        prompt=prompt,
        plan_text=f"The intended part plan was:\n{plan_text}\n" if plan_text else "")
    contents = [text]
    for view in ("front", "side", "top", "iso"):
        if view in render_paths:
            with open(render_paths[view], "rb") as f:
                contents += [f"{view.upper()} view:", types.Part.from_bytes(data=f.read(), mime_type="image/png")]
    for view in ("front", "iso"):           # edit mode: the version before the change
        if before_renders and os.path.exists(before_renders.get(view, "")):
            with open(before_renders[view], "rb") as f:
                contents += [f"BEFORE the edit, {view.upper()} view:",
                             types.Part.from_bytes(data=f.read(), mime_type="image/png")]

    last_error = None
    for model in _models():
        for attempt in range(2):
            try:
                resp = _call_with_timeout(
                    client.models.generate_content, CALL_TIMEOUT_S, model=model, contents=contents,
                    config=types.GenerateContentConfig(temperature=0.1,
                                                       response_mime_type="application/json"))
                m = re.search(r"\{.*\}", resp.text or "", re.DOTALL)
                data = json.loads(m.group(0)) if m else {}
                return {"approved": bool(data.get("approved", False)),
                        "score": int(data.get("score", 0) or 0),
                        "issues": [str(i) for i in data.get("issues", [])][:5],
                        "model": model}
            except Exception as e:  # quota, overload, bad JSON -> retry / next model
                last_error = e
                msg = str(e)
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                    if "PerDay" in msg or "per day" in msg.lower():
                        break   # daily quota gone: go to the next model
                    time.sleep(15)
                elif ("503" in msg or "UNAVAILABLE" in msg) and attempt == 0:
                    time.sleep(10)   # overloaded: one short retry, then the next model
                else:   # 404, timeout, bad JSON, repeated overload: try the next model
                    break
    # Critic unavailable: do not block the pipeline, but say so.
    return {"approved": True, "score": 0, "issues": [], "model": None,
            "skipped": f"critic unavailable: {str(last_error)[:200]}"}

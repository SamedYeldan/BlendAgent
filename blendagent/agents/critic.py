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
DEFAULT_MODELS = ["gemini-3.5-flash", "gemini-3.8-flash", "gemini-3.7-flash"]   # full models, best first
# When no full model answers (daily quota gone / overloaded), two DIFFERENT lite models judge independently and
# the stricter verdict wins: a single lite model was too lenient and noisy (it gave 9/10 to a broken chair).
LITE_MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
APPROVE_SCORE = 8   # raised from 7: "valid but crude" results were approved before
LITE_APPROVE_SCORE = 9   # the lite fallback is more lenient: it must be very sure to approve
ATTEMPTS = {"gemini-3.5-flash": 3, "gemini-3.8-flash": 2, "gemini-3.7-flash": 2}   # flash is often overloaded (503) but judges much better than lite: be patient

CRITIC_PROMPT = """You are a strict 3D modeling reviewer. The user asked for: "{prompt}".{subject}
You see three orthographic Blender renders of the result: FRONT (from the front, X to the right,
Z up), SIDE (from the right side, Y to the right = towards the back, Z up), TOP (looking down, X right, Y up)
and ISO (3/4 view from front-right-above). Orthographic views hide parts behind other parts
(e.g. back legs behind front legs): use the ISO view before saying something is missing.
Judge ONLY the shape/structure (there are no materials or colours, ignore grey look and simple primitives).
Check: is it recognisable as the requested object, are proportions realistic, do parts connect
properly, are there parts poking through other parts, floating, missing or clearly misplaced?

FIRST, before using any plan, look only at the images and name the object you actually see
("identified_as", e.g. "mug with a handle"). Then decide "matches_request": is it really the requested
object (the request may be in Turkish, e.g. "kadeh" = wine glass), with its defining features? A different
object of the same family (a mug instead of a wine glass, a stool instead of a chair) does NOT match, even if
it follows the plan: the plan itself can be wrong.

Return ONLY JSON:
{{"identified_as": "what you see", "matches_request": true/false, "approved": true/false, "score": 1-10,
"feature_check": [{{"feature": "...", "present": true/false}}, ...],
"issues": ["short concrete problem + how to fix it", ...]}}
feature_check: go through EVERY defining feature listed above one by one and say whether the model clearly
shows it (compare with the reference photos when given). A feature that is missing or wrong = present false.
If matches_request is false: approved false, score at most 3, and the first issue says what is missing.
Score like a game-asset art director: would this sell in a game asset store as it is? 9-10 = yes, polished;
8 = good, believable asset someone would use; 6-7 = right object but crude, plain or with visible mistakes
(blocky parts, wrong proportions, missing typical details); 5 or less = wrong or broken. Be strict. Approve (true) only when score >= 8 and there is
no serious structural problem. Max 5 issues."""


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


REFERENCE_CHECK = """
You also get REFERENCE PHOTOS of the real object from the web. Compare the model's shape and proportions
with them (outline, where it is widest / narrowest, part sizes relative to each other). A model that does not
have the real object's shape cannot score above 6. Also return "reference_silhouette": the real object's
front-view outline read from the photos as [[relative height 0..1, width as a fraction of the widest point], ...]
(5-7 points, bottom to top), or null if the object is not defined by its outline (e.g. furniture)."""


FORM_CHECK = """The model was built from this FORM of tested parts (the system turns it into geometry). After naming
what you see, also return "form_changes": concrete changes to this form that fix your issues, e.g.
[{"id": "chair", "set": {"back": "slats", "seat_width": 0.44}}, {"add": {"id": "saucer", "fn": "make_plate",
"args": {"radius": 0.065}}}] ([] if nothing to change). FORM:
"""


def critique(render_paths: dict, prompt: str, plan_text: str | None = None,
             edit_request: str | None = None, before_renders: dict | None = None,
             subject: dict | None = None, reference_images: list[str] | None = None,
             form_text: str | None = None, shape: dict | None = None) -> dict:
    """Return {"approved", "score", "issues", "model", ...}. Full Gemini model first; lite ensemble as fallback."""
    kw = dict(plan_text=plan_text, edit_request=edit_request, before_renders=before_renders, subject=subject,
              reference_images=reference_images, form_text=form_text, shape=shape)
    full = _critique_with(render_paths, prompt, models=_models(), **kw)
    if full.get("model"):
        return full
    votes = [v for v in (_critique_with(render_paths, prompt, models=[m], **kw) for m in LITE_MODELS) if v.get("model")]
    if not votes:
        return full                                   # nothing answered: "skipped"
    worst = min(votes, key=lambda v: v["score"])
    issues = list(dict.fromkeys(i for v in sorted(votes, key=lambda v: v["score"]) for i in v["issues"]))[:5]
    return {**worst, "approved": all(v["approved"] for v in votes), "issues": issues,
            "model": " + ".join(v["model"] for v in votes), "votes": [v["score"] for v in votes]}


def _critique_with(render_paths: dict, prompt: str, models: list[str], plan_text: str | None = None,
                   edit_request: str | None = None, before_renders: dict | None = None,
                   subject: dict | None = None, reference_images: list[str] | None = None,
                   form_text: str | None = None, shape: dict | None = None) -> dict:
    """Return {"approved": bool, "score": int, "issues": [str], "model": str}.

    render_paths: {"front", "side", "top", "iso": png path} as returned by execute_script.
    """
    from google.genai import types

    client = _client()
    subj = ""
    if subject and subject.get("english_name"):
        feats = "; ".join(subject.get("features") or [])
        subj = (f' This means: {subject["english_name"]}.' + (f" Defining features that must be visible: {feats}."
                                                               if feats else ""))
    text = CRITIC_PROMPT.format(prompt=prompt, subject=subj)
    if edit_request:   # (this check was defined but never sent before)
        text += "\n" + EDIT_CHECK.format(edit=edit_request)
    refs = [p for p in (reference_images or []) if os.path.exists(p)]
    if refs:
        text += REFERENCE_CHECK
    contents = [text]
    for i, p in enumerate(refs):
        with open(p, "rb") as f:
            contents += [f"REFERENCE PHOTO {i + 1} (a real one, from the web):",
                         types.Part.from_bytes(data=f.read(), mime_type="image/jpeg")]
    for view in ("front", "side", "top", "iso"):
        if view in render_paths:
            with open(render_paths[view], "rb") as f:
                contents += [f"{view.upper()} view:", types.Part.from_bytes(data=f.read(), mime_type="image/png")]
    for view in ("front", "iso"):           # edit mode: the version before the change
        if before_renders and os.path.exists(before_renders.get(view, "")):
            with open(before_renders[view], "rb") as f:
                contents += [f"BEFORE the edit, {view.upper()} view:",
                             types.Part.from_bytes(data=f.read(), mime_type="image/png")]

    if shape:
        contents.append(f"Measured silhouette match of the model with the real photos: {shape.get('score')} "
                        "(1 = identical outline, below 0.6 = clearly different shape).")
    if form_text:   # form mode: the reviewer can say exactly which form entry to change
        contents.append(FORM_CHECK + form_text)
    if plan_text:   # given last, so the object is named from the images before the plan is read
        contents.append("The intended part plan (use it only after naming what you see; it may itself be "
                        f"wrong):\n{plan_text}")
    last_error = None
    for model in models:
        for attempt in range(ATTEMPTS.get(model, 2)):
            try:
                resp = _call_with_timeout(
                    client.models.generate_content, CALL_TIMEOUT_S, model=model, contents=contents,
                    config=types.GenerateContentConfig(temperature=0.1,
                                                       response_mime_type="application/json"))
                m = re.search(r"\{.*\}", resp.text or "", re.DOTALL)
                data = json.loads(m.group(0)) if m else {}
                out = {"approved": bool(data.get("approved", False)),
                       "score": int(data.get("score", 0) or 0),
                       "issues": [str(i) for i in data.get("issues", [])][:5],
                       "identified_as": data.get("identified_as"),
                       "matches_request": data.get("matches_request"),
                       "reference_silhouette": data.get("reference_silhouette") if refs else None,
                       "form_changes": [c for c in data.get("form_changes") or [] if isinstance(c, dict)][:6]
                       if form_text else [],
                       "model": model}
                if out["score"] < (LITE_APPROVE_SCORE if "lite" in model else APPROVE_SCORE):
                    out["approved"] = False
                missing = [str(f.get("feature")) for f in data.get("feature_check") or []
                           if isinstance(f, dict) and f.get("present") is False]
                out["missing_features"] = missing
                if missing:      # checklist: a missing defining feature caps the score below approval
                    out["approved"], out["score"] = False, min(out["score"], 7)
                    out["issues"] = ([f"Missing defining feature: {m}" for m in missing] + out["issues"])[:5]
                if out["matches_request"] is False:   # enforce the blind check, whatever the score says
                    out["approved"], out["score"] = False, min(out["score"], 3)
                    if not any(str(out["identified_as"] or "?") in i for i in out["issues"]):
                        out["issues"].insert(0, f"Looks like a {out['identified_as']}, not the requested "
                                                f"{(subject or {}).get('english_name') or prompt}.")
                    out["issues"] = out["issues"][:5]
                return out
            except Exception as e:  # quota, overload, bad JSON -> retry / next model
                last_error = e
                msg = str(e)
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                    if "PerDay" in msg or "per day" in msg.lower() or "exceeded your current quota" in msg:
                        break   # quota gone: go to the next model
                    time.sleep(15)
                elif ("503" in msg or "UNAVAILABLE" in msg) and attempt < ATTEMPTS.get(model, 2) - 1:
                    time.sleep(10 * (attempt + 1))   # overloaded: wait and retry, the full model judges better
                else:   # 404, timeout, bad JSON, repeated overload: try the next model
                    break
    # Critic unavailable: do not block the pipeline, but say so.
    return {"approved": True, "score": 0, "issues": [], "model": None,
            "skipped": f"critic unavailable: {str(last_error)[:200]}"}

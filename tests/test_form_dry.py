"""Dry run of the form pipeline with a FAKE LLM (no Groq, no Gemini): checks routing, compiling, the fix loop.

    .venv\\Scripts\\python.exe -m tests.test_form_dry          (Blender only)
"""

import json
import tempfile
from pathlib import Path

import blendagent.recipes as recipes_mod

import blendagent.agents.form as form_mod
import blendagent.agents.scout as scout_mod
from blendagent.agents.pipeline import run_pipeline

SCOUT = {"english_name": "wooden dining chair", "features": ["back legs continue up as backrest posts",
                                                            "vertical slats in the back", "stretchers on all sides"],
         "size": [0.45, 0.48, 0.92], "materials": ["pine wood"], "silhouette": None,
         "parts": ["make_chair_frame", "mat_wood"], "reason": "chair template"}
FORMS = [
    # 1st form: a broken one (unknown option, absurd sizes, a typo'd script) -> must be fixed in round 2
    {"calls": [{"id": "chair", "fn": "make_chair_frame",
                "args": {"seat_width": 0.62, "back_height": 0.35, "leg": "cabriole"}}],
     "script": "this is not python"},
    {"calls": [{"id": "chair", "fn": "make_chair_frame", "args": {"back": "slats", "seat": "planks"}},
               {"fn": "mat_wood", "on": ["chair"], "args": {"species": "pine"}}], "script": None},
]
calls = {"form": 0, "prompts": []}


def fake_chat(messages, model=None, **kw):
    text = messages[-1]["content"]
    if "scout" in text.lower() and "english_name" in text:
        return json.dumps(SCOUT)
    calls["prompts"].append(text)
    f = FORMS[min(calls["form"], len(FORMS) - 1)]
    calls["form"] += 1
    return json.dumps(f)


recipes_mod.RECIPES = Path(tempfile.mkdtemp())          # never write test recipes into the real library
scout_mod.chat = fake_chat
form_mod.chat = fake_chat

r = run_pipeline("ahşap sandalye", use_critic=False, beauty=False, use_web=False)
steps = [(h["step"], h.get("mode")) for h in r["history"]]
print(steps)
print("success", r["success"], "valid", r["validation"]["ok"], "form calls", calls["form"])
assert ("adapt", "form") in steps and ("adapt", "form_fix") in steps, steps
assert r["success"] and r["validation"]["ok"]
assert "crashed" in calls["prompts"][1] or "Traceback" in calls["prompts"][1], "the fix prompt must show the error"
print("OK", r["out_dir"])

# --- round 2: with a (fake) critic that first rejects with a concrete form change, then approves ---
import blendagent.agents.pipeline as pipe  # noqa: E402

reviews = []


def fake_critique(renders, prompt, *a, **kw):
    assert kw.get("form_text"), "the critic must get the form"
    ok = len(reviews) >= 1
    rev = {"approved": ok, "score": 9 if ok else 6, "issues": [] if ok else ["back legs do not continue up"],
           "model": "fake", "form_changes": [] if ok else [{"id": "chair", "set": {"back": "ladder"}}]}
    reviews.append(rev)
    return rev


pipe.critique = fake_critique
calls["form"], calls["prompts"] = 1, []
r = run_pipeline("ahşap sandalye", use_critic=True, beauty=False, use_web=False)
steps = [(h["step"], h.get("mode")) for h in r["history"]]
print(steps)
assert any('"back": "ladder"' in p for p in calls["prompts"]), "critic's form change must reach the Adaptor"
chair_args = next(c for c in r["form"]["calls"] if c.get("fn") == "make_chair_frame")["args"]
assert chair_args.get("back") == "ladder", "the reviewer's change must survive a revision that reverts it"
print("OK critic loop", r["review"]["score"], "| locked change kept:", chair_args.get("back"))

# --- round 3: the approved form was saved as a recipe and the next similar request starts from it ---
assert r.get("recipe_saved"), "an approved form must become a recipe"
calls["form"], calls["prompts"] = 1, []
reviews.clear()
r = run_pipeline("çam sandalye", use_critic=False, beauty=False, use_web=False)
assert any("APPROVED form of a similar object" in p for p in calls["prompts"]), "the recipe must reach the form"
print("OK recipe reused", [h.get("recipe") for h in r["history"] if h.get("step") == "adapt"])

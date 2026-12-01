r"""Dry run of the NEURAL path (organic objects): fake LLM, fake image-to-3D (a blob .obj written here, no Hugging
Face call), real Blender import / clean-up / texture projection, fake critic that rejects once.

    .venv\Scripts\python.exe -m tests.test_neural_dry          (Blender only)
"""

import json
import math
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

import blendagent.agents.form as form_mod
import blendagent.agents.pipeline as pipe
import blendagent.agents.scout as scout_mod
import blendagent.recipes as recipes_mod
import blendagent.tools.neural as neural

recipes_mod.RECIPES = Path(tempfile.mkdtemp())
SCOUT = {"english_name": "red fox", "features": ["pointed ears", "bushy tail"], "size": [0.6, 0.25, 0.45],
         "materials": ["orange fur"], "silhouette": None, "build": "generate", "parts": [], "reason": "animal"}
calls = {"gen": 0, "extra": []}


def fake_chat(messages, model=None, **kw):
    return json.dumps(SCOUT)


def fake_generate(name, features, out_dir, seed=0, extra=""):
    """A lumpy blob with a loose fragment (must be removed) and an orange picture, like a real generation."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    calls["gen"] += 1
    calls["extra"].append(extra)
    lines = []
    n, m = 16, 24
    for i in range(n + 1):
        th = math.pi * i / n
        for j in range(m):
            ph = 2 * math.pi * j / m
            r = 1 + 0.15 * math.sin(3 * ph) * math.sin(th)
            lines.append(f"v {r * math.sin(th) * math.cos(ph):.4f} {r * math.cos(th) * 1.4:.4f} "
                         f"{r * math.sin(th) * math.sin(ph):.4f}")            # OBJ is Y-up
    for i in range(n):
        for j in range(m):
            a, b = i * m + j + 1, i * m + (j + 1) % m + 1
            lines.append(f"f {a} {b} {b + m} {a + m}")
    base = (n + 1) * m
    lines += [f"v 3 {y} 0" for y in (0, 0.05)] + ["v 3.05 0 0", f"f {base + 1} {base + 2} {base + 3}"]  # debris
    (out / "mesh.obj").write_text("\n".join(lines), encoding="utf-8")
    im = Image.new("RGBA", (256, 256), (255, 255, 255, 255))
    ImageDraw.Draw(im).ellipse((40, 20, 216, 236), fill=(220, 110, 30, 255))
    im.save(out / "texture.png")
    (out / "base_color.txt").write_text("0.7,0.16,0.02", encoding="utf-8")
    return {"image": str(out / "texture.png"), "cutout": str(out / "texture.png"), "texture": str(out / "texture.png"),
            "glb": str(out / "mesh.obj"), "textured": False, "model": "fake", "errors": [], "prompt": name,
            "seconds": 0.0}


reviews = []


def fake_critique(renders, prompt, *a, **kw):
    ok = len(reviews) >= 1
    rev = {"approved": ok, "score": 9 if ok else 6, "issues": [] if ok else ["the ears are missing"],
           "model": "fake", "form_changes": []}
    reviews.append(rev)
    return rev


scout_mod.chat = fake_chat
form_mod.chat = fake_chat
neural.generate = fake_generate
pipe.critique = fake_critique

r = pipe.run_pipeline("tilki", beauty=False, use_web=False)
steps = [(h["step"], h.get("mode")) for h in r["history"]]
print(steps)
obj = next(o for o in r["objects"] if o["type"] == "MESH")
print("size", obj["dimensions"], "valid", r["validation"]["ok"], "generations", calls["gen"])
assert ("adapt", "neural") in steps, "an organic object must take the neural path"
assert calls["gen"] == 2 and "ears are missing" in calls["extra"][1], "a rejection must regenerate with the issues"
assert abs(obj["dimensions"][2] - 0.45) < 0.01, "scaled to the real height"
assert r["validation"]["ok"] and r["review"]["approved"]
assert len([o for o in r["objects"] if o["type"] == "MESH"]) == 1
print("OK neural", r["out_dir"])

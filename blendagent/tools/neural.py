"""Neural path: text -> image -> 3D mesh with free models on Hugging Face Spaces (no local GPU, no cost).

    1. image:  FLUX.1-schnell (fallback SD 3.5 large turbo) draws the object alone on a white background
    2. cut-out: rembg (IS-Net, local CPU) removes the background; the colours are bled past the edge so a
       projected texture has no dark seams
    3. mesh:   TRELLIS (textured GLB) or Hunyuan3D-2 (shape only; then the cut-out is projected as texture in
       Blender by parts/neural.py import_generated)

ZeroGPU Spaces give anonymous users only a few minutes of GPU time per day (TRELLIS asks 120 s per call,
Hunyuan3D-2 shape ~25 s). A free Hugging Face token in .env (HF_TOKEN=...) raises that quota. Plain Python with
clean signatures (MCP-ready). Every step is cached in the run folder.
"""

from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

IMAGE_SPACES = ("black-forest-labs/FLUX.1-schnell", "stabilityai/stable-diffusion-3.5-large-turbo")
TRELLIS = "trellis-community/TRELLIS"
HUNYUAN = "tencent/Hunyuan3D-2"


def _client(space: str):
    from dotenv import load_dotenv
    from gradio_client import Client
    load_dotenv()                                    # HF_TOKEN from .env (optional)
    return Client(space, token=os.environ.get("HF_TOKEN") or None, verbose=False)


def image_prompt(english_name: str, features: list[str] | None = None) -> str:
    feats = "; ".join((features or [])[:4])
    return (f"a single {english_name}{', ' + feats if feats else ''}. Full object in frame, centred, isolated on a "
            "plain pure white background, studio product photo, soft even light, three-quarter front view, "
            "no shadow, no text, no other objects")


def text_to_image(prompt: str, out: Path, seed: int = 0) -> Path:
    last = None
    for space in IMAGE_SPACES:
        try:
            c = _client(space)
            kw = dict(prompt=prompt, seed=seed, randomize_seed=False, width=768, height=768, num_inference_steps=4,
                      api_name="/infer")
            if "stable-diffusion" in space:
                kw.update(negative_prompt="text, watermark, several objects, cropped", guidance_scale=0.0)
            res = c.predict(**kw)
            path = res[0] if isinstance(res, (list, tuple)) else res
            dst = out / f"image{Path(str(path)).suffix or '.webp'}"
            shutil.copy(path, dst)
            return dst
        except Exception as e:  # noqa: BLE001 - try the next Space
            last = e
    raise RuntimeError(f"no image Space worked: {last}")


def cutout(image: Path, out: Path) -> tuple[Path, Path]:
    """(cut-out with alpha, texture with the colours bled outwards over the background)."""
    import numpy as np
    from PIL import Image
    from rembg import new_session, remove
    from scipy import ndimage
    cut = remove(Image.open(image).convert("RGB"), session=new_session("isnet-general-use"))
    cut_path = out / "cutout.png"
    cut.save(cut_path)
    a = np.asarray(cut).astype(float)
    alpha = a[..., 3] > 127
    if alpha.any():   # every background pixel takes the colour of the nearest object pixel
        _, (iy, ix) = ndimage.distance_transform_edt(~alpha, return_indices=True)
        rgb = a[..., :3][iy, ix]
    else:
        rgb = a[..., :3]
    tex = out / "texture.png"
    Image.fromarray(np.dstack([rgb, np.full(alpha.shape, 255.0)]).astype("uint8"), "RGBA").save(tex)
    if alpha.any():   # the object's average colour (linear), for the faces the picture does not show
        srgb = a[..., :3][alpha].mean(axis=0) / 255
        lin = [round(float(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4), 4) for c in srgb]
        (out / "base_color.txt").write_text(",".join(map(str, lin)), encoding="utf-8")
    return cut_path, tex


def _trellis(cut: Path, out: Path, seed: int, simplify: float = 0.8, texture: int = 2048) -> Path:
    from gradio_client import handle_file
    c = _client(TRELLIS)
    try:
        c.predict(api_name="/start_session")
    except Exception:  # noqa: BLE001 - older versions have no session endpoint
        pass
    pre = c.predict(image=handle_file(str(cut)), api_name="/preprocess_image")
    res = c.predict(image=handle_file(pre), multiimages=[], seed=seed, ss_guidance_strength=7.5, ss_sampling_steps=12,
                    slat_guidance_strength=3.0, slat_sampling_steps=12, multiimage_algo="stochastic",
                    mesh_simplify=simplify, texture_size=texture, api_name="/generate_and_extract_glb")
    glb = next(x for x in res if isinstance(x, str) and x.endswith(".glb"))
    dst = out / "mesh_trellis.glb"
    shutil.copy(glb, dst)
    return dst


def _hunyuan(cut: Path, out: Path, seed: int) -> Path:
    from gradio_client import handle_file
    c = _client(HUNYUAN)
    res = c.predict(caption=None, image=handle_file(str(cut)), mv_image_front=None, mv_image_back=None,
                    mv_image_left=None, mv_image_right=None, steps=30, guidance_scale=5.0, seed=seed,
                    octree_resolution=256, check_box_rembg=True, num_chunks=8000, randomize_seed=False,
                    api_name="/shape_generation")
    first = res[0]
    path = first.get("value") if isinstance(first, dict) else first
    dst = out / "mesh_hunyuan.glb"
    shutil.copy(path, dst)
    return dst


def image_to_mesh(cut: Path, out: Path, seed: int = 0) -> dict:
    """{"glb", "textured", "model", "errors"}: TRELLIS first when a token is set (needs the bigger quota), else
    Hunyuan3D-2 shape first."""
    order = [("trellis", _trellis, True), ("hunyuan3d-2", _hunyuan, False)]
    if not os.environ.get("HF_TOKEN"):
        order.reverse()
    errors = []
    for model, fn, textured in order:
        try:
            return {"glb": str(fn(cut, out, seed)), "textured": textured, "model": model, "errors": errors}
        except Exception as e:  # noqa: BLE001 - quota / Space down: try the next model
            errors.append(f"{model}: {str(e)[:200]}")
    raise RuntimeError("no 3D Space worked: " + " | ".join(errors))


def generate(english_name: str, features: list[str] | None, out_dir: str | Path, seed: int = 0,
             extra: str = "") -> dict:
    """Whole neural path for one object. Returns {image, cutout, texture, glb, textured, model, prompt, seconds}."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    t = time.time()
    prompt = image_prompt(english_name, features) + (f". {extra}" if extra else "")
    image = text_to_image(prompt, out, seed)
    cut, tex = cutout(image, out)
    mesh = image_to_mesh(cut, out, seed)
    return {"image": str(image), "cutout": str(cut), "texture": str(tex), "prompt": prompt,
            "seconds": round(time.time() - t, 1), **mesh}


def asset_code(english_name: str, gen: dict, size: list | tuple | None) -> str:
    """The Blender script that turns the generated mesh into the asset (runs through the normal executor)."""
    import re
    name = re.sub(r"[^A-Za-z0-9]+", "_", english_name).strip("_") or "Asset"
    sz = tuple(float(x) for x in (size or (0, 0, 0)))[:3]
    image = None if gen.get("textured") else gen.get("texture")

    def fwd(p):
        return str(p).replace("\\", "/") if p else None
    base = None
    bc = Path(gen.get("texture") or ".").parent / "base_color.txt"
    if image and bc.exists():
        base = tuple(float(x) for x in bc.read_text(encoding="utf-8").split(","))
    return ("import bpy\n\n"
            f"obj = import_generated({name!r}, {fwd(gen['glb'])!r}, size={sz!r}, image={fwd(image)!r}, "
            f"base_color={base!r})\n"
            f"asset({name!r}, [obj])\n")

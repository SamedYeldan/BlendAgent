r"""Download the free CC0 PBR texture sets the materials use (Poly Haven, public domain), 1K JPG:
colour, OpenGL normal and roughness maps -> assets/textures/<id>/{diff,nor,rough}.jpg + tile.txt (real size of
one repeat in metres) + tint.jpg (grey version with the same pattern, recoloured in Blender to any requested
colour: a coloured photo cannot be tinted to every colour by multiplying). Without them every material stays procedural, so this is optional.

    .venv\Scripts\python.exe -m blendagent.tools.textures            all sets (~30 MB)
    .venv\Scripts\python.exe -m blendagent.tools.textures --list     what is used / already here
"""

from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "assets" / "textures"
API = "https://api.polyhaven.com"
UA = {"User-Agent": "BlendAgent-texture-fetch"}

SETS = {   # id: what uses it (parts/materials.py)
    "oak_veneer_01": "mat_wood (all species, tinted)",
    "weathered_brown_planks": "mat_wood weathered",
    "rough_linen": "mat_fabric linen / cotton (tinted)",
    "velour_velvet": "mat_fabric velvet (tinted)",
    "poly_wool_herringbone": "mat_fabric wool (tinted)",
    "brown_leather": "mat_fabric leather (tinted)",
    "rusty_metal_02": "mat_metal rusty",
    "rock_face_03": "mat_stone granite",
    "marble_01": "mat_stone marble",
    "concrete_floor_02": "mat_stone concrete",
    "red_brick_03": "mat_stone brick",
    "bark_brown_02": "mat_plant bark",
}
MAPS = {"diff": "Diffuse", "nor": "nor_gl", "rough": "Rough"}


def _get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def have(set_id: str) -> bool:
    return all((DIR / set_id / f"{k}.jpg").exists() for k in MAPS) and (DIR / set_id / "tint.jpg").exists()


def make_tint(set_id: str, target: float = 0.78) -> None:
    """Grey copy of the colour map, brightened so its mean is `target` (sRGB): multiplying it by a colour
    gives that colour with the texture's pattern."""
    from PIL import Image, ImageOps
    im = ImageOps.grayscale(Image.open(DIR / set_id / "diff.jpg"))
    px = list(im.getdata())
    mean = sum(px) / len(px) / 255
    k = target / max(mean, 1e-3)
    im = im.point(lambda v: max(0, min(255, round(v * k))))
    im.convert("RGB").save(DIR / set_id / "tint.jpg", quality=92)


def download(set_id: str, res: str = "1k") -> int:
    """Fetch one set; returns the bytes written (0 if it was already here)."""
    if have(set_id):
        return 0
    if all((DIR / set_id / f"{k}.jpg").exists() for k in MAPS):
        make_tint(set_id)
        return 0
    files = json.loads(_get(f"{API}/files/{set_id}"))
    out = DIR / set_id
    out.mkdir(parents=True, exist_ok=True)
    total = 0
    for key, name in MAPS.items():
        url = files[name][res]["jpg"]["url"]
        if not url.startswith("https://dl.polyhaven.org/"):
            raise ValueError(f"unexpected download host: {url}")
        data = _get(url)
        (out / f"{key}.jpg").write_bytes(data)
        total += len(data)
    try:
        dims = json.loads(_get(f"{API}/info/{set_id}")).get("dimensions")   # [width_mm, height_mm]
        if dims:
            (out / "tile.txt").write_text(str(round(float(dims[0]) / 1000, 3)), encoding="utf-8")
    except Exception:  # noqa: BLE001 - the size is optional (default 1 m)
        pass
    make_tint(set_id)
    return total


def main() -> None:
    if "--list" in sys.argv:
        for k, v in SETS.items():
            print(f"{'ok ' if have(k) else '-- '} {k:<24} {v}")
        return
    total = 0
    for k in SETS:
        n = download(k)
        total += n
        print(f"{k:<24} {'already here' if not n else f'{n / 1e6:.1f} MB'}")
    print(f"done, {total / 1e6:.1f} MB -> {DIR}")


if __name__ == "__main__":
    main()

r"""Test every part in Blender: run its EXAMPLE, validate the geometry, render it (Blender only, no Groq).

    .venv\Scripts\python.exe -m blendagent.parts.test_parts                 all parts
    .venv\Scripts\python.exe -m blendagent.parts.test_parts make_vessel ... only these
    add --beauty for the EEVEE showcase render (slower) and --sheet to build the gallery contact sheet

Results: outputs/_parts/<part>/ (renders, result.json) and outputs/_parts/summary.json; contact sheet
outputs/_parts/gallery.png. A part passes when the example runs, the validator reports no error, and the part
file loaded without errors.
"""

from __future__ import annotations

import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from blendagent.parts import catalog
from blendagent.tools.executor import execute_script, render_beauty
from blendagent.tools.validator import validate_scene

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs" / "_parts"


def test_one(name: str, beauty: bool = False) -> dict:
    part = catalog()[name]
    code = part["example"]
    target = OUT / name
    r = execute_script(code, run_name=name, out_root=OUT / "_tmp", resolution=384)
    if target.exists():
        shutil.rmtree(target)
    shutil.move(r["out_dir"], target)
    rep = validate_scene(r.get("objects") or [])
    errors = [i for i in rep["issues"] if i["severity"] == "error"]
    ok = bool(r["success"]) and not errors and not r.get("parts_errors")
    beauty_png = None
    if ok and beauty:
        beauty_png = render_beauty(str(target / "scene.blend"))
    res = {"name": name, "category": part["category"], "ok": ok, "seconds": r["seconds"],
           "error": (r.get("error") or "")[-800:] or None, "parts_errors": r.get("parts_errors"),
           "issues": rep["issues"], "size": rep["stats"].get("size"), "objects": rep["stats"].get("parts"),
           "beauty": beauty_png}
    (target / "test.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


def contact_sheet(results: list[dict], cell: int = 256, cols: int = 8) -> Path:
    from PIL import Image, ImageDraw
    items = [r for r in results]
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell, rows * (cell + 22)), (245, 245, 247))
    draw = ImageDraw.Draw(sheet)
    for i, r in enumerate(items):
        d = OUT / r["name"]
        src = Path(r["beauty"]) if r.get("beauty") else d / "render_iso.png"
        x, y = (i % cols) * cell, (i // cols) * (cell + 22)
        if src.exists():
            im = Image.open(src).convert("RGB")
            im.thumbnail((cell, cell))
            sheet.paste(im, (x + (cell - im.width) // 2, y + (cell - im.height) // 2))
        draw.text((x + 6, y + cell + 4), ("" if r["ok"] else "FAIL ") + r["name"].replace("make_", ""),
                  fill=(20, 20, 20) if r["ok"] else (200, 30, 30))
    path = OUT / "gallery.png"
    sheet.save(path)
    return path


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    beauty = "--beauty" in sys.argv
    names = args or list(catalog())
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda n: test_one(n, beauty), names))
    shutil.rmtree(OUT / "_tmp", ignore_errors=True)
    summary_path = OUT / "summary.json"
    old = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}
    old.update({r["name"]: r for r in results})
    old = {k: v for k, v in old.items() if k in catalog()}
    summary_path.write_text(json.dumps(old, indent=1), encoding="utf-8")
    for r in results:
        line = f"{'ok  ' if r['ok'] else 'FAIL'} {r['name']:<26} {r['seconds']:>5}s size={r['size']}"
        print(line)
        if not r["ok"]:
            print("     ", (r["error"] or "").strip().splitlines()[-1:] or "", r["parts_errors"] or "",
                  [i["message"] for i in r["issues"] if i["severity"] == "error"])
    print(f"{sum(r['ok'] for r in results)}/{len(results)} passed")
    if "--sheet" in sys.argv:
        print("sheet:", contact_sheet(sorted(old.values(), key=lambda r: (r["category"], r["name"]))))


if __name__ == "__main__":
    main()

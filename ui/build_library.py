r"""Render every RAG example (knowledge/*.py) once, for the UI's library gallery and 3D viewer.

    .venv\Scripts\python.exe -m ui.build_library          (Blender only, no Groq)

Each example is run in Blender into outputs/_library/<id>/ (renders, scene.blend, result.json).
Already rendered examples are skipped unless their file changed.
"""

from __future__ import annotations

import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from blendagent.tools.executor import execute_script

ROOT = Path(__file__).resolve().parents[1]
LIB_OUT = ROOT / "outputs" / "_library"


def build_one(path: Path) -> str:
    target = LIB_OUT / path.stem
    stamp = target / "source_mtime.txt"
    if stamp.exists() and stamp.read_text() == str(path.stat().st_mtime) and (target / "render_iso.png").exists():
        return f"skip {path.stem}"
    tmp_root = LIB_OUT / "_tmp"
    r = execute_script(path.read_text(encoding="utf-8"), run_name=path.stem, out_root=tmp_root, resolution=384)
    if target.exists():
        shutil.rmtree(target)
    shutil.move(r["out_dir"], target)
    res = json.loads((target / "result.json").read_text(encoding="utf-8"))
    res["renders"] = {k: str(target / Path(v).name) for k, v in (res.get("renders") or {}).items()}
    res["blend_path"] = str(target / "scene.blend")
    (target / "result.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    stamp.write_text(str(path.stat().st_mtime))
    return f"{'ok  ' if r['success'] else 'FAIL'} {path.stem} ({r['seconds']}s)"


def main() -> None:
    files = sorted((ROOT / "knowledge").glob("*.py"))
    if len(sys.argv) > 1:
        files = [f for f in files if f.stem in sys.argv[1:]]
    LIB_OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for line in pool.map(build_one, files):
            print(line, flush=True)
    shutil.rmtree(LIB_OUT / "_tmp", ignore_errors=True)


if __name__ == "__main__":
    main()

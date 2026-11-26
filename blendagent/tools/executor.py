"""Run a bpy script in a headless Blender and return what happened.

Plain Python with a clean signature so it can be wrapped as an MCP tool later.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BLENDER_SIDE = Path(__file__).with_name("blender_side.py")
DEFAULT_BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"


def blender_path() -> str:
    return os.environ.get("BLENDER_PATH", DEFAULT_BLENDER)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:40] or "run"


def execute_script(
    code: str,
    run_name: str = "run",
    out_root: str | os.PathLike | None = None,
    render: bool = True,
    resolution: int = 512,
    timeout: int = 180,
    beauty: bool = False,
) -> dict:
    """Execute bpy `code` in Blender (background mode).

    Returns a dict with:
      success     – True if the script ran without an exception
      error       – traceback text, or None
      objects     – list of {name, type, location, dimensions, bbox_min, bbox_max, ...}
      scene_bounds– overall bbox of all geometry, or None
      blend_path  – saved .blend file
      renders     – {"front", "side", "top": orthographic png, "iso": 3/4 view png}
      out_dir     – folder holding all files for this run
      seconds     – wall-clock time
    """
    out_root = Path(out_root) if out_root else PROJECT_ROOT / "outputs"
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = (out_root / f"{stamp}_{_slug(run_name)}").resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    script_path = out_dir / "script.py"
    script_path.write_text(code, encoding="utf-8")

    cmd = [
        blender_path(), "-b", "--factory-startup",
        "--python", str(BLENDER_SIDE), "--",
        "--script", str(script_path), "--out", str(out_dir),
        "--resolution", str(resolution),
    ]
    if not render:
        cmd.append("--no-render")
    if beauty:
        cmd.append("--beauty")

    start = time.time()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                              encoding="utf-8", errors="replace")
        log = proc.stdout + "\n" + proc.stderr
    except subprocess.TimeoutExpired:
        log = f"Blender timed out after {timeout}s"
    (out_dir / "blender_log.txt").write_text(log, encoding="utf-8")

    result_file = out_dir / "result.json"
    if result_file.exists():
        result = json.loads(result_file.read_text(encoding="utf-8"))
    else:
        result = {"success": False, "objects": [], "renders": {}, "blend_path": None,
                  "error": "Blender did not produce result.json. Log tail:\n" + log[-2000:]}

    result["out_dir"] = str(out_dir)
    result["seconds"] = round(time.time() - start, 2)
    result_file.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def render_beauty(blend_path: str, timeout: int = 240) -> str | None:
    """Showcase render (materials, soft studio light, EEVEE) of a saved .blend -> render_beauty.png next to it.
    Slower than the check renders (~20-40 s), so the pipeline only does it for the final result."""
    blend = Path(blend_path).resolve()          # absolute: Blender resolves relative output paths oddly
    out = blend.with_name("render_beauty.png")
    if not blend.exists():
        return None
    cmd = [blender_path(), "-b", str(blend), "--factory-startup", "--python",
           str(Path(__file__).with_name("beauty.py")), "--", "--out", str(out)]
    try:
        subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return None
    return str(out) if out.exists() and out.stat().st_mtime >= blend.stat().st_mtime else None


if __name__ == "__main__":
    # Quick smoke test: a hand-written cube.
    demo = "import bpy\nbpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 1))\n"
    res = execute_script(demo, run_name="cube_test")
    print(json.dumps(res, indent=2))

"""Export the meshes of a saved .blend as JSON (world-space triangles per object) for the UI's 3D viewer.

Two halves in one file:
  - export_mesh(blend_path) runs in our venv: starts `blender -b <blend> --python mesh_export.py -- --out <json>`
    and caches the result next to the .blend (mesh.json).
  - when executed INSIDE Blender (bpy importable), it writes that JSON (modifiers applied, curves/text
    converted through the evaluated depsgraph). Only the standard library + bpy are used on that side.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

MAX_TRIANGLES = 60000   # whole scene; objects are decimated by stride above this (keeps the browser fast)


def export_mesh(blend_path: str, force: bool = False, timeout: int = 120) -> dict | None:
    """Return {"objects": [{name, x, y, z, i, j, k}], "bounds": ...} for a .blend (cached as mesh.json)."""
    from blendagent.tools.executor import blender_path   # venv side only

    blend = Path(blend_path)
    out = blend.with_name("mesh.json")
    if out.exists() and not force and out.stat().st_mtime >= blend.stat().st_mtime:
        return json.loads(out.read_text(encoding="utf-8"))
    if not blend.exists():
        return None
    cmd = [blender_path(), "-b", str(blend), "--factory-startup", "--python", str(Path(__file__).resolve()),
           "--", "--out", str(out)]
    subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
    return json.loads(out.read_text(encoding="utf-8")) if out.exists() else None


def _blender_main() -> None:
    import bpy  # noqa: PLC0415

    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out_path = argv[argv.index("--out") + 1]
    deps = bpy.context.evaluated_depsgraph_get()
    objects, total = [], 0
    for obj in bpy.context.scene.objects:
        if obj.type not in {"MESH", "CURVE", "SURFACE", "META", "FONT"} or obj.hide_render:
            continue
        ev = obj.evaluated_get(deps)
        try:
            mesh = ev.to_mesh()
        except RuntimeError:
            continue
        if mesh is None:
            continue
        mesh.calc_loop_triangles()
        mw = ev.matrix_world
        verts = [mw @ v.co for v in mesh.vertices]
        tris = [tuple(t.vertices) for t in mesh.loop_triangles]
        objects.append({"name": obj.name, "parent": obj.parent.name if obj.parent else None,
                        "verts": [[round(c, 5) for c in v] for v in verts], "tris": tris})
        total += len(tris)
        ev.to_mesh_clear()

    stride = max(1, -(-total // MAX_TRIANGLES))   # ceil division
    result = {"objects": [], "triangles": total, "stride": stride}
    lo, hi = [1e9] * 3, [-1e9] * 3
    for o in objects:
        tris = o["tris"][::stride] if stride > 1 else o["tris"]
        xs, ys, zs = zip(*o["verts"]) if o["verts"] else ((), (), ())
        for v in o["verts"]:
            for a in range(3):
                lo[a], hi[a] = min(lo[a], v[a]), max(hi[a], v[a])
        result["objects"].append({
            "name": o["name"], "parent": o["parent"], "x": list(xs), "y": list(ys), "z": list(zs),
            "i": [t[0] for t in tris], "j": [t[1] for t in tris], "k": [t[2] for t in tris]})
    result["bounds"] = {"min": lo, "max": hi} if objects else None
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f)


if __name__ == "__main__":
    try:
        import bpy  # noqa: F401
    except ImportError:
        print(json.dumps(export_mesh(sys.argv[1], force=True), indent=1)[:500])
    else:
        _blender_main()

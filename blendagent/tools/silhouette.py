"""Silhouette check: does the object's outline have the right SHAPE (not just the right size)?

The front render is orthographic, so the object's width at each height can be measured straight from the
image (pixels that differ from the background). The scout gives the expected outline as relative widths at
relative heights, e.g. a Turkish tea glass: thin waist in the lower third, widest at the rim. Comparing the two
catches shape mistakes a bounding-box validator cannot see (a waist in the wrong place, a straight cylinder
instead of a tulip), deterministically and without an LLM.

Plain Python + Pillow/numpy; works on any render_front.png from execute_script.
"""

from __future__ import annotations

import numpy as np
from PIL import Image

TOLERANCE = 0.15     # allowed difference in relative width (fraction of the widest point)


def measure(front_png: str, heights: list[float]) -> list[float] | None:
    """Relative width (0..1 of the widest row) at each relative height (0 = bottom, 1 = top)."""
    a = np.asarray(Image.open(front_png).convert("RGB")).astype(int)
    bg = a[2, 2]
    mask = np.abs(a - bg).sum(axis=2) > 18
    rows = np.where(mask.any(axis=1))[0]
    if len(rows) < 10:
        return None
    top, bottom = rows.min(), rows.max()

    def width(r):
        band = mask[max(r - 1, top):min(r + 2, bottom + 1)]       # 3 rows, ignores single-pixel noise
        cols = np.where(band.any(axis=0))[0]
        return float(cols.max() - cols.min() + 1) if len(cols) else 0.0

    widest = max(width(r) for r in range(top, bottom + 1, max(1, (bottom - top) // 80)))
    if widest <= 0:
        return None
    out = []
    for h in heights:
        h = min(max(float(h), 0.03), 0.97)       # stay off the very rim / base edge
        r = int(round(bottom - (bottom - top) * h))
        out.append(round(width(r) / widest, 3))
    return out


def check(front_png: str | None, target: list | None) -> list[dict]:
    """target: [[relative height, relative width], ...]. Returns validator-style error issues (empty = ok)."""
    if not front_png or not target:
        return []
    try:
        pts = [(float(h), float(w)) for h, w in target if 0 <= float(h) <= 1 and 0 <= float(w) <= 1.2]
    except (TypeError, ValueError):
        return []
    if len(pts) < 3:
        return []
    pts.sort()
    # measure() reads the very bottom / top rows a little inside (0.03 .. 0.97): compare the target at the SAME
    # heights (interpolated), otherwise a correct outline that widens quickly above the base is rejected
    pts = [(min(max(h, 0.03), 0.97), float(np.interp(min(max(h, 0.03), 0.97), [p[0] for p in pts], [p[1] for p in pts])))
           for h, _ in pts]
    got = measure(front_png, [h for h, _ in pts])
    if got is None:
        return []
    bad = [(h, w, g) for (h, w), g in zip(pts, got) if abs(g - w) > TOLERANCE]
    if not bad:
        return []
    detail = "; ".join(f"at {int(h * 100)}% height the width is {g:.2f} of the widest point but should be ~{w:.2f}"
                       for h, w, g in bad)
    return [{"severity": "error", "check": "silhouette",
             "message": f"The outline (front view) has the wrong shape: {detail}. "
                        f"Expected outline (height: width) = {[(round(h, 2), round(w, 2)) for h, w in pts]}; "
                        f"measured = {[(round(h, 2), g) for (h, _), g in zip(pts, got)]}."}]

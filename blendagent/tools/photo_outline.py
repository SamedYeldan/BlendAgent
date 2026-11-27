"""Read the real outline of an object from product photos (no LLM): relative width at each height.

Turned objects (glasses, vases, bottles, lamps) are defined by their outline, and LLMs guess those numbers
badly (a tea glass with its waist and bulb swapped). Product photos on a plain background show the real outline,
so we measure it in pixels:

  1. keep only photos with a clean, plain border (isolated product shots),
  2. object mask = pixels that differ from the background colour, or strong edges (transparent glass shows
     mostly edges),
  3. width per row = leftmost..rightmost mask pixel; a sudden wide band at the bottom (a saucer, a coaster,
     a reflection) is cut off,
  4. several photos must agree, then their median is the outline.

Returns [[relative height, width as a fraction of the widest point], ...] bottom to top, plus the photo's
height / width ratio. Plain Python + Pillow / numpy.
"""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageFilter

HEIGHTS = (0.0, 0.08, 0.18, 0.3, 0.42, 0.55, 0.7, 0.85, 1.0)


def _crop_banners(a: np.ndarray) -> np.ndarray:
    """Stock photos often carry a solid banner (logo bar) at the bottom or top: crop those rows off."""
    def banner(row):
        return row.std(axis=0).mean() < 25 and row.mean() < 120 or (row.std(axis=0).mean() < 8 and row.mean() < 200)
    b = len(a)
    while b > len(a) * 0.75 and banner(a[b - 1]):
        b -= 1
    t = 0
    while t < len(a) * 0.15 and banner(a[t]):
        t += 1
    return a[t:b]


def _clean_background(a: np.ndarray) -> tuple[bool, np.ndarray]:
    """Plain border = an isolated product photo. Returns (is_clean, background colour). The bottom edge is
    ignored (shadows, reflections, table edges)."""
    h = len(a)
    border = np.concatenate([a[:4].reshape(-1, 3), a[: int(h * 0.8), :4].reshape(-1, 3),
                             a[: int(h * 0.8), -4:].reshape(-1, 3)])
    bg = np.median(border, axis=0)
    spread = np.percentile(np.abs(border - bg).sum(axis=1), 90)
    return bool(spread < 40), bg


def _mask(img: Image.Image, bg: np.ndarray) -> np.ndarray:
    a = np.asarray(img).astype(int)
    diff = np.abs(a - bg).sum(axis=2) > 45
    edges = np.asarray(img.convert("L").filter(ImageFilter.FIND_EDGES)).astype(int) > 40
    m = diff | edges
    m[:3], m[-3:], m[:, :3], m[:, -3:] = False, False, False, False
    m[m.mean(axis=1) > 0.85] = False                  # full-width lines (table edge, cropped banner seam)
    return m


def _row_widths(m: np.ndarray) -> tuple[np.ndarray, int, int] | None:
    """Width per row for a TURNED (symmetric) object: twice the smaller half-width around the object's centre
    line, so a spoon or a handle sticking out on one side does not count."""
    rows = np.where(m.sum(axis=1) >= 2)[0]
    if len(rows) < 30:
        return None
    top, bottom = rows.min(), rows.max()
    lr = []
    for r in range(top, bottom + 1):
        cols = np.where(m[max(r - 1, top):r + 2].any(axis=0))[0]
        lr.append((cols.min(), cols.max()) if len(cols) >= 2 else None)
    centres = [(a + b) / 2 for a, b in (x for x in lr if x)]
    if not centres:
        return None
    c = float(np.median(centres))
    widths = np.array([2 * min(c - x[0], x[1] - c) + 1 if x and x[0] < c < x[1] else 0 for x in lr])
    return widths, top, bottom


def _cut_base_band(widths: np.ndarray) -> tuple[np.ndarray, bool]:
    """Find a saucer / coaster / plate under the object: a band at the bottom much wider than the object above
    it (returns the widths above it and True: the object's own bottom is hidden, so the caller drops the photo).
    Also drops thin things sticking out at the top (a pouring stream, a spoon, a straw)."""
    n = len(widths)
    if n < 10:
        return widths, False
    upper = max(float(np.median(widths[: int(n * 0.5)])), 1.0)
    for i in range(int(n * 0.5), n):
        if widths[i] > 1.45 * upper:
            # the saucer starts where the width JUMPS most (its rim), not where it first exceeds the threshold
            lo = max(int(n * 0.4), i - 40)
            jumps = [widths[j] - widths[max(j - 4, 0)] for j in range(lo, i + 1)]
            j = lo + int(np.argmax(jumps)) - 4
            return widths[:max(j, 10)], True
    start = 0
    while start < len(widths) // 3 and widths[start] < 0.3 * widths.max():
        start += 1
    return widths[start:], False


def outline_from_image(path: str, heights=HEIGHTS) -> dict | None:
    """{"outline": [[h, w], ...], "aspect": height / width} for one photo, or None if it is not usable."""
    try:
        img = Image.open(path).convert("RGB")
    except Exception:  # noqa: BLE001
        return None
    img.thumbnail((400, 400))
    arr = _crop_banners(np.asarray(img).astype(int))
    img = Image.fromarray(arr.astype("uint8"))
    clean, bg = _clean_background(arr)
    if not clean:
        return None
    res = _row_widths(_mask(img, bg))
    if res is None:
        return None
    widths, hidden_base = _cut_base_band(res[0])
    # smooth (3-row median) and drop empty rows at the ends
    widths = np.array([np.median(widths[max(i - 2, 0):i + 3]) for i in range(len(widths))])
    nz = np.where(widths > 0)[0]
    if len(nz) < 30:
        return None
    widths = widths[nz.min():nz.max() + 1]
    widest = widths.max()
    h = len(widths)
    if widest < 15 or widest > img.width * 0.95 or h > img.height * 0.98:
        return None                                   # tiny, or cut off by the frame
    rim = float(widths[: max(2, int(h * 0.05))].max())
    # the upper outline in rim-width units (comparable between a full photo and one with a hidden base)
    profile = [float(widths[int(k * rim / 20)] / rim) for k in range(int((h - 1) * 20 / rim) + 1)]
    if hidden_base:              # standing in a saucer: the real bottom is hidden, only the upper part counts
        return {"partial": True, "profile": profile}
    out = []
    for t in heights:
        if t >= 0.97:          # the rim is seen slightly from above (an ellipse): take the widest of the top rows
            w = widths[: max(2, int(h * 0.05))].max()
        else:
            w = widths[int(round((h - 1) * (1 - max(t, 0.02))))]       # row 0 = top
        out.append([round(float(t), 2), round(float(w / widest), 3)])
    return {"outline": out, "aspect": round(float(h / widest), 3), "profile": profile, "partial": False}


def _profiles_agree(a: list[float], b: list[float], tol: float = 0.08) -> bool:
    n = min(len(a), len(b))
    return n >= 8 and float(np.mean(np.abs(np.array(a[:n]) - np.array(b[:n])))) <= tol


def outline_from_photos(paths: list[str], heights=HEIGHTS, agree: float = 0.15) -> dict | None:
    """Outline from several photos. Needs 2+ full photos that agree (median), or 1 full photo whose upper outline
    is confirmed by 2+ photos where the base is hidden (e.g. a glass in its saucer). None otherwise (then keep the
    guessed outline). Returns {"outline", "aspect", "photos": n used}."""
    got = [o for o in (outline_from_image(p, heights) for p in paths) if o]
    full = [o for o in got if not o["partial"]]
    partial = [o for o in got if o["partial"]]
    if len(full) >= 2:
        arr = np.array([[w for _, w in o["outline"]] for o in full])
        med = np.median(arr, axis=0)
        keep = [i for i in range(len(full)) if np.abs(arr[i] - med).max() <= agree * 1.6]
        if len(keep) >= 2:
            med = np.median(arr[keep], axis=0)
            aspect = float(np.median([full[i]["aspect"] for i in keep]))
            return {"outline": [[float(h), round(float(w), 3)] for h, w in zip(heights, med)],
                    "aspect": round(aspect, 3), "photos": len(keep)}
    best = None
    for f in full:
        confirm = sum(_profiles_agree(f["profile"], p["profile"]) for p in partial + [g for g in full if g is not f])
        if confirm >= 2 and (best is None or confirm > best[0]):
            best = (confirm, f)
    if best:
        f = best[1]
        return {"outline": f["outline"], "aspect": f["aspect"], "photos": best[0] + 1}
    return None


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        print(p, outline_from_image(p))
    if len(sys.argv) > 2:
        print("combined:", outline_from_photos(sys.argv[1:]))

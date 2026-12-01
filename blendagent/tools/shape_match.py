"""Objective shape score: how well does the model's silhouette match REAL photos of the object? (no LLM)

  1. the object is cut out of each reference photo with a local, free segmentation model (rembg, IS-Net,
     CPU; masks are cached next to the photos),
  2. the render (the "photo" view: front-right, slightly above, like a product shot; or the front view for
     turned objects) gives the model's mask (pixels that differ from the plain background),
  3. both masks are cropped to their bounding box, scaled to the same box and compared (IoU), also mirrored
     (a photo taken from the left); the best photo counts.

The score (0..1) is a deterministic, reproducible metric for the benchmark and a signal for the agents
("the outline matches the photos only 41%"). Plain Python + numpy / Pillow (+ rembg for the photos).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

SIZE = 128
_session = None


def _rembg():
    global _session
    if _session is None:
        from rembg import new_session
        _session = new_session("isnet-general-use")
    return _session


def photo_mask(path: str) -> np.ndarray | None:
    """Boolean mask of the main object in a photo (cached as <photo>.mask.png). None if it fails."""
    p = Path(path)
    cache = p.with_suffix(p.suffix + ".mask.png")
    try:
        if cache.exists():
            m = np.asarray(Image.open(cache).convert("L")) > 127
        else:
            from rembg import remove
            im = Image.open(p).convert("RGB")
            im.thumbnail((512, 512))
            mk = remove(im, session=_rembg(), only_mask=True)
            mk.save(cache)
            m = np.asarray(mk.convert("L")) > 127
    except Exception:  # noqa: BLE001 - best effort
        return None
    return _largest_blob(m) if m.sum() > 50 else None


def render_mask(path: str) -> np.ndarray | None:
    try:
        a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    except Exception:  # noqa: BLE001
        return None
    bg = np.median(np.concatenate([a[:3].reshape(-1, 3), a[-3:].reshape(-1, 3)]), axis=0)
    m = np.abs(a - bg).sum(axis=2) > 18
    return m if m.sum() > 50 else None


def _largest_blob(m: np.ndarray) -> np.ndarray:
    """Keep the biggest connected region (drops a stray second object / a reflection)."""
    h, w = m.shape
    lab = np.zeros((h, w), dtype=np.int32)
    best, best_n, cur = 0, 0, 0
    ys, xs = np.nonzero(m)
    for y0, x0 in zip(ys[::7], xs[::7]):           # flood fill from sparse seeds (fast enough at 512 px)
        if lab[y0, x0]:
            continue
        cur += 1
        stack, n = [(y0, x0)], 0
        lab[y0, x0] = cur
        while stack:
            y, x = stack.pop()
            n += 1
            for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= yy < h and 0 <= xx < w and m[yy, xx] and not lab[yy, xx]:
                    lab[yy, xx] = cur
                    stack.append((yy, xx))
        if n > best_n:
            best, best_n = cur, n
    return lab == best if best else m


def _normalise(m: np.ndarray, size: int = SIZE) -> np.ndarray:
    ys, xs = np.nonzero(m)
    crop = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    im = Image.fromarray((crop * 255).astype("uint8")).resize((size, size), Image.BILINEAR)
    return np.asarray(im) > 127


def _iou(a: np.ndarray, b: np.ndarray) -> float:
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else 0.0


def _aspect(m: np.ndarray) -> float:
    ys, xs = np.nonzero(m)
    return (ys.max() - ys.min() + 1) / (xs.max() - xs.min() + 1)


def shape_score(render_png: str | None, photos: list[str]) -> dict | None:
    """{"iou": best balanced IoU 0..1 (object + gaps inside the box), "aspect_error": relative difference of height / width,
    "score": iou penalised by the aspect error, "photos": n compared} or None (no usable masks)."""
    if not render_png or not photos:
        return None
    r = render_mask(render_png)
    if r is None:
        return None
    rn, ra = _normalise(r), _aspect(r)
    rows = []
    for p in photos:
        m = photo_mask(p)
        if m is None:
            continue
        pn = _normalise(m)
        # balanced IoU: the object AND the empty space inside its box (gaps between slats, a handle's hole)
        iou = max((_iou(rn, c) + _iou(~rn, ~c)) / 2 for c in (pn, pn[:, ::-1]))
        aerr = abs(_aspect(m) - ra) / max(ra, 1e-6)
        rows.append((iou * max(0.0, 1 - aerr), iou, aerr))
    if not rows:
        return None
    best = max(rows)
    return {"score": round(float(best[0]), 3), "iou": round(float(best[1]), 3), "aspect_error": round(float(best[2]), 3),
            "photos": len(rows)}


def comparison_image(render_png: str, photos: list[str], out_png: str) -> str | None:
    """Side by side: the best-matching photo mask and the render mask (for the UI / the critic)."""
    r = render_mask(render_png)
    if r is None:
        return None
    rn = _normalise(r, 160)
    best, best_iou = None, -1.0
    for p in photos:
        m = photo_mask(p)
        if m is None:
            continue
        pn = _normalise(m, 160)
        for cand in (pn, pn[:, ::-1]):
            v = _iou(rn, cand)
            if v > best_iou:
                best, best_iou = cand, v
    if best is None:
        return None
    rgb = np.zeros((160, 160, 3), dtype="uint8")
    rgb[best & rn] = (240, 240, 240)          # both
    rgb[best & ~rn] = (230, 70, 70)           # only in the photo (missing in the model)
    rgb[~best & rn] = (70, 140, 240)          # only in the model (extra)
    Image.fromarray(rgb).resize((320, 320), Image.NEAREST).save(out_png)
    return out_png

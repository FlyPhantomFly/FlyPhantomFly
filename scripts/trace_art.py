#!/usr/bin/env python3
"""Trace the avatar into profile/phantom.txt.

The silhouette comes from a matting model, the parts from SAM, and the
folds and eyes from the avatar itself:

  rembg (u2net)      -> subject mask, no mountains
  SAM vit_b          -> head / wings / body masks, so the collar and the
                        wing seams become real lines
  avatar edges       -> cape folds inside the body
  avatar eye pixels  -> punched out, and printed in char coordinates

Usage:
  SAM_CKPT=/path/sam_vit_b_01ec64.pth python3 scripts/trace_art.py \
      avatar.png profile/phantom.txt [--folds]

Needs the heavy extras, not the renderer:
  pip install rembg onnxruntime segment-anything
  pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu

Then copy the two eye coordinates it prints into render_profile.py.
"""

import os
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

CW, LH = 7 * 0.602, 7 * 1.15
MAX_COLS, MAX_ROWS = 135, 67

# SAM prompts on the 460x460 avatar: positive points, negative points, box
PARTS = {
    "head": ([(232, 170), (205, 120)], [(240, 330), (95, 235)], (158, 82, 308, 246)),
    "wing_l": ([(95, 235), (120, 180)], [(232, 170)], None),
    "wing_r": ([(385, 205), (365, 120)], [(232, 170)], None),
    "body": ([(240, 330), (215, 380)], [(232, 170), (95, 235)], None),
}
HEAD_FILL, REST_FILL = "▓", "░"
USE_FOLDS = "--folds" in sys.argv


def components(mask):
    h, w = mask.shape
    seen = np.zeros_like(mask, bool)
    out = []
    for y in range(h):
        for x in range(w):
            if mask[y, x] and not seen[y, x]:
                q = deque([(y, x)])
                seen[y, x] = True
                pts = []
                while q:
                    cy, cx = q.popleft()
                    pts.append((cy, cx))
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            q.append((ny, nx))
                out.append(pts)
    return out


def erode(a, n=1):
    for _ in range(n):
        p = np.pad(a, 1, constant_values=True)
        a = a & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    return a


def dilate(a, n=1):
    for _ in range(n):
        p = np.pad(a, 1, constant_values=False)
        a = (
            a
            | p[:-2, 1:-1]
            | p[2:, 1:-1]
            | p[1:-1, :-2]
            | p[1:-1, 2:]
            | p[:-2, :-2]
            | p[:-2, 2:]
            | p[2:, :-2]
            | p[2:, 2:]
        )
    return a


def segment(avatar: Image.Image):
    """Subject mask from rembg, part masks from SAM."""
    from rembg import new_session, remove
    from segment_anything import SamPredictor, sam_model_registry

    mask = remove(avatar, session=new_session("u2net"), only_mask=True)
    subject = np.array(mask.convert("L")) > 127

    ckpt = os.environ.get("SAM_CKPT")
    if not ckpt:
        raise SystemExit("set SAM_CKPT to sam_vit_b_01ec64.pth")
    sam = sam_model_registry["vit_b"](checkpoint=ckpt)
    predictor = SamPredictor(sam)
    predictor.set_image(np.array(avatar))

    parts = {}
    for name, (pos, neg, box) in PARTS.items():
        coords = np.array(pos + neg, dtype=float)
        labels = np.array([1] * len(pos) + [0] * len(neg), dtype=int)
        kwargs = dict(point_coords=coords, point_labels=labels, multimask_output=True)
        if box:
            kwargs["box"] = np.array(box, dtype=float)
        masks, scores, _ = predictor.predict(**kwargs)
        parts[name] = masks[int(np.argmax(scores))]
    return subject, parts


def main() -> None:
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    avatar_path, out_path = sys.argv[1], sys.argv[2]
    avatar = Image.open(avatar_path).convert("RGB")
    rgb = np.array(avatar).astype(int)
    gray = avatar.convert("L")
    lum = rgb.mean(2)

    subject_mask, part_masks = segment(avatar)
    subject = max(components(subject_mask), key=len)
    ys = [p[0] for p in subject]
    xs = [p[1] for p in subject]
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    pad = 3
    x0, y0, x1, y1 = max(0, x0 - pad), max(0, y0 - pad), min(rgb.shape[1] - 1, x1 + pad), min(rgb.shape[0] - 1, y1 + pad)
    sw, sh = x1 - x0 + 1, y1 - y0 + 1
    aspect = sw / sh
    cols = min(MAX_COLS, int(MAX_ROWS * aspect * LH / CW))
    rows = min(MAX_ROWS, round(cols * CW / (LH * aspect)))
    px_h = rows * 2
    print(f"subject {sw}x{sh} aspect {aspect:.3f} -> grid {cols}x{rows}")

    def grid(mask):
        return np.array(Image.fromarray((mask[y0:y1 + 1, x0:x1 + 1] * 255).astype(np.uint8)).resize((cols, px_h), Image.LANCZOS)) > 127

    sub = np.zeros_like(subject_mask)
    for py, px in subject:
        sub[py, px] = True
    M = grid(sub)
    parts = {n: grid(m) & M for n, m in part_masks.items()}

    outer = dilate(M & ~erode(M), 1)
    inner = erode(M, 1)
    seams = np.zeros_like(M)
    for P in parts.values():
        seams |= dilate(P & ~erode(P), 1) & inner

    folds = np.zeros_like(M)
    if USE_FOLDS:
        crop = gray.crop((x0, y0, x1 + 1, y1 + 1))
        e = ImageOps.autocontrast(crop).filter(ImageFilter.FIND_EDGES)
        e = ImageOps.autocontrast(e)
        folds_full = np.array(e) > 42
        for comp in components(folds_full):
            if len(comp) < 5:
                for py, px in comp:
                    folds_full[py, px] = False
        folds = np.array(Image.fromarray((folds_full * 255).astype(np.uint8)).resize((cols, px_h), Image.LANCZOS)) > 80
        folds &= erode(M, 2)

    eye_px = (lum > 175) & (rgb[:, :, 0] > 150)
    eyes = []
    eye_mask = np.zeros_like(subject_mask)
    for comp in components(eye_px):
        if len(comp) > 40:
            cy = sum(p[0] for p in comp) / len(comp)
            cx = sum(p[1] for p in comp) / len(comp)
            eyes.append((cx, cy, len(comp)))
            for py, px in comp:
                eye_mask[py, px] = True
    eyes.sort(key=lambda t: -t[2])
    eyes = sorted(eyes[:2], key=lambda t: t[0])
    eye_grid = grid(eye_mask)

    E = outer | seams | folds
    lines = []
    for r in range(rows):
        line = []
        for c in range(cols):
            t, b = M[2 * r, c], M[2 * r + 1, c]
            et, eb = E[2 * r, c], E[2 * r + 1, c]
            hole = eye_grid[2 * r, c] or eye_grid[2 * r + 1, c]
            if hole:
                line.append(" ")
            elif et or eb:
                line.append("█" if (t and b) else "▀" if et else "▄" if eb else " ")
            elif t or b:
                in_head = parts["head"][2 * r, c] or parts["head"][2 * r + 1, c]
                line.append(HEAD_FILL if in_head else REST_FILL)
            else:
                line.append(" ")
        lines.append("".join(line).rstrip())

    width = max(len(l) for l in lines)
    g = np.array([[ch != " " for ch in l.ljust(width)] for l in lines])
    comps = components(g)
    if len(comps) > 1:
        keep = set(max(comps, key=len))
        lines = ["".join(ch if (y, x) in keep else " " for x, ch in enumerate(l.ljust(width))).rstrip() for y, l in enumerate(lines)]

    Path(out_path).write_text("\n".join(lines) + "\n")
    print(f"wrote {out_path} ({cols}x{rows}, {len(comps)} component(s))")
    for cx, cy, n in eyes:
        print(f"eye {n}px -> char ({((cx - x0) / sw * cols):.1f}, {((cy - y0) / sh * rows):.1f})")


if __name__ == "__main__":
    main()

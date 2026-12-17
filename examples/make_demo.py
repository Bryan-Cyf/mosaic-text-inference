"""Build a deterministic pair of synthetic chat fixtures. No captured pixels."""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "mosaic-text-inference" / "scripts"))
from glyphs import glyphs
from matching import PROFILES

# Positions are measured in pixels, with a baseline 24 px below each bubble top.
# The text is fictional. The matcher receives only the rendered image.
MESSAGES = [
    (52, 20, "dark14", "周末去公园吗？"),
    (174, 74, "green14", "好呀，几点见？"),
    (52, 128, "dark14", "上午十点东门见"),
]
COLORS = {"green14": (53, 210, 141), "dark14": (47, 47, 48)}


def build():
    canvas = Image.new("RGB", (348, 184), (30, 30, 31))
    pen = ImageDraw.Draw(canvas)
    for left, top, profile, text in MESSAGES:
        bg = COLORS[profile]
        right = left + 24 + 14 * len(text)
        pen.rounded_rectangle((left, top, right - 1, top + 35), radius=8, fill=bg)
        if profile == "dark14":
            pen.ellipse((12, top + 3, 41, top + 32), fill="#f4c073")
            pen.ellipse((20, top + 11, 33, top + 24), fill="#1e1e1f")
            pen.polygon([(left, top + 13), (left - 5, top + 18), (left, top + 23)], fill=bg)
        else:
            pen.ellipse((306, top + 3, 335, top + 32), fill="#9cc7fb")
            pen.polygon([(320, top + 8), (330, top + 26), (311, top + 26)], fill="#1e1e1f")
            pen.polygon([(right-1, top+13), (right+4, top+18), (right-1, top+23)], fill=bg)

    clear = np.array(canvas)
    masked = clear.copy()
    for left, top, profile, text in MESSAGES:
        size, mode, channel, bg, contrast = PROFILES[profile]
        _, tiles = glyphs(text, size, mode)
        y, x = top + 9, left + 12
        ink = np.hstack(tiles)[2*size - 15:2*size + 3]
        alpha = np.asarray(contrast)[ink] / contrast[-1]
        foreground = np.array([225, 225, 229] if channel == "R" else [22, 22, 22])
        background = np.array(COLORS[profile])
        region = clear[y:y+18, x:x+ink.shape[1]]
        region[:] = np.rint(background + alpha[..., None] * (foreground - background))
        region[:, :, "RGB".index(channel)] = np.rint(bg + np.asarray(contrast)[ink])
        # Show 9 px cells with the fractional sampling grid used by the native preset.
        # Integrate channel sums along x and evaluate at each subpixel boundary.
        phase = .4 if channel == "R" else .316
        edges = x + phase + np.arange(12) * 8.996
        for row in (y, y + 9):
            columns = clear[row:row+9].mean(axis=0)
            integral = np.vstack([np.zeros(3), columns.cumsum(axis=0)])
            values = np.stack([np.interp(edges, np.arange(len(c)), c) for c in integral.T], axis=1)
            averages = np.diff(values, axis=0) / np.diff(edges)[:, None]
            masked[row:row+9, x:x+99] = np.rint(np.repeat(averages, 9, axis=0))
    return Image.fromarray(clear), Image.fromarray(masked)


if __name__ == "__main__":
    clear, masked = build()
    clear.save(HERE / "clear.png")
    masked.save(HERE / "mosaic.png")

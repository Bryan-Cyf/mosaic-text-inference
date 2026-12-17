"""Generate a standalone, light-background table with no chat layout."""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "mosaic-text-inference" / "scripts"))
from glyphs import glyphs

FIELDS = [
    ("主题", "城市摄影分享会"),
    ("地点", "市图书馆报告厅"),
    ("时间", "周六下午两点半"),
]
FIELD_LEFT = 122
ROW_TOPS = (59, 100, 141)
TILE = 9


def draw_text(image, left, top, text, color):
    _, tiles = glyphs(text, 14, 4)
    coverage = np.hstack(tiles)[13:31, :, None] / 8
    area = image[top:top+18, left:left+coverage.shape[1]]
    area[:] = np.rint(area * (1 - coverage) + np.array(color) * coverage)


def build_schedule():
    canvas = Image.new("RGB", (348, 184), "white")
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, 347, 46), fill="#183958")
    draw.rectangle((18, 15, 21, 30), fill="#79decd")
    draw.rectangle((0, 47, 92, 183), fill="#eef4f9")
    for y in (88, 129, 183):
        draw.line((0, y, 347, y), fill="#d9e3eb")
    clear = np.array(canvas)
    draw_text(clear, 32, 15, "活动日程", (255, 255, 255))
    for (label, value), y in zip(FIELDS, ROW_TOPS):
        draw_text(clear, 31, y, label, (43, 71, 95))
        draw_text(clear, FIELD_LEFT, y, value, (31, 47, 63))
    masked = clear.copy()
    for (_, value), y in zip(FIELDS, ROW_TOPS):
        for row in (y, y + TILE):
            for col in range(FIELD_LEFT, FIELD_LEFT + len(value) * 14, TILE):
                field = masked[row:row+TILE, col:col+TILE]
                field[:] = np.rint(field.mean(axis=(0, 1)))
    return Image.fromarray(clear), Image.fromarray(masked)


if __name__ == "__main__":
    original, pixelated = build_schedule()
    original.save(HERE / "schedule-clear.png")
    pixelated.save(HERE / "schedule.png")

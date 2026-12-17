"""Local screenshot inspection, candidate comparison and batch inference."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image


def inspect(rgb, box):
    left, top, right, bottom = box or (0, 0, rgb.shape[1], rgb.shape[0])
    if not (0 <= left < right <= rgb.shape[1] and 0 <= top < bottom <= rgb.shape[0]):
        raise ValueError("检查矩形越界")
    cut = rgb[top:bottom, left:right]
    out = {"size": [rgb.shape[1], rgb.shape[0]], "box": [left, top, right, bottom]}
    for axis, start, name in [(1, left, "x"), (0, top, "y")]:
        change = np.any(np.diff(cut, axis=axis) != 0, axis=2)
        fraction = change.mean(axis=1 - axis)
        jumps = np.flatnonzero(fraction >= .20) + start + 1
        gaps, times = np.unique(np.diff(jumps), return_counts=True)
        hist = sorted(zip(times.tolist(), gaps.tolist()), reverse=True)
        out[name] = dict(flat_fraction=round(float(1 - change.mean()), 3),
                         jumps=jumps[:100].tolist(), total=len(jumps),
                         gap_counts={d: n for n, d in hist[:6]})
    if box:
        colors, freq = np.unique(cut.reshape(-1, 3), return_counts=True, axis=0)
        out["distinct_colors"] = len(freq)
        out["most_common_rgb"] = [colors[i].tolist() for i in np.argsort(-freq)[:6]]
        if len(freq) < 3:
            out["note"] = "颜色极少，检查是否为纯色覆盖。"
        elif (min(out[d]["flat_fraction"] for d in ("x", "y")) < .65 or
              any(out[d]["gap_counts"].get(1, 0) >= max(4, out[d]["total"] * .45)
                  for d in ("x", "y"))):
            out["note"] = "边界较密，可能含缩放、压缩、清晰笔画或其他干扰。"
    return out


def native_jobs(rgb):
    # Only the native 36-pixel single-line layout has this exact rounded edge pair.
    for profile, color, channel in [("dark14", (47, 47, 48), 0),
                                    ("green14", (53, 210, 141), 1)]:
        same = np.all(rgb == color, axis=2)
        for y in range(6, len(same) - 29):
            diff = np.diff(same[y].astype(np.int8), prepend=0, append=0)
            for left, right in zip(np.flatnonzero(diff == 1), np.flatnonzero(diff == -1)):
                left, right = int(left), int(right)
                width = right - left
                count, extra = divmod(width - 24, 14)
                if extra or not 2 <= count <= 80:
                    continue
                if same[y - 1, left] or same[y - 1, right - 1]:
                    continue
                if not same[y - 1, left + 1:right - 1].all():
                    continue
                if not same[y + 25, left + 1:right - 1].all():
                    continue
                top = y - 6
                start, finish = left + 12, right - 12
                strip = rgb[top + 13:top + 25, start:finish, channel].astype(int)
                vx = np.count_nonzero(np.diff(strip, axis=1), axis=0)
                vy = np.count_nonzero(np.diff(strip, axis=0), axis=1)
                if not len(vy) or vy.max() < .35 * strip.shape[1]:
                    continue
                seam = int(vy.argmax()) + top + 14
                phase = np.bincount((np.arange(len(vx)) + start + 1) % 9, weights=vx)
                if phase.max() < max(6, .63 * phase.sum()):
                    continue
                x = start - (start - int(phase.argmax())) % 9
                cols = (finish - x + 8) // 9
                grid_top = seam - 9
                # Near a mask edge the nominal center may be outside the painted area.
                yield dict(profile=profile, origin=[start, top + 24], count=count,
                           grid=[x, grid_top, cols, 2], cell=[9, 9],
                           pitch=[8.996, 9], offset=[.4 if channel == 0 else .316, 0],
                           sample_rows=[seam - 2, seam + 1])


def process(args, path):
    with Image.open(path) as image:
        if "A" in image.getbands() and image.getextrema()[-1][0] < 255:
            raise ValueError("透明像素会影响色值，请先明确合成背景")
        rgb = np.asarray(image.convert("RGB"))
    if args.command == "scan":
        return inspect(rgb, args.box)
    from matching import match
    if args.command == "auto":
        jobs = sorted(native_jobs(rgb), key=lambda item: item["origin"][1])
        if not jobs:
            return {"note": "未找到适用的原尺寸深色气泡，请用 scan 和手动网格检查。"}
    else:
        raw = sys.stdin.read() if args.jobs == "-" else Path(args.jobs).read_text(encoding="utf-8-sig")
        jobs = json.loads(raw.lstrip("\ufeff"))
        if isinstance(jobs, dict):
            jobs = [jobs]
        if not isinstance(jobs, list) or not jobs:
            raise ValueError("需要非空 JSON 任务或任务数组")
    result = []
    for job in jobs:
        if not isinstance(job, dict):
            raise ValueError("每个任务必须是 JSON 对象")
        meta = {k: v for k, v in job.items() if k not in ("samples", "candidates", "alphabet")}
        try:
            data = match(rgb, job)
            if args.command == "auto":
                data.pop("alternatives_delta_sse", None)
                if data["best_fit"]["max_error"] > 2:
                    data["note"] = "预设偏差大，请手动校准。暂不采纳自动候选。"
                    data["best_fit"].pop("text")
            result.append({"job": meta, **data})
        except (ValueError, KeyError, TypeError, IndexError, RuntimeError) as exc:
            result.append({"job": meta, "error": str(exc)})
    return result


def main():
    for stream in (sys.stdout, sys.stdin):
        if stream and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    inspect_cmd = sub.add_parser("scan", help="检查色块边界和像素变化")
    inspect_cmd.add_argument("images", nargs="+")
    inspect_cmd.add_argument("--box", type=int, nargs=4, metavar=("L", "T", "R", "B"))
    auto = sub.add_parser("auto", help="识别原尺寸 36px 高的 Windows 微信深色气泡")
    auto.add_argument("images", nargs="+")
    manual = sub.add_parser("match", help="按手动网格或残留笔画比对")
    manual.add_argument("images", nargs=1)
    manual.add_argument("--jobs", required=True, help="本地 UTF-8 JSON 文件或 - 表示 stdin")
    args = parser.parse_args()
    failed = False
    for name in args.images:
        try:
            result = process(args, name)
            if isinstance(result, list) and any("error" in item for item in result):
                failed = True
        except (ValueError, OSError, ImportError, RuntimeError) as exc:
            failed = True
            result = {"error": str(exc)}
        print(json.dumps({"image": name, "result": result}, ensure_ascii=False))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())

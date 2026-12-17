"""Block integration and exact chain inference for fixed-width Chinese text."""

from collections import Counter
import unicodedata

import numpy as np
from scipy.spatial import cKDTree

from glyphs import glyphs


# Pixel coverage -> signed contrast against the bubble in the chosen channel.
# These are starting calibrations for native Windows screenshots, not constants of WeChat.
PROFILES = {
    "dark14": (14, 4, "R", 47, [0, 56, 77, 101, 122, 137, 152, 166, 178]),
    "green14": (14, 4, "G", 210, [0, -20.26, -40.1, -55, -80.55, -98.84,
                                 -126.15, -147.68, -190.08]),
    "light28": (28, 5, "R", 238, [0, -11, -23, -33, -45, -56, -68, -78, -90,
                                  -101, -113, -124, -137, -150, -164, -181, -213]),
    "quote12": (12, 4, "R", 30, [0, 12, 24, 36, 48, 60, 71, 83, 93]),
}
PUNCT = "，。？！、；：…～「」“”‘’（）【】＋－《》—　"


def charset(kind):
    if kind == "all":
        return PUNCT + "".join(map(chr, range(0x4e00, 0xa000)))
    if kind == "common":
        return PUNCT + b"".join(bytes([hi, lo]) for hi in range(176, 216)
                                for lo in range(161, 255)).decode("gb2312", "ignore")
    if not isinstance(kind, str) or not kind:
        raise ValueError("字符集为空")
    return kind


def weights(edges, pixel_start, width):
    # Intersect [edge_i, edge_i+1) with each unit pixel, including fractional edges.
    bounds = edges[:, None] - (pixel_start + np.arange(width))
    return np.diff(np.clip(bounds, 0, 1), axis=0) / np.diff(edges)[:, None]


def block_data(plane, job, size, x0, baseline, count, background):
    left, top, cols, rows = job["grid"]
    if not (1 <= cols <= 2048 and 1 <= rows <= 32):
        raise ValueError("色块行列数无效")
    cw, ch = job.get("cell", [round(size * 9 / 14)] * 2)
    px, py = job.get("pitch", [cw, ch])
    dx, dy = job.get("offset", [0, 0])
    if min(cw, ch, px, py) <= 0 or px > size:
        raise ValueError("块宽大于字宽，无法逐字搜索。只报告可见字和可验证的局部。")
    xe = left + dx + np.arange(cols + 1) * px
    ye = top + dy + np.arange(rows + 1) * py
    wx = weights(xe, x0, size * count)
    wy = weights(ye, baseline - 2 * size, 3 * size)
    xs = np.floor(left + (np.arange(cols) + .5) * cw).astype(int)
    ys = np.floor(top + (np.arange(rows) + .5) * ch).astype(int)
    if "sample_rows" in job:
        ys = np.asarray(job["sample_rows"], dtype=int)
        if ys.shape != (rows,):
            raise ValueError("sample_rows 须为每一行提供一个纵坐标")
    height, width = plane.shape
    if xs.min() < 0 or ys.min() < 0 or xs.max() >= width or ys.max() >= height:
        raise ValueError("采样点越过原图边界")
    observed = plane[np.ix_(ys, xs)].T.copy() - background
    for col, row, x, y in job.get("samples", []):
        if not (0 <= col < cols and 0 <= row < rows and 0 <= x < width and 0 <= y < height):
            raise ValueError("替换采样点越界")
        observed[col, row] = plane[y, x] - background
    used = np.ones_like(observed, dtype=bool)
    for col, row in job.get("ignore", []):
        if not (0 <= col < cols and 0 <= row < rows):
            raise ValueError("忽略的色块越界")
        used[col, row] = False
    if not used.any() or np.ptp(observed[used]) < 2:
        raise ValueError("采样近乎纯色，不支持从这些色块推断文字")
    return wx, wy, observed, used


def transition(previous, prev_value, next_value, target):
    # For a shared column, minimize prev_cost + ||target - left - right||^2.
    # Adding sqrt(prev_cost) as one coordinate avoids a quadratic pairwise table.
    minimum = previous.min()
    tree = cKDTree(np.column_stack((prev_value, np.sqrt(previous - minimum))))
    points = np.column_stack((target - next_value, np.zeros(len(next_value))))
    distances, parents = tree.query(points)
    return minimum + distances**2, parents


def solve(costs, spans, values, obs):
    def link(k, j, cost):
        a, b = np.intersect1d(spans[k], spans[j], return_indices=True)[1:]
        if not len(a):
            return cost.min(), np.full(len(costs[j]), cost.argmin(), dtype=int)
        if len(a) > 1:
            raise ValueError("相邻字共享多个色块列，请校准字宽和网格")
        return transition(cost, values[k][:, a[0]], values[j][:, b[0]], obs[spans[k][a[0]]])

    forward, parents = [costs[0]], []
    for j in range(1, len(costs)):
        extra, parent = link(j - 1, j, forward[-1])
        forward.append(costs[j] + extra)
        parents.append(parent)
    best = [forward[-1].argmin()]
    for parent in reversed(parents):
        best.append(parent[best[-1]])
    # Compute the best possible whole-line cost conditional on each individual character.
    marginal = [forward[-1]]
    reverse = costs[-1]
    for j in range(len(costs) - 2, -1, -1):
        extra, _ = link(j + 1, j, reverse)
        marginal.append(forward[j] + extra)
        reverse = costs[j] + extra
    return best[::-1], marginal[::-1]


def match(rgb, job):
    size, mode, channel, bg, levels = PROFILES[job["profile"]]
    size = job.get("size", size)
    channel = job.get("channel", channel)
    bg = job.get("bg", bg)
    if channel not in ("R", "G", "B"):
        raise ValueError("channel 须为 R、G 或 B")
    plane = rgb[:, :, "RGB".index(channel)].astype(float)
    lut = np.asarray(job.get("lut", levels), dtype=float)
    if lut.shape != (len(levels),) or lut[0] != 0 or not np.isfinite(lut).all():
        raise ValueError("lut 必须从 0 开始且与渲染灰阶数一致")
    count = job["count"]
    if not isinstance(count, int) or not 1 <= count <= 128:
        raise ValueError("请将长消息按行分段，每行 1 至 128 个全角字符")
    x0, baseline = job["origin"]
    candidates = job.get("candidates", [])
    pattern = job.get("pattern", "?" * count)
    if not isinstance(candidates, list) or any(not isinstance(t, str) or len(t) != count
                                               for t in [pattern, *candidates]):
        raise ValueError("候选句或 pattern 长度与 count 不符")
    search = job.get("search", not candidates)
    if not (search or candidates):
        raise ValueError("需要启用搜索或提供候选句")
    if not search and "pattern" in job:
        raise ValueError("pattern 只约束搜索，如需同时比较候选请指定 search=true")
    base = charset(job.get("alphabet", "common")) if search else ""
    required = pattern.replace("?", "") + "".join(candidates)
    chars = "".join(dict.fromkeys(base + required))
    if any(ord(c) > 65535 or unicodedata.east_asian_width(c) not in "WFA" for c in chars):
        raise ValueError("等宽模型只接受中文和全角字符。分开处理半角、英文、数字或表情。")
    chars, glyph = glyphs(chars, size, mode)
    index = {c: i for i, c in enumerate(chars)}
    if not set(required) <= set(chars):
        raise ValueError("字体缺少指定的候选字符")
    if not chars:
        raise ValueError("没有可用字形")
    if "grid" in job:
        wx, wy, obs, mask = block_data(plane, job, size, x0, baseline, count, bg)
        vertical = wy @ lut[glyph]
    else:
        wx = np.zeros((0, count * size))
        obs = np.zeros((0, 0))
        mask = np.zeros_like(obs, dtype=bool)
    edges = job.get("edges", [])
    if not edges and not obs.size:
        raise ValueError("需要 grid 或可见笔画矩形 edges")
    for left, top, right, bottom in edges:
        if not (0 <= left < right <= plane.shape[1] and 0 <= top < bottom <= plane.shape[0]):
            raise ValueError("笔画矩形越界，请使用左闭右开坐标")
    spans, values, pools, costs, edge_costs = [], [], [], [], []
    observed = obs * mask
    edge_count = 0
    unsupported = []
    edge_weight = float(job.get("edge_weight", .1))
    if edge_weight <= 0:
        raise ValueError("edge_weight 必须为正")
    for j, known in enumerate(pattern):
        x = x0 + j * size
        part = wx[:, j * size:(j + 1) * size]
        cols = np.flatnonzero((part.sum(1) > 1e-8) & mask.any(1))
        ids = np.arange(len(chars)) if known == "?" else np.array([index[known]])
        pools.append(ids)
        spans.append(cols)
        if len(cols):
            val = (vertical[ids] @ part[cols].T).transpose(0, 2, 1) * mask[cols]
        else:
            val = np.zeros((len(ids), 0, obs.shape[1]))
        values.append(val)
        edge_loss = np.zeros(len(ids))
        usable = 0
        for left, top, right, bottom in edges:
            a, b = max(x, left), min(x + size, right)
            c, d = max(top, baseline - 2 * size), min(bottom, baseline + size)
            if a >= b or c >= d:
                continue
            sub = glyph[ids, c - baseline + 2 * size:d - baseline + 2 * size, a - x:b - x]
            actual = plane[c:d, a:b] - bg
            usable += actual.size
            edge_loss += np.sum((lut[sub] - actual)**2, axis=(1, 2))
        edge_count += usable
        edge_costs.append(edge_loss)
        if not usable and not len(cols):
            unsupported.append(j + 1)

    if not edge_count and not obs.size:
        raise ValueError("所选笔画未覆盖文字区域")
    if unsupported:
        raise ValueError(f"这些位置没有采样，请缩小字数或调整网格 {unsupported}")
    shared = Counter(col for span in spans for col in span)
    for cols, val, edge_loss in zip(spans, values, edge_costs):
        local = np.array([shared[col] == 1 for col in cols], dtype=bool)
        delta = val[:, local] - observed[cols[local]]
        costs.append(np.sum(delta**2, axis=(1, 2)) + edge_weight * edge_loss)

    def metrics(text, path):
        pred = np.zeros_like(observed)
        edge_sum = 0
        for j, k in enumerate(path):
            pred[spans[j]] += values[j][k]
            edge_sum += edge_costs[j][k]
        error = np.abs((pred - obs)[mask])
        row = {"text": text, "sse": round(float(error @ error + edge_weight * edge_sum), 3)}
        if error.size:
            row.update(mae=round(float(error.mean()), 3), max_error=round(float(error.max()), 3))
            if job.get("detail"):
                row["residual_rows"] = np.where(mask, (pred - obs).round(2), None).T.tolist()
        if edge_count:
            row["edge_rmse"] = round(float(np.sqrt(edge_sum / edge_count)), 3)
        return row

    out = dict(profile=job["profile"], channel=channel, blocks=int(mask.sum()),
               edge_pixels=edge_count, glyphs=len(chars))
    if search:
        best, marginal = solve(costs, spans, values, observed)
        text = "".join(chars[pool[k]] for pool, k in zip(pools, best))
        out["best_fit"] = metrics(text, best)
        alt, tied = [], {}
        for j, (pool, score) in enumerate(zip(pools, marginal)):
            matches = int(np.sum(score - score.min() < 1e-7))
            if matches > 1:
                tied[j + 1] = matches
            choices = np.argsort(score, kind="stable")[:max(1, min(job.get("top", 3), 20))]
            alt.append({chars[pool[k]]: round(float(score[k] - score.min()), 3) for k in choices})
        if tied:
            out["tied_positions"] = tied
            out["best_fit"]["text"] = "".join("□" if i in tied else ch
                                                for i, ch in enumerate(text, 1))
        out["alternatives_delta_sse"] = alt
    if candidates:
        ranked = []
        for s in candidates:
            ids = [index[c] for c in s]
            if any(c != "?" and a != c for a, c in zip(s, pattern)):
                raise ValueError("候选违反了固定 pattern，请取消冲突的固定字")
            ranked.append(metrics(s, [i if c == "?" else 0 for i, c in zip(ids, pattern)]))
        out["ranked"] = sorted(ranked, key=lambda row: row["sse"])
    return out

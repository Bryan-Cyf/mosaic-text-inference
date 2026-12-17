"""Grayscale Microsoft YaHei glyphs rendered locally by Windows DirectWrite."""

import ctypes as ct
import os
import uuid
from functools import lru_cache
from pathlib import Path

import numpy as np


P, U, F, H = ct.c_void_p, ct.c_uint32, ct.c_float, ct.c_long


class GlyphRun(ct.Structure):
    _fields_ = [
        ("face", P), ("size", F), ("count", U), ("ids", P), ("advances", P),
        ("offsets", P), ("sideways", U), ("bidi", U),
    ]


def _invoke(obj, slot, types, *args):
    table = ct.cast(obj, ct.POINTER(ct.POINTER(P))).contents
    return ct.WINFUNCTYPE(H, P, *types)(table[slot])(obj, *args)


def _check(hr):
    if hr < 0:
        raise RuntimeError(f"DirectWrite 调用失败 0x{hr & 0xffffffff:08X}")


def _create(obj, slot, types, *args):
    result = P()
    _check(_invoke(obj, slot, [*types, P], *args, ct.byref(result)))
    return result


def _release(obj):
    if obj:
        _invoke(obj, 2, [])


def _render(factory, face, chars, size, mode):
    # One fixed-width cell per BMP character. Keep NumPy buffers alive through rendering.
    codes = np.array(list(map(ord, chars)), np.uint32)
    n = len(chars)
    ids = np.zeros(n, np.uint16)
    _check(_invoke(face, 11, [P, U, P], codes.ctypes.data, n, ids.ctypes.data))
    advances = np.full(n, size, np.float32)
    run = GlyphRun(face, size, n, ids.ctypes.data, advances.ctypes.data, None, 0, 0)
    # IDWriteFactory2::CreateGlyphRunAnalysis, natural measurement, grayscale AA
    analysis = _create(factory, 30, [P, P, U, U, U, U, F, F],
                       ct.byref(run), None, mode, 0, 0, 1, 0, 0)
    try:
        bounds = (H * 4)(0, -2 * size, n * size, size)
        raw = np.empty((3 * size, n * size), np.uint8)
        _check(_invoke(analysis, 4, [U, P, P, U], 0, ct.byref(bounds),
                       raw.ctypes.data, raw.size))
        levels = 8 if mode == 4 else 16
        tiles = raw.reshape(3 * size, n, size).transpose(1, 0, 2)
        return np.rint(tiles * (levels / 255)).astype(np.uint8), ids != 0
    finally:
        _release(analysis)


@lru_cache(maxsize=2)
def glyphs(chars, size, mode):
    """Return supported characters and coverage indices. Baseline at row 2*size."""
    if os.name != "nt":
        raise RuntimeError("字形匹配需要 Windows DirectWrite，其他系统可使用 scan。")
    font = Path(os.environ["WINDIR"]) / "Fonts" / "msyh.ttc"
    if not font.is_file():
        raise RuntimeError("未找到微软雅黑 msyh.ttc，无法使用此字形模型。")
    if not chars or not 8 <= size <= 64 or mode not in (4, 5):
        raise ValueError("检查字符集、字号和 DirectWrite 模式。")
    # Request IDWriteFactory2 specifically. A v1 factory has a different vtable.
    iid = ct.create_string_buffer(uuid.UUID("0439fc60-ca44-4994-8dee-3a9af7b732ec").bytes_le)
    factory, font_file, face = P(), None, None
    _check(ct.windll.dwrite.DWriteCreateFactory(0, iid, ct.byref(factory)))
    try:
        font_file = _create(factory, 7, [ct.c_wchar_p, P], str(font), None)
        face = _create(factory, 9, [U, U, P, U, U], 2, 1, ct.byref(font_file), 0, 0)
        chunks = [_render(factory, face, chars[i:i + 256], size, mode)
                  for i in range(0, len(chars), 256)]
        supported = np.concatenate([valid for _, valid in chunks])
        return ("".join(ch for ch, ok in zip(chars, supported) if ok),
                np.concatenate([tiles for tiles, _ in chunks])[supported])
    finally:
        for obj in (face, font_file, factory):
            _release(obj)

"""Exercise detection, inference and packaging without private screenshots."""

import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from package import build, FILES, NAME, SOURCE

sys.path.insert(0, str(SOURCE / "scripts"))
import matching
import mosaic

EXAMPLES = ROOT / "examples"
WINDOWS_FONT = (os.name == "nt" and
                (Path(os.environ["WINDIR"]) / "Fonts" / "msyh.ttc").is_file())


class TestSkill(unittest.TestCase):
    def test_standalone_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            archive = build(dest)
            with ZipFile(archive) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(sorted(z.namelist()), sorted(f"{NAME}/{f}" for f in FILES))
                z.extractall(tmp)
            for line in (dest / "SHA256SUMS").read_text().splitlines():
                checksum, name = line.split()
                self.assertEqual(hashlib.sha256((dest / name).read_bytes()).hexdigest(), checksum)
            self.assertEqual(archive.read_bytes(), archive.with_suffix(".skill").read_bytes())
            skill = (dest / NAME / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn(f"name: {NAME}\n", skill)
            for rel in re.findall(r"\]\(([^)]+)\)", skill):
                self.assertTrue((dest / NAME / rel).is_file(), rel)
            output = subprocess.check_output(
                [sys.executable, "-B", str(dest / NAME / "scripts/mosaic.py"),
                 "scan", str(EXAMPLES / "mosaic.png"), "--box", "64", "29", "163", "47"],
                cwd=dest)
            self.assertEqual(json.loads(output)["result"]["x"]["gap_counts"]["9"], 9)

    def test_demo_layout_and_clear_control(self):
        with Image.open(EXAMPLES / "mosaic.png") as image:
            jobs = sorted(mosaic.native_jobs(np.array(image)), key=lambda job: job["origin"][1])
        expected = json.loads((EXAMPLES / "jobs.json").read_text(encoding="utf-8"))
        self.assertEqual(len(jobs), 3)
        for job, manual in zip(jobs, expected):
            for key in ("origin", "grid", "count", "pitch", "offset", "profile"):
                self.assertEqual(job[key], manual[key])
        with Image.open(EXAMPLES / "clear.png") as image:
            self.assertEqual(list(mosaic.native_jobs(np.array(image))), [])

    def test_schedule_has_independent_regions_without_chat_bubbles(self):
        with Image.open(EXAMPLES / "schedule.png") as image:
            pixels = np.array(image)
        self.assertEqual(list(mosaic.native_jobs(pixels)), [])
        jobs = json.loads((EXAMPLES / "schedule.json").read_text(encoding="utf-8"))
        self.assertEqual(len(jobs), 3)
        for job in jobs:
            self.assertTrue({"pattern", "candidates", "alphabet"}.isdisjoint(job))
            x, y, cols, rows = job["grid"]
            scan = mosaic.inspect(pixels, (x, y, x + cols * 9, y + rows * 9))
            self.assertGreaterEqual(scan["x"]["gap_counts"][9], 8)
            self.assertEqual(scan["y"]["jumps"], [y + 9])

    @unittest.skipUnless(WINDOWS_FONT, "Requires DirectWrite and Microsoft YaHei")
    def test_schedule_match(self):
        sys.path.insert(0, str(EXAMPLES))
        from make_schedule import build_schedule, FIELDS
        jobs = json.loads((EXAMPLES / "schedule.json").read_text(encoding="utf-8"))
        _, masked = build_schedule()
        for job, (label, expected) in zip(jobs, FIELDS):
            with self.subTest(field=label):
                result = matching.match(np.asarray(masked), job)
                self.assertEqual(result["blocks"], 22)
                self.assertEqual(result["best_fit"]["text"], expected)

    def test_reject_flat_and_oversize_cells(self):
        plane = np.full((72, 72), 47)
        for cell in ([9, 9], [18, 18]):
            with self.assertRaises(ValueError):
                matching.block_data(plane, {"grid": [1, 1, 3, 2], "cell": cell},
                                    14, 4, 16, 2, 47)

    def test_shared_column_against_exhaustive_search(self):
        # The reference enumerates all sentences. The solver sees individual glyphs.
        alphabet = "甲乙丙"
        rng = np.random.default_rng(74)
        tiles = rng.integers(0, 9, size=(3, 42, 14), dtype=np.uint8)
        data = rng.integers(50, 160, size=(18, 45, 3), dtype=np.uint8)
        strings = list(map("".join, itertools.product(alphabet, repeat=3)))
        job = dict(profile="dark14", origin=[1, 12], count=3, grid=[0, 0, 5, 2],
                   alphabet=alphabet, search=True, candidates=strings, top=3)
        with patch.object(matching, "glyphs", return_value=(alphabet, tiles)):
            result = matching.match(data, job)
        self.assertEqual(result["best_fit"]["sse"], result["ranked"][0]["sse"])
        for j, alternatives in enumerate(result["alternatives_delta_sse"]):
            for char, delta in alternatives.items():
                other = min(item["sse"] for item in result["ranked"] if item["text"][j] == char)
                self.assertAlmostEqual(delta, other - result["best_fit"]["sse"], delta=.0011)

    def test_indistinguishable_glyphs_leave_a_gap(self):
        tiles = np.zeros((2, 42, 14), dtype=np.uint8)
        job = dict(profile="dark14", origin=[0, 12], count=1, alphabet="甲乙",
                   edges=[[0, 11, 14, 12]])
        with patch.object(matching, "glyphs", return_value=("甲乙", tiles)):
            result = matching.match(np.full((12, 14, 3), 47), job)
        self.assertEqual(result["best_fit"]["text"], "□")
        self.assertEqual(result["tied_positions"], {1: 2})

    @unittest.skipUnless(WINDOWS_FONT, "Requires DirectWrite and Microsoft YaHei")
    def test_windows_end_to_end(self):
        sys.path.insert(0, str(EXAMPLES))
        from make_demo import build as make_pair
        clear, masked = make_pair()
        self.assertNotEqual(clear.tobytes(), masked.tobytes())
        image = np.asarray(masked)
        jobs = sorted(mosaic.native_jobs(image), key=lambda job: job["origin"][1])
        self.assertEqual(len(jobs), 3)
        results = [matching.match(image, j) for j in jobs]
        self.assertEqual(results[0]["best_fit"]["text"], "周末去公园吗？")
        self.assertIn(results[1]["best_fit"]["text"], ("好呀，几点见？", "好呀、几点见？",
                                                     "好呀□几点见？"))
        self.assertEqual(results[2]["best_fit"]["text"], "上午十点东门见")
        for item in results:
            self.assertLess(item["best_fit"]["max_error"], 2)

#!/usr/bin/env python3
"""Unit tests for skill/scripts/woodwork_engine.py."""

from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skill" / "scripts"))

import woodwork_engine as we  # noqa: E402


class TestWoodworkEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.bookcase = json.loads((ROOT / "examples" / "bookcase.json").read_text(encoding="utf-8"))

    def test_bookcase_validates_cleanly(self) -> None:
        parts = we.parse_parts(self.bookcase)
        val = we.validate_geometry(self.bookcase, parts)
        self.assertTrue(val["ok"], f"Expected clean validation, got errors: {val['errors']}")
        self.assertEqual(val["bounds"]["w"], 800)
        self.assertEqual(val["bounds"]["h"], 1800)
        self.assertEqual(val["bounds"]["d"], 300)

    def test_collision_detection_catches_back_overlap(self) -> None:
        broken = copy.deepcopy(self.bookcase)
        # Move back panel inside sides (reproduces the classic overlap bug)
        broken["parts"][-1]["z"] = 292
        parts = we.parse_parts(broken)
        val = we.validate_geometry(broken, parts)
        self.assertFalse(val["ok"])
        self.assertTrue(any("3D collision" in e for e in val["errors"]))

    def test_envelope_mismatch_detected(self) -> None:
        broken = copy.deepcopy(self.bookcase)
        broken["envelope"]["w"] = 900
        parts = we.parse_parts(broken)
        val = we.validate_geometry(broken, parts)
        self.assertFalse(val["ok"])
        self.assertTrue(any("Envelope width mismatch" in e for e in val["errors"]))

    def test_thick_edge_banding_deduction(self) -> None:
        proj = copy.deepcopy(self.bookcase)
        # Side has finished L=1800 (h), W=292 (d). Banding L1+L2 with 2 mm ABS deducts 4 mm from cut_w.
        proj["parts"][0]["edge_banding"] = {"L1": True, "L2": True, "l1": True, "thickness": 2.0}
        p0 = we.parse_parts(proj)[0]
        self.assertEqual(p0.finished_l, 1800)
        self.assertEqual(p0.finished_w, 292)
        self.assertEqual(p0.cut_l, 1798)
        self.assertEqual(p0.cut_w, 288)
        self.assertEqual(p0.edge_length_mm, 1800 * 2 + 292)

    def test_deflection_formula_accuracy(self) -> None:
        # 764 mm melamine shelf, 280 mm deep, 18 mm thick, 12 kg load -> should PASS
        defs = we.compute_deflections(self.bookcase)
        self.assertEqual(len(defs), 1)
        d = defs[0]
        # Manual check: q = (12*9.81)/764 = 0.15408 N/mm, I = 280*18^3/12 = 136080 mm^4
        # f = 5 * q * 764^4 / (384 * 2750 * 136080) = 1.83 mm (<= L/360 = 2.12 mm -> OK)
        self.assertAlmostEqual(d["deflection_mm"], 1.83, delta=0.05)
        self.assertEqual(d["status"], "OK")

        # Heavy overloaded shelf must FAIL
        overloaded = {
            "shelf_checks": [
                {"ref": "Long", "span": 1000, "depth": 300, "thickness": 18, "material": "melamine", "load_kg": 40}
            ]
        }
        res = we.compute_deflections(overloaded)[0]
        self.assertEqual(res["status"], "FAIL")
        self.assertGreater(res["deflection_mm"], 10.0)

        # Solid oak 22 mm over 800 mm with 25 kg must PASS
        oak = {
            "shelf_checks": [
                {"ref": "Oak", "span": 800, "depth": 300, "thickness": 22, "material": "oak", "load_kg": 25}
            ]
        }
        res_oak = we.compute_deflections(oak)[0]
        self.assertEqual(res_oak["status"], "OK")
        self.assertLess(res_oak["deflection_mm"], 1.0)

    def test_guillotine_optimizer_respects_grain_and_kerf(self) -> None:
        parts = we.parse_parts(self.bookcase)
        layouts = we.optimize_cuts(self.bookcase, parts)
        self.assertIn("melamine_18", layouts)
        self.assertIn("plywood_8", layouts)
        # All 9 melamine parts fit on 1 sheet of 2800x2070 with grain locked
        self.assertEqual(len(layouts["melamine_18"]), 1)
        for pp in layouts["melamine_18"][0].placed:
            self.assertFalse(pp.rotated, "Grain-locked board must never rotate parts")
        self.assertEqual(len(layouts["plywood_8"]), 1)

    def test_full_build_generates_all_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            report = we.run_build(self.bookcase, out)
            self.assertTrue(report["validation"]["ok"])
            for fname in ("summary.md", "cutlist.csv", "plans-2d.svg", "cutting-diagrams.svg", "model-3d.html", "report.json"):
                fp = out / fname
                self.assertTrue(fp.exists(), f"Missing generated artifact: {fname}")
                self.assertGreater(fp.stat().st_size, 100)

            svg_2d = (out / "plans-2d.svg").read_text(encoding="utf-8")
            self.assertIn('orient="auto-start-reverse"', svg_2d)
            self.assertIn("FRONT VIEW", svg_2d)
            self.assertIn("SIDE VIEW", svg_2d)
            self.assertIn("TOP VIEW", svg_2d)

            html_3d = (out / "model-3d.html").read_text(encoding="utf-8")
            self.assertIn("three@0.147.0", html_3d)
            self.assertIn("X-Ray", html_3d)
            self.assertIn("Parts (grouped)", html_3d)

            summary = (out / "summary.md").read_text(encoding="utf-8")
            # Identical shelves D (x4) and sides A (x2) must be grouped
            self.assertIn("| A | Left side / Right side | 2 |", summary)
            self.assertIn("| D | Adjustable shelf | 4 |", summary)

    def test_solid_oak_desk_example_validates(self) -> None:
        desk = json.loads((ROOT / "examples" / "solid-oak-desk.json").read_text(encoding="utf-8"))
        parts = we.parse_parts(desk)
        val = we.validate_geometry(desk, parts)
        self.assertTrue(val["ok"], val["errors"])
        defs = we.compute_deflections(desk)
        self.assertEqual(defs[0]["status"], "OK")

    def test_cabinet_with_doors_and_drawers(self) -> None:
        # Full-overlay 2-door base cabinet 800 W x 760 H x 420 D (400 carcass + 20 front incl. 2 mm buffer)
        cab = {
            "title": "Base Cabinet 800x760x420",
            "envelope": {"w": 800, "h": 760, "d": 420},
            "kerf": 4,
            "trim": 10,
            "boards": {
                "mel_18": {"material": "Melamine", "thickness": 18, "length": 2800, "width": 2070, "grain": True},
                "ply_8": {"material": "Plywood", "thickness": 8, "length": 2500, "width": 1250, "grain": False},
            },
            "parts": [
                {"ref": "F", "name": "Back", "x": 0, "y": 0, "z": 0, "w": 800, "h": 760, "d": 8, "mat": "plywood", "board": "ply_8", "role": "back"},
                {"ref": "A", "name": "Left side", "x": 0, "y": 0, "z": 8, "w": 18, "h": 760, "d": 392, "mat": "melamine", "board": "mel_18", "grain_axis": "h", "edge_banding": "L1", "role": "side"},
                {"ref": "A", "name": "Right side", "x": 782, "y": 0, "z": 8, "w": 18, "h": 760, "d": 392, "mat": "melamine", "board": "mel_18", "grain_axis": "h", "edge_banding": "L1", "role": "side"},
                {"ref": "B", "name": "Bottom", "x": 18, "y": 0, "z": 8, "w": 764, "h": 18, "d": 392, "mat": "melamine", "board": "mel_18", "grain_axis": "w", "edge_banding": "L1"},
                {"ref": "B", "name": "Top", "x": 18, "y": 742, "z": 8, "w": 764, "h": 18, "d": 392, "mat": "melamine", "board": "mel_18", "grain_axis": "w", "edge_banding": "L1"},
                {"ref": "P", "name": "Left door", "x": 2, "y": 2, "z": 402, "w": 397, "h": 756, "d": 18, "mat": "oak", "col": "#c8924a", "board": "mel_18", "grain_axis": "h", "edge_banding": "all", "role": "door", "hinge_side": "left"},
                {"ref": "P", "name": "Right door", "x": 401, "y": 2, "z": 402, "w": 397, "h": 756, "d": 18, "mat": "oak", "col": "#c8924a", "board": "mel_18", "grain_axis": "h", "edge_banding": "all", "role": "door", "hinge_side": "right"},
            ],
        }
        parts = we.parse_parts(cab)
        val = we.validate_geometry(cab, parts)
        self.assertTrue(val["ok"], val["errors"])
        svg = we.generate_plans_2d_svg(cab, parts)
        # Both door swing dashed polylines should be rendered
        self.assertEqual(svg.count('stroke-dasharray="14,10"'), 2)


if __name__ == "__main__":
    unittest.main()

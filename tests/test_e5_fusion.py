"""Frozen grid, formula boundaries, calibration guard and resumable receipts."""
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from src import e5_fusion as f
from src.rsna_ap import score


class FusionTests(unittest.TestCase):
    def test_frozen_grid_and_formula_boundaries(self):
        self.assertEqual(Counter(m for m, _ in f.GRID), dict(D0=1, D1=15, F1=15, F2=15, F3=15))
        scores = [[s, 0, 1, 2, 3, 4] for s in (.05, .075, .10, .125, .30)]
        indices = lambda method, p, cfg: [i for i, _ in f.accepted(scores, p, method, cfg)]
        self.assertEqual(indices("D0", .5, {"t": .10}), [3, 4])
        self.assertEqual(indices("D1", .5, {"t": .10}), [3, 4])
        self.assertEqual(indices("F1", .5, {"t": .075, "g": .5}), [2, 3, 4])
        self.assertEqual(indices("F1", .499, {"t": .075, "g": .5}), [])
        self.assertEqual(indices("F3", .5, {"low": .05, "high": .125, "g": .5}), [1, 2, 3, 4])
        self.assertEqual(indices("F3", .499, {"low": .05, "high": .125, "g": .5}), [4])
        raised = f.accepted(scores, 1., "F2", {"t": .10, "w": .10})
        self.assertEqual([i for i, _ in raised], list(range(5)))
        self.assertEqual(raised[0][1][1:], scores[0][1:])
        self.assertLess(f.accepted(scores, 0., "F2", {"t": .1, "w": .2})[-1][1][0], .30)

    def test_scoring_parity_and_holdout_guard(self):
        rows = [{"patientId": "cal-pos", "gt": [[0, 0, 1, 1]],
                 "predictions": [[.4, 0, 0, 0, 1, 1]]},
                {"patientId": "cal-neg", "gt": [], "predictions": [[.1, 0, 0, 0, 1, 1]]}]
        p = {"cal-pos": .1, "cal-neg": .9}
        report = f.evaluate(rows, p, set(p), "D0", {"t": .1})
        self.assertEqual(report["ap"], score(rows, .1)["mean_image_ap"])
        self.assertEqual((report["tp"], report["fp"], report["fn"]), (1, 0, 0))
        with self.assertRaisesRegex(ValueError, "Calibration"):
            f.evaluate([{**rows[0], "patientId": "holdout"}, rows[1]], p, set(p), "D0", {"t": .1})

    def test_tie_order_and_infeasible_arm(self):
        base = {"index": 1, "method": "D0", "parameters": {"t": .1}, "configuration_sha256": "stub",
                "feasible": True, "ap": .2, "recall": .6, "background_fp_per_image": .2}
        infeasible = {**base, "index": 3, "method": "F2", "feasible": False, "ap": .9}
        tie = {**base, "index": 2, "ap": .2 - 1e-13, "background_fp_per_image": .1}
        self.assertIs(f.choose([base, infeasible, tie]), tie)
        self.assertIsNone(f.decisions([base, infeasible])["primary_fusion"])

    def test_interrupted_resume_and_freeze_validation(self):
        grid = [("D0", {"t": .10}), ("D1", {"t": .10})]
        a = {"ap": .1, "recall": .5, "feasible": False, "background_fp_per_image": 0,
             "precision": .5, "fp": 0, "fn": 1}
        with tempfile.TemporaryDirectory() as temp, patch.object(f, "GRID", grid):
            root = Path(temp)
            def interrupt(method, config):
                if method == "D1":
                    raise RuntimeError("interrupt")
                return a
            with self.assertRaisesRegex(RuntimeError, "interrupt"):
                f.run_groups(root, {}, interrupt)
            self.assertTrue((root / "groups/01.json").is_file())
            def resume(method, config):
                self.assertEqual(method, "D1")
                return a
            records = f.run_groups(root, {}, resume)
            f.write_json(root / "calibration_results.json", records)
            (root / "calibration_sweep.csv").write_text("fixture")
            names = ("search_protocol.json", "calibration_results.json", "calibration_sweep.csv")
            manifest = {"holdout_status": "LOCKED_NOT_EVALUATED", "selection": f.decisions(records),
                        "files": {name: f.sha256(root / name) for name in names}}
            f.write_json(root / "freeze_manifest.json", manifest)
            f.verify_freeze(root)
            with self.assertRaisesRegex(ValueError, "implementation"):
                f.run_groups(root, {"different": 1}, resume)
            (root / "calibration_sweep.csv").write_text("tampered")
            with self.assertRaisesRegex(ValueError, "Freeze"):
                f.verify_freeze(root)

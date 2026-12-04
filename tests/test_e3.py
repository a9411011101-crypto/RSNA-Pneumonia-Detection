import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src.analysis import GROUPS, read_json, verified_receipt
from src.e3 import PUBLIC_FILES, operation, paired_partitions, phase1, select_operation


class E3PreparationTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {"patientId": "p", "group": GROUPS[0], "gt": [[0, 0, 5, 5]],
             "predictions": [[.2, 0, 0, 0, 5, 5], [.15, 0, 0, 0, 5, 5]]},
            {"patientId": "p2", "group": GROUPS[0], "gt": [[0, 0, 5, 5]],
             "predictions": [[.2, 0, 2, 0, 5, 5]]},
            {"patientId": "n", "group": GROUPS[1], "gt": [],
             "predictions": [[.1, 0, 0, 0, 5, 5]]},
        ]

    def test_strict_confidence_and_one_to_one_matching(self):
        result = operation(self.rows, .1, floor=.001, nms_iou=.7)
        self.assertEqual((result["tp"], result["fp"], result["fn"]), (1, 2, 1))
        self.assertEqual(result["background_fp_per_image"], 0)
        self.assertEqual(result["positive_unmatched"], 1)
        self.assertEqual(result["positive_no_prediction"], 0)
        self.assertEqual(operation(self.rows, .2, floor=.001, nms_iou=.7)["positive_no_prediction"], 2)
        with self.assertRaises(ValueError):
            operation(self.rows, .0009, floor=.001, nms_iou=.7)

    def test_split_is_order_independent_and_disjoint(self):
        a, b = paired_partitions(self.rows)
        self.assertEqual((a, b), paired_partitions(list(reversed(self.rows))))
        self.assertFalse(a & b)
        self.assertEqual(a | b, {"p", "p2", "n"})
        with self.assertRaises(ValueError):
            paired_partitions(self.rows + [self.rows[0]])

    def test_recall_constraint_and_tie_break(self):
        def candidate(threshold, recall, fp):
            return {"confidence": threshold, "nms_iou": .7, "precision": .5,
                    "recall": recall, "background_fp_per_image": fp}

        low = candidate(.20, .49, .05)
        valid = candidate(.15, .5, .12)
        preferred = candidate(.10, .55, .12)
        self.assertEqual(select_operation([low, valid, preferred], .5), preferred)
        self.assertIsNone(select_operation([low], .5))
        with self.assertRaises(ValueError):
            select_operation([valid], 0)

    def test_phase1_freezes_calibration_before_held_out_and_verifies_outputs(self):
        held = [{**row, "patientId": "held-" + row["patientId"], "predictions": []}
                for row in self.rows]
        workspace = {name: (self.rows + held, {}) for name in ("E1", "E2")}
        calibration_ids = {r["patientId"] for r in self.rows}
        held_ids = {r["patientId"] for r in held}

        def plot(output, sweeps, frozen, held_results):
            self.assertTrue((output.parent / "selection.json").is_file())
            self.assertEqual(frozen["minimum_recall"], .49)
            self.assertEqual(len(sweeps["E1"]), 51)
            self.assertFalse(held_results["E1"]["selected_meets_recall"])
            output.write_bytes(b"mock plot")

        with TemporaryDirectory() as temp:
            out = Path(temp) / "run"
            with (
                patch("src.e3.preflight", return_value=(workspace, {}, calibration_ids, held_ids)),
                patch("src.e3.comparison_plot", side_effect=plot),
            ):
                phase1(Path(temp), out)
                with self.assertRaises(FileExistsError):
                    phase1(Path(temp), out)
            frozen = read_json(out / "selection.json")
            held_results = read_json(out / "results.json")["held_out"]
            self.assertEqual(held_results["E1"]["selected"]["confidence"], frozen["selected"]["E1"]["confidence"])
            self.assertEqual(held_results["E1"]["selected"]["positive_no_prediction"], 2)
            self.assertTrue(verified_receipt(out, "manifest.json", required=PUBLIC_FILES))
            self.assertNotIn("private_split.json", read_json(out / "manifest.json")["files"])

import json
import io
import tempfile
import unittest
from pathlib import Path

from src.analysis import GROUPS, publish_receipt
from src.e3 import operation
from src.e4_cases import aggregate, draw_case, paired_rows, select_cases, verified_rows


class E4CasesTest(unittest.TestCase):
    def setUp(self):
        gt = [[10, 10, 20, 20], [100, 100, 20, 20]]
        hit = [.8, 0, *gt[0]]
        other = [.7, 0, *gt[1]]
        positive = {"patientId": "fixture-1", "group": GROUPS[0], "gt": gt}
        background = {"patientId": "fixture-2", "group": GROUPS[1], "gt": []}
        self.r = [{**positive, "predictions": [hit, [.3, *hit[1:]]]},
                  {**background, "predictions": [hit]}]
        self.h = [{**positive, "predictions": [other]},
                  {**background, "predictions": [[.10, *hit[1:]]]}]

    def test_gt_swap_with_equal_fn_and_background_improvement(self):
        rows = list(paired_rows(self.r, self.h))
        self.assertEqual(rows[0]["new_missed_gt_indices"], [0])
        self.assertEqual(rows[0]["new_detected_gt_indices"], [1])
        self.assertFalse(rows[0]["flags"]["fn_worsened"])
        self.assertTrue(rows[0]["flags"]["fewer_duplicate_fp"])
        self.assertEqual(aggregate(rows)["all"]["background_fp_r_only"], 1)
        self.assertEqual([tag for tag, _ in select_cases(rows)],
                         ["background_fp_removed", "new_missed_gt"])

    def test_rejects_duplicate_and_misaligned_rows(self):
        with self.assertRaises(ValueError):
            list(paired_rows(self.r, self.h[::-1]))
        with self.assertRaises(ValueError):
            list(paired_rows(self.r, self.h[:1]))
        with self.assertRaises(ValueError):
            list(paired_rows([self.r[0]] * 2, self.h))

    def test_plot_geometry_with_synthetic_pixels(self):
        from PIL import Image

        row = next(paired_rows(self.r, self.h))
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "case-01.png"
            pixels = io.BytesIO()
            Image.new("L", (512, 512)).save(pixels, format="PNG")
            draw_case(pixels.getvalue(), row, "case-01", target)
            with Image.open(target) as figure:
                self.assertEqual(figure.width, 2700)
                self.assertGreater(figure.height, 1000)
            with self.assertRaisesRegex(ValueError, "geometry"):
                pixels = io.BytesIO()
                Image.new("L", (256, 256)).save(pixels, format="PNG")
                draw_case(pixels.getvalue(), row, "case-01", target)

    def test_receipt_geometry_and_formal_totals(self):
        groups = {row["patientId"]: row["group"] for row in self.r}
        truth = {row["patientId"]: row["gt"] for row in self.r}
        formal = operation(self.r, .10, floor=.001, nms_iou=.70)
        formal["background_fp_images"] = 1
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            original = folder / "predictions.jsonl"

            def seal(rows):
                original.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf8")
                publish_receipt(folder, "predictions_manifest.json", [original],
                                {"evaluation": {}, "arm": "E4-R"})

            seal(self.r)
            self.assertEqual(verified_rows(folder, {}, "E4-R", groups, groups, truth, formal), self.r)
            with self.assertRaisesRegex(ValueError, "formal summary"):
                verified_rows(folder, {}, "E4-R", groups, groups, truth, {**formal, "tp": 0})
            original.write_text("", encoding="utf8")
            with self.assertRaisesRegex(ValueError, "missing or invalid"):
                verified_rows(folder, {}, "E4-R", groups, groups, truth, formal)
            seal([self.r[0], {**self.r[1], "predictions": [[.4, 0, 1000, 0, 25, 10]]}])
            with self.assertRaisesRegex(ValueError, "bounds"):
                verified_rows(folder, {}, "E4-R", groups, groups, truth, formal)

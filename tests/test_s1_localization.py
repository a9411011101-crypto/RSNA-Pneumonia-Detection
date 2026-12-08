import unittest

from src.s1_localization import dimensions, image_diagnostics, summarize


class LocalizationTest(unittest.TestCase):
    def test_frozen_matching_and_error_partition(self):
        gt = [0, 0, 10, 10]
        for boxes, expected in (
                ([], "no_saved_candidate"),
                ([[.10, 0, *gt]], "below_confidence"),
                ([[.2, 0, 0, 0, 4, 10]], "localization"),
                ([[.2, 0, 0, 0, 5, 10]], "matched")):
            rows, counts, _ = image_diagnostics({"gt": [gt], "predictions": boxes})
            self.assertEqual(rows[0]["status"], expected)
            self.assertEqual(counts["tp"], int(expected == "matched"))
        rows, counts, _ = image_diagnostics({"gt": [gt, gt], "predictions": [[.2, 0, *gt]]})
        self.assertEqual({r["status"] for r in rows}, {"matched", "assignment_conflict"})
        self.assertEqual(summarize(rows)["recall"], .5)
        _, counts, _ = image_diagnostics({"gt": [gt], "predictions": [[.2, 0, *gt], [.3, 0, *gt]]})
        self.assertEqual(counts["duplicate_fp"], 1)
        _, counts, _ = image_diagnostics({"gt": [], "predictions": [[.2, 0, *gt]]})
        self.assertEqual((counts["background_fp"], counts["duplicate_fp"]), (1, 0))

    def test_geometry_and_recenter_bound_remain_diagnostic(self):
        gt = [10, 10, 10, 10]
        box = [17, 10, 10, 10]
        g = dimensions(box, gt)
        self.assertEqual((g["area_ratio"], g["offset_x_gt_width"], g["center_distance_px"]), (1, .7, 7))
        rows, counts, _ = image_diagnostics({"gt": [gt], "predictions": [[.8, 0, *box]]})
        self.assertEqual(counts["tp"], 0)
        self.assertEqual(rows[0]["centered_same_shape_iou_upper_bound"], 1)

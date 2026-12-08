import unittest
from math import nextafter

from src.rsna_reference import evaluation, overlap, reference_counts


class IndependentReferenceTest(unittest.TestCase):
    def test_empty_perfect_miss_and_background(self):
        box = [0, 0, 10, 10]
        rows = [{"patientId": str(i), "gt": gt, "predictions": p} for i, (gt, p) in enumerate(
            [([box], [[.8, 0, *box]]), ([box], []), ([], [[.8, 0, *box]]), ([], [])])]
        actual, _ = evaluation(rows)
        self.assertEqual(actual["scored_images"], 3)
        self.assertEqual(actual["ap"], 1/3)  # One perfect, two errors, one excluded.
        self.assertEqual(actual["by_iou"]["0.50"], {"ap": 1/3, "tp": 1, "fp": 1, "fn": 1})
        self.assertEqual(evaluation(rows, "include_double_empty")[0]["ap"], .25)

    def test_duplicate_and_iou_boundary(self):
        gt = [[0, 0, 10, 10]]
        p = [.8, 0, 0, 0, 5, 10]
        self.assertEqual(overlap(p[2:], gt[0]), .5)
        self.assertEqual(reference_counts([p], gt, .5)[0], (0, 1, 1))
        self.assertEqual(reference_counts([p], gt, .5, "inclusive_threshold")[0], (1, 0, 0))
        self.assertEqual(reference_counts([p], gt, nextafter(.5, 0))[0], (1, 0, 0))
        self.assertEqual(reference_counts([p], gt, nextafter(.5, 1))[0], (0, 1, 1))
        exact = [.7, 0, *gt[0]]
        self.assertEqual(reference_counts([exact, exact], gt, .5)[0], (1, 1, 0))

    def test_confidence_order_and_matching_conflict(self):
        gt = [[0, 0, 10, 10], [4, 0, 10, 10]]
        flexible = [.9, 0, 1, 0, 10, 10]
        exact = [.8, 0, *gt[0]]
        # Flexible scores 9/11 with first GT, 7/13 with second.
        # Exact can only match the first at 0.5 (4-pixel shift gives 6/14).
        self.assertEqual(reference_counts([exact, flexible], gt, .5)[0], (1, 1, 1))
        self.assertEqual(reference_counts([exact, [.7, *flexible[1:]]], gt, .5)[0], (2, 0, 0))
        self.assertEqual(reference_counts([flexible, [.9, *exact[1:]]], gt, .5,
                                          "reverse_confidence_ties")[0], (2, 0, 0))
        symmetric = [.9, 0, 2, 0, 10, 10]
        self.assertEqual(reference_counts([symmetric, exact], gt, .5)[0], (2, 0, 0))
        self.assertEqual(reference_counts([symmetric, exact], gt, .5, "first_iou_tie")[0], (1, 1, 1))

    def test_float_boxes_and_per_image_average(self):
        gt = [0., 0., 10., 10.]
        p = [0., 0., 5.01, 10.]
        self.assertGreater(overlap(p, gt), .5)
        self.assertEqual(overlap([round(v) for v in p], gt), .5)
        rows = [{"patientId": "a", "gt": [gt], "predictions": [[.8, 0, *gt]]},
                {"patientId": "b", "gt": [], "predictions": [[.7, 0, *gt]] * 3}]
        # Macro = mean(1,0); micro = 1/(1+3).
        self.assertEqual(evaluation(rows)[0]["ap"], .5)
        self.assertEqual(evaluation(rows, "micro_average")[0]["ap"], .25)

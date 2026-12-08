import unittest

from src.s2_scaling import choose, evaluate, scale_box, scale_rows, transitions


class ScalingTest(unittest.TestCase):
    def test_bounds_center_and_immutable_order(self):
        original = [{"gt": [], "predictions": [[.2, 0, 0, 20, 100, 40], [.9, 0, 100, 100, 10, 10]]}]
        transformed = scale_rows(original, .90)
        self.assertEqual([p[:2] for p in transformed[0]["predictions"]], [[.2, 0], [.9, 0]])
        for actual, expected in zip(transformed[0]["predictions"][0][2:], [5, 22, 90, 36], strict=True):
            self.assertAlmostEqual(actual, expected)
        self.assertEqual(original[0]["predictions"][0][2:], [0, 20, 100, 40])
        self.assertEqual(scale_rows(original, 1.0), original)
        for factor, box in ((.95, [0, 0, 10, 10]), (.90, [1020, 0, 10, 10]), (.90, [0, 0, 0, 10])):
            with self.assertRaises(ValueError):
                scale_box(box, factor)

    def test_select_only_if_ap_improves_and_tie_prefers_identity(self):
        self.assertEqual(choose({1.0: {"ap": .5}, .96: {"ap": .5}, .90: {"ap": .4}}), 1.0)
        self.assertEqual(choose({1.0: {"ap": .5}, .96: {"ap": .6}, .90: {"ap": .6}}), .96)

    def test_tp_changes_use_gt_identity_and_official_matching(self):
        gt = [20, 20, 20, 20]
        rows = [{"patientId": "gain", "gt": [gt], "predictions": [[.8, 0, 15, 15, 30, 30]]},
                {"patientId": "loss", "gt": [gt], "predictions": [[.8, 0, 23, 23, 14.3, 14.3]]}]
        baseline, before = evaluate(rows, [400, 900])
        selected, after = evaluate(scale_rows(rows, .90), [400, 900])
        self.assertEqual((baseline["tp"], selected["tp"]), (1, 1))
        result = transitions(before, after)
        self.assertEqual((result["lost_tp"], result["new_tp"]), (1, 1))
        self.assertEqual(result["by_size"]["Small"], {"lost_tp": 1, "new_tp": 1})

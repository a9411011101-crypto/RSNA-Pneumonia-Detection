import unittest

from src.rsna_ap import IOU_THRESHOLDS, image_precision, score


class RsnaApTests(unittest.TestCase):
    def test_empty_images(self):
        box = [0, 0, 2, 2]
        self.assertIsNone(image_precision([], [], .5))
        self.assertEqual(image_precision([], [box], .5), 0)
        self.assertEqual(image_precision([(.8, box)], [], .5), 0)

    def test_duplicate_prediction_and_missing_target(self):
        first, second = [0, 0, 2, 2], [4, 4, 2, 2]
        self.assertEqual(image_precision([(.9, first), (.8, first)], [first, second], .5), 1 / 3)
        self.assertEqual(image_precision([(.8, second), (.9, first)], [first, second], .5), 1)

    def test_strict_iou_and_confidence_order(self):
        first, second = [0, 0, 10, 10], [4, 0, 10, 10]
        self.assertEqual(image_precision([(.8, [0, 0, 5, 10])], [first], .5), 0)
        flexible = [1, 0, 10, 10]
        self.assertEqual(image_precision([(.9, flexible), (.8, first)], [first, second], .5), 1 / 3)
        self.assertEqual(image_precision([(.8, flexible), (.9, first)], [first, second], .5), 1)

    def test_image_mean_with_false_positive_and_missed_images(self):
        box = [0, 0, 2, 2]
        pred = [.2, 0, *box]
        rows = [
            {"patientId": "hit", "gt": [box], "predictions": [pred]},
            {"patientId": "miss", "gt": [box], "predictions": []},
            {"patientId": "false", "gt": [], "predictions": [pred]},
            {"patientId": "empty", "gt": [], "predictions": []},
            {"patientId": "edge", "gt": [], "predictions": [[.1, 0, *box]]},
        ]
        output = score(rows, .1)
        self.assertEqual(output["scored_images"], 3)
        self.assertEqual(output["excluded_double_empty_images"], 2)
        self.assertEqual(output["mean_image_ap"], 1 / 3)
        self.assertEqual(len(output["mean_image_precision_by_iou"]), len(IOU_THRESHOLDS))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            score(rows + rows[:1], .1)

    def test_averages_all_eight_iou_thresholds(self):
        row = {"patientId": "p", "gt": [[0, 0, 10, 10]],
               "predictions": [[.8, 0, 0, 0, 6, 10]]}
        output = score([row], .001)
        self.assertEqual(output["mean_image_ap"], 4 / 8)
        self.assertEqual(output["mean_image_precision_by_iou"]["0.60"], 0)

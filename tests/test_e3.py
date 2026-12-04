import unittest

from src.analysis import GROUPS
from src.e3 import operation, paired_partitions, select_operation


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

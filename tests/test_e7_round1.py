import tempfile
import unittest
from pathlib import Path

from src.e7_confirm import verify_freeze
from src.e7_private import hidden_rows
from src.e7_round1 import apply_rule, calculate, go, maximum_matching


class E7Round1Tests(unittest.TestCase):
    def test_oracle_reassigns_competing_candidate(self):
        self.assertEqual(maximum_matching([[0, 1], [0], []]), {0: 1, 1: 0})

    def test_rule_retains_identity_and_promotes_at_most_one_box(self):
        boxes = [[.075, 0, 0, 0, 10, 10], [.1, 0, 20, 20, 10, 10]]
        cfg = {"suppression": None, "rescue": [.75, .075]}
        self.assertEqual(apply_rule(boxes, .74, cfg), [])
        [(index, kept)] = apply_rule(boxes, .75, cfg)
        self.assertEqual(index, 1)
        self.assertEqual(kept[1:], boxes[1][1:])
        self.assertGreater(kept[0], .1)
        cfg["rescue"][1] = .1
        self.assertEqual(apply_rule(boxes, 1., cfg), [])

    def test_overlap_removes_only_lower_score_box(self):
        cfg = {"suppression": .5, "rescue": [.75, .075]}
        boxes = [[.2, 0, 1, 1, 10, 10], [.3, 0, 0, 0, 10, 10],
                 [.09, 0, 90, 90, 10, 10]]
        self.assertEqual(apply_rule(boxes, 1., cfg), [(1, boxes[1])])

    def test_calibration_guard_refuses_holdout_rows(self):
        with self.assertRaisesRegex(ValueError, "Calibration"):
            calculate([{"patientId": "fixture-holdout"}], {"fixture-calibration": .5},
                      {"fixture-calibration"}, [100, 200], {})

    def test_go_requires_ap_recall_and_target_gain(self):
        base = {"ap": .2, "recall": .55, "background_fp": 20, "duplicate_fp": 10,
                "by_size": {"Small": {"tp": 3}}}
        self.assertFalse(go(base, base))
        self.assertFalse(go({**base, "ap": .3}, base))
        self.assertFalse(go({**base, "ap": .3, "recall": .53, "background_fp": 0}, base))
        self.assertTrue(go({**base, "ap": .3, "recall": .545, "background_fp": 15}, base))

    def test_holdout_requires_frozen_selection(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(FileNotFoundError):
            verify_freeze(Path(folder))

    def test_hidden_serialization_uses_original_coordinates(self):
        rows = [{"patientId": "fixture", "size": [1024, 1024],
                 "boxes": [[.2, 10, 10, 20, 20], [.3, 10, 10, 21, 21]]}]
        self.assertEqual(list(hidden_rows(rows, {"suppression": .66, "rescue": None})),
                         [("fixture", "0.3 20 20 22 22")])

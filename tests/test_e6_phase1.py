from collections import Counter
import unittest

from results.E6.phase1 import oracular_add, signals, transitions
from results.E7.round2.e1_transfer_complement import classify, trace


class E6PhaseOneTest(unittest.TestCase):
    def test_fixed_final_gate_preserves_higher_scored_order(self):
        boxes = [[.75, 0, 0, 0, 10, 10], [.21, 0, 2, 0, 10, 10],
                 [.15, 0, 30, 0, 10, 10]]
        policy = {"candidate_entry_confidence_strict_gt": .1,
                  "linear_decay_iou_strict_gt": .5, "final_confidence_strict_gt": .05}
        a, _ = trace(boxes, policy)
        b, _ = trace(boxes, {**policy, "final_confidence_strict_gt": .1})
        self.assertEqual([i for i, _ in a], [0, 2, 1])
        self.assertEqual(b, [item for item in a if item[1][0] > .1])

    def test_e2_oracle_namespaces_ids_and_reassigns_matches(self):
        base = [(0, [.51, 0, 0, 0, 10, 10])]
        extra = [(0, [.6, 0, 20, 20, 10, 10])]
        output = oracular_add(base, extra)
        gt = [[0, 0, 10, 10], [20, 20, 10, 10]]
        original, _ = classify(base, gt)
        result, _ = classify(output, gt)
        self.assertEqual(result, {0: 0, 1: 300})
        counts = Counter()
        transitions(original, result, gt, [100, 200], counts)
        self.assertEqual((counts["gain"], counts["loss"], counts["Small_gain"]), (1, 0, 1))

    def test_signal_keeps_declared_score_direction(self):
        report = signals([(True, {"c": .1}), (False, {"c": .8})])
        self.assertEqual(report["scores"]["c"]["auc"], 0)
        self.assertEqual(report["scores"]["c"]["ap"], .5)
        self.assertEqual(signals([(False, {"c": .8})])["scores"], {})

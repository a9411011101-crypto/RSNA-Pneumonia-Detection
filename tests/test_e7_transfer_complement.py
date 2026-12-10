import unittest

from results.E7.round2.e1_transfer_complement import (
    classify, difference, metrics, oracle_output, separability,
)


class CandidateAttributionTests(unittest.TestCase):
    def test_identity_and_class_transitions_are_distinct(self):
        gain, loss = difference({4: "TP", 9: "Duplicate"}, {4: "Duplicate", 13: "TP"})
        self.assertEqual(gain, {"Duplicate": 1, "TP": 1})
        self.assertEqual(loss, {"Duplicate": 1, "TP": 1})

    def test_oracle_deduplicates_restoration_and_recomputes_assignment(self):
        match = [.4, 0, 10, 10, 20, 20]
        duplicate = [.3, 0, 10, 10, 20, 20]
        background = [.5, 0, 70, 70, 10, 10]
        kept = [(9, duplicate), (4, match)]
        hits, kinds = classify(oracle_output(kept, [(9, match)], set()), [match[2:]])
        self.assertEqual(hits, {0: 4})
        self.assertEqual(kinds, {4: "TP", 9: "Duplicate"})
        rows = [{"patientId":"syn-a","group":"Lung Opacity","gt":[match[2:], [100,100,30,30], [300,300,40,40]]},
                {"patientId":"syn-b","group":"Normal","gt":[]}]
        policy = {"final_confidence_strict_gt": .05}
        before = metrics(rows, [kept, [(2,background)]], policy, [500,1200], "test baseline")
        after = metrics(rows, [oracle_output(kept, [], {9}), oracle_output([(2,background)],[],{2})],
                        policy, [500,1200], "test oracle")
        self.assertEqual((before["tp"], before["fp"], after["tp"], after["fp"]), (1, 2, 1, 0))
        self.assertGreater(after["ap"], before["ap"])
        self.assertEqual(len(after["iou_ap"]), 8)

    def test_image_projection_avoids_replicating_classifier_scores(self):
        positive = [{"image": 1, "e5": .6}, {"image": 1, "e5": .6}]
        negative = [{"image": 2, "e5": .2}, {"image": 3, "e5": .6}]
        result = separability(positive, negative, True)
        self.assertEqual((result["positive"],result["negative"]), (1,2))
        self.assertEqual(result["roc_auc"], .75)
        self.assertEqual(result["max_background_removed_at_tp_retention"]["1.0"], .5)

import unittest

from src.e7_round2 import GRID, classify, paired_boxes, transform


def box(score, x=0):
    return [score, 0, x, 0, 10, 10]


class E7Round2Tests(unittest.TestCase):
    def test_cross_model_pairing_is_one_to_one_and_stable(self):
        self.assertEqual(list(paired_boxes([box(.2), box(.3)], [box(.4)], .5)), [(0, 0)])

    def test_agreement_promotes_low_box_only_with_active_partner(self):
        policy = {"method": "B", "iou": .5, "boost": .02}
        self.assertEqual(transform([box(.09)], [box(.09)], policy, {}), [])
        boxes = transform([box(.09)], [box(.15), box(.2, 80)], policy, {})
        self.assertEqual(len(boxes), 3)
        self.assertAlmostEqual(boxes[0][0], .11)
        self.assertEqual(boxes[-1], box(.2, 80))

    def test_weighted_fusion_uses_confidence_and_keeps_unique(self):
        result = transform([box(.4)], [box(.2, 2), box(.3, 60)],
                           {"method": "C", "iou": .55, "weight": 2}, {})
        self.assertEqual(len(result), 2)
        self.assertAlmostEqual(result[0][0], 1/3)
        self.assertAlmostEqual(result[0][2], .4)
        self.assertEqual(result[-1], box(.3, 60))

    def test_post_suppression_can_remove_union_duplicate(self):
        policy = {"method": "D", "fusion": {"method": "B", "iou": .5, "boost": .01},
                  "suppression": .66}
        kept = transform([box(.40)], [box(.20)], policy, {})
        self.assertEqual(len(kept), 1)
        self.assertAlmostEqual(kept[0][0], .41)

    def test_transfer_can_pass_its_own_control_without_replacing_best(self):
        def metric(ap, recall, fp):
            return {"ap": ap, "recall": recall, "background_fp": fp, "duplicate_fp": fp,
                    "by_size": {"Small": {"tp": 10}}}
        rows = [{"policy": cfg, "metrics": m} for cfg, m in zip(GRID, (
            metric(.18, .54, 20), metric(.16, .60, 30), metric(.20, .53, 16), metric(.19, .595, 20)))]
        classify(rows)
        self.assertTrue(rows[-1]["go"])
        self.assertFalse(rows[-1]["research_best_go"])

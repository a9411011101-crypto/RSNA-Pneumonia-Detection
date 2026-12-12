import unittest

from src.e7_learned_quality import (CONFIG, assignment_labels, candidate_features,
                                    partition, read_json, rescore)


class LearnedQualityTest(unittest.TestCase):
    def test_partition_is_exhaustive_reproducible_and_disjoint(self):
        rows = [{"patientId": f"{c}-{i}", "class": c} for c in ("a","b","c") for i in range(100)]
        config = read_json(CONFIG)
        roles, counts = partition(rows, ["official-val"], config)
        self.assertEqual(partition(list(reversed(rows)), [], config), (roles, counts))
        self.assertEqual(list(map(len, roles.values())), [216, 24, 45, 15])
        combined = [pid for ids in roles.values() for pid in ids]
        self.assertEqual(len(combined), len(set(combined)))
        self.assertEqual(set(combined), {r["patientId"] for r in rows})
        with self.assertRaisesRegex(ValueError, "overlap"):
            partition(rows, ["b-1"], config)

    def test_scores_and_gt_labels_are_separate(self):
        boxes = [[.4,10,10,20,20],[.4,10,10,20,20]]
        features = candidate_features(boxes,100,100)
        self.assertEqual([r[-2] for r in features], [.4,0.])
        self.assertEqual(features[0][1:4], (.04,0.,.2))
        labels = assignment_labels(boxes, [[10,10,20,20]])
        self.assertEqual([r["tp"] for r in labels], [1,0])
        self.assertEqual([r["duplicate_fp"] for r in labels], [False,True])
        self.assertEqual([r["max_iou"] for r in labels], [1.,1.])
        self.assertTrue(all(r["background_fp"] for r in assignment_labels(boxes, [])))

    def test_rescore_preserves_geometry_and_validates_scores(self):
        box = [.09,10,12,20,22]
        scored, = rescore([box],[.7],.1)
        self.assertGreater(scored[0],.10)
        self.assertEqual(scored[1:],tuple(box[1:]))
        with self.assertRaises(ValueError):
            rescore([box],[float("nan")],.1)

    def test_invalid_candidate_geometry_is_rejected(self):
        with self.assertRaises(ValueError):
            candidate_features([[.1,90,10,20,20]],100,100)

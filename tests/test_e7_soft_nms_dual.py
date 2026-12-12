import unittest

from results.E7.round2.soft_nms_dual import frozen
from results.E7.round2.soft_nms_dual_export import predictions


class SoftNMSDualTest(unittest.TestCase):
    def test_frozen_sources_and_export_thresholds(self):
        _, configs = frozen()
        rows = [{"patientId": "synthetic", "size": [1024, 2048],
                 "boxes": [[.2, 0, 0, 100, 100], [.18, 25, 0, 125, 100],
                           [.1, 200, 0, 250, 50]]}]
        a, = predictions(rows, configs["A"])
        b, = predictions(rows, configs["B"])
        self.assertEqual(len(a[1].split()), 10)
        self.assertEqual(len(b[1].split()), 5)
        self.assertTrue(a[1].startswith(b[1] + " "))
        self.assertAlmostEqual(float(a[1].split()[5]), .072)
        self.assertEqual(a[1].split()[6:], ["50", "0", "200", "400"])
        self.assertEqual(a, next(predictions(rows, configs["A"])))

    def test_empty_prediction_remains_empty(self):
        _, configs = frozen()
        self.assertEqual(list(predictions([{"patientId": "empty", "size": [512,512],
                                           "boxes": []}], configs["A"])), [("empty","")])

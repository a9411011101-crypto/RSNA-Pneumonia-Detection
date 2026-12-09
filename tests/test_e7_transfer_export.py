import unittest

from results.E7.round2.e1_transfer_export import csv_rows, transfer_rows
from src.leaderboard_batch import csv_bytes


class FrozenTransferExportTest(unittest.TestCase):
    def test_native_geometry_and_final_floor(self):
        policy = {
            "candidate_entry_confidence_strict_gt": .10,
            "final_confidence_strict_gt": .05,
            "linear_decay_iou_strict_gt": .50,
        }
        rows = [{"patientId": "synthetic", "size": [1024, 1024],
                 "boxes": [[.5, 10, 10, 110, 110], [.2, 35, 10, 135, 110]]}]
        scores = [[.5, .2]]
        raw = csv_bytes(transfer_rows(rows, scores, .05, policy))
        self.assertEqual(raw, csv_bytes(transfer_rows(rows, scores, .05, policy)))
        (_, prediction), = csv_rows(raw)
        values = prediction.split()
        self.assertEqual(values[1:5], ["20", "20", "200", "200"])
        self.assertEqual(values[6:10], ["70", "20", "200", "200"])
        self.assertAlmostEqual(float(values[5]), .08)

    def test_invalid_header(self):
        with self.assertRaisesRegex(ValueError, "header"):
            csv_rows(b"patientId,Other\n")

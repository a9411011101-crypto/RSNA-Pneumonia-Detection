import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch

from src.analysis import read_json
from src.leaderboard_audit import (LEVELS, PAIRS, POLICY, REPORT, SUBMISSION_SHA, audit_stage, classify,
                                   compare, rounding_effect, save_result, verify_result)


class LeaderboardAuditTests(unittest.TestCase):
    def test_stage_heartbeat_and_failure_propagation(self):
        messages = []
        pulsed = Event()

        def capture(message):
            messages.append(message)
            if "RUNNING" in message:
                pulsed.set()

        with patch("src.leaderboard_audit.audit_log", side_effect=capture):
            with audit_stage("Drive verification", heartbeat_seconds=.01):
                self.assertTrue(pulsed.wait(2))
            with self.assertRaisesRegex(OSError, "read failure"):
                with audit_stage("SSD copy", announce=False):
                    raise OSError("read failure")
        self.assertEqual(messages[0], "[Drive verification] START")
        self.assertTrue(any("Drive verification] OK" in message for message in messages))
        self.assertTrue(messages[-1].startswith("[SSD copy] FAILED"))

    def test_order_tolerances_and_non_equivalence(self):
        a = [.11, 0, 10, 10, 11, 11]
        b = [.2, 0, 20, 20, 21, 21]
        self.assertEqual(compare([a, b], [a, b]), "ordered_exact")
        self.assertEqual(compare([a, b], [b, a]), "exact_boxes_reordered")
        self.assertEqual(compare([a], [[.110001, 0, 10.009, 10, 11, 11]]),
                         "ordered_within_tolerance")
        self.assertEqual(compare([a], [[.11, 0, 10.02, 10, 11, 11]]), "box_values_changed")
        self.assertEqual(compare([a], []), "box_count_changed")

    def test_rounding_holds_score_and_count_at_strict_threshold(self):
        rows = [{"patientId": "fixture-pos", "gt": [[0, 0, 10, 10]],
                 "predictions": [[.11, 0, .1, .1, 9.9, 9.9]]},
                {"patientId": "fixture-neg", "gt": [], "predictions": [[.10, 0, 0, 0, 10, 10]]}]
        result = rounding_effect(rows)
        self.assertEqual(result["boxes"], 1)
        self.assertEqual(result["boxes_with_changed_coordinates"], 1)
        self.assertEqual(result["rsna_style"]["submission_coordinates"]["scored_images"], 1)

    def test_classification_and_full_coverage(self):
        counts = {pair: {f"{level}:ordered_exact": 2 for level in LEVELS} for pair in PAIRS}
        replay = {"comparisons": counts, "differing_preprocessed_images": 0,
                  "images_with_different_prediction_strings": 0}
        result = {"images": 2, "replay": replay, "submitted_csv": {"csv_sha256": SUBMISSION_SHA}}
        self.assertEqual(classify(result), "SUCCESS")
        replay["images_with_different_prediction_strings"] = 1
        self.assertEqual(classify(result), "PARTIAL")
        replay["differing_preprocessed_images"] = 1
        self.assertEqual(classify(result), "FAILED_EQUIVALENCE")
        counts["archive_vs_png"]["candidate_floor:ordered_exact"] = 1
        with self.assertRaisesRegex(ValueError, "cover"):
            classify(result)

    def test_saved_receipt_no_overwrite_and_tamper_detection(self):
        report = read_json(REPORT)
        result = {"run_id": report["run_id"], "images": report["validation_images"],
                  "policy": POLICY, "status": "PARTIAL", "replay": None, "submitted_csv": None,
                  "checkpoint_sha256": report["local_audit"]["checkpoint_sha256"]["weights/best.pt"],
                  "source_sha256": {"evaluation_manifest": report["source_receipts_sha256"]["evaluation_manifest.json"]}}
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "fresh"
            save_result(folder, result)
            self.assertEqual(verify_result(folder), result)
            with self.assertRaises(FileExistsError):
                save_result(folder, result)
            (folder / "replay_summary.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "mismatch"):
                verify_result(folder)

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.analysis import read_json, verified_receipt
from src.dataset import write_json
from src.e3 import NMS, ROOT
from src.e3_nms import GRID, controlled_run, execute, freeze, infer, partition


class NmsPipelineTests(unittest.TestCase):
    def test_fixed_partition_rejects_wrong_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            write_json(path / "split.json", {"calibration": [], "held_out": []})
            with self.assertRaisesRegex(ValueError, "published Phase 1"):
                partition(path / "split.json", path)

    def test_only_baseline_and_frozen_candidate_access_held_out(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            calls = []

            def predict(phase, model, iou, ids):
                calls.append((phase, model, iou, ids))
                if phase == "held_out":
                    self.assertEqual(read_json(root / "selection.json")["selected"][model]["nms_iou"], .60)
                candidate = [.9, 0, 0, 0, 4, 4]
                return [
                    {"gt": [[0, 0, 4, 4]], "predictions": [candidate] if iou != .50 else []},
                    {"gt": [], "predictions": [] if iou == .60 else [candidate]},
                ]

            calibration, held = controlled_run(root, {"calibration": ["a"], "held_out": ["b"]},
                                               {"minimum_recall": .9}, predict)
            self.assertEqual(len(calibration), 2 * len(GRID))
            self.assertEqual({(p, i) for p, _, i, _ in calls[8:]}, {("held_out", NMS), ("held_out", .60)})
            self.assertTrue(held["E1"]["improves_background_fp_within_constraint"])

    def test_no_feasible_candidate_keeps_baseline_only(self):
        with tempfile.TemporaryDirectory() as temp:
            def predict(phase, model, iou, ids):
                if phase == "held_out":
                    self.assertEqual(iou, NMS)
                return [{"gt": [[0, 0, 4, 4]], "predictions": []}, {"gt": [], "predictions": []}]

            _, held = controlled_run(Path(temp), {"calibration": [], "held_out": []},
                                     {"minimum_recall": .5}, predict)
            self.assertIsNone(held["E1"]["selected"])
            self.assertFalse(held["E1"]["improves_background_fp_within_constraint"])

    def test_verified_batches_resume_after_interruption(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            ids = [str(n) for n in range(17)]
            batches = []

            def factory(model, iou):
                def predict(batch):
                    batches.append(batch)
                    if batch == ["16"] and batches.count(batch) == 1:
                        raise RuntimeError("interrupted")
                    return [{"patientId": key, "group": "Normal", "gt": [], "predictions": []} for key in batch]
                return predict

            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                infer(root, "calibration", "E1", .70, ids, {"test": True}, factory)
            rows, folder = infer(root, "calibration", "E1", .70, ids, {"test": True}, factory)
            self.assertEqual(batches, [ids[:16], ids[16:], ids[16:]])
            self.assertEqual([r["patientId"] for r in rows], ids)
            self.assertTrue(verified_receipt(folder, "predictions_manifest.json"))
            with self.assertRaisesRegex(ValueError, "Frozen settings"):
                freeze(folder / "config.json", {"different": True})

    def test_formal_run_requires_matching_smoke(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp)
            with (
                patch("src.e3_nms.preflight", return_value=({}, {}, {}, None, None, None, None)),
                patch("src.e3_nms.stage_cache") as stage_cache,
            ):
                with self.assertRaisesRegex(ValueError, "128-image"):
                    execute("run", project, project / "split", ROOT, "test")
                stage_cache.assert_not_called()

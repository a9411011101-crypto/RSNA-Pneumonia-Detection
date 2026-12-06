import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import call, patch

from src.analysis import GROUPS, publish_receipt, verified_receipt
from src.dataset import write_json
from src.e1 import REPO
from src.e4 import (MINING, evaluate_predictions, mine, mining_root, planned_updates, ranking,
                    sampling_plan, save_sampling_plan, trainer_type, training_pool, verify_mining)
from src.e4_smoke import bounded_pool, compare_states, load_smoke_model, verify_smoke


class E4Tests(unittest.TestCase):
    def test_formal_verify_checks_ranking_and_batch_evidence(self):
        import hashlib
        from src.analysis import prediction_evidence

        with TemporaryDirectory() as temp:
            project = Path(temp)
            with self.assertRaises(ValueError):
                mining_root(project, "smoke-e4-v2")
            root = mining_root(project, "hnm-test")
            root.mkdir(parents=True)
            rows = {row["patientId"]: row for row in self.rows}
            settings = {"scope": "formal", "run_id": root.name, "inference": MINING,
                        "pool_sha256": hashlib.sha256(json.dumps(self.pool, sort_keys=True).encode()).hexdigest()}
            write_json(root / "mining_protocol.json", settings)
            predictions = prediction_evidence(root, sorted(rows), settings, lambda ids: [rows[key] for key in ids])
            write_json(root / "hardness.json", ranking(self.pool, predictions))
            files = [root / name for name in ("hardness.json", "predictions.jsonl", "predictions_manifest.json")]
            publish_receipt(root, "mining_manifest.json", files, settings)
            summary = verify_mining(root, self.pool, {})
            self.assertEqual(summary["Normal"]["fp_images"], 4)
            self.assertEqual(summary["Normal"]["hard_candidate_shortfall"], 2044)
            self.assertEqual(sum(summary["Normal"]["confidence_histogram"].values()), 4)
            (root / "prediction_batches/00000.jsonl").write_text("damaged")
            with self.assertRaisesRegex(ValueError, "batch receipt"):
                verify_mining(root, self.pool, {})

    def test_smoke_initialization_uses_e1_checkpoint_and_in_place_load(self):
        weight = Path("E1/runs/e1_yolov8n_30ep_v1/weights/best.pt")
        initial = SimpleNamespace(yaml={"nc": 1})
        with (
            patch("ultralytics.YOLO", return_value=SimpleNamespace(model=initial)) as load_weight,
            patch("ultralytics.nn.tasks.DetectionModel") as build_model,
        ):
            model = build_model.return_value
            model.load.return_value = None
            model.cuda.return_value = model.float.return_value = model.train.return_value = model
            self.assertIs(load_smoke_model(weight), model)
        load_weight.assert_called_once_with(str(weight))
        build_model.assert_called_once_with(initial.yaml, nc=1, verbose=False)
        self.assertEqual(model.method_calls, [call.load(initial), call.cuda(), call.float(), call.train()])

    def test_smoke_cap_and_quota_guard(self):
        with self.assertRaisesRegex(ValueError, "quota unavailable"):
            bounded_pool({"one": GROUPS[0]})
        pool = {f"{i}-{j:05}": group for i, group in enumerate(GROUPS) for j in range(4200)}
        bounded = bounded_pool(pool)
        self.assertEqual(len(bounded), 96)
        self.assertEqual(bounded, bounded_pool(dict(reversed(list(pool.items())))))

    def test_smoke_verify_rejects_incomplete_but_hashed_receipt(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            write_json(path / "summary.json", {})
            publish_receipt(path, "smoke_manifest.json", [path / "summary.json"], {})
            with self.assertRaisesRegex(ValueError, "omits"):
                verify_smoke(path)

    def test_resume_comparison_checks_tensors_and_rng_values(self):
        import numpy as np
        import torch

        state = {"optimizer": {0: [torch.tensor([2.])]}, "rng": ("numpy", np.array([4, 8]))}
        self.assertTrue(compare_states(state, state))
        self.assertFalse(compare_states(state, {**state, "rng": ("numpy", np.array([4, 9]))}))

    def setUp(self):
        self.pool = {f"{i}-{j}": group for i, group in enumerate(GROUPS) for j in range(4)}
        self.rows = [{"patientId": key, "group": group, "gt": [],
                      "predictions": [[.9 if key.endswith("0") else .4, 0, 0, 0, 5, 5]]}
                     for key, group in self.pool.items() if group != GROUPS[0]]
        self.budget = {"epochs": 3, "batch": 2, "nbs": 2, "seed": 42, "amp": False,
                       "warmup_epochs": 0, "quota": dict(zip(GROUPS, (2, 1, 1)))}

    def test_mining_scope_ranking_and_authorization(self):
        ranked = ranking(self.pool, self.rows)
        self.assertEqual(ranked, ranking(self.pool, self.rows[::-1]))
        self.assertEqual([r["patientId"] for r in ranked[:2]], ["1-0", "2-0"])
        with self.assertRaises(ValueError):
            ranking(self.pool, self.rows + [{"patientId": "validation"}])
        with self.assertRaises(ValueError):
            ranking(self.pool, [{**self.rows[0], "gt": [[0, 0, 1, 1]]}, *self.rows[1:]])
        with self.assertRaisesRegex(ValueError, "authorization"):
            mine(Path("private"), Path("work"), Path("out"))

    def test_patient_overlap_is_rejected(self):
        with TemporaryDirectory() as temp:
            split = Path(temp)
            with (split / "train_split.csv").open("w", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(("patientId", "class", "Target"))
                writer.writerows((key, group, int(group == GROUPS[0])) for key, group in self.pool.items())
            self.assertEqual(training_pool(split, {"train": self.pool.keys(), "val": {"held"}}), self.pool)
            with self.assertRaisesRegex(ValueError, "overlap"):
                training_pool(split, {"train": self.pool.keys(), "val": {"0-0"}})

    def test_matched_exposures_updates_and_seed(self):
        ranked = ranking(self.pool, self.rows)
        plans = sampling_plan(self.pool, ranked, self.budget)
        self.assertEqual(plans, sampling_plan(self.pool, ranked, self.budget))
        self.assertNotEqual(plans, sampling_plan(self.pool, ranked, {**self.budget, "seed": 43}))
        for left, right in zip(*plans.values(), strict=True):
            self.assertEqual([self.pool[key] for key in left], [self.pool[key] for key in right])
            self.assertEqual([key for key in left if key.startswith("0-")],
                             [key for key in right if key.startswith("0-")])
            self.assertEqual({key for key in right if not key.startswith("0-")}, {"1-0", "2-0"})
            self.assertEqual(len(left), 4)
        config = json.loads((REPO / "configs/E4.json").read_bytes())
        self.assertEqual(planned_updates(config["training"]), 1280)
        evaluation = config["evaluation"]
        self.assertEqual(evaluation["diagnostic_box_recall_floor"],
                         json.loads((REPO / evaluation["phase1_selection_reference"]).read_bytes())["minimum_recall"])

    def test_sampling_manifest_rejects_mutated_mining(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            write_json(path / "hardness.json", ranking(self.pool, self.rows))
            (path / "predictions.jsonl").write_text("\n".join(map(json.dumps, self.rows)))
            write_json(path / "predictions_manifest.json", {})
            files = [path / name for name in ("hardness.json", "predictions.jsonl", "predictions_manifest.json")]
            publish_receipt(path, "mining_manifest.json", files, {"test": True})
            save_sampling_plan(path, path / "plan", self.pool, self.budget)
            self.assertTrue(verified_receipt(path / "plan", "sampling_manifest.json"))
            self.assertNotIn("patientId", (path / "plan/sampling_manifest.json").read_text())
            write_json(path / "hardness.json", [])
            with self.assertRaisesRegex(ValueError, "receipt"):
                save_sampling_plan(path, path / "bad", self.pool, self.budget)

    def test_frozen_evaluation_counts_background_at_both_cutoffs(self):
        policy = json.loads((REPO / "configs/E4.json").read_bytes())["evaluation"]
        box = [0, 0, 4, 4]
        result = evaluate_predictions([
            {"patientId": "p", "gt": [box], "predictions": [[.9, 0, *box]]},
            {"patientId": "b", "gt": [], "predictions": [[.8, 0, *box], [.7, 0, *box]]},
            {"patientId": "c", "gt": [], "predictions": [[.01, 0, *box]]},
        ], policy)
        self.assertEqual(result["primary_rsna"]["scored_images"], 2)
        self.assertEqual(result["secondary_rsna"]["scored_images"], 3)
        self.assertEqual(result["diagnostics"]["background_fp_per_image"], 1)
        self.assertTrue(result["recall_meets_floor"])

    def test_pinned_detection_trainer_reads_real_yolo_batches_and_resumes(self):
        import torch
        from PIL import Image
        from ultralytics.cfg import get_cfg
        from ultralytics.models.yolo.detect import DetectionTrainer

        with TemporaryDirectory() as temp:
            path = Path(temp)
            for sub in ("images/train", "labels/train"):
                (path / sub).mkdir(parents=True)
            for key, group in self.pool.items():
                Image.new("RGB", (64, 64)).save(path / "images/train" / f"{key}.png")
                (path / "labels/train" / f"{key}.txt").write_text(
                    "0 0.5 0.5 0.5 0.5\n" if group == GROUPS[0] else "")
            plans = sampling_plan(self.pool, ranking(self.pool, self.rows), self.budget)
            for plan in plans.values():
                cls = trainer_type(plan, set(self.pool), 2)
                trainer = cls.__new__(cls)
                trainer.model = None
                trainer.args = get_cfg(overrides={"imgsz": 64, "workers": 0, "mosaic": 0.0})
                trainer.data = {"names": {0: "opacity"}, "nc": 1, "channels": 3}
                loader = trainer.get_dataloader(str(path / "images/train"), 2, -1)
                for epoch in (0, 1, 2, 1):
                    trainer.epoch = epoch
                    batches = list(loader)
                    self.assertEqual(len(batches), 2)
                    self.assertTrue(all(isinstance(batch["img"], torch.Tensor) for batch in batches))
                    actual = [Path(f).stem for batch in batches for f in batch["im_file"]]
                    self.assertEqual(actual, plan[epoch])
                with patch.object(DetectionTrainer, "get_dataloader", return_value="native") as native:
                    self.assertEqual(trainer.get_dataloader("eval", 2, -1, "val"), "native")
                    native.assert_called_once_with("eval", 2, -1, "val")

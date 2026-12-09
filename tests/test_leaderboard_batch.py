"""CPU-only coverage of private archives, frozen fusion and CSV identity."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src import leaderboard_batch as batch
from src.analysis import publish_receipt, read_json
from src.dataset import sha256, write_json


class BatchTests(unittest.TestCase):
    def test_stage2_table_contract(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / batch.lb.SAMPLE
            for contents, message in (("", "columns"), ("wrong,PredictionString\n", "columns"),
                                      ("patientId,PredictionString\n", "rows"),
                                      ("patientId,PredictionString\na,\na,\n", "Repeated")):
                with self.subTest(message=message):
                    path.write_text(contents)
                    with self.assertRaisesRegex(ValueError, message):
                        batch.lb.table(path)
            path.write_text("patientId,PredictionString\nz,\na,\n")
            self.assertEqual(batch.lb.table(path), [["z", ""], ["a", ""]])
            self.assertEqual(batch.lb.sample_ids(path), ["z", "a"])

    def test_distributions_cli_resume_with_optional_e4(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp)
            root = project / "leaderboard/external-stage2-fixture"
            root.mkdir(parents=True)
            sample = project / batch.lb.SAMPLE
            rows = [("fixture-" + str(i), "") for i in range(2999, -1, -1)]
            sample.write_bytes(batch.csv_bytes(rows))
            index = {}
            for name in ("E1", "E5-F1", "E5-F2", "E5-F3", "E4-R", "E4-H"):
                path = root / name / "file.csv"
                path.parent.mkdir()
                path.write_bytes(sample.read_bytes())
                publish_receipt(path.parent, "manifest.json", [path], {})
                index[name] = {"file": f"{name}/file.csv", "submission_csv_sha256": sha256(path),
                               "test": {"images": 3000, "sample_sha256": sha256(sample)},
                               "distribution": {"images": 3000}}
            write_json(root / "submission_index.json", index)
            before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            classifier = project / "E5/classifier/resnet18-train-only-v1"
            classifier.mkdir(parents=True)
            (classifier / "classification_scores.csv").write_text("patientId,lung_opacity_score\nval,0.5\n")
            (project / "val_split.csv").write_text("patientId\nval\n")
            split = project / "E3/runs/e3_confidence_phase1_v1/private_split.json"
            split.parent.mkdir(parents=True)
            write_json(split, {})
            validation = [{"patientId": "val", "group": "Normal", "gt": [], "predictions": []}]
            args = ["batch", "distributions", "--project", str(project), "--test", str(project / "absent.zip"),
                    "--sample", str(sample), "--work", str(project / "ssd"), "--output", str(root)]
            with (patch("sys.argv", args), patch.object(batch, "load_reference", return_value=(validation, "weight")),
                  patch("src.e5_classifier.verify_run"), patch("src.s2_scaling.split_rows", return_value=([], validation)),
                  patch.object(batch.lb, "layout", return_value=(project, project)),
                  patch.object(batch, "run_inference", side_effect=AssertionError("GPU not permitted"))):
                batch.main()
                output = root / "distribution_comparison_v1.1.json"
                first = read_json(output)
                self.assertEqual(first["test_images"], 3000)
                self.assertEqual(first["models"]["E5-F2"]["validation"]["images"], 1)
                self.assertEqual(first["supplemental_common_holdout"]["E4-H"]["status"],
                                 "FORMAL_VALIDATION_PREDICTIONS_NOT_AVAILABLE")
                formal = project / "E4/training/formal-e4-v1/evaluation"
                arm = formal / "E4-H"
                arm.mkdir(parents=True)
                write_json(formal / "protocol.json", {})
                (arm / "predictions.jsonl").write_text("fixture")
                publish_receipt(arm, "predictions_manifest.json", [arm / "predictions.jsonl"],
                                {"evaluation": {}, "arm": "E4-H"})
                with (patch.object(batch.lb, "E4_PROTOCOL_SHA", sha256(formal / "protocol.json")),
                      patch("src.analysis.read_predictions", return_value=validation),
                      patch("src.rsna_ap.score", return_value={"mean_image_ap": 0.25})):
                    batch.main()
                    self.assertEqual(read_json(output)["supplemental_common_holdout"]["E4-H"]["mean_image_ap"], .25)
                self.assertTrue(all(p.read_bytes() == content for p, content in before.items()))
                sample.write_bytes(batch.csv_bytes(rows[:-1]))
                with self.assertRaisesRegex(ValueError, "3000 unique"):
                    batch.main()

    def test_frozen_filter_rank_and_alias(self):
        policy = batch.policy()
        rows = [{"patientId": "a", "size": [1024, 1024], "boxes": [
            [.10, 0, 0, 10, 10], [.11, 10, 10, 20, 20], [.2, 20, 20, 30, 30]]}]
        base = list(batch.strings(rows, "D0", policy["D0"]))
        batch.verify_alias(base, list(batch.strings(rows, "D1", policy["D1"])))
        self.assertEqual(list(batch.strings(rows, "F1", policy["F1"], {"a": .24})), [("a", "")])
        self.assertEqual(list(batch.strings(rows, "F3", policy["F3"], {"a": .25})), base)
        fused = list(batch.strings(rows, "F2", policy["F2"], {"a": 1.}))
        self.assertEqual(len(fused[0][1].split()), 15)
        scores = list(map(float, fused[0][1].split()[::5]))
        self.assertEqual(scores, sorted(scores, reverse=True))
        with self.assertRaisesRegex(ValueError, "alias"):
            batch.verify_alias(base, fused)

    def test_resume_and_archive_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            ids = ["a", "b"]
            settings = {"model": "E1", "batch": 1, "checkpoint_sha256": "fixture"}
            first = [{"patientId": "a", "size": [512, 512], "boxes": []}]

            def interrupted(group):
                if group == ["b"]:
                    raise RuntimeError("interrupt")
                return first

            with self.assertRaisesRegex(RuntimeError, "interrupt"):
                batch.batches(path, settings, ids, interrupted)
            second = [{"patientId": "b", "size": [512, 512], "boxes": []}]

            def resume(group):
                self.assertEqual(group, ["b"])
                return second

            self.assertEqual(batch.batches(path, settings, ids, resume), first + second)
            self.assertEqual(batch.batches(path, settings, ids), first + second)
            target = path / "batch-00000.json"
            record = read_json(target)
            record["rows"][0]["size"][0] = 0
            write_json(target, record)
            with self.assertRaisesRegex(ValueError, "verification"):
                batch.batches(path, settings, ids)

    def test_cpu_render_all_csvs_and_aliases(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            ids = ["fixture-a", "fixture-b"]
            identity = {"test_zip_sha256": "fixture"}
            models = (*batch.BASE_MODELS, "E0-Rerun")
            for model in models:
                settings = batch.model_settings(model, {"checkpoint_sha256": f"fixture-{model}", "model": model}, identity)
                def predict(group):
                    return [{"patientId": pid, "size": [1024, 1024],
                             **({"logit": 0., "probability": .5} if model == "E5-B"
                                else {"boxes": [[.2, 1., 2., 3., 4.]]})} for pid in group]
                batch.batches(root / "archives" / model, settings, ids, predict)
            batch.render(root, ids, identity, models, root)
            index = read_json(root / "submission_index.json")
            self.assertEqual(len(index), 13)
            self.assertEqual(index["E3-Selected"]["submission_csv_sha256"], index["E1"]["submission_csv_sha256"])
            self.assertTrue((root / "external_evaluation_summary.csv").is_file())
            batch.render(root, ids, identity, models, root)

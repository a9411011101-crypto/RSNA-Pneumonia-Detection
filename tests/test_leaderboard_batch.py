"""CPU-only coverage of private archives, frozen fusion and CSV identity."""
import tempfile
import unittest
from pathlib import Path

from src import leaderboard_batch as batch
from src.analysis import read_json
from src.dataset import write_json


class BatchTests(unittest.TestCase):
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

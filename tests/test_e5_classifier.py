"""CPU checks for E5 label isolation and epoch-boundary recovery."""
import importlib.util
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from io import BytesIO
from unittest.mock import patch

from src import e5_classifier as e5
from src.dataset import sha256, write_json


class ClassifierTest(unittest.TestCase):
    def test_original_run_is_read_only_and_receipt_remains_compatible(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / e5.ORIGINAL_RUN
            output.mkdir()
            (output / "best.pt").write_bytes(b"synthetic receipt member")
            write_json(output / "split_manifest.json", {"implementation": "older-digest"})
            write_json(output / "classifier_split.json", {})
            names = ("best.pt", "split_manifest.json", "classifier_split.json")
            write_json(output / "training_manifest.json",
                       {"status": "FROZEN", "configuration": e5.CONFIG, "best_epoch": 2,
                        "protocol": {"split_sha256": sha256(output / "split_manifest.json")},
                        "files": {name: sha256(output / name) for name in names}})
            split = output.parent / "private_split.json"
            sets = {"calibration": [f"fixture-{i}" for i in range(2668)],
                    "held_out": [f"fixture-{i}" for i in range(2668, 5337)]}
            write_json(split, sets)
            roles = {pid: key for key, members in (("calibration", sets["calibration"]),
                                                   ("holdout", sets["held_out"])) for pid in members}
            e5.publish_scores(output, [(pid, None, 0., .5) for pid in roles], roles, {
                "checkpoint_sha256": sha256(output / "best.pt"),
                "preprocessing": e5.CONFIG["preprocessing"], "rows": 5337, "inference": "FP32",
                "training_manifest_sha256": sha256(output / "training_manifest.json"),
                "e1_evaluation_manifest_sha256": e5.read_json(e5.REPORT)["source_receipts_sha256"]["evaluation_manifest.json"],
                "e3_split_sha256": sha256(split),
            })
            read_json = e5.read_json

            def fixture_json(path):
                if path == e5.REPO / "results/E3/manifest.json":
                    return {"settings": {"private_split_sha256": sha256(split)}}
                return read_json(path)

            before = {p.name: sha256(p) for p in output.iterdir()}
            self.assertEqual(e5.verify_run(output)["implementation"], "older-digest")
            with patch.object(e5, "read_json", side_effect=fixture_json):
                self.assertEqual(e5.verify_run(output, split)["validation_images"], 5337)
            with self.assertRaisesRegex(ValueError, "reserved"):
                e5.require_current_run(output)
            self.assertEqual(before, {p.name: sha256(p) for p in output.iterdir()})

    def test_notebook_order_and_source_hash(self):
        path = e5.REPO / "notebooks/E5_B_Train_Only_ResNet18.ipynb"
        cells = [c for c in json.loads(path.read_text(encoding="utf8"))["cells"] if c["cell_type"] == "code"]
        self.assertEqual(len(cells), 5)
        for cell, operation in zip(cells, ("GradScaler", "sys.modules", "e5.prepare", "e5.train", "e5.predict")):
            code = "".join(cell["source"])
            compile(code, str(path), "exec")
            self.assertIn(operation, code)
            self.assertEqual(cell["outputs"], [])
        data = Path(e5.__file__).read_bytes().replace(b"\r\n", b"\n")
        self.assertIn(hashlib.sha256(data).hexdigest(), "".join(cells[1]["source"]))

    def test_selection_preserves_first_tie_and_counts_patience(self):
        history = [{"epoch": i, "pr_auc": ap} for i, ap in enumerate((.8, .8, .7, .8, .9), 1)]
        best = stale = 0
        for epoch in range(1, 5):
            best, stale = e5.selection(history[:epoch], best, stale)
        self.assertEqual((best, stale), (1, e5.CONFIG["patience"]))
        self.assertEqual(e5.selection(history, best, stale), (5, 0))

    def test_plan_is_stratified_and_never_admits_validation(self):
        ids = [f"fixture-{i}" for i in range(25)]
        groups = {"train": set(ids[:20]), "val": set(ids[20:])}
        classes = [{"patientId": pid, "class": ("Normal", "Lung Opacity")[i % 2]}
                   for i, pid in enumerate(ids)]
        labels = [{"patientId": pid, "Target": i % 2} for i, pid in enumerate(ids)]
        plan = e5.split_plan(groups, classes, labels)
        self.assertEqual(plan, e5.split_plan(groups, list(reversed(classes)), labels))
        training, dev = ({r[0] for r in plan[k]} for k in ("training", "development"))
        self.assertEqual((len(training), len(dev)), (16, 4))
        self.assertEqual(sum(r[2] for r in plan["development"]), 2)
        self.assertFalse(training & dev or (training | dev) & groups["val"])
        self.assertEqual(training | dev, groups["train"])
        diagnostics = {}
        self.assertEqual(plan, e5.split_plan(groups, classes + classes[:2], labels + labels[:2],
                                              diagnostics=diagnostics))
        self.assertEqual(diagnostics["class"]["identical_repeats"], 2)
        for c, t, pattern in (
            (classes + [{**classes[0], "class": "Lung Opacity"}], labels, "conflicting_ids.*1"),
            ([{**classes[0], "class": "Other"}, *classes[1:]], labels, "invalid_values.*1"),
            (classes, labels + [{**labels[0], "Target": 1}], "conflicting_ids.*1"),
            (classes, [{**labels[0], "Target": 2}, *labels[1:]], "invalid_values.*1"),
            (classes[1:] + [{"patientId": "extra", "class": "Normal"}], labels, "missing.*1.*extra.*1"),
        ):
            with self.subTest(pattern=pattern), self.assertRaisesRegex(ValueError, pattern):
                e5.split_plan(groups, c, t)
        with self.assertRaisesRegex(ValueError, "overlap"):
            e5.split_plan({**groups, "val": groups["val"] | {ids[0]}}, classes, labels)
        classes[0]["class"] = "Lung Opacity"
        with self.assertRaisesRegex(ValueError, "labels"):
            e5.split_plan(groups, classes, labels)

    def test_ap_definition_and_nonfinite_rejection(self):
        rows = [("a", 0, 1.0, .75), ("b", 1, 0.0, .5)]
        result = e5.metrics(rows)
        self.assertEqual(result["pr_auc"], .5)
        self.assertEqual(result["confusion"], [[0, 1], [0, 1]])
        with self.assertRaisesRegex(ValueError, "Invalid"):
            e5.metrics([("a", 0, float("inf"), .75), rows[1]])

    def test_prediction_receipt_recovers_without_overwriting_scores(self):
        roles = {"a": "calibration", "b": "holdout"}
        rows = [("a", 0, 0., .5), ("b", 0, 0., .5)]
        meta = {"checkpoint_sha256": "fixture", "preprocessing": "fixture"}
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            with self.assertRaisesRegex(ValueError, "IDs"):
                e5.publish_scores(work, rows[:1] * 2, roles, meta)
            with self.assertRaisesRegex(ValueError, "raw logit"):
                e5.publish_scores(work, [rows[0], ("b", 0, 0., .4)], roles, meta)
            with patch.object(e5, "write_json", side_effect=OSError("receipt interrupted")):
                with self.assertRaises(OSError):
                    e5.publish_scores(work, rows, roles, meta)
            before = (work / "classification_scores.csv").read_bytes()
            e5.publish_scores(work, rows, roles, meta)
            self.assertEqual(before, (work / "classification_scores.csv").read_bytes())
            self.assertTrue((work / "prediction_manifest.json").is_file())

    @unittest.skipUnless(all(importlib.util.find_spec(m) for m in ("torchvision", "matplotlib")),
                         "requires classifier image and plotting dependencies")
    def test_real_resnet_cpu_smoke_recovers_after_plot_failure(self):
        import torch
        from PIL import Image

        threads = torch.get_num_threads()
        torch.set_num_threads(1)
        self.addCleanup(torch.set_num_threads, threads)
        with tempfile.TemporaryDirectory() as temp, patch.dict(e5.CONFIG, {"input": 64}):
            work = Path(temp)
            images = work / "images/train"
            images.mkdir(parents=True)
            fixtures = [(f"fixture-{i}", group, label)
                        for i, (group, label) in enumerate(e5.CLASSES.items())]
            for i, (pid, _, _) in enumerate(fixtures):
                Image.new("L", (96, 96), i * 90).save(images / f"{pid}.png")
            plan = {"training": fixtures[:1] + fixtures[2:], "development": fixtures[1:]}
            _, loader = e5.model_and_loader(work, plan["development"], "train", make_model=False)
            batch, targets, _ = next(iter(loader))
            self.assertEqual((tuple(batch.shape), batch.dtype, tuple(targets.shape)),
                             ((2, 3, 64, 64), torch.float32, (2,)))
            # A zero logit has BCE ln(2) for either class; pos_weight=3 doubles the batch mean.
            logits = torch.zeros(2)
            value = torch.nn.functional.binary_cross_entropy_with_logits(
                logits, torch.tensor([0., 1.]), pos_weight=torch.tensor(3.))
            self.assertAlmostEqual(value.item(), 1.38629436, places=6)
            write_json(work / "classifier_split.json", plan)
            write_json(work / "split_manifest.json", {})
            trends = []
            with patch.object(e5, "plot_development", side_effect=RuntimeError("plot interruption")), \
                    patch("tqdm.auto.tqdm") as bar:
                with self.assertRaisesRegex(RuntimeError, "interruption"):
                    e5.train(work, plan, work, device="cpu", pretrained=False, smoke=True,
                             on_epoch=lambda history: trends.append(e5.epoch_trend(history)))
                self.assertTrue(bar.return_value.__enter__.return_value.update.called)
                self.assertEqual([c.kwargs["desc"] for c in bar.call_args_list], ["Training 1/1", "Development 1/1"])
            self.assertEqual(len(trends), 1)
            with Image.open(BytesIO(trends[0])) as trend:
                trend.load()
                self.assertEqual(trend.format, "PNG")
            saved = torch.load(work / "resume.pt", weights_only=True)
            write_json(work / "split_manifest.json", {"changed": True})
            with self.assertRaisesRegex(ValueError, "Resume protocol"):
                e5.train(work, plan, work, device="cpu", pretrained=False, smoke=True)
            write_json(work / "split_manifest.json", {})
            with patch.object(torch.optim.AdamW, "step", side_effect=AssertionError("unexpected retraining")):
                result = e5.train(work, plan, work, device="cpu", pretrained=False, smoke=True)
            self.assertEqual(result["status"], "SMOKE")
            self.assertEqual(result["epochs"], 1)
            best = torch.load(work / "best.pt", weights_only=True)
            self.assertTrue(all(torch.equal(value, best[k]) for k, value in saved["best"].items()))
            with Image.open(work / "development_curves.png") as plot:
                plot.load()
                self.assertGreater(plot.width, 100)
            with self.assertRaisesRegex(ValueError, "not frozen"):
                e5.verify_frozen(work)

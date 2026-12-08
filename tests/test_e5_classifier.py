"""CPU checks for E5 label isolation and epoch-boundary recovery."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src import e5_classifier as e5
from src.dataset import write_json


class ClassifierTest(unittest.TestCase):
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
            write_json(work / "classifier_split.json", plan)
            write_json(work / "split_manifest.json", {})
            with patch.object(e5, "plot_development", side_effect=RuntimeError("plot interruption")):
                with self.assertRaisesRegex(RuntimeError, "interruption"):
                    e5.train(work, plan, work, device="cpu", pretrained=False, smoke=True)
            saved = torch.load(work / "resume.pt", weights_only=True)
            with patch.object(torch.optim.AdamW, "step", side_effect=AssertionError("unexpected retraining")):
                result = e5.train(work, plan, work, device="cpu", pretrained=False, smoke=True)
            self.assertEqual(result["status"], "SMOKE")
            self.assertEqual(result["epochs"], 1)
            best = torch.load(work / "best.pt", weights_only=True)
            self.assertTrue(all(torch.equal(value, best[k]) for k, value in saved["best"].items()))
            with self.assertRaisesRegex(ValueError, "not frozen"):
                e5.verify_frozen(work)

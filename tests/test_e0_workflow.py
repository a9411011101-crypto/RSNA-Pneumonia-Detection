import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

from src.dataset import read_split, sha256, stage_cache, write_json, write_yolo_yaml
from src.run import ARTIFACTS, copy_atomic, match_boxes, train_ssd, valid_snapshot, verified_complete


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.split = self.root / "splits"
        self.split.mkdir()
        self.train = self.split / "train_split.csv"
        self.val = self.split / "val_split.csv"
        self.train.write_text("patientId,class,Target\na,Normal,0\n")
        self.val.write_text("patientId,class,Target\nb,Lung Opacity,1\n")
        self.write_manifest()

    def write_manifest(self):
        write_json(self.split / "manifest.json", {
            "splits": {path.name: sha256(path) for path in (self.train, self.val)},
        })

    def test_split_digest_and_overlap(self):
        groups, _ = read_split(self.split, counts=(1, 1))
        self.assertEqual(groups, {"train": {"a"}, "val": {"b"}})
        self.val.write_text(self.train.read_text())
        with self.assertRaisesRegex(ValueError, "digest"):
            read_split(self.split, counts=(1, 1))
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "overlap"):
            read_split(self.split, counts=(1, 1))

    @unittest.skipUnless(all(importlib.util.find_spec(pkg) for pkg in ("yaml", "tqdm")), "Optional cache dependencies")
    def test_cache_stage_reuse_and_unexpected_member(self):
        archive = self.root / "data.zip"
        metadata = self.root / "data.json"

        def generate(unsafe=False):
            with ZipFile(archive, "w") as z:
                for name in ("data.yaml", "images/train/a.png", "images/val/b.png",
                             "labels/train/a.txt", "labels/val/b.txt"):
                    z.writestr(name, "fixture")
                if unsafe:
                    z.writestr("../bad", "fixture")
            write_json(metadata, {
                "split_manifest_sha256": sha256(self.split / "manifest.json"),
                "train_split_sha256": sha256(self.train), "val_split_sha256": sha256(self.val),
                "zip_filename": archive.name, "zip_size_bytes": archive.stat().st_size,
                "zip_sha256": sha256(archive),
            })

        generate()
        with patch("src.dataset.shutil.disk_usage", return_value=SimpleNamespace(free=1)), \
             patch("src.dataset.copy_progress", side_effect=AssertionError("copied before capacity check")):
            with self.assertRaisesRegex(OSError, "before transfer"):
                stage_cache(archive, metadata, self.split, self.root / "insufficient", counts=(1, 1))
        with patch("src.dataset.copy_progress", side_effect=AssertionError("smoke copied full ZIP")):
            subset_yaml = stage_cache(archive, metadata, self.split, self.root / "subset", counts=(1, 1),
                                      subset_dir=self.split, subset_counts=(1, 1))
        self.assertTrue(subset_yaml.is_file())
        root = self.root / "ssd"
        yaml = stage_cache(archive, metadata, self.split, root, counts=(1, 1))
        self.assertEqual(stage_cache(archive, metadata, self.split, root, counts=(1, 1)), yaml)
        self.assertNotIn("fixture", yaml.read_text())
        generate(unsafe=True)
        with self.assertRaisesRegex(ValueError, "ZIP members"):
            stage_cache(archive, metadata, self.split, self.root / "bad-ssd", counts=(1, 1))

    def test_snapshot_and_completion_require_verified_epochs_and_hashes(self):
        snapshot = self.root / "resume/epoch-001"
        for name in ARTIFACTS:
            path = snapshot / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("epoch, loss\n1, 2\n" if name.endswith(".csv") else "fixture")
        hashes = {name: sha256(snapshot / name) for name in ARTIFACTS}
        write_json(snapshot / "saved.json", {"epoch": 1, "config_sha256": "config", "files": hashes})
        self.assertEqual(valid_snapshot(self.root, "config", 2), (1, snapshot))
        self.assertIsNone(valid_snapshot(self.root, "different", 2))
        (snapshot / "weights/best.pt").write_text("corrupt")
        self.assertIsNone(valid_snapshot(self.root, "config", 2))
        (self.root / "results.csv").write_text("epoch, loss\n1, 2\n")
        write_json(self.root / "training_complete.json", {"epochs": 2, "files": {}})
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            verified_complete(self.root, 2)

    def test_duplicate_prediction_can_match_target_only_once(self):
        box = (0, 0, 10, 10)
        self.assertEqual(match_boxes([(0.9, box), (0.8, box)], [box], 0.5), (1, 1, 0))

    def training_fixture(self):
        groups, manifest = read_split(self.split, counts=(1, 1))
        manifest["inputs"] = {}
        local = self.root / "ssd"
        for group, ids in groups.items():
            for pid in ids:
                for kind, suffix in (("images", "png"), ("labels", "txt")):
                    path = local / kind / group / f"{pid}.{suffix}"
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("test only")
        write_yolo_yaml(local)
        write_json(local / "prepared_manifest.json", {
            "splits": manifest["splits"], "inputs": {}, "image_size": 512,
        })
        return local / "data.yaml", groups, manifest

    def fake_runtime(self, detector):
        module = SimpleNamespace(
            YOLO=detector, __version__="test-ultralytics",
        )
        cuda = SimpleNamespace(is_available=lambda: True, get_device_name=lambda device: "test-gpu")
        return patch.dict(sys.modules, {
            "ultralytics": module, "torch": SimpleNamespace(__version__="test-torch", cuda=cuda),
            "numpy": SimpleNamespace(__version__="test-numpy"),
        })

    def fake_detector(self):
        calls = []

        class Detector:
            def __init__(self, weight):
                self.weight = Path(weight)

            def add_callback(self, name, callback):
                self.callback = callback

            def train(self, **kwargs):
                resume = kwargs.get("resume", False)
                calls.append(resume)
                work = self.weight.parent.parent if resume else Path(kwargs["project"]) / kwargs["name"]
                last, best = work / "weights/last.pt", work / "weights/best.pt"
                history = work / "results.csv"
                if resume:
                    assert last.is_file() and best.is_file()
                    assert history.read_text().splitlines() == ["epoch,loss", "1,1"]
                    epochs = [2]
                else:
                    epochs = range(1, kwargs["epochs"] + 1)
                last.parent.mkdir(parents=True, exist_ok=True)
                for epoch in epochs:
                    last.write_text(f"{work.name}-last-{epoch}")
                    best.write_text(f"{work.name}-best-{epoch}")
                    if not history.exists():
                        history.write_text("epoch,loss\n")
                    with history.open("a") as stream:
                        stream.write(f"{epoch},1\n")
                    self.callback(SimpleNamespace(epoch=epoch-1, last=last, best=best, csv=history))

        return Detector, calls

    def test_training_rejects_split_manifest_mismatch_before_gpu(self):
        yaml, groups, manifest = self.training_fixture()
        manifest["splits"] = {**manifest["splits"], "val_split.csv": "wrong"}
        target = self.root / "drive" / "E1"
        with self.assertRaisesRegex(ValueError, "SSD split"):
            train_ssd(yaml, groups, manifest, target, self.root / "local", {"imgsz": 512}, "revision")
        self.assertFalse(target.exists())

    def test_training_rejects_yaml_reusing_validation_for_train(self):
        yaml, groups, manifest = self.training_fixture()
        yaml.write_text(yaml.read_text().replace("train: images/train", "train: images/val"))
        target = self.root / "drive" / "E1"
        with self.assertRaisesRegex(ValueError, "split path"):
            train_ssd(yaml, groups, manifest, target, self.root / "local", {"imgsz": 512}, "revision")
        self.assertFalse(target.exists())

    def test_training_rejects_unverified_yaml_beside_valid_yaml(self):
        yaml, groups, manifest = self.training_fixture()
        wrong_yaml = yaml.with_name("unverified.yaml")
        wrong_yaml.write_text("train: images/val")
        with self.assertRaisesRegex(ValueError, "verified dataset data.yaml"):
            train_ssd(wrong_yaml, groups, manifest, self.root / "drive/E1", self.root / "local",
                      {"imgsz": 512}, "revision")

    def test_training_rejects_different_prepared_members(self):
        yaml, groups, manifest = self.training_fixture()
        (yaml.parent / "images/train/a.png").rename(yaml.parent / "images/train/unexpected.png")
        with self.assertRaisesRegex(ValueError, "does not match the split"):
            train_ssd(yaml, groups, manifest, self.root / "drive" / "E1", self.root / "local",
                      {"imgsz": 512}, "revision")

    def test_backup_failure_never_publishes_partial_epoch_and_resumes(self):
        yaml, groups, manifest = self.training_fixture()
        detector, calls = self.fake_detector()
        drive, project = self.root / "drive" / "E1", self.root / "local"
        params = {"epochs": 2, "imgsz": 512}

        def fail_second_epoch(source, target):
            if "epoch-002" in target.parts and target.name == "best.pt":
                raise OSError("simulated Drive write failure")
            copy_atomic(source, target)

        with self.fake_runtime(detector):
            with patch("src.run.copy_atomic", side_effect=fail_second_epoch):
                with self.assertRaisesRegex(OSError, "simulated Drive"):
                    train_ssd(yaml, groups, manifest, drive, project, params, "revision")
            self.assertFalse((drive / "training_complete.json").exists())
            self.assertTrue((drive / "resume/epoch-002/weights/last.pt").exists())
            self.assertFalse((drive / "resume/epoch-002/saved.json").exists())
            fingerprint = sha256(drive / "run_config.json")
            self.assertEqual(valid_snapshot(drive, fingerprint, 2)[0], 1)
            # Simulate a fresh Colab session while preserving the interrupted local directory.
            (project / "E1").rename(project / "previous-session-E1")
            with self.assertRaisesRegex(ValueError, "Run settings changed"):
                train_ssd(yaml, groups, manifest, drive, project, {**params, "epochs": 3}, "revision")
            best = train_ssd(yaml, groups, manifest, drive, project, params, "revision")
        self.assertEqual(calls, [False, True])
        self.assertEqual(best.read_text(), "E1-best-2")

    def test_run_ids_keep_separate_artifacts_and_completed_run_is_reused(self):
        yaml, groups, manifest = self.training_fixture()
        detector, calls = self.fake_detector()
        drive, project = self.root / "drive", self.root / "local"
        params = {"epochs": 1, "imgsz": 512}
        with self.fake_runtime(detector):
            first = train_ssd(yaml, groups, manifest, drive / "E1", project, params, "revision")
            before = sha256(first)
            second = train_ssd(yaml, groups, manifest, drive / "E2", project, params, "revision")
            self.assertEqual(train_ssd(yaml, groups, manifest, drive / "E1", project, params, "revision"), first)
        self.assertEqual(calls, [False, False])
        self.assertEqual(sha256(first), before)
        self.assertNotEqual(sha256(second), before)
        self.assertEqual(json.loads((drive / "E2/run_config.json").read_text())["run_id"], "E2")

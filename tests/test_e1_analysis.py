import importlib.util
import json
import tempfile
import unittest
import warnings
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from src.analysis import (FIGURES, METRICS, SERIES, analyze_evidence, baseline_data, prediction_evidence,
                          save_rows, verified_receipt)
from src.dataset import sha256, write_json
from src.e1 import (EPOCHS, REPO, RUN_ID, SMOKE_ID, ensure_ap_numpy, main, run_analysis, smoke_split,
                    verify_augmentations)
from src.progress import stage
from src.run import ARTIFACTS


class E1ReportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.run = Path(temp.name) / "run"
        self.split = Path(temp.name) / "split"
        self.split.mkdir()
        self.root = self.run / "evaluation"
        self.root.mkdir(parents=True)
        self.evidence = [
            {"patientId": "positive", "group": "Lung Opacity", "gt": [[0, 0, 10, 10]],
             "predictions": [[.9, 0, 0, 0, 10, 10], [.8, 0, 0, 0, 10, 10]]},
            {"patientId": "abnormal", "group": "No Lung Opacity / Not Normal", "gt": [],
             "predictions": [[.2, 0, 2, 2, 5, 5]]},
            {"patientId": "normal", "group": "Normal", "gt": [],
             "predictions": [[.05, 0, 0, 0, 5, 5]]},
        ]
        self.ids = [row["patientId"] for row in self.evidence]
        self.baseline = baseline_data(REPO)
        self.settings = {"confidence": .1, "nms_iou": .7, "match_iou": .5, "floor": .001,
                         "splits": self.baseline["splits"], "native": {"device": 0}}

    def test_console_run_journals_are_isolated_and_record_failures(self):
        project = self.run.parent / "project"
        with patch("src.e1.execute") as execute:
            def report(*args):
                with stage("Checkpoint Backup", "test epoch"):
                    raise OSError("test backup failure")

            execute.side_effect = report
            for mode in ("train", "smoke-e2e"):
                with self.assertRaisesRegex(OSError, "test backup failure"):
                    main([mode, "--project", str(project)])
        formal, = (project / "E1/run_logs" / RUN_ID).glob("*.log")
        smoke, = (project / "E1/smoke/run_logs" / SMOKE_ID).glob("*.log")
        for path in (formal, smoke):
            journal = path.read_text(encoding="utf-8")
            self.assertIn("[Checkpoint Backup] START", journal)
            self.assertIn("[Checkpoint Backup] FAILED after", journal)
            self.assertIn("[Run] FAILED after", journal)
        self.assertNotIn(SMOKE_ID, formal.read_text(encoding="utf-8"))
        self.assertNotIn(RUN_ID, smoke.read_text(encoding="utf-8"))

    def test_numpy_shim_is_idempotent_and_keeps_native_api(self):
        import numpy as np

        missing_trapz = SimpleNamespace(trapezoid=np.trapezoid)
        self.assertEqual(ensure_ap_numpy(missing_trapz), "numpy.trapezoid alias")
        self.assertEqual(missing_trapz.trapz([0, 2, 0], [0, 1, 2]), 2.0)
        self.assertEqual(ensure_ap_numpy(missing_trapz), "numpy.trapezoid alias")
        native = SimpleNamespace(trapz=lambda y: 123, trapezoid=np.trapezoid)
        self.assertEqual(ensure_ap_numpy(native), "numpy.trapz (native)")
        self.assertEqual(native.trapz([]), 123)
        with self.assertRaisesRegex(RuntimeError, "numpy.trapz or numpy.trapezoid"):
            ensure_ap_numpy(SimpleNamespace())

    def test_augmentation_probe_detects_drift_and_disables_no_transforms(self):
        def op(name, **attributes):
            return type(name, (), attributes)()

        compression = op("ImageCompression", p=0)
        transforms = [op("Blur", p=.01, blur_limit=(3, 7)),
                      op("MedianBlur", p=.01, blur_limit=(3, 7)),
                      op("ToGray", p=.01, num_output_channels=3, method="weighted_average"),
                      op("CLAHE", p=.01, clip_limit=(1, 4), tile_grid_size=(8, 8)), compression]
        wrapper = SimpleNamespace(p=1, contains_spatial=False,
                                  transform=SimpleNamespace(p=1, transforms=transforms))
        self.assertEqual(verify_augmentations(wrapper, ())["ToGray"], .01)
        with self.assertRaisesRegex(RuntimeError, "disabled Albumentations"):
            verify_augmentations(SimpleNamespace(transform=None), ())
        transforms[2].method = "average"
        with self.assertRaisesRegex(RuntimeError, "parameters differ"):
            verify_augmentations(wrapper, ())
        transforms[2].method = "weighted_average"
        compression.p = .01
        with self.assertRaisesRegex(RuntimeError, "Unexpected active"):
            verify_augmentations(wrapper, ())

    @unittest.skipUnless(all(importlib.util.find_spec(p) for p in ("ultralytics", "albumentations")),
                         "Install pinned Ultralytics and Albumentations for the real CPU probe")
    def test_pinned_ultralytics_ap_and_augmentations_on_cpu(self):
        import albumentations
        import numpy as np
        import ultralytics
        from ultralytics.data.augment import Albumentations
        from ultralytics.utils.metrics import compute_ap

        self.assertEqual((np.__version__, ultralytics.__version__, albumentations.__version__),
                         ("2.4.6", "8.3.40", "2.0.8"))
        self.assertEqual(ensure_ap_numpy(np), "numpy.trapezoid alias")
        ap, _, _ = compute_ap(np.array([1.0]), np.array([1.0]))
        self.assertAlmostEqual(ap, .995)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            wrapper = Albumentations()
        self.assertEqual(len(verify_augmentations(wrapper, caught)), 4)

    def test_pairing_sweep_and_negative_images(self):
        matches, images, sweep, groups = analyze_evidence(self.evidence, .1, .5, .001)
        by_threshold = {row["confidence"]: row for row in sweep}
        self.assertEqual((by_threshold[.1]["tp"], by_threshold[.1]["fp"], by_threshold[.1]["fn"]), (1, 2, 0))
        self.assertEqual(by_threshold[.001]["fp"], 3)
        self.assertEqual(by_threshold[.9]["fn"], 1)
        self.assertEqual(matches[0]["iou"], 1.0)
        self.assertEqual(sum(group["fn"] for group in groups[1:]), 0)
        self.assertEqual(sum(row["n_gt"] for row in images), 1)

    def test_prediction_reuse_and_manifest_tamper(self):
        self.assertEqual(prediction_evidence(self.root, self.ids, self.settings, lambda _: self.evidence),
                         self.evidence)
        with patch("builtins.__import__", wraps=__import__) as loading:
            self.assertEqual(prediction_evidence(self.root, self.ids, self.settings), self.evidence)
        self.assertFalse(any(call.args[0] in ("torch", "ultralytics") for call in loading.call_args_list))
        (self.root / "predictions.jsonl").write_text("incomplete")
        self.assertFalse(verified_receipt(self.root, "predictions_manifest.json"))
        # Saved batches can reconstruct the merged file even on CPU.
        self.assertEqual(prediction_evidence(self.root, self.ids, self.settings), self.evidence)

    def test_e1_uses_existing_split_and_fair_overrides(self):
        e1 = json.loads((REPO / "configs/E1.json").read_bytes())
        e0 = json.loads((REPO / "configs/E0.json").read_bytes())["rerun"]
        params = {**e0["training"], **e1["training_overrides"]}
        self.assertEqual((params["epochs"], params["batch"], params["workers"], params["seed"]), (30, 32, 0, 42))
        self.assertEqual((params["optimizer"], params["lr0"], params["mosaic"]), ("AdamW", .002, 0))
        self.assertEqual(e1["split_version"], e0["split_version"])
        self.assertEqual(e1["status"], "Planned")

    def completed_fixture(self, epochs=EPOCHS):
        for name in ("weights/last.pt", "weights/best.pt", "run_config.json", "args.yaml"):
            path = self.run / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("mock")
        values = {metric: .25 for metric in SERIES.values()}
        save_rows(self.run / "results.csv", ("epoch", "time", *values),
                  [{"epoch": i, "time": i * 2, **values} for i in range(1, epochs + 1)])
        write_json(self.run / "training_complete.json", {
            "epochs": EPOCHS, "single_process": True, "best_epoch": 26,
            "files": {name: sha256(self.run / name) for name in (*ARTIFACTS, "run_config.json")},
        })
        save_rows(self.split / "val_split.csv", ("patientId", "class"),
                  [{"patientId": row["patientId"], "class": row["group"]} for row in self.evidence])
        native = self.root / "yolo_metrics.csv"
        save_rows(native, METRICS, [{metric: .4 for metric in METRICS}])
        best_hash = sha256(self.run / "weights/best.pt")
        write_json(self.root / "validation_manifest.json", {
            "sha256": sha256(native), "settings": {"best_sha256": best_hash, "options": self.settings["native"],
                                                 "image_size": 512, "batch": 16, "split": "val"},
        })
        prediction_evidence(self.root, self.ids, {**self.settings, "best_sha256": best_hash},
                            lambda _: self.evidence)

    def test_smoke_subset_has_no_overlap_and_does_not_change_source(self):
        from src.analysis import GROUPS

        manifest = {"inputs": {"source": "mock"}, "splits": {}}
        for partition in ("train", "val"):
            path = self.split / f"{partition}_split.csv"
            save_rows(path, ("patientId", "class", "Target"), [
                {"patientId": f"{partition}-{group}-{i}", "class": label, "Target": int(group == 0)}
                for group, label in enumerate(GROUPS) for i in range(5)
            ])
            manifest["splits"][path.name] = sha256(path)
        smoke_dir = self.run.parent / "smoke-evidence"
        groups, small = smoke_split(self.split, manifest, smoke_dir)
        self.assertEqual([len(groups[key]) for key in ("train", "val")], [12, 6])
        self.assertTrue(groups["train"].isdisjoint(groups["val"]))
        self.assertEqual(smoke_split(self.split, manifest, smoke_dir), (groups, small))
        self.assertEqual({name: sha256(self.split / name) for name in manifest["splits"]}, manifest["splits"])

    def test_incomplete_training_stops_analysis(self):
        self.completed_fixture(29)
        with self.assertRaisesRegex(ValueError, "Incomplete epoch"):
            run_analysis(self.run, self.split, {"val": set(self.ids)}, self.settings, self.baseline)
        self.assertFalse((self.run / "result_manifest.json").exists())

    def test_e2_checks_verified_e1_controls_and_cache_marker(self):
        import hashlib
        from src import e2

        e0 = e2.read_json(REPO / "configs/E0.json")["rerun"]
        e1 = e2.read_json(REPO / "configs/E1.json")
        params = {**e0["training"], **e1["training_overrides"], "pretrained": True}
        project = self.run.parent
        baseline = e2.baseline_data(params, e0, project)
        self.assertAlmostEqual(baseline["metrics"]["mAP50_95"], .155125, places=6)
        self.assertEqual(len(baseline["history"]), 30)
        with self.assertRaisesRegex(ValueError, "training settings"):
            e2.baseline_data({**params, "batch": 16}, e0, project)
        path = project / "E1/runs" / RUN_ID / "run_config.json"
        path.parent.mkdir(parents=True)
        provenance = {"zip_sha256": "a" * 64}
        marker = (json.dumps(provenance, indent=2) + "\n").encode()
        write_json(path, {"dataset_provenance": {"cache_manifest.json": hashlib.sha256(marker).hexdigest()}})
        baseline["receipts"] = {"run_config.json": sha256(path)}
        e2.check_e1_cache(project, baseline, provenance)
        with self.assertRaisesRegex(ValueError, "cache marker"):
            e2.check_e1_cache(project, baseline, {"zip_sha256": "b" * 64})

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "Install Matplotlib for CPU plot tests")
    def test_e2_offline_26_plots_capacity_and_background_comparison(self):
        from src import e2
        from src.analysis import read_csv, report_files
        from src.e1 import execute_verify

        e0 = e2.read_json(REPO / "configs/E0.json")["rerun"]
        e1_config = e2.read_json(REPO / "configs/E1.json")
        params = {**e0["training"], **e1_config["training_overrides"], "pretrained": True}
        baseline = e2.baseline_data(params, e0, self.run.parent)
        self.settings = {**baseline["evaluation"], "experiment": "E2"}
        self.completed_fixture()
        config = self.run / "run_config.json"
        write_json(config, {"environment": {"gpu": "mock"}})
        complete = self.run / "training_complete.json"
        state = e2.read_json(complete)
        state["files"]["run_config.json"] = sha256(config)
        write_json(complete, state)
        native = self.root / "validation_manifest.json"
        write_json(native, {**e2.read_json(native), "capacity": {"parameters": 123, "gflops": None,
                    "checkpoint_bytes": 4, "inference_ms_per_image": 2.0}})
        args = self.run, self.split, {"val": set(self.ids)}, self.settings, baseline
        with patch("src.e1.validate", side_effect=AssertionError("unexpected native validation")), \
             patch("src.e1.predictor", side_effect=AssertionError("unexpected prediction")):
            run_analysis(*args, extra=("src/e2.py",))
        plots, _ = report_files(self.settings)
        self.assertEqual(len(plots), 26)
        self.assertEqual({path.stem for path in (self.root / "plots").glob("*.png")}, set(plots))
        comparison = {row["metric"]: row for row in read_csv(self.root / "comparison.csv")}
        row = comparison["background_fp_per_image"]
        self.assertAlmostEqual(float(row["E1"]), 926 / 4134)
        self.assertEqual(float(row["E2"]), .5)
        self.assertEqual(comparison["best_checkpoint_epoch"]["E1"], "30")
        execute_verify(self.run, 30, self.settings)
        (self.root / "capacity_comparison.csv").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "result manifest"):
            execute_verify(self.run, 30, self.settings)

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "Install Matplotlib for CPU plot tests")
    def test_smoke_reports_are_marked_and_complete(self):
        self.settings["smoke"] = True
        self.completed_fixture(1)
        complete = self.run / "training_complete.json"
        state = json.loads(complete.read_text())
        state.update(epochs=1, best_epoch=1)
        write_json(complete, state)
        run_analysis(self.run, self.split, {"val": set(self.ids)}, self.settings, self.baseline, epochs=1)
        self.assertTrue(verified_receipt(self.run, "result_manifest.json"))
        self.assertEqual(len(list((self.root / "plots").glob("*.png"))), 26)
        self.assertIn("Not Available", (self.root / "comparison.csv").read_text())
        self.assertIn("Smoke", (self.root / "E1_analysis_summary.md").read_text(encoding="utf-8"))

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "Install Matplotlib for CPU plot tests")
    def test_offline_all_plots_failure_recovery_and_final_manifest(self):
        from matplotlib.figure import Figure

        self.completed_fixture()
        args = self.run, self.split, {"val": set(self.ids)}, self.settings, self.baseline
        original = Figure.savefig
        count = 0

        def fail_second(fig, *args, **kwargs):
            nonlocal count
            count += 1
            if count == 2:
                raise OSError("test plot failure")
            return original(fig, *args, **kwargs)

        with patch.object(Figure, "savefig", fail_second):
            with self.assertRaisesRegex(OSError, "test plot"):
                run_analysis(*args)
        first = self.root / "plots/train_box_loss.png"
        saved = first.stat().st_mtime_ns
        self.assertTrue((self.run / "evaluation_manifest.json").exists())
        self.assertFalse((self.run / "result_manifest.json").exists())
        with patch("src.e1.validate", side_effect=AssertionError("unexpected native validation")),              patch("src.e1.predictor", side_effect=AssertionError("unexpected diagnostic inference")):
            run_analysis(*args)
            self.assertEqual(first.stat().st_mtime_ns, saved)
            self.assertEqual({f.stem for f in (self.root / "plots").glob("*.png")}, set(FIGURES))
            self.assertEqual(len(FIGURES), 26)
            self.assertTrue(verified_receipt(self.run, "result_manifest.json"))
            with patch("src.e1.draw_reports", side_effect=AssertionError("unexpected redraw")):
                run_analysis(*args)
            first.write_bytes(b"corrupt")
            self.assertFalse(verified_receipt(self.run, "result_manifest.json"))
            run_analysis(*args)
            self.assertTrue(verified_receipt(self.run, "result_manifest.json"))

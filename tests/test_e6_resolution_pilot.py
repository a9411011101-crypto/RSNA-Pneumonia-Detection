import io
import hashlib
import ast
import json
import sys
import unittest
from types import SimpleNamespace
from threading import Event
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from contextlib import contextmanager, nullcontext

from results.E6.resolution_pilot import compare_smoke, evaluation_binding, folder_members, geometry, members, native_source, run, stage, validate
from src.analysis import publish_receipt
from src.dataset import sha256, write_json
from src.leaderboard_batch import batches
from results.E6.run_p1 import bootstrap
from results.E6.resolution_monitor import run as monitor
from results.E6.resolution_resume import pixel_batch


class ResolutionContracts(unittest.TestCase):
    def test_notebook_fixed_paths_and_independent_export(self):
        notebook = Path(__file__).resolve().parents[1] / "notebooks/RSNA_E6_Resolution_Pilot.ipynb"
        cells = ["".join(c["source"]) for c in json.loads(notebook.read_text(encoding="utf-8"))["cells"]
                 if c["cell_type"] == "code"]
        self.assertEqual(len(cells), 6)
        self.assertTrue(all(ast.parse(cell).body for cell in cells))
        self.assertNotIn("os.walk", cells[1])
        self.assertNotIn(".rglob", cells[1])
        self.assertIn("raise FileNotFoundError", cells[1])
        self.assertEqual(cells[4], "run_phase('evaluate')")
        self.assertNotIn("evaluate", cells[5])
        self.assertIn("run_phase('export')", cells[5])
        check, = [node for node in ast.parse(cells[1]).body if isinstance(node, ast.With)
                  and any(isinstance(item.context_expr, ast.Call)
                          and any(isinstance(arg, ast.Constant) and arg.value == "固定來源檢查"
                                  for arg in item.context_expr.args) for item in node.items)]
        with TemporaryDirectory() as temp:
            paths = {name: Path(temp) / name for name in ("archive", "split", "cache", "native")}
            with self.assertRaisesRegex(FileNotFoundError, "archive"):
                exec(compile(ast.Module(body=[check], type_ignores=[]), "<fixed-source-cell>", "exec"),
                     {**paths, "visible_activity": lambda _: nullcontext()})

    def test_export_with_verified_summary_and_fresh_ssd(self):
        with TemporaryDirectory() as temp:
            drive = Path(temp) / "drive"
            archive = drive / "R768"
            archive.mkdir(parents=True)
            paths = [archive / f"batch-{i:05d}.json" for i in range(167)]
            for path in paths:
                write_json(path, {"synthetic": path.stem})
            settings = {"test": True}
            write_json(drive / "smoke.json", {"settings": settings})
            publish_receipt(archive, "manifest.json", paths, settings)
            summary = drive / "summary.json"
            write_json(summary, {"synthetic": True})
            write_json(drive / "summary-receipt.json",
                       {"binding": evaluation_binding(drive), "sha256": sha256(summary)})
            args = SimpleNamespace(stage="export", output=drive)
            run(args)
            target = drive / "e6-resolution-private-intake.zip"
            expected = sha256(target)
            run(args)
            self.assertEqual(sha256(target), expected)
            paths[0].write_text("corrupt")
            with self.assertRaisesRegex(ValueError, "archive differs"):
                run(args)

    def test_partial_batch_commit_and_incompatible_rebuild(self):
        def digest(raw):
            return hashlib.sha256(raw).hexdigest()

        def interrupt():
            raise KeyboardInterrupt

        data = {"512/a.png": b"one", "768/a.png": b"two"}
        with TemporaryDirectory() as drive:
            first, second = (Path(drive) / f"{i}.zip" for i in range(2))
            pixel_batch(first, {"source": "original"}, ["a"], digest, lambda: data)
            with self.assertRaises(KeyboardInterrupt):
                pixel_batch(second, {}, ["a"], digest, interrupt)
            self.assertFalse(second.exists())
            pixel_batch(first, {"source": "original"}, ["a"], digest, lambda: self.fail("must reuse"))
            pixel_batch(second, {}, ["a"], digest, lambda: data)
            with self.assertRaisesRegex(ValueError, "source changed"):
                def reject():
                    raise ValueError("source changed")
                pixel_batch(first, {"source": "different"}, ["a"], digest, reject)
            pixel_batch(first, {"source": "original"}, ["a"], digest, lambda: self.fail("must preserve"))

    def test_slow_mirror_does_not_block_monitor(self):
        from contextlib import redirect_stdout
        from time import monotonic

        release = Event()
        final_attempt = Event()
        attempts = 0
        @contextmanager
        def stall(path):
            nonlocal attempts
            attempts += 1
            release.wait(10)
            if attempts == 2:
                final_attempt.set()
            raise OSError("simulated blocked Drive")
            yield path

        with TemporaryDirectory() as temp, patch("results.E6.resolution_monitor.atomic_output", stall):
            root = Path(temp)
            console = io.StringIO()
            started = monotonic()
            try:
                with redirect_stdout(console):
                    result = monitor([sys.executable, "-c", "import time; print('worker'); time.sleep(.3)"],
                                     root/"ssd", root/"drive", "probe", interval=.1)
                self.assertEqual(result, 0)
                self.assertLess(monotonic()-started, 7)
                self.assertIn("worker", console.getvalue())
                self.assertIn("last worker output", console.getvalue())
            finally:
                release.set()
                self.assertTrue(final_attempt.wait(2))

    def test_real_dicom_staging_in_both_modes(self):
        import numpy as np
        from PIL import Image
        from pydicom.dataset import Dataset, FileMetaDataset
        from pydicom.uid import ExplicitVRLittleEndian, SecondaryCaptureImageStorage, generate_uid

        pixels = np.tile(np.arange(1024, dtype=np.uint8), (1024, 1))
        data = Dataset()
        data.file_meta = FileMetaDataset()
        data.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
        data.SOPClassUID = SecondaryCaptureImageStorage
        data.SOPInstanceUID = generate_uid()
        data.Rows = data.Columns = 1024
        data.SamplesPerPixel = 1
        data.PhotometricInterpretation = "MONOCHROME2"
        data.BitsAllocated = data.BitsStored = 8
        data.HighBit = 7
        data.PixelRepresentation = 0
        data.PixelData = pixels.tobytes()
        with TemporaryDirectory() as temp, patch("results.E6.resolution_pilot.require_ssd"):
            root = Path(temp)
            folder = root / "dicoms"
            folder.mkdir()
            data.save_as(folder / "a.dcm", enforce_file_format=True)
            archive = root / "native.zip"
            cache = root / "cache.zip"
            with ZipFile(archive, "w") as bundle:
                bundle.write(folder / "a.dcm", "stage_2_train_images/a.dcm")
            png = io.BytesIO()
            Image.fromarray(pixels).resize((512, 512), Image.Resampling.BILINEAR).save(png, format="PNG")
            with ZipFile(cache, "w") as bundle:
                bundle.writestr("images/val/a.png", png.getvalue())
            identities = []
            for i, native in enumerate((folder, archive)):
                args = SimpleNamespace(native=native, cache=cache, work=root / str(i), output=root / f"drive-{i}")
                dest, identity = stage(args, ["a"], {})
                self.assertEqual((dest / "512/a.png").read_bytes(), png.getvalue())
                with Image.open(dest / "768/a.png") as high:
                    self.assertEqual(high.size, (768, 768))
                new_work = root / f"reset-{i}"
                args.work = new_work
                with patch("pydicom.dcmread", side_effect=AssertionError("Verified images must not decode")):
                    restored, restored_identity = stage(args, ["a"], {})
                self.assertEqual(restored_identity, identity)
                self.assertEqual((restored / "768/a.png").read_bytes(), (dest / "768/a.png").read_bytes())
                batch = next((args.output / "preflight-batches").glob("*.zip"))
                batch.write_bytes(b"corrupted")
                self.assertEqual(stage(args, ["a"], {})[1], identity)
                identities.append(identity["native_source"]["files"])
            self.assertEqual(*identities)

    def test_mapping_and_bounds(self):
        self.assertEqual(geometry([64, 128, 192, 256], 512),
                         geometry([96, 192, 288, 384], 768))
        with self.assertRaises(ValueError):
            geometry([0, 0, 769, 1], 768)

    def test_native_members(self):
        with ZipFile(io.BytesIO(), "w") as z:
            z.writestr("stage_2_train_images/a.dcm", b"x")
            z.writestr("stage_2_train_images/b.dcm", b"x")
            self.assertEqual(set(members(z, ["a"])), {"a"})
            with self.assertRaises(ValueError):
                members(z, ["c"])
            z.writestr("a.dcm", b"duplicate")
            with self.assertRaises(ValueError):
                members(z, ["a"])

    def test_directory_source_contract(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "stage_2_train_images"
            root.mkdir()
            (root / "a.dcm").write_bytes(b"dicom-a")
            with native_source(root, ["a"]) as (mode, read_member):
                self.assertEqual(mode, "directory")
                self.assertEqual(read_member("a"), b"dicom-a")
            archive = Path(temp) / "source.zip"
            with ZipFile(archive, "w") as z:
                z.writestr("stage_2_train_images/a.dcm", b"dicom-a")
            with native_source(archive, ["a"]) as (mode, read_member):
                self.assertEqual(mode, "zip")
                self.assertEqual(read_member("a"), b"dicom-a")
            nested = root / "nested"
            nested.mkdir()
            (nested / "a.dcm").write_bytes(b"duplicate")
            with self.assertRaisesRegex(ValueError, "flat"):
                folder_members(root, ["a"])

    def test_bootstrap_cross_runtime_resume(self):
        rows = [{"patientId": pid, "group": "g", "gt": [[0, 0, 10, 10]]} for pid in ("a", "b")]
        empty = [[], []]
        good = [[(0, [.9, 0, 0, 0, 10, 10])], []]
        arms = {"base": empty, "copy": empty, "high": good}

        @contextmanager
        def interrupted(name, total, **kwargs):
            count = 0
            def tick():
                nonlocal count
                count += 1
                if total == 20000 and count == 501:
                    raise KeyboardInterrupt
            yield tick

        with TemporaryDirectory() as drive:
            path = Path(drive) / "bootstrap.json"
            with patch("results.E6.run_p1.work_progress", interrupted), self.assertRaises(KeyboardInterrupt):
                bootstrap(rows, arms, ("base", "copy", "high"), checkpoint=path, binding="test")
            resumed = bootstrap(rows, arms, ("base", "copy", "high"), checkpoint=path, binding="test")
            baseline_path = Path(drive) / "uninterrupted.json"
            baseline = bootstrap(rows, arms, ("base", "copy", "high"), checkpoint=baseline_path, binding="test")
            self.assertEqual(resumed, baseline)
            self.assertEqual(path.read_bytes(), baseline_path.read_bytes())
            with self.assertRaisesRegex(ValueError, "integrity or source"):
                bootstrap(rows, arms, ("base", "copy", "high"), checkpoint=path, binding="different")

    def test_smoke_and_archive_resume(self):
        def row(pid):
            return {"patientId": pid, "predictions": [[.5, 0, 0, 0, 1, 1]]}
        compare_smoke([row("a")], [row("a")])
        with self.assertRaises(ValueError):
            compare_smoke([row("a")], [row("b")])
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            settings = {"model": "synthetic", "batch": 1}
            def interrupted(ids):
                if ids == ["b"]:
                    raise RuntimeError("interrupted")
                return list(map(row, ids))
            with self.assertRaises(RuntimeError):
                batches(folder, settings, ["a", "b"], interrupted, validator=validate)
            def resume(ids):
                self.assertEqual(ids, ["b"])
                return list(map(row, ids))
            self.assertEqual(batches(folder, settings, ["a", "b"], resume, validator=validate),
                             [row("a"), row("b")])
            self.assertEqual(batches(folder, settings, ["a", "b"], validator=validate),
                             [row("a"), row("b")])

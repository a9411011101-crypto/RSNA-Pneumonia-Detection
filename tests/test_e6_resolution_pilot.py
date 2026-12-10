import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from results.E6.resolution_pilot import compare_smoke, folder_members, geometry, members, native_source, source_manifest, validate
from src.leaderboard_batch import batches


class ResolutionContracts(unittest.TestCase):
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
            mode, read_member = native_source(root, ["a"])
            self.assertEqual(mode, "directory")
            self.assertEqual(read_member("a"), b"dicom-a")
            record = source_manifest(root, ["a"])
            self.assertEqual(record["mode"], "directory")
            self.assertEqual(record["files"]["a"]["bytes"], 7)
            archive = Path(temp) / "source.zip"
            with ZipFile(archive, "w") as z:
                z.writestr("stage_2_train_images/a.dcm", b"dicom-a")
            self.assertEqual(source_manifest(archive, ["a"])["mode"], "zip")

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

import io
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from results.E6.resolution_pilot import compare_smoke, folder_members, geometry, members, native_source, stage, validate
from src.leaderboard_batch import batches


class ResolutionContracts(unittest.TestCase):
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
                args = SimpleNamespace(native=native, cache=cache, work=root / str(i))
                dest, identity = stage(args, ["a"], {})
                self.assertEqual((dest / "512/a.png").read_bytes(), png.getvalue())
                with Image.open(dest / "768/a.png") as high:
                    self.assertEqual(high.size, (768, 768))
                self.assertEqual(stage(args, ["a"], {}), (dest, identity))
                (dest / "768/a.png").write_bytes(b"corrupted")
                with self.assertRaisesRegex(ValueError, "SSD pixel file differs"):
                    stage(args, ["a"], {})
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
            with self.assertRaisesRegex(ValueError, "Repeated"):
                folder_members(root, ["a"])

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

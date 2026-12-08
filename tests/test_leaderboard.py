import csv
import json
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

from src import leaderboard as lb
from src.analysis import publish_receipt
from src.dataset import sha256


class LeaderboardTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.sample = self.root / lb.SAMPLE
        self.output = self.root / "submission.csv"
        self.ids = ["patient-b", "patient-a"]
        self.sizes = {"patient-b": (1024, 768), "patient-a": (512, 512)}

    def write(self, path, rows, fields=lb.FIELDS):
        with path.open("w", encoding="utf8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(fields)
            writer.writerows(rows)

    def test_geometry_and_strict_confidence(self):
        boxes = [(0.10, (0, 0, 20, 20)), (.10000000000000002, (-3, 4, 20, 9.1)),
                 (.4, (510, 510, 520, 530)), (.5, (4, 4, 4, 9)),
                 (float("nan"), (0, 0, 20, 20)), (.7, (0, 0, float("inf"), 20))]
        self.assertEqual(lb.prediction_string(boxes, (1024, 768), .1),
                         "0.10000000000000002 0 6 40 8 0.4 1020 765 4 3")
        self.assertEqual(lb.prediction_string(boxes[:1], (1024, 768), .1), "")

    def test_csv_validation_order_boxes_and_hash(self):
        self.write(self.sample, [("patient-b", ""), ("patient-a", "0.4 0 0 1 1")])
        ids = lb.sample_ids(self.sample)
        self.assertEqual(ids, self.ids)
        self.write(self.output, [("patient-b", "0.8 0 0 1024 768 0.2 3 4 5 6"), ("patient-a", "")])
        self.assertEqual(lb.validate(self.output, ids, self.sizes),
                         {"rows": 2, "boxes": 2, "empty_rows": 1, "bytes": self.output.stat().st_size,
                          "submission_csv_sha256": sha256(self.output)})
        for rows in ([("patient-a", ""), ("patient-b", "")],
                     [("patient-a", ""), ("patient-a", "")],
                     [("patient-b", "")], [("patient-b", ""), ("foreign", "")]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.write(self.output, rows)
                lb.validate(self.output, ids, self.sizes)

    def test_malformed_predictions_and_sample(self):
        for value in ("0.1 0 0 1 1", "nan 0 0 1 1", "0.8 0 0 1025 2",
                      "0.8 0 0 0 1", "0.8 -1 0 2 1", "0.8 0 0 1.5 2",
                      "0.8 0 0 1", " ", "0.8  0 0 1 1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.write(self.output, [("patient-b", value), ("patient-a", "")])
                lb.validate(self.output, self.ids, self.sizes)
        self.write(self.sample, [("patient-b", "")], ("PatientID", "PredictionString"))
        with self.assertRaisesRegex(ValueError, "columns"):
            lb.sample_ids(self.sample)

    def test_zip_inventory_and_safe_extraction(self):
        source = self.root / lb.TEST_ZIP
        for members in (["patient-a.dcm"], ["patient-a.dcm", "../patient-b.dcm"],
                        ["patient-a.dcm", "patient-b.dcm", "stage_2_test_images/patient-b.dcm"]):
            with ZipFile(source, "w") as archive:
                for name in members:
                    archive.writestr(name, b"fixture")
            with self.subTest(members=members), ZipFile(source) as archive, self.assertRaises(ValueError):
                lb.zip_members(archive, self.ids)
        with ZipFile(source, "w") as archive:
            for pid in self.ids:
                archive.writestr(f"stage_2_test_images/{pid}.dcm", pid.encode())
        with lb.dicoms(source, self.ids, self.root) as (directory, receipt):
            self.assertEqual(receipt["test_zip_sha256"], sha256(source))
            self.assertEqual((directory / "patient-a.dcm").read_bytes(), b"patient-a")
        self.assertFalse(directory.exists())
        self.assertTrue(source.is_file())

    def test_native_dicom_dimensions_and_resize(self):
        import numpy as np
        from PIL import Image
        from pydicom.dataset import Dataset, FileMetaDataset
        from pydicom.uid import ExplicitVRLittleEndian, SecondaryCaptureImageStorage, generate_uid
        path = self.root / "synthetic.dcm"
        data = Dataset()
        data.file_meta = FileMetaDataset()
        data.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
        data.SOPClassUID = SecondaryCaptureImageStorage
        data.SOPInstanceUID = generate_uid()
        pixels = np.arange(24, dtype=np.uint8).reshape(4, 6)
        data.Rows, data.Columns = pixels.shape
        data.SamplesPerPixel = 1
        data.PhotometricInterpretation = "MONOCHROME2"
        data.BitsAllocated = data.BitsStored = 8
        data.HighBit = 7
        data.PixelRepresentation = 0
        data.PixelData = pixels.tobytes()
        data.save_as(path, enforce_file_format=True)
        self.assertEqual(lb.dicom_dimensions(path), (6, 4))
        image = lb.prepare_image(path, (6, 4))
        reference = np.asarray(Image.fromarray(pixels).resize((512, 512), Image.Resampling.BILINEAR))
        np.testing.assert_array_equal(image, np.repeat(reference[:, :, None], 3, axis=2))

    def test_rejects_frozen_validation_id(self):
        self.write(self.sample, [("patient-a", "")])
        with patch.object(lb, "verified_split", return_value=(
                {"train": set(), "val": {"patient-a"}}, {})):
            with self.assertRaisesRegex(ValueError, "overlaps"):
                lb.stage2_ids(self.root, self.sample)

    def test_wrong_checkpoint_and_protected_output(self):
        checkpoint = self.root / "incorrect.pt"
        checkpoint.write_bytes(b"not model data")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            lb.checkpoint_source(self.root, "E1", checkpoint)
        with self.assertRaisesRegex(ValueError, "new output"):
            lb.private_output(self.root / "E4/training/formal-e4-v1", self.root)
        path = self.root / "leaderboard/e1"
        lb.private_output(path, self.root)
        path.mkdir(parents=True)
        with self.assertRaises(ValueError):
            lb.private_output(path, self.root)

    def test_tracking_preserves_receipt_and_requires_an_observed_score(self):
        folder = self.root / "leaderboard/e1"
        folder.mkdir(parents=True)
        csv_path = folder / "submission.csv"
        self.write(csv_path, [("patient-a", "")])
        csv_sha = sha256(csv_path)
        settings = dict(model="E1", run_id="fixture", checkpoint_sha256="a"*64,
                        git_commit_sha="a"*40, confidence_strictly_above=.10, nms_iou=.70,
                        status="CSV_VALIDATED", validation={"submission_csv_sha256": csv_sha})
        publish_receipt(folder, "manifest.json", [csv_path], settings)
        receipt_sha = sha256(folder / "manifest.json")
        args = SimpleNamespace(project=self.root, output=folder, notes="private",
                               public_score=None, private_score=None, status="submitted",
                               date=date(2026, 12, 6), submission_id=1)
        self.assertIsNone(lb.record(args)["kaggle_public_score"])
        event, = (folder / "tracking").glob("*.json")
        self.assertEqual(json.loads(event.read_bytes())["submission_manifest_sha256"], receipt_sha)
        args.status = "scored"
        with self.assertRaises(ValueError):
            lb.record(args)
        csv_path.write_text("tampered")
        with self.assertRaisesRegex(ValueError, "receipt"):
            lb.record(args)
        self.assertEqual(sha256(folder / "manifest.json"), receipt_sha)

    def test_generate_records_verified_csv_without_touching_inputs(self):
        self.write(self.sample, [(pid, "") for pid in self.ids])
        weight = self.root / "official.pt"
        weight.write_bytes(b"fixture")
        test = self.root / lb.TEST_ZIP
        with ZipFile(test, "w") as archive:
            for pid in self.ids:
                archive.writestr(pid + ".dcm", b"fixture")
        inputs = {path: sha256(path) for path in (weight, test, self.sample)}
        out = self.root / "leaderboard/e1"
        args = SimpleNamespace(project=self.root, output=out, work=self.root, commit=None,
                               batch=2, model="E1", confidence=.1, nms=.7,
                               test=test, sample=self.sample)
        detector = SimpleNamespace(predict=lambda images, **settings: [
            SimpleNamespace(orig_shape=(512, 512), boxes=SimpleNamespace(
                conf=SimpleNamespace(cpu=lambda score=score: SimpleNamespace(tolist=lambda: [score])),
                xyxy=SimpleNamespace(cpu=lambda: SimpleNamespace(tolist=lambda: [[0, 0, 12, 12]]))))
            for score in (.10, .80)])
        model = dict(model="E1", run_id="fixture", checkpoint_sha256=inputs[weight])
        with (patch("src.e1.verify_evaluation_runtime"),
              patch("torch.cuda.get_device_name", return_value="test GPU"),
              patch.object(lb, "version", return_value="fixture"),
              patch.object(lb, "revision", return_value={"git_commit_sha": "a"*40}),
              patch.object(lb, "detector_for", return_value=detector),
              patch.object(lb, "dicom_dimensions", return_value=(1024, 768)),
              patch.object(lb, "prepare_image", return_value=None)):
            result = lb.generate(args, self.ids, "b"*64, inputs[self.sample], weight, model)
        self.assertEqual(result["boxes"], 1)
        self.assertEqual(lb.table(out / "submission.csv"),
                         [["patient-b", ""], ["patient-a", "0.8 0 0 24 18"]])
        receipt = json.loads((out / "manifest.json").read_bytes())
        self.assertEqual(receipt["settings"]["test_zip_sha256"], inputs[test])
        self.assertEqual(receipt["files"]["submission.csv"]["sha256"], result["submission_csv_sha256"])
        self.assertEqual({path: sha256(path) for path in inputs}, inputs)

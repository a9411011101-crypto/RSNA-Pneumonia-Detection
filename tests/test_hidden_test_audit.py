import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from src.hidden_test_audit import distribution, quantiles, test_dimensions as dicom_sizes
from src.leaderboard import TEST_ZIP


class HiddenTestAuditTests(unittest.TestCase):
    def test_label_free_geometry_on_different_rasters(self):
        rows = [("a", "0.25 0 0 1 1 0.75 20 30 20 40"),
                ("b", "0.5 20 40 20 40"), ("c", "")]
        actual = distribution(rows, {"a": (1000, 500), "b": (100, 200), "c": (100, 200)})
        self.assertEqual(actual["images_with_boxes"], 2)
        self.assertEqual(actual["fraction_without_boxes"], 1/3)
        self.assertEqual(actual["boxes_per_image"], 1)
        self.assertEqual(actual["confidence"]["p05"], .275)
        self.assertEqual(actual["width_to_height"]["p50"], .5)
        self.assertEqual(actual["normalized_center_x"]["p50"], .03)
        self.assertEqual(actual["normalized_center_y"]["p50"], .1)
        self.assertEqual(actual["area_fraction"]["p50"], .0016)
        self.assertEqual(actual["tiny_box_fraction"], 1/3)
        self.assertEqual(actual["boundary_box_fraction"], 1/3)
        self.assertNotIn("patientId", str(actual))

    def test_empty_submission_quantiles_are_null(self):
        actual = distribution([("synthetic", "")], {"synthetic": (512, 512)})
        self.assertEqual(actual["fraction_without_boxes"], 1.0)
        self.assertEqual(actual["confidence"], quantiles([]))
        self.assertIsNone(actual["area_fraction"]["p50"])
        self.assertIsNone(actual["boundary_box_fraction"])

    def test_archive_inventory_checked_before_reading_headers(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / TEST_ZIP
            with ZipFile(path, "w") as archive:
                archive.writestr("stage_2_test_images/b.dcm", b"header b")
                archive.writestr("stage_2_test_images/a.dcm", b"header a")
            read = []
            def read_header(stream):
                read.append(stream.read())
                return 1024, 1024
            with patch("src.hidden_test_audit.dicom_dimensions", side_effect=read_header):
                with self.assertRaisesRegex(ValueError, "missing"):
                    dicom_sizes(path, ["a", "c"])
                self.assertEqual(read, [])
                self.assertEqual(dicom_sizes(path, ["a", "b"]), {"a": (1024, 1024), "b": (1024, 1024)})
                self.assertEqual(read, [b"header b", b"header a"])

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from src.analysis import publish_receipt, read_json
from src.dataset import sha256, write_json
from src.e4_inbox import package_run


class E4InboxTests(unittest.TestCase):
    def test_package_preserves_manifest_and_member_paths(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "run"
            evidence = source / "evaluation" / "predictions.jsonl"
            evidence.parent.mkdir(parents=True)
            evidence.write_bytes(b'{"synthetic":true}\n')
            receipt = source / "evaluation_manifest.json"
            publish_receipt(source, receipt.name, [evidence], {})
            report = root / "report.json"
            write_json(report, {"run_id": "formal", "source_receipts_sha256": {receipt.name: sha256(receipt)}})
            with patch("src.e4_inbox.checked_payload") as verify:
                archive, upper = package_run(source, root / "out", report, "formal")
                verify.assert_called_once_with(archive, upper, report)
            self.assertEqual(receipt.read_bytes(), upper.read_bytes())
            with ZipFile(archive) as bundle:
                self.assertEqual(bundle.namelist(), ["evaluation/predictions.jsonl"])
                self.assertEqual(bundle.read(bundle.namelist()[0]), evidence.read_bytes())
            evidence.write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                package_run(source, root / "bad", report, "formal")
            evidence.unlink()
            with self.assertRaisesRegex(ValueError, "missing .*predictions"):
                package_run(source, root / "missing", report, "formal")
            self.assertNotEqual(read_json(receipt)["files"], {})

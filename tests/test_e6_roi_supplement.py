import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from scripts import package_e6_roi_supplement as supplement


class RoiSupplementTest(unittest.TestCase):
    def write_inputs(self, project):
        roi = project / supplement.ROI
        proxy = project / supplement.PROXY
        files = {}

        def put(name, content):
            path = project / name
            path.parent.mkdir(parents=True, exist_ok=True)
            data = content if isinstance(content,bytes) else json.dumps(content).encode()
            path.write_bytes(data)
            key = path.relative_to(roi) if path.is_relative_to(roi) else path.relative_to(proxy)
            files[("roi/" if path.is_relative_to(roi) else "proxy/")+key.as_posix()] = supplement.hex_digest(data)
            return supplement.hex_digest(data)

        sources = {}
        for role in ("quality_fit","quality_dev"):
            raw_sha = put(supplement.PROXY / role / "predictions.jsonl",b'{"synthetic":true}\n')
            manifest_sha = put(supplement.PROXY / role / "predictions_manifest.json",
                               {"files":{"predictions.jsonl":{"sha256":raw_sha}}})
            sources[role] = {"predictions_sha256":raw_sha,"manifest_sha256":manifest_sha}
        archived = put(supplement.PROXY / supplement.PROXY_RECEIPT,b"Synthetic evidence fixture")
        run = put(supplement.ROI / "run-manifest.json",{"run_id":supplement.RUN_ID,
                  "evidence_sha256":archived,"sources":sources})
        feature_files = {"index.json":put(supplement.ROI / "features/index.json",b"[]")}
        for k in range(2):
            for suffix,data in (("json",b"{}"),("npy",f"array-{k}".encode())):
                name = f"batch-{k:05d}.{suffix}"
                feature_files[name] = put(supplement.ROI / "features" / name,data)
                if k == 0:
                    put(supplement.ROI / "smoke" / name,data)
        feature = put(supplement.ROI / "features/manifest.json",{"rows":65,"features":512,
                      "run_sha256":run,"files":feature_files,"index_sha256":feature_files["index.json"]})
        model_shas = {arm:put(supplement.ROI/f"lr-{arm}.json",{"synthetic":arm}) for arm in "ABC"}
        summary = put(supplement.ROI/"summary.json",
                      {"arms":{a:{"serialized_lr_sha256":v} for a,v in model_shas.items()}})
        result = put(supplement.ROI/"result-manifest.json",
                     {"settings":{"run_sha256":run,"features_sha256":feature},"files":{
                         "summary.json":{"sha256":summary},
                         **{f"lr-{a}.json":{"sha256":v} for a,v in model_shas.items()}}})
        log = put(supplement.ROI/"logs/fixture.log",b"Completed synthetic fixture")
        anchors = {"run-manifest.json":run,"summary.json":summary,"features/manifest.json":feature,
                   "result-manifest.json":result}
        return anchors,{"logs/fixture.log":log},files

    def test_package_verify_and_resume_without_drive(self):
        with TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            folder = Path(temp)
            project = folder/"drive"
            anchors,logs,files = self.write_inputs(project)
            output = folder/"results.zip"
            with patch.multiple(supplement,ANCHORS=anchors,ORIGINAL_LOGS=logs,BATCHES=2,ROWS=65):
                args = ["--project",str(project),"--output",str(output)]
                supplement.main(args)
                original = output.read_bytes()
                with ZipFile(output) as archive:
                    self.assertIsNone(archive.testzip())
                    exported = json.loads(archive.read("supplement-manifest.json"))["files"]
                    self.assertEqual({k:v["sha256"] for k,v in exported.items()},files)
                self.assertIn(supplement.hex_digest(original),output.with_suffix(".zip.sha256").read_text())
                (project/supplement.ROI/"features/batch-00000.npy").unlink()
                supplement.main(args)
                supplement.main(args+["--verify-only"])
                self.assertEqual(output.read_bytes(),original)

    def test_bad_or_missing_input_never_publishes_an_output(self):
        with TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            folder = Path(temp)
            project = folder/"drive"
            anchors,logs,_ = self.write_inputs(project)
            output = folder/"results.zip"
            with patch.multiple(supplement,ANCHORS=anchors,ORIGINAL_LOGS=logs,BATCHES=2,ROWS=65):
                args = ["--project",str(project),"--output",str(output)]
                tensor = project/supplement.ROI/"features/batch-00001.npy"
                tensor.write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError,"Original member SHA-256 mismatch"):
                    supplement.main(args)
                self.assertFalse(output.exists())
                tensor.unlink()
                with self.assertRaisesRegex(FileNotFoundError,"batch-00001.npy"):
                    supplement.main(args)
                self.assertFalse(output.exists())

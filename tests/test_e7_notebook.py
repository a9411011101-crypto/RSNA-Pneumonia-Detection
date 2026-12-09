"""Execute the notebook workflow on disposable synthetic inputs, without Colab."""
import ast
import hashlib
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

from src import e7_private
from src.leaderboard_batch import csv_bytes, strings


ROOT = Path(__file__).resolve().parents[1]


def cells():
    notebook = json.loads((ROOT / "notebooks/RSNA_E7_Plan_B.ipynb").read_bytes())
    return ["".join(cell["source"]) for cell in notebook["cells"] if cell["cell_type"] == "code"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


class E7NotebookTests(unittest.TestCase):
    def test_each_of_six_code_cells_has_executable_ast(self):
        code = cells()
        self.assertEqual(len(code), 6)
        for i, cell in enumerate(code, 1):
            with self.subTest(cell=i):
                self.assertTrue(ast.parse(cell).body)
                compile(cell, f"cell-{i}", "exec")
        raw = (ROOT / "notebooks/RSNA_E7_Plan_B.ipynb").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\?{2,}|\ufffd", raw))

    def test_optional_and_export_paths_with_executed_cells(self):
        for mode in ("omitted", "skipped", "success", "failed_after_success"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                self.smoke(Path(tmp), mode)

    def smoke(self, root, mode):
        # Load pandas before replacing Colab's subprocess boundary.
        __import__("pandas")
        project = root / "drive/MyDrive/RSNA_Project"
        hidden = project / "leaderboard/external-stage2-v1/archives/E1"
        hidden.mkdir(parents=True)
        legacy = project / "leaderboard/e7-round1-e1-overlap066/complement-manifest.json"
        legacy.parent.mkdir()
        legacy.write_bytes(b'{"legacy":true}')
        sample = project / "leaderboard/input/stage_2_sample_submission.csv"
        sample.parent.mkdir()
        ids = [f"fixture-{i}" for i in range(3000)]
        sample.write_bytes(csv_bytes([(pid, "") for pid in ids]))
        hidden_record = {"checkpoint_sha256": "fixture", "sample_sha256": sha(sample.read_bytes())}
        (hidden / "manifest.json").write_text(json.dumps({"settings": hidden_record}), encoding="utf-8")
        rows = [{"patientId": pid, "size": [1024, 1024], "boxes": []} for pid in ids]
        rows[0]["boxes"] = [[.3, 10, 10, 21, 21], [.2, 10, 10, 20, 20]]
        old_sha = sha(csv_bytes(strings(rows, "D0", {"t": .10})))
        frozen = {"policy": {"suppression": .66, "rescue": None},
                  "protocol": {"sources": {"e1_checkpoint_sha256": "fixture"}}}
        freeze_bytes = b"{}"
        holdout_bytes = json.dumps({"freeze_sha256": sha(freeze_bytes),
                                    "holdout": {"go": True, "grade": "A"}}).encode()
        zip_path = root / "rsna-e7-plan-b-v1.1.zip"
        source = {"sample_sha256": sha(sample.read_bytes()),
                  "archives": {"E1": {"archive_manifest_sha256": sha((hidden / "manifest.json").read_bytes())}},
                  "csvs": {"E1": {"submission_csv_sha256": old_sha, "boxes": 2}}}
        members = {"results/external/external_evaluation_manifest.json": json.dumps(source).encode(),
                   "frozen/freeze.json": freeze_bytes, "frozen/holdout.json": holdout_bytes,
                   "frozen/refinement.json": b"{}", "frozen/holdout-manifest.json": b"{}",
                   "results/E1/report-manifest.json": (
                       ROOT / "results/E1/report-manifest.json").read_bytes().replace(b"\r\n", b"\n")}
        with ZipFile(zip_path, "w") as z:
            for name, data in members.items():
                z.writestr(name, data)
            z.writestr("source_bundle.json", json.dumps({"files": {n: sha(b) for n, b in members.items()}}))
        payload = zip_path.read_bytes()
        downloads, calls = [], []
        colab = ModuleType("google.colab")
        google = ModuleType("google")
        colab.drive = SimpleNamespace(mount=lambda path: self.assertEqual(Path(path), root / "drive"))
        colab.files = SimpleNamespace(upload=lambda: {zip_path.name: payload}, download=downloads.append)
        env = {}

        def run(command, *, check=False, cwd=None, **kwargs):
            if command[1:4] == ["-m", "pip", "install"]:
                self.assertTrue(check)
                self.assertTrue({"numpy==2.4.6", "pandas==2.2.3", "tqdm"}.issubset(command))
                return
            if command[1] == "-c":
                self.assertIn("verify_freeze", command[2])
                self.assertTrue((cwd / "frozen/freeze.json").is_file())
                return
            self.assertEqual(command[1:4], ["-u", "-m", "src.e7_private"])
            phase = command[4]
            calls.append(phase)
            # Parse the production CLI and run the real export with fixture provenance.
            if phase == "export":
                with patch.multiple(e7_private, REPO=cwd, E1_CSV_SHA=old_sha,
                                    verify_freeze=lambda _: (frozen, {}),
                                    verified_receipt=lambda *a, **kw: True,
                                    batches=lambda *a: rows):
                    options = dict(zip(command[5::2], command[6::2], strict=True))
                    e7_private.export(**{flag[2:]: Path(value) for flag, value in options.items()})
            elif phase == "complement":
                if mode == "failed_after_success" and calls.count("complement") == 2:
                    return subprocess.CompletedProcess(command, 2, stdout="failed stdout", stderr="failed stderr")
                path = Path(command[command.index("--out") + 1])
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps({"partition": "calibration", "n": 2668,
                                            "e3_split_sha256": "fixture",
                                            "e4_predictions_sha256": "fixture",
                                            "agreement_by_gt_size": {"Small": {"both_hit": 1}}}))
            else:
                self.fail(f"Unexpected phase: {phase}")
            self.assertTrue(kwargs["capture_output"])
            return subprocess.CompletedProcess(command, 0, stdout="fixture stdout", stderr="fixture stderr")

        log = io.StringIO()
        with (patch.dict(sys.modules, {"google": google, "google.colab": colab,
                                       "subprocess": SimpleNamespace(run=run)}),
              redirect_stdout(log)):
            for i, cell in enumerate(cells(), 1):
                if i == 3 and mode == "omitted":
                    continue
                if i == 3:
                    for path in env["optional"]:
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.touch()
                code = cell.replace("/content", root.as_posix()).replace(
                    "d576f50250f000867290cfe122ee0b01334ad32360030a1e76e60fba7e661691", sha(payload))
                if i == 3 and mode == "skipped":
                    code = code.replace("SKIP_COMPLEMENT = False", "SKIP_COMPLEMENT = True")
                exec(compile(code, f"cell-{i}", "exec"), env)
                if i == 3 and mode == "failed_after_success":
                    with self.assertRaises(subprocess.CalledProcessError):
                        exec(compile(code, "cell-3 retry", "exec"), env)
        count = {"success": 1, "failed_after_success": 2}.get(mode, 0)
        self.assertEqual(calls, ["complement"] * count + ["export"])
        self.assertEqual(Path(downloads[0]).name, "E7-R1-E1-overlap066-stage2.csv")
        self.assertRegex(Path(downloads[1]).name, r"^e7-overlap066-receipts-[0-9a-f]{32}\.zip$")
        self.assertEqual(env["count"], 1)
        self.assertEqual(legacy.read_bytes(), b'{"legacy":true}')
        self.assertIn("PASS | CSV", log.getvalue())
        self.assertIn("fixture stdout", log.getvalue())
        self.assertIn("fixture stderr", log.getvalue())
        with ZipFile(downloads[1]) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual("complement-manifest.json" in z.namelist(), mode == "success")
            status = json.loads(z.read("complement-status.json"))
            self.assertEqual(status["run_id"], env["run_id"])
            self.assertEqual(status["status"], {"success": "PASS", "failed_after_success": "FAILED"}.get(mode, "SKIPPED"))
            if mode == "failed_after_success":
                self.assertIn("failed stderr", log.getvalue())
                self.assertEqual(len(list((env["output"] / "complement").glob("*/complement-manifest.json"))), 1)

    def test_cli_help_exposes_notebook_flags(self):
        for phase, flags in {"export": ("project", "receipts", "out"),
                             "complement": ("project", "archive", "upper", "split", "out")}.items():
            result = subprocess.run([sys.executable, "-m", "src.e7_private", phase, "--help"],
                                    cwd=ROOT, capture_output=True, text=True, check=True)
            self.assertTrue(all("--" + flag in result.stdout for flag in flags))

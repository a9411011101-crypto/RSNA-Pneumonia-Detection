import ast
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from results.E6.tfm01 import midpoint


class LPQTFMTests(unittest.TestCase):
    def test_center_and_bounds(self):
        self.assertEqual(midpoint([10,10,4,4], [12,12,8,8]), [12,12,4,4])
        self.assertEqual(midpoint([0,0,4,4], [-12,-12,4,4]), [0,0,4,4])
        self.assertEqual(midpoint([1020,1020,4,4], [1020,1020,4,4]), [1020,1020,4,4])

    def test_synthetic_notebook_recovery_and_intake(self):
        path = Path("notebooks/RSNA_E6_LPQ01.ipynb")
        code = [compile(ast.parse("".join(c["source"])), str(path), "exec")
                for c in json.loads(path.read_text(encoding="utf-8"))["cells"] if c["cell_type"] == "code"]
        self.assertEqual(len(code), 6)
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, LPQ01_SYNTHETIC_DIR=temp):
            root = Path(temp)
            state = {}
            for cell in code[:3]:
                exec(cell, state)
            first = root/"quality_fit-0000.zip"
            original = hashlib.sha256(first.read_bytes()).hexdigest()
            saved = state["commit"]
            def interrupt(name, payload, binding):
                saved(name, payload, binding)
                if name == "epoch-1.zip":
                    raise KeyboardInterrupt
            state["commit"] = interrupt
            with self.assertRaises(KeyboardInterrupt):
                exec(code[3], state)
            # Fresh notebook namespace represents loss of kernel/SSD state.
            resumed = {}
            for cell in code:
                exec(cell, resumed)
            self.assertEqual(original,hashlib.sha256(first.read_bytes()).hexdigest())
            export = root/"lpq01-intake.zip"
            with ZipFile(export) as z:
                self.assertIsNone(z.testzip())
                metadata = json.loads(z.read("intake-manifest.json"))
                for member, expected in metadata["files"].items():
                    self.assertEqual(hashlib.sha256(z.read(member)).hexdigest(),expected)
            self.assertEqual(hashlib.sha256(export.read_bytes()).hexdigest(),
                             (root/"lpq01-intake.zip.sha256").read_text().strip())
            first.write_bytes(b"bad")
            exec(code[1], resumed)
            self.assertIsNotNone(resumed["restore"](first.name, resumed["shards"]["quality_fit"][0]["binding"]))
            with self.assertRaisesRegex(RuntimeError, "Incompatible"):
                resumed["restore"](first.name,"wrong")
            exec(code[-1], resumed)
            # A blocked log sink must not delay heartbeat or the main operation.
            output = io.StringIO()
            atomic = resumed["atomic"]
            def slow(path, payload):
                if path.name.startswith("log-"):
                    time.sleep(.5)
                    return
                atomic(path,payload)
            resumed["atomic"] = slow
            started = time.monotonic()
            with contextlib.redirect_stdout(output), resumed["observed"]("slow-mirror",interval=.02):
                time.sleep(.08)
                print("worker-visible")
            self.assertLess(time.monotonic()-started,.5)
            self.assertIn("Heartbeat",output.getvalue())
            self.assertIn("worker-visible",output.getvalue())

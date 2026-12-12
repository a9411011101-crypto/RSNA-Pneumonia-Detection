import ast
import csv
import io
import json
import math
import unittest
import hashlib
import tempfile
import zipfile
from collections import Counter
from contextlib import contextmanager, nullcontext
from pathlib import Path
from statistics import fmean

from results.E6.export_final_pair import render
from src.leaderboard import prediction_string
from src.leaderboard_batch import csv_bytes
from src.rsna_ap import score

ROOT = Path(__file__).resolve().parents[1]
NB = ROOT / "notebooks/RSNA_Final_YOLOv8n_TTA_D3.ipynb"


class FinalNotebookContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cells = ["".join(c["source"]) for c in json.loads(NB.read_bytes())["cells"]
                     if c["cell_type"] == "code"]
        cls.core = dict(math=math, fmean=fmean, csv=csv, io=io)
        exec(next(c for c in cls.cells if "def final_boxes" in c), cls.core)

    def test_cells_compile_and_no_repo_import(self):
        for i, cell in enumerate(self.cells):
            compile(cell, f"cell-{i}", "exec")
            for node in ast.walk(ast.parse(cell)):
                if isinstance(node, ast.ImportFrom):
                    self.assertNotIn((node.module or "").split(".")[0], {"src", "results", "notebooks"})
                if isinstance(node, ast.Import):
                    self.assertFalse({"src", "results", "notebooks"} & {n.name.split(".")[0] for n in node.names})
        split = next(i for i,c in enumerate(self.cells) if "def reconstruct_e1_split" in c)
        training = next(i for i,c in enumerate(self.cells) if "model.train(" in c)
        evaluate = next(i for i,c in enumerate(self.cells) if "def evaluate_rows" in c)
        self.assertLess(split,training)
        self.assertLess(training,evaluate)
        self.assertIn("reconstruct_e1_split(DATA)",self.cells[split])
        self.assertIn("if not SPLIT_OK",self.cells[training])
        self.assertIn("smoke-pass.json",self.cells[training])

    def test_render_ties_decay_empty_boundary_and_native_projection(self):
        base = [
            {"patientId":"a","size":[1024,800],"boxes":[[.8,0,0,20,20],[.8,0,0,20,20],[.1,300,70,310,90]]},
            {"patientId":"b","size":[1024,1024],"boxes":[[.21,4,4,60,60],[.8,60,70,100,110]]},
            {"patientId":"c","size":[1024,1024],"boxes":[]},
        ]
        flips = [
            {"boxes":[[.75,490,0,512,22]]},
            {"boxes":[[.28,451,8,506,61],[.77,410,71,451,112]]},
            {"boxes":[[.7,300,100,330,120]]},
        ]
        policy={"candidate_entry_confidence_strict_gt":.10,"final_confidence_strict_gt":.05,
                "linear_decay_iou_strict_gt":.50}
        for variant in ("T2","D3"):
            got=[]
            for original,flip in zip(base,flips,strict=True):
                kept, adjusted=self.core["final_boxes"](original,flip)
                if variant=="T2":
                    adjusted=[(box[0],original["boxes"][i][1:]) for i,box in kept]
                got.append((original["patientId"],prediction_string(adjusted,original["size"],.05)))
            self.assertEqual(self.core["encode_csv"](got),csv_bytes(render(base,flips,policy,variant)))
        self.assertEqual(self.core["midpoint"]([0,0,100,100],[0,0,20,20]),[0,0,100,100])

    def test_rsna_strict_threshold_duplicate_and_empty(self):
        rows=[
            {"patientId":"p","gt":[[0,0,20,20]],
             "predictions":[[.9,0,0,0,10,20],[.8,0,0,0,20,20],[.05,0,0,0,20,20]]},
            {"patientId":"b","gt":[],"predictions":[[.9,0,0,0,20,20]]},
            {"patientId":"e","gt":[],"predictions":[]},
        ]
        self.assertEqual(self.core["score"](rows,.05),score(rows,.05))

    def test_persistence_identity_and_corruption(self):
        trees = [ast.parse(cell) for cell in self.cells]
        wanted = {"sha","atomic","dump","load","valid_file","publish"}
        functions = [node for tree in trees for node in tree.body
                     if isinstance(node,ast.FunctionDef) and node.name in wanted]
        env = dict(Path=Path,hashlib=hashlib,json=json)
        exec(compile(ast.Module(body=functions,type_ignores=[]),"durability-cell","exec"),env)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"snapshot"
            key={"run":"synthetic","epoch":2}
            env["publish"](path,b"synthetic checkpoint",key)
            self.assertTrue(env["valid_file"](path,key))
            self.assertFalse(env["valid_file"](path,{"run":"other","epoch":2}))
            path.write_bytes(b"corrupt")
            self.assertFalse(env["valid_file"](path,key))

    def test_intake_snapshots_log_while_writer_appends(self):
        cell = next(c for c in self.cells if "def package_intake" in c)
        package = next(n for n in ast.parse(cell).body
                       if isinstance(n, ast.FunctionDef) and n.name == "package_intake")
        env = dict(hashlib=hashlib, json=json, zipfile=zipfile, nullcontext=nullcontext,
                   sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest(),
                   atomic=lambda p,b: p.write_bytes(b))
        exec(compile(ast.Module(body=[package], type_ignores=[]), "intake-cell", "exec"), env)
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            log = run / "stage-log.jsonl"
            report = run / "report.json"
            log.write_bytes(b'{"previous":"completed"}\n')
            before = log.read_bytes()
            report.write_bytes(b'{"valid":true}')

            @contextmanager
            def live_log():
                with log.open("ab") as f:
                    f.write(b'{"intake":"running"}\n')
                yield
                with log.open("ab") as f:
                    f.write(b'{"intake":"completed"}\n')

            archive, digest = env["package_intake"](run, [log, report], live_log())
            self.assertNotEqual(log.read_bytes(), before)
            self.assertEqual(archive.with_suffix(".zip.sha256").read_text().strip(), digest)
            with zipfile.ZipFile(archive) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(z.read(log.name), before)
                manifest = json.loads(z.read("intake-manifest.json"))
                self.assertEqual(manifest[log.name], hashlib.sha256(before).hexdigest())
                self.assertEqual(manifest[report.name], hashlib.sha256(report.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()

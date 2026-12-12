import ast
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile


def notebook(kind):
    path = Path(f"notebooks/RSNA_E6_FE_{kind}.ipynb")
    source = ["".join(c["source"]) for c in json.loads(path.read_text(encoding="utf-8"))["cells"]
              if c["cell_type"] == "code"]
    state = {}
    for cell in source:
        exec(compile(ast.parse(cell), str(path), "exec"), state)
    return state, source


class FinalExplorationTest(unittest.TestCase):
    def test_shift_inverse_and_border_fill(self):
        s, cells = notebook("SHIFT")
        self.assertIn("RUN_PRIVATE=False", cells[0])
        self.assertEqual(s["inverse_xyxy"](.4, [8,0,512,512]), [.4,0,0,0,1008,1024])
        self.assertIsNone(s["inverse_xyxy"](.4,[7.9,0,14,10]))
        image=s["np"].tile(s["np"].arange(512,dtype=s["np"].uint16).astype("uint8"),(512,1))
        self.assertTrue(s["np"].array_equal(s["shift_pixels"](image)[:,8:],image[:,:504]))
        self.assertTrue((s["shift_pixels"](image)[:,:8]==image[:,:1]).all())
        original=[[.095,0,90,90,20,20],[.09,0,150,150,20,20]]
        support=[[.5,0,150,150,20,20]]
        self.assertIsNone(s["choose_donor"](original,[],support))
        base=[(0,[.5,0,90,90,20,20])]
        self.assertEqual(s["choose_donor"](original,base,support),(301,original[1]))

    def test_small_planning_preserves_total_and_dev_isolation(self):
        s, cells=notebook("SMALL")
        self.assertIn("RUN_PRIVATE=False",cells[0])
        ids=[str(i) for i in range(100)]
        small={str(i) for i in range(30)}
        dev,uniform,trial=s["plan"](ids,small,10)
        self.assertEqual(len(uniform),len(trial))
        self.assertEqual(len(trial),90)
        self.assertFalse(set(dev)&set(trial))
        n=sum(p in small for p in uniform)
        self.assertEqual(sum(p in small for p in trial),n+n//4)
        self.assertEqual(s["plan"](ids[::-1],small,10),(dev,uniform,trial))

    def test_atomic_receipt_resume_and_export(self):
        s,_=notebook("SHIFT")
        with TemporaryDirectory() as temp:
            s["RUN"]=Path(temp)
            s["RUN_PRIVATE"]=False
            p=s["RUN"]/"tested.json"
            s["save_batch"](p,"fixed",{"count":16})
            self.assertEqual(s["load_batch"](p,"fixed"),{"count":16})
            with self.assertRaises(ValueError):
                s["load_batch"](p,"other")
            out=s["export_evidence"]([p])
            self.assertEqual(hashlib.sha256(out.read_bytes()).hexdigest(),
                             out.with_suffix(".zip.sha256").read_text().strip())
            with ZipFile(out) as z:
                self.assertIsNone(z.testzip())
                m=json.loads(z.read("manifest.json"))
                self.assertEqual(hashlib.sha256(z.read("tested.json")).hexdigest(),m["files"]["tested.json"])
            p.write_text('{"binding":"fixed","sha256":"bad","data":{}}')
            with self.assertRaises(ValueError):
                s["load_batch"](p,"fixed")

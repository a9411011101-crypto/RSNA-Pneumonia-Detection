import ast
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree
from zipfile import ZipFile

import numpy as np

from results.E6.plot_roi_pilot import export_run, render
from src.analysis import publish_receipt
from src.e6_roi_pilot import (
    CONFIG, budget, cached_batch, candidate_metrics, cpu_evaluate, quality_records,
    read, roi_pixels, selected_fit, verify_baseline,
)
from src.e7_learned_quality import FEATURES, fit_classifier
from src.e7_quality_pilot import model_json


class RoiPilotTest(unittest.TestCase):
    def test_roi_geometry_channels_and_padding(self):
        from PIL import Image

        image = Image.new("L", (512, 512), 180)
        image.paste(240, (500, 501, 512, 512))
        tile = roi_pixels(image, (1000, 1000, 24, 22), read(CONFIG)["crop"])
        self.assertEqual((tile.size, tile.mode), ((224, 224), "RGB"))
        self.assertEqual(tile.getpixel((112, 112)), (240, 240, 240))
        wide = roi_pixels(image, (0, 0, 350, 40), read(CONFIG)["crop"])
        self.assertEqual(wide.getpixel((112, 0)), (0, 0, 0))
        self.assertEqual(wide.getpixel((112, 112)), (180, 180, 180))
        with self.assertRaisesRegex(ValueError, "geometry"):
            roi_pixels(image, (1020, 0, 5, 12), read(CONFIG)["crop"])

    def test_cache_resume_tamper_and_uncommitted_recovery(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            keys = [["quality_fit", "synthetic", 0]]
            (root/"batch-00000.npy").write_bytes(b"incomplete")
            compute = lambda: np.ones((1, 512), dtype=np.float32)
            _, reused = cached_batch(root, 0, keys, 512, compute)
            self.assertFalse(reused)
            _, reused = cached_batch(root, 0, keys, 512, lambda: self.fail("Extracted twice"))
            self.assertTrue(reused)
            with self.assertRaisesRegex(ValueError, "Resume"):
                cached_batch(root, 0, [["quality_dev", "synthetic", 0]], 512, compute)
            (root/"batch-00000.npy").write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "Resume"):
                cached_batch(root, 0, keys, 512, compute)

    def test_sampling_and_budget_use_stable_identities(self):
        records = [dict(tp=i == 0, image=0, rank=i, kind="Background", box=[i*.03])
                   for i in range(10)]
        self.assertIn(0, selected_fit(records, 42, 3))
        self.assertEqual(len(selected_fit(records, 42, 3)), 4)
        self.assertEqual(selected_fit(records, 42, 3), selected_fit(records, 42, 3))
        labels = np.array([1, 1, 0, 0, 0], dtype=bool)
        result = budget(labels, np.array([.9,.6,.7,.7,.5]), ~labels, .34)
        self.assertEqual(result["background_budget"], 1)
        self.assertEqual((result["background_fp"],result["hits"]), (0,1))

    def test_synthetic_cpu_chain_baseline_isolation_and_report(self):
        def rows(prefix):
            each = []
            for i,(size,x) in enumerate(((10,10),(22,48),(38,90))):
                each.append({"patientId":f"{prefix}-{i}","group":"Lung Opacity",
                             "gt":[[x,x,size,size]],"predictions":[[.16,0,x,x,size,size],[.06,0,2,x,10,10]]})
            return each+[{"patientId":f"{prefix}-bg","group":"Normal","gt":[],
                          "predictions":[[.08,0,30,30,20,20]]}]
        inputs={"quality_fit":rows("fit"),"quality_dev":rows("dev")}
        cuts=[200,850]
        fit,dev=(quality_records(inputs[r],cuts,r) for r in ("quality_fit","quality_dev"))
        self.assertNotEqual(fit[0]["key"],dev[0]["key"])
        self.assertEqual(sum(r["high_iou_tp"] for r in dev),3)
        model=fit_classifier([r["features"] for r in fit],[r["tp"] for r in fit])
        old=model_json(model,FEATURES)
        p=model.predict_proba([r["features"] for r in dev])[:,1]
        ap=candidate_metrics(np.asarray([r["tp"] for r in dev],dtype=bool),p)["ap"]
        report={"counts":{k:{"candidates":len(v),"tp":sum(r["tp"] for r in v)}
                          for k,v in (("quality_fit",fit),("quality_dev",dev))},
                "results":{"full":{"classification":{"candidate_average_precision":ap}}}}
        parity=verify_baseline(dict(quality_fit=fit,quality_dev=dev),old,report,1e-6)
        self.assertEqual(parity["historical_dev_ap"],parity["reproduced_dev_ap"])
        with self.assertRaisesRegex(ValueError, "coefficients"):
            verify_baseline(dict(quality_fit=fit,quality_dev=dev),{**old,"intercept":42},report,1e-6)
        cfg=read(CONFIG)
        cfg["pilot_gate"]["bootstrap_draws"]=5
        embed=np.asarray([[r["box"][0],r["box"][4]/1024] for r in fit+dev],dtype=np.float32)
        with TemporaryDirectory() as folder:
            root=Path(folder)
            result=cpu_evaluate(inputs,fit,dev,embed,cfg,cuts,root)
            self.assertEqual(len(result["arms"]["B"]["actual_detection"]["iou_ap"]),8)
            self.assertEqual(result["bootstrap"]["candidate_ap"]["valid_draws"],5)
            payload={"run_id":cfg["run_id"],**result}
            json.dumps(payload,allow_nan=False)
            plots=render(payload,root)
            originals={p.name:p.read_bytes() for p in plots}
            self.assertEqual(len(plots),3)
            self.assertEqual(originals,{p.name:p.read_bytes() for p in render(payload,root)})
            for svg in plots:
                ElementTree.parse(svg)
            candidate=result["arms"]["B"]["candidate"]
            self.assertEqual(candidate["roc_fpr"][0],0)
            self.assertEqual(candidate["roc_tpr"][-1],1)
            self.assertIn(f'{candidate["ap"]:.4f}'.encode(),originals["roi-pilot-diagnostics.svg"])
            run=root/"run"
            run.mkdir()
            for path in ("features","smoke","logs"):
                (run/path).mkdir()
            for path in ("run-manifest.json","features/manifest.json","smoke/batch-00000.json"):
                (run/path).write_text("{}",encoding="utf8")
            identity={key:sha256(b"{}").hexdigest() for key in ("run_sha256","features_sha256")}
            summary=run/"summary.json"
            summary.write_text(json.dumps(payload),encoding="utf8")
            arms=[(root/f"lr-{arm}.json").replace(run/f"lr-{arm}.json") for arm in "ABC"]
            publish_receipt(run,"result-manifest.json",[summary,*arms],identity)
            archive=root/"results.zip"
            export_run(run,archive)
            with ZipFile(archive) as package:
                self.assertIsNone(package.testzip())
                for name,raw in originals.items():
                    self.assertEqual(raw,package.read("plots/"+name))
            summary.write_text("{}",encoding="utf8")
            with self.assertRaisesRegex(ValueError,"Committed ROI result"):
                export_run(run,root/"invalid.zip")
            self.assertFalse((root/"invalid.zip").exists())

    def test_colab_cells_are_executable(self):
        path=CONFIG.parents[1]/"notebooks/RSNA_E6_ROI_Pilot.ipynb"
        cells=json.loads(path.read_bytes())["cells"]
        code=["".join(cell["source"]) for cell in cells if cell["cell_type"]=="code"]
        self.assertEqual(len(code),4)
        self.assertTrue(all(ast.parse(src).body for src in code))
        self.assertIn('monitored("preflight")',code[1])
        self.assertIn('monitored("run")',code[2])
        self.assertIn("--drive",code[1])
        self.assertIn("--export-run",code[3])
        self.assertIn("v1.1/e6-roi-quality-pilot-v1",code[1])
        self.assertIn("colab_files.download",code[3])

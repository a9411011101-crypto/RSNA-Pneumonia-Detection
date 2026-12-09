import tempfile
import unittest
from pathlib import Path

from src.dataset import sha256, write_json
from src.e7_quality_pilot import (candidate_data, checkpoints, classify, model_json,
                                  operating_metrics, viable, verify_model_scores)
from src.e7_learned_quality import FEATURES, fit_classifier


class QualityPilotTest(unittest.TestCase):
    def test_resume_sequence_and_digest(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            weight = folder/"epoch-01.pt"
            weight.write_bytes(b"synthetic-not-a-checkpoint")
            key = {"fit":64}
            write_json(folder/"epoch-01.json",{"epoch":1,"key":key,"sha256":sha256(weight)})
            self.assertEqual(len(checkpoints(folder,key)),1)
            with self.assertRaises(ValueError):
                checkpoints(folder,{"fit":128})
            weight.write_bytes(b"damaged")
            with self.assertRaises(ValueError):
                checkpoints(folder,key)

    def test_quality_metrics_and_serialized_logistic_scores(self):
        rows = [
            {"group":"Lung Opacity","gt":[[10,10,20,20]],
             "predictions":[[.6,0,10,10,20,20],[.4,0,11,10,20,20],[.03,0,80,80,8,8]]},
            {"group":"Normal","gt":[],"predictions":[[.2,0,30,30,25,10]]},
        ]
        cuts = [500,2000]
        x,y,pairs,stats = candidate_data(rows,cuts)
        self.assertTrue(viable(stats,{"tp":1,"fp":3,"small_gt":1},1.0))
        self.assertFalse(viable(stats,{"tp":2,"fp":3,"small_gt":1},1.0))
        model = fit_classifier(x,y)
        p = model.predict_proba(x)[:,1]
        verify_model_scores(model_json(model,FEATURES),x,p)
        result = classify(y,[values[0] for values in x])
        self.assertEqual(result["candidate_average_precision"],1.)
        policy = {"pilot_blend":.10,"entry_strict_gt":.10,"final_strict_gt":.05,"linear_iou_strict_gt":.50}
        report,hits = operating_metrics(pairs,None,cuts,policy,quality=False)
        self.assertEqual((report["small_recall"],report["background_fp"],len(hits)),(1.,1,1))
        rescored,_ = operating_metrics(pairs,p,cuts,policy,quality=True)
        self.assertEqual(rescored["tp"]+rescored["fn"],1)

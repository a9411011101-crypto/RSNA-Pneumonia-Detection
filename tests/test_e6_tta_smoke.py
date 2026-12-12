import unittest

from src.e6_tta import smoke_differences


class OriginalViewSmokeTest(unittest.TestCase):
    def test_order_count_and_numeric_diagnostics(self):
        a, b = [.2,0,3,4,10,10], [.3,0,35,40,10,10]

        def row(boxes, patient="synthetic"):
            return {"patientId":patient,"predictions":boxes}

        self.assertEqual(smoke_differences([row([a,b])],[row([a,b])]),[])
        changed, = smoke_differences([row([a,b])],[row([b,a])])
        self.assertEqual(changed["reordered_pairs"],2)
        self.assertEqual(changed["min_paired_iou"],1)
        missing, = smoke_differences([row([a])],[row([])])
        self.assertEqual(missing["actual_boxes"],0)
        delta, = smoke_differences([row([a])],[row([[.20002,*a[1:]]])])
        self.assertGreater(delta["paired_max_conf_delta"],1e-5)
        wrong, = smoke_differences([row([a])],[row([a],"other")])
        self.assertFalse(wrong["id_matches"])

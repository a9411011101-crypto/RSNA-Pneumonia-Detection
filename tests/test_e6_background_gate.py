import unittest
from results.E6.run_e5_background_gate import apply_gate


class BackgroundGateTest(unittest.TestCase):
    def test_fixed_gate_and_equal_count_control(self):
        rows=[{"patientId":"a"},{"patientId":"b"},{"patientId":"c"},{"patientId":"d"}]
        a=[[],[],[],[(0,[.2,0,0,1,1])]]
        tta=[[(0,[.4,0,0,1,1])],[(0,[.1,0,0,1,1])],[],[(0,[.2,0,0,1,1])]]
        gate,control,info=apply_gate(rows,a,tta,{"a":.2,"b":.8,"c":.1,"d":.1})
        self.assertEqual((info["trigger_images"],info["interventions"]),(2,1))
        self.assertFalse(gate[0]); self.assertTrue(gate[1])
        self.assertFalse(control[1]); self.assertTrue(control[0])
        self.assertEqual(gate[3],tta[3]); self.assertEqual(control[3],tta[3])

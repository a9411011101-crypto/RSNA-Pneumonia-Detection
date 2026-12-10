import unittest

from results.E6.run_p1 import select


class FixedP1Test(unittest.TestCase):
    def test_match_and_control_use_same_trigger_but_different_boxes(self):
        weak = [.1, 0, 20, 0, 10, 10]
        paired = [.2, 0, 20, 0, 10, 10]
        distractor = [.9, 0, 40, 0, 10, 10]
        base = [(0, [.3, 0, 0, 0, 10, 10])]
        self.assertEqual(select([weak], [paired,distractor],base), ((0,paired),(1,distractor)))
        weak[0] = .05
        self.assertEqual(select([weak], [paired,distractor],base), (None,None))

    def test_base_and_reciprocal_tie_exclusions(self):
        weak = [.08,0,0,0,10,10]
        first, second = [.2,0,0,0,10,10], [.9,0,0,0,10,10]
        self.assertEqual(select([weak], [first,second], []), ((0,first),(1,second)))
        self.assertEqual(select([weak], [first,second], [(0,first)]), (None,None))

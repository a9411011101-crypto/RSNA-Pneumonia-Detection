import unittest
from results.E6.run_p2 import select


class FixedP2Test(unittest.TestCase):
    def test_reciprocal_pair_and_confidence_control(self):
        donor = [.2, 0, 0, 0, 20, 20]
        other = [.9, 0, 40, 0, 20, 20]
        self.assertEqual(select([], [donor, other], [donor], []), ((0, donor), (1, other)))
        self.assertEqual(select([donor], [donor, other], [donor], []), (None, None))
        self.assertEqual(select([], [donor, other], [donor], [(0, donor)]), (None, None))

    def test_strict_support_and_area(self):
        donor = [.2, 0, 0, 0, 250, 250]
        self.assertEqual(select([], [donor], [donor], []), (None, None))
        donor = [.2, 0, 0, 0, 20, 20]
        self.assertEqual(select([], [donor], [[.10, *donor[1:]]], []), (None, None))

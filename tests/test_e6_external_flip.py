"""Verify that external TTA stages only canonical Validation members."""
import unittest

from results.E6.archive_e1_flip import validation_members


class FlipValidationMembersTest(unittest.TestCase):
    def test_canonical_validation_member_with_train_in_same_zip(self):
        members = {"images/train/t.png": 4, "images/val/v.png": 5}
        self.assertEqual(validation_members(["v"],{"v"},members),{"v":"images/val/v.png"})

    def test_train_prefix_cannot_substitute_for_validation(self):
        with self.assertRaisesRegex(ValueError,"images/val"):
            validation_members(["v"],{"v"},{"images/train/v.png":4})

    def test_duplicate_and_nonvalidation_ids_rejected(self):
        for ids in (["v","v"],["t"]):
            with self.assertRaisesRegex(ValueError,"outside formal Validation"):
                validation_members(ids,{"v"},{"images/val/v.png":5})

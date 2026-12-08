"""E5-D tests use artificial data and never score the real held-out split."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src import e5_holdout as h


class HoldoutTests(unittest.TestCase):
    def test_paired_denominators_and_equivalence(self):
        import numpy as np

        def row(i, group, ap, eligible):
            return dict(id=i, group=group, ap_sum=ap, eligible=eligible)

        baseline = [row("a", "positive", 1., True), row("b", "background", 0., False)]
        changed = [baseline[0], row("b", "background", 0., True)]
        inputs = {m: (changed if m == "F3" else baseline) for m in h.METHODS}
        differences = h.paired_draws(inputs, 8, 42, lambda **_: None)
        self.assertTrue(np.all(differences[:, 0] == 0))
        self.assertTrue(np.all(differences[:, 3:] == -.5))
        inputs["D1"] = list(reversed(baseline))
        with self.assertRaisesRegex(ValueError, "inventories"):
            h.paired_draws(inputs, 8, 42, lambda **_: None)

    def test_bootstrap_interruption_preserves_seed_stream(self):
        import numpy as np

        rows = [dict(id=str(i), group="positive", ap_sum=i/10, eligible=True) for i in range(4)]
        inputs = {m: [{**r, "ap_sum": r["ap_sum"]*(.9 if m == "F3" else 1)} for r in rows] for m in h.METHODS}
        expected = h.paired_draws(inputs, 10, 42, lambda **_: None)
        captured = {}

        def interrupt(data):
            captured.update(data)
            raise InterruptedError

        with patch.object(h, "BATCH", 3), self.assertRaises(InterruptedError):
            h.paired_draws(inputs, 10, 42, lambda **_: None, checkpoint=interrupt)
        actual = h.paired_draws(inputs, 10, 42, lambda **_: None,
                                state=captured["rng"], previous=captured["effects"])
        self.assertTrue(np.array_equal(expected, actual))

    def test_method_checkpoint_is_bound_to_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "D0.json"
            self.assertEqual(h.saved_or_run(path, "first", lambda: {"score": 1}), {"score": 1})
            self.assertEqual(h.saved_or_run(path, "first", self.fail), {"score": 1})
            with self.assertRaisesRegex(ValueError, "Invalid checkpoint"):
                h.saved_or_run(path, "changed", self.fail)

    def test_box_identity_and_s1_duplicate_policy(self):
        gt = [[0, 0, 1, 1]]
        kept = [(1, [.9, 0, 0, 0, 1, 1]), (7, [.2, 0, 0, 0, 1, 1]),
                (8, [.15, 0, 3, 3, 1, 1])]
        self.assertEqual(h.diagnose(kept, gt), ({0: 1}, {7, 8}, {7}, set()))
        self.assertEqual(h.diagnose(kept[2:], gt), ({}, {8}, set(), {0}))

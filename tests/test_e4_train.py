import unittest
from types import SimpleNamespace

from src.e4_train import advance, check_plan, compare_resume, epoch_lr
from src.e4_eval import paired_intervals


class E4TrainTests(unittest.TestCase):
    def test_paired_ap_uses_each_arms_eligible_denominator(self):
        box = [0, 0, 4, 4]
        positive = {"patientId": "p", "group": "positive", "gt": [box],
                    "predictions": [[.9, 0, *box]]}
        negative = {"patientId": "n", "group": "negative", "gt": [],
                    "predictions": [[.9, 0, *box]]}
        baseline = [positive, negative]
        clean = [positive, {**negative, "predictions": []}]
        results = paired_intervals({"E1": baseline, "E4-R": baseline, "E4-H": clean}, draws=10)
        self.assertEqual(results["E4-H_minus_E4-R"], {"delta": .5, "ci95": [.5, .5]})
        with self.assertRaisesRegex(ValueError, "IDs"):
            paired_intervals({"E1": baseline, "E4-R": baseline, "E4-H": clean[:1]}, draws=10)

    def test_real_optimizer_uses_full_epoch_then_next_batch(self):
        import torch

        budget = {"batch": 1, "epochs": 5, "lrf": .01, "learning_rate": .0002, "seed": 42}
        plan = [[f"{epoch}-{index}" for index in range(256)] for epoch in range(5)]
        model = torch.nn.Linear(1, 1, bias=False)
        trainer = SimpleNamespace(model=lambda batch: (model(torch.ones(1, 1)).square().sum(), None),
                                  preprocess_batch=lambda batch: batch)
        optimizer = torch.optim.AdamW(model.parameters(), lr=.0002)
        scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lambda epoch: epoch_lr(budget, epoch))

        class Loader:
            dataset = SimpleNamespace(transforms=SimpleNamespace(transforms=[]))

            def __len__(self):
                return 256

            def __iter__(self):
                return ({"im_file": [name + ".png"]} for name in plan[trainer.epoch])

        state = trainer, optimizer, scheduler, Loader()
        first = advance(state, plan, budget, 0, 256)
        self.assertEqual(len(first["batch_trace"]), 256)
        self.assertEqual(scheduler.last_epoch, 1)
        second = advance(state, plan, budget, 256, 257)
        self.assertEqual((second["epoch"], second["batch"], second["global_step"]), (1, 0, 257))
        self.assertAlmostEqual(second["lr"][0], .0001604)
        self.assertEqual(int(next(iter(optimizer.state.values()))["step"]), 257)
        with self.assertRaisesRegex(ValueError, "complete epoch"):
            advance(state, plan, budget, 257, 258)

        # Run a separate uninterrupted five-epoch budget through the same loop.
        trainer.model = lambda batch: (model(torch.ones(1, 1)).square().sum(), None)
        optimizer = torch.optim.AdamW(model.parameters(), lr=.0002)
        scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lambda epoch: epoch_lr(budget, epoch))
        state = trainer, optimizer, scheduler, Loader()
        for epoch in range(5):
            result = advance(state, plan, budget, epoch * 256, (epoch + 1) * 256)
            self.assertEqual(len(result["batch_trace"]), 256)
            self.assertEqual(result["global_step"], (epoch + 1) * 256)
        self.assertEqual(int(next(iter(optimizer.state.values()))["step"]), 1280)

    def test_resume_evidence_distinguishes_exact_tolerant_and_execution_only(self):
        import torch

        trace = {"epoch": 1, "batch": 0, "global_step": 257, "lr": [.0001604],
                 "patient_batch_sha256": "synthetic", "loss": 1.0}
        ref = dict.fromkeys(("python", "numpy", "cpu", "cuda", "next_position", "scheduler", "plan_sha"), 0)
        ref.update(trace=trace, model={"p": torch.tensor([1.0])}, optimizer={})
        self.assertEqual(compare_resume(ref, ref)["classification"], "exact-state")
        almost = {**ref, "model": {"p": torch.tensor([1.000001])}}
        self.assertEqual(compare_resume(ref, almost)["classification"], "within-tolerance")
        self.assertEqual(compare_resume(ref, {**almost, "cpu": 1})["classification"], "execution-only")

    def test_sampler_rejects_changed_hard_subset(self):
        pool = {"a": "Lung Opacity", "b": "Normal", "c": "Normal"}
        budget = {"epochs": 2, "quota": {"Lung Opacity": 1, "Normal": 1}}
        plans = {"E4-R": [["a", "c"], ["a", "b"]], "E4-H": [["a", "b"], ["a", "b"]]}
        check_plan(plans, pool, budget)
        plans["E4-H"][1] = ["a", "c"]
        with self.assertRaisesRegex(ValueError, "fixed"):
            check_plan(plans, pool, budget)

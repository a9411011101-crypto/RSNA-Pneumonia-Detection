"""Bounded E4 Colab diagnostics. No formal mining or training mode."""
import argparse
import json
import os
import random
from collections import Counter
from pathlib import Path
from time import perf_counter

from .analysis import GROUPS, publish_receipt, read_json, verified_receipt
from .dataset import atomic_output, sha256, stage_cache, write_json
from .e1 import REPO, verify_evaluation_runtime
from .e4 import mine_pool, ranking, sampling_plan, trainer_type, verified_inputs
from .progress import run_log, stage

BATCH = 32
QUOTA = dict(zip(GROUPS, (16, 8, 8)))


def bounded_pool(pool):
    for group, quota in read_json(REPO / "configs/E4.json")["training"]["quota"].items():
        if sum(value == group for value in pool.values()) < quota:
            raise ValueError(f"Formal training quota unavailable: {group}")
    return {key: group for group in GROUPS for key in
            sorted(k for k in pool if pool[k] == group)[:32]}


def verify_smoke(root):
    required = {"summary.json", "plan.json", "mining/mining_manifest.json",
                "mining/hardness.json", "mining/predictions.jsonl", "mining/predictions_manifest.json",
                *(f"{arm}/{name}" for arm in ("E4-R", "E4-H")
                  for name in ("boundary.pt", "checkpoint_manifest.json"))}
    if not verified_receipt(root, "smoke_manifest.json"):
        raise ValueError("Smoke evidence absent or invalid")
    if not required <= set(read_json(root / "smoke_manifest.json")["files"]):
        raise ValueError("Smoke manifest omits required evidence")
    summary = read_json(root / "summary.json")
    if (summary["run_id"] != root.name or summary["scope"] != "smoke-only"
            or set(summary["arms"]) != {"E4-R", "E4-H"}
            or any(not arm["resume_exact"] or arm["updates"] != 3 for arm in summary["arms"].values())):
        raise ValueError("Smoke summary does not demonstrate both arms and replay")
    return summary


def snapshot(model, optimizer, scheduler, updates, plan_sha):
    import numpy as np
    import torch

    return {"model": model.state_dict(), "optimizer": optimizer.state_dict(),
            "scheduler": scheduler.state_dict(), "updates": updates, "plan_sha": plan_sha,
            "python": random.getstate(), "numpy": np.random.get_state(),
            "cpu": torch.get_rng_state(), "cuda": torch.cuda.get_rng_state()}


def restore(state, model, optimizer, scheduler, plan_sha):
    import numpy as np
    import torch

    if state["updates"] != 1 or state["plan_sha"] != plan_sha:
        raise ValueError("Checkpoint is not the expected epoch boundary")
    model.load_state_dict(state["model"])
    optimizer.load_state_dict(state["optimizer"])
    scheduler.load_state_dict(state["scheduler"])
    random.setstate(state["python"])
    np.random.set_state(state["numpy"])
    torch.set_rng_state(state["cpu"])
    torch.cuda.set_rng_state(state["cuda"])


def cpu_state(value):
    import torch

    if isinstance(value, torch.Tensor):
        return value.detach().to("cpu", copy=True)
    if isinstance(value, dict):
        return {key: cpu_state(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(cpu_state(item) for item in value)
    return value


def compare_states(left, right):
    import numpy as np
    import torch

    if isinstance(left, torch.Tensor):
        return torch.equal(left, right)
    if isinstance(left, np.ndarray):
        return np.array_equal(left, right)
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(compare_states(v, right[k]) for k, v in left.items())
    if isinstance(left, (tuple, list)):
        return len(left) == len(right) and all(compare_states(a, b) for a, b in zip(left, right))
    return left == right


def load_smoke_model(weight):
    from ultralytics import YOLO
    from ultralytics.nn.tasks import DetectionModel

    initial = YOLO(str(weight)).model
    # Rebuild to clear checkpoint inference caches and freeze flags.
    model = DetectionModel(initial.yaml, nc=1, verbose=False)
    model.load(initial)
    return model.cuda().float().train()


def smoke_arm(folder, weight, yaml, plan, pool):
    import numpy as np
    import torch
    from ultralytics.cfg import get_cfg

    report = read_json(REPO / "results/E1/report-manifest.json")
    train = report["training"]
    seed = 42
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.cuda.reset_peak_memory_stats()
    start = perf_counter()
    args = get_cfg(overrides={**train, "epochs": 2, "imgsz": 512, "workers": 0,
                              "lr0": .0002, "nbs": 32, "amp": False, "warmup_epochs": 0})
    cls = trainer_type(plan, set(pool), BATCH)
    plan_sha = sha256(folder.parent / "plan.json")

    def fresh():
        trainer = cls.__new__(cls)
        model = load_smoke_model(weight)
        trainer.model, trainer.args = model, args
        trainer.device = torch.device("cuda:0")
        trainer.data = {"names": {0: "opacity"}, "nc": 1, "channels": 3}
        model.args = args
        optimizer = trainer.build_optimizer(model, name="AdamW", lr=.0002,
                                            momentum=args.momentum, decay=args.weight_decay)
        scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lambda epoch: 1 - .99 * epoch / 2)
        loader = trainer.get_dataloader(str(yaml.parent / "images/train"), BATCH, -1)
        return trainer, optimizer, scheduler, loader

    def update(state, epoch):
        started = perf_counter()
        trainer, opt, scheduler, loader = state
        trainer.epoch = epoch
        # Albumentations Compose owns independent RNGs. Bind them to this epoch.
        for transform in loader.dataset.transforms.transforms:
            wrapped = getattr(transform, "transform", None)
            if hasattr(wrapped, "set_random_seed"):
                wrapped.set_random_seed(seed + epoch)
        batch, = loader
        actual = [Path(path).stem for path in batch["im_file"]]
        groups = Counter(pool[key] for key in actual)
        if actual != plan[epoch] or groups != QUOTA:
            raise ValueError("Smoke batch does not follow its frozen plan")
        opt.zero_grad(set_to_none=True)
        before = opt.param_groups[0]["lr"]
        loss, _ = trainer.model(trainer.preprocess_batch(batch))
        if not torch.isfinite(loss):
            raise ValueError("Non-finite smoke loss")
        loss.backward()
        steps = []
        with opt.register_step_post_hook(lambda *_: steps.append(1)):
            opt.step()
        if len(steps) != 1:
            raise ValueError("Expected one optimizer update")
        scheduler.step()
        torch.cuda.synchronize()
        return {"loss": float(loss.detach()), "lr": before, "next_lr": opt.param_groups[0]["lr"],
                "updates": len(steps), "group_counts": dict(groups), "seconds": perf_counter() - started}

    original = fresh()
    first = update(original, 0)
    checkpoint = folder / "boundary.pt"
    folder.mkdir()
    with atomic_output(checkpoint) as pending:
        torch.save(snapshot(original[0].model, *original[1:3], 1, plan_sha), pending)
    publish_receipt(folder, "checkpoint_manifest.json", [checkpoint], {"plan_sha": plan_sha})
    second = update(original, 1)
    reference = cpu_state(snapshot(original[0].model, *original[1:3], 2, plan_sha))
    del original
    restarted = fresh()
    if not verified_receipt(folder, "checkpoint_manifest.json", {"plan_sha": plan_sha}, ["boundary.pt"]):
        raise ValueError("Failed to verify boundary checkpoint")
    restore(torch.load(checkpoint, map_location="cpu", weights_only=False),
            restarted[0].model, *restarted[1:3], plan_sha)
    replay = update(restarted, 1)
    if ({k: v for k, v in second.items() if k != "seconds"} !=
            {k: v for k, v in replay.items() if k != "seconds"} or
            not compare_states(reference, cpu_state(snapshot(restarted[0].model, *restarted[1:3], 2, plan_sha)))):
        raise ValueError("Replay did not exactly reproduce uninterrupted update and training state")
    return {"updates": 3, "updates_uninterrupted": 2, "updates_replayed": 1,
            "epochs": [first, second], "resume_exact": True, "seconds": perf_counter()-start,
            "rough_training_only_seconds_at_1280_updates": second["seconds"] * 1280,
            "peak_allocated_bytes": torch.cuda.max_memory_allocated(), "checkpoint_bytes": checkpoint.stat().st_size}


def run(project, work, run_id, mode):
    if (not run_id.startswith("smoke-") or not run_id.removeprefix("smoke-")
            or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in run_id)):
        raise ValueError("Use a dedicated smoke-<id> with lowercase letters, digits and hyphens")
    root = (project / "E4/smoke" / run_id).resolve()
    if root.is_relative_to(REPO) or not root.is_relative_to(project.resolve()):
        raise ValueError("Use a private project outside the repository")
    if mode == "verify":
        print(json.dumps(verify_smoke(root), indent=2))
        return
    if not work.resolve().is_relative_to(Path("/content")) or work.resolve().is_relative_to(Path("/content/drive")):
        raise ValueError("Use Colab SSD storage under /content outside Drive")
    os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    import torch

    if not torch.cuda.is_available():
        raise ValueError("Select a Colab GPU runtime")
    with stage("Source verification"):
        pool, weight, archive, sidecar, split, provenance = verified_inputs(project)
        small = bounded_pool(pool)
        counts = Counter(pool.values())
        verify_evaluation_runtime()
        yaml = stage_cache(archive, sidecar, split, work / "dataset")
        for key, group in pool.items():
            label = yaml.parent / "labels/train" / f"{key}.txt"
            if bool(label.read_bytes().strip()) != (group == GROUPS[0]):
                raise ValueError("SSD training label presence differs from verified class")
        print("Verified training counts:", dict(counts))
    if mode == "preflight":
        return
    provenance = {**provenance, "implementation_sha256": {
        name: sha256(REPO / name) for name in ("src/e4.py", "src/e4_smoke.py", "configs/E4.json", "requirements.txt")
    }}
    root.mkdir(parents=True, exist_ok=False)
    with run_log(root / "logs"):
        start = perf_counter()
        mining = root / "mining"
        with stage("Mining Smoke", "64 fixed training negatives"):
            mine_pool(small, weight, yaml, mining, {**provenance, "scope": "smoke-only"})
            ranked = read_json(mining / "hardness.json")
            rows = [json.loads(line) for line in (mining / "predictions.jsonl").read_text(encoding="utf8").splitlines()]
            if ranking(small, list(reversed(rows))) != ranked:
                raise ValueError("Smoke ranking does not reproduce from saved predictions")
        seconds = perf_counter() - start
        budget = {"quota": QUOTA, "epochs": 2, "batch": BATCH, "seed": 42}
        plans = sampling_plan(small, ranked, budget)
        write_json(root / "plan.json", plans)
        arms = {}
        for arm, plan in plans.items():
            with stage("Training Smoke", arm):
                arms[arm] = smoke_arm(root / arm, weight, yaml, plan, pool)
        counts_fp = {group: sum(r["has_fp"] for r in ranked if r["group"] == group) for group in GROUPS[1:]}
        write_json(root / "summary.json", {"run_id": run_id, "scope": "smoke-only",
                   "gpu": torch.cuda.get_device_name(0), "training_counts": dict(counts),
                   "mining_count_per_negative_group": 32, "mining_fp_images": counts_fp,
                   "mining_fp_boxes": {group: sum(r["boxes"] for r in ranked if r["group"] == group)
                                       for group in GROUPS[1:]},
                   "mining_seconds": seconds, "arms": arms})
        files = [p for p in root.rglob("*") if p.is_file() and "logs" not in p.relative_to(root).parts]
        publish_receipt(root, "smoke_manifest.json", files, provenance)
        print(json.dumps(verify_smoke(root), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("preflight", "smoke", "verify"))
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--work", default=Path("/content/rsna_e4_smoke"), type=Path)
    parser.add_argument("--run-id", default="smoke-e4-v1")
    args = parser.parse_args()
    run(args.project, args.work, args.run_id, args.mode)

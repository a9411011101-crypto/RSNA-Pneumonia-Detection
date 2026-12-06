"""E4 fixed-budget trainer and bounded cross-runtime acceptance."""
import argparse
import hashlib
import json
import math
import os
import platform
import random
from pathlib import Path
from time import perf_counter

from .analysis import publish_receipt, read_json, verified_receipt
from .dataset import atomic_output, sha256, stage_cache, write_json
from .e1 import REPO, verify_evaluation_runtime
from .e4 import formal_inputs, mining_root, planned_updates, sampling_plan, trainer_type, verify_mining
from .e4_smoke import compare_states, cpu_state, load_smoke_model, snapshot

ARMS = ("E4-R", "E4-H")


def epoch_lr(budget, epoch):
    return 1 - (1 - budget["lrf"]) * epoch / budget["epochs"]


def position(updates, batches):
    return divmod(updates, batches)


def patient_digest(ids):
    return hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest()


def check_plan(plans, pool, budget):
    if set(plans) != set(ARMS) or any(len(plan) != budget["epochs"] for plan in plans.values()):
        raise ValueError("Plan must contain both complete arms")
    positives = "Lung Opacity"
    from collections import Counter

    fixed = None
    for left, right in zip(*(plans[arm] for arm in ARMS), strict=True):
        for ids in (left, right):
            if len(set(ids)) != len(ids) or Counter(pool[key] for key in ids) != budget["quota"]:
                raise ValueError("Invalid epoch membership or exposure quota")
        if any(pool[a] != pool[b] or (pool[a] == positives and a != b)
               for a, b in zip(left, right, strict=True)):
            raise ValueError("Arms differ in positive exposure or class positions")
        hard = {key for key in right if pool[key] != positives}
        if fixed is not None and fixed != hard:
            raise ValueError("Hard negatives must be fixed across epochs")
        fixed = hard


def seed_epoch(seed, epoch, transforms):
    import numpy as np
    import torch

    value = seed + epoch
    random.seed(value)
    np.random.seed(value)
    torch.manual_seed(value)
    for transform in transforms:
        wrapped = getattr(transform, "transform", None)
        if hasattr(wrapped, "set_random_seed"):
            wrapped.set_random_seed(value)


def session(weight, yaml, plan, pool, budget):
    import torch
    from ultralytics.cfg import get_cfg

    seed_epoch(budget["seed"], 0, ())
    cfg = read_json(REPO / "results/E1/report-manifest.json")["training"]
    args = get_cfg(overrides={**cfg, "epochs": budget["epochs"], "lr0": budget["learning_rate"],
                              "lrf": budget["lrf"], "batch": budget["batch"], "workers": 0,
                              "nbs": budget["nbs"], "amp": False, "warmup_epochs": 0, "mosaic": 0.})
    cls = trainer_type(plan, set(pool), budget["batch"])
    trainer = cls.__new__(cls)
    trainer.model = load_smoke_model(weight)
    trainer.device = torch.device("cuda:0")
    trainer.args = trainer.model.args = args
    trainer.data = {"names": {0: "opacity"}, "nc": 1, "channels": 3}
    optimizer = trainer.build_optimizer(trainer.model, name="AdamW", lr=args.lr0,
                                        momentum=args.momentum, decay=args.weight_decay)
    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lambda epoch: epoch_lr(budget, epoch))
    loader = trainer.get_dataloader(str(yaml.parent / "images/train"), budget["batch"], -1)
    return trainer, optimizer, scheduler, loader


def advance(state, plan, budget, updates, stop):
    import torch

    trainer, optimizer, scheduler, loader = state
    batches = len(loader)
    if batches != 256 or position(updates, batches)[1]:
        raise ValueError("Resume requires a verified complete epoch and 256 batches per epoch")
    if scheduler.last_epoch != position(updates, batches)[0]:
        raise ValueError("Scheduler epoch differs from optimizer progress")
    last = None
    actual_steps = []
    traces = []
    started = perf_counter()
    with optimizer.register_step_post_hook(lambda *_: actual_steps.append(1)):
        while updates < stop:
            epoch, _ = position(updates, batches)
            trainer.epoch = epoch
            seed_epoch(budget["seed"], epoch, loader.dataset.transforms.transforms)
            for index, batch in enumerate(loader):
                ids = [Path(file).stem for file in batch["im_file"]]
                if ids != plan[epoch][index * budget["batch"]:(index + 1) * budget["batch"]]:
                    raise ValueError("Actual batch differs from recorded sampler order")
                rates = [group["lr"] for group in optimizer.param_groups]
                if not all(math.isclose(rate, budget["learning_rate"] * epoch_lr(budget, epoch))
                           for rate in rates):
                    raise ValueError("Unexpected effective learning rate")
                optimizer.zero_grad(set_to_none=True)
                loss, _ = trainer.model(trainer.preprocess_batch(batch))
                if not torch.isfinite(loss):
                    raise ValueError("Non-finite training loss")
                loss.backward()
                before = len(actual_steps)
                optimizer.step()
                if len(actual_steps) != before + 1:
                    raise ValueError("Optimizer did not update exactly once")
                updates += 1
                last = {"epoch": epoch, "batch": index, "global_step": updates, "lr": rates,
                        "patient_batch_sha256": patient_digest(ids), "loss": float(loss.detach())}
                traces.append(last)
                if updates % batches == 0:
                    scheduler.step()
                if updates == stop:
                    return {**last, "batch_trace": traces, "seconds": perf_counter()-started,
                            "peak_allocated_bytes": torch.cuda.max_memory_allocated() if torch.cuda.is_available() else None}
            if updates % batches:
                raise ValueError("Trainer did not consume a complete epoch")
    raise ValueError("No updates requested")


def save(root, name, state, trace, protocol):
    import torch

    root.mkdir(parents=True, exist_ok=True)
    checkpoint = root / f"{name}.pt"
    receipt = root / f"{name}.json"
    if checkpoint.exists() and not receipt.exists():
        from uuid import uuid4

        checkpoint.rename(root / f"{name}.uncommitted-{uuid4().hex}.pt")
    if checkpoint.exists() or receipt.exists():
        raise FileExistsError(f"Preserve existing checkpoint: {name}")
    trainer, optimizer, scheduler, _ = state
    step = trace["global_step"]
    data = snapshot(trainer.model, optimizer, scheduler, step, protocol["plan_sha256"])
    data["trace"] = trace
    data["next_position"] = position(step, 256)
    with atomic_output(checkpoint) as pending:
        torch.save(cpu_state(data), pending)
    publish_receipt(root, receipt.name, [checkpoint], protocol)


def load(root, name, protocol):
    import torch

    if not verified_receipt(root, f"{name}.json", protocol, [f"{name}.pt"]):
        raise ValueError(f"Invalid private checkpoint receipt: {name}")
    data = torch.load(root / f"{name}.pt", map_location="cpu", weights_only=False)
    if data["plan_sha"] != protocol["plan_sha256"] or tuple(data["next_position"]) != position(data["updates"], 256):
        raise ValueError("Checkpoint plan or sampler position differs")
    if data["trace"]["global_step"] != data["updates"]:
        raise ValueError("Checkpoint trace differs from update count")
    return data


def restore_boundary(data, state):
    import numpy as np
    import torch

    trainer, optimizer, scheduler, _ = state
    if position(data["updates"], 256)[1]:
        raise ValueError("Checkpoint is not an epoch boundary")
    trainer.model.load_state_dict(data["model"])
    optimizer.load_state_dict(data["optimizer"])
    scheduler.load_state_dict(data["scheduler"])
    random.setstate(data["python"])
    np.random.set_state(data["numpy"])
    torch.set_rng_state(data["cpu"])
    torch.cuda.set_rng_state(data["cuda"])
    restored = cpu_state(snapshot(trainer.model, optimizer, scheduler, data["updates"], data["plan_sha"]))
    if not compare_states({key: data[key] for key in restored}, restored):
        raise ValueError("Loaded boundary state differs from checkpoint")


def compare_resume(reference, replay):
    import torch

    def close(left, right):
        if isinstance(left, torch.Tensor):
            if not isinstance(right, torch.Tensor) or left.shape != right.shape or left.dtype != right.dtype:
                return False
            return bool(torch.allclose(left, right, rtol=1e-5, atol=1e-6)) if left.is_floating_point() else torch.equal(left, right)
        if isinstance(left, dict):
            return left.keys() == right.keys() and all(close(value, right[key]) for key, value in left.items())
        if isinstance(left, (tuple, list)):
            return len(left) == len(right) and all(close(a, b) for a, b in zip(left, right))
        if isinstance(left, float):
            return math.isclose(left, right, rel_tol=1e-5, abs_tol=1e-6)
        return compare_states(left, right)

    identity = ("epoch", "batch", "global_step", "lr", "patient_batch_sha256")
    checks = {"batch_step_lr": all(reference["trace"][key] == replay["trace"][key] for key in identity),
              "rng_sampler_scheduler": all(compare_states(reference[key], replay[key]) for key in
                                          ("python", "numpy", "cpu", "cuda", "next_position", "scheduler", "plan_sha"))}
    numerical = ("model", "optimizer")
    exact = (all(checks.values()) and all(compare_states(reference[key], replay[key]) for key in numerical)
             and reference["trace"]["loss"] == replay["trace"]["loss"])
    tolerant = (all(checks.values()) and all(close(reference[key], replay[key]) for key in numerical)
                and close(reference["trace"]["loss"], replay["trace"]["loss"]))
    return {**checks, "classification": "exact-state" if exact else "within-tolerance" if tolerant else "execution-only",
            "model_within_tolerance": close(reference["model"], replay["model"]),
            "optimizer_within_tolerance": close(reference["optimizer"], replay["optimizer"]),
            "reference_trace": reference["trace"], "resumed_trace": replay["trace"]}


def verify_formal(root, protocol, plan):
    traces = []
    for epoch in range(5):
        data = load(root, f"epoch-{epoch + 1}", protocol)
        trace = data["trace"]
        batches = trace["batch_trace"]
        if (data["updates"] != 256 * (epoch + 1) or len(batches) != 256
                or data["scheduler"]["last_epoch"] != epoch + 1):
            raise ValueError("Incomplete formal epoch checkpoint")
        for index, batch in enumerate(batches):
            ids = plan[epoch][index * 32:(index + 1) * 32]
            if ((batch["epoch"], batch["batch"], batch["global_step"]) !=
                    (epoch, index, epoch * 256 + index + 1)
                    or batch["patient_batch_sha256"] != patient_digest(ids)
                    or not batch["lr"]
                    or not all(math.isclose(v, .0002 * epoch_lr(protocol["budget"], epoch)) for v in batch["lr"])
                    or not math.isfinite(batch["loss"])):
                raise ValueError("Invalid formal batch trace")
        traces.append(trace)
    return {"updates": 1280, "training_seconds": sum(t["seconds"] for t in traces),
            "peak_allocated_bytes": max(t["peak_allocated_bytes"] for t in traces)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("preflight", "train", "resume", "verify"))
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--arm", choices=ARMS, required=True)
    parser.add_argument("--mining-id", default="hnm-e4-v1")
    parser.add_argument("--work", type=Path, default=Path("/content/rsna_e4_smoke"))
    parser.add_argument("--formal", action="store_true")
    parser.add_argument("--authorize-formal", action="store_true")
    args = parser.parse_args()
    if args.formal != args.authorize_formal:
        parser.error("Formal five-epoch mode requires both explicit flags")
    prefix = "formal-" if args.formal else "accept-"
    if not args.run_id.startswith(prefix) or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in args.run_id):
        parser.error(f"Use a dedicated {prefix} run ID")
    private = (args.project / "E4/training" / args.run_id / args.arm)
    root = private.resolve()
    if root.is_relative_to(REPO) or not root.is_relative_to(args.project.resolve()) or root != private.absolute():
        parser.error("Use private, external, non-aliased E4 storage")
    if args.mode == "verify":
        protocol = read_json(root / "protocol.json")
        if protocol["formal"] != args.formal or protocol["arm"] != args.arm or protocol["run_id"] != args.run_id:
            raise ValueError("Training receipt belongs to a different run")
        if args.formal:
            plans = read_json(root / "private_plan.json")
            if patient_digest(plans) != protocol["plan_sha256"]:
                raise ValueError("Private plan digest differs")
            print(json.dumps(verify_formal(root, protocol, plans[args.arm]), indent=2))
        else:
            reference = load(root, "reference", protocol)
            replay = load(root, "replay", protocol)
            if reference["updates"] != 257 or replay["updates"] != 257:
                raise ValueError("Acceptance must compare the first update of epoch two")
            result = compare_resume(reference, replay)
            print(json.dumps(result, indent=2))
            if result["classification"] == "execution-only":
                raise ValueError("Cross-runtime numerical acceptance failed; inspect reported comparisons")
        return
    work = args.work.resolve()
    if not work.is_relative_to(Path("/content")) or work.is_relative_to(Path("/content/drive")):
        parser.error("Use local Colab SSD under /content")
    os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    import torch
    import torchvision
    from importlib.metadata import version

    verify_evaluation_runtime()
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32 = torch.backends.cudnn.allow_tf32 = False
    pool, weight, archive, sidecar, split, source = formal_inputs(args.project)
    mining = mining_root(args.project, args.mining_id)
    verify_mining(mining, pool, source)
    budget = read_json(REPO / "configs/E4.json")["training"]
    if planned_updates(budget) != 1280:
        raise ValueError("Budget differs from approved configuration")
    plans = sampling_plan(pool, read_json(mining / "hardness.json"), budget)
    check_plan(plans, pool, budget)
    plan = plans[args.arm]
    protocol = {"arm": args.arm, "run_id": args.run_id, "formal": args.formal, "source": source,
                "plan_sha256": patient_digest(plans), "budget": budget,
                "config_sha256": sha256(REPO / "configs/E4.json"),
                "mining_manifest_sha256": sha256(mining / "mining_manifest.json"),
                "code": {name: sha256(REPO / name) for name in
                         ("src/e4_train.py", "src/e4.py", "src/e4_smoke.py", "requirements.txt")},
                "runtime": {"python": platform.python_version(), "torch": str(torch.__version__),
                            "numpy": version("numpy"), "albumentations": version("albumentations"),
                            "ultralytics": version("ultralytics"), "torchvision": torchvision.__version__,
                            "cuda": torch.version.cuda, "gpu": torch.cuda.get_device_name(0)}}
    if args.mode == "preflight":
        import shutil
        free = shutil.disk_usage(args.project).free
        print(json.dumps({"planned_updates": 1280, "training_images": len(pool),
                          "reported_free_bytes": free, "teacher_sha256": sha256(weight)}))
        return
    if args.mode == "train":
        root.mkdir(parents=True, exist_ok=False)
        write_json(root / "protocol.json", protocol)
        write_json(root / "private_plan.json", plans)
    elif read_json(root / "protocol.json") != protocol or patient_digest(read_json(root / "private_plan.json")) != protocol["plan_sha256"]:
        raise ValueError("Resume source, plan, runtime or configuration changed")
    yaml = stage_cache(archive, sidecar, split, work / "dataset")
    started = perf_counter()
    torch.cuda.reset_peak_memory_stats()
    state = session(weight, yaml, plan, pool, budget)
    updates = 0
    if args.mode == "resume":
        committed = [e for e in range(1, (5 if args.formal else 1) + 1)
                     if (root / f"epoch-{e}.json").exists()]
        if not committed:
            raise ValueError("No completed epoch checkpoint")
        if committed != list(range(1, committed[-1] + 1)):
            raise ValueError("Committed epoch history has a gap")
        for epoch in committed:
            data = load(root, f"epoch-{epoch}", protocol)
            if data["updates"] != epoch * 256:
                raise ValueError("Checkpoint epoch differs from file name")
        updates = data["updates"]
        restore_boundary(data, state)
    if args.formal or args.mode == "train":
        for end in range(updates + 256, (1280 if args.formal else 256) + 1, 256):
            trace = advance(state, plan, budget, updates, end)
            save(root, f"epoch-{end // 256}", state, trace, protocol)
            updates = end
            print(json.dumps(trace), flush=True)
    if not args.formal:
        trace = advance(state, plan, budget, updates, 257)
        save(root, "reference" if args.mode == "train" else "replay", state, trace, protocol)
        print(json.dumps(trace), flush=True)
    print(json.dumps({"seconds": perf_counter() - started, "peak_allocated": torch.cuda.max_memory_allocated()}))


if __name__ == "__main__":
    main()

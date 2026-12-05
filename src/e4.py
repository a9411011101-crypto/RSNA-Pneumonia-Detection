"""E4 private mining and matched sampling primitives. No training entry point."""
import hashlib
import json
import math
import random
from pathlib import Path

from .analysis import GROUPS, prediction_evidence, publish_receipt, read_csv, read_json, verified_receipt
from .dataset import inspect_cache, sha256, stage_cache, write_json
from .e1 import REPO, cache_paths, layout, verified_split
from .e2 import check_e1_cache, receipt_file
from .e3 import operation
from .rsna_ap import IOU_THRESHOLDS, score

MINING = {"imgsz": 512, "conf": .10, "iou": .70, "max_det": 300}


def evaluate_predictions(rows, policy):
    if (policy["protocol"] != "e4-evaluation-v1"
            or tuple(policy["rsna_iou_thresholds_strictly_above"]) != IOU_THRESHOLDS
            or policy["diagnostic_match_iou_minimum_inclusive"] != .50):
        raise ValueError("Unsupported frozen E4 protocol")
    primary = policy["primary_confidence_strictly_above"]
    floor = policy["saved_candidate_floor"]
    secondary = policy["secondary_confidence_strictly_above"]
    metrics = operation(rows, primary, floor=floor, nms_iou=policy["nms_iou"])
    return {"primary_rsna": score(rows, primary), "secondary_rsna": score(rows, secondary),
            "diagnostics": metrics, "recall_meets_floor":
                metrics["recall"] >= policy["diagnostic_box_recall_floor"]}


def training_pool(split, groups):
    if groups["train"] & groups["val"]:
        raise ValueError("Training and evaluation IDs overlap")
    rows = read_csv(split / "train_split.csv")
    result = {row["patientId"]: row["class"] for row in rows}
    if len(result) != len(rows) or result.keys() != groups["train"]:
        raise ValueError("Invalid training inventory")
    if any(row["class"] not in GROUPS or row["Target"] != str(int(row["class"] == GROUPS[0])) for row in rows):
        raise ValueError("Classification and detection targets disagree")
    return result


def ranking(pool, rows):
    negatives = {key for key, group in pool.items() if group in GROUPS[1:]}
    if len(rows) != len(negatives) or {row["patientId"] for row in rows} != negatives:
        raise ValueError("Mining predictions must cover exactly the training negatives")
    records = []
    for row in rows:
        key = row["patientId"]
        if row["gt"] or row["group"] != pool[key]:
            raise ValueError("Mining row is not a verified training negative")
        scores = [box[0] for box in row["predictions"]]
        if len(scores) > MINING["max_det"] or any(not MINING["conf"] < s <= 1 for s in scores):
            raise ValueError("Predictions outside the fixed mining policy")
        records.append({"patientId": key, "group": pool[key], "has_fp": bool(scores),
                        "boxes": len(scores), "max_confidence": max(scores, default=0),
                        "mean_confidence": math.fsum(scores) / len(scores) if scores else 0})
    return sorted(records, key=lambda r: (-r["max_confidence"], -r["boxes"],
                                          -r["mean_confidence"], r["patientId"]))


def sampling_plan(pool, ranked, budget):
    quota = budget["quota"]
    if set(quota) != set(GROUPS) or min(quota.values()) <= 0 or sum(quota.values()) % budget["batch"]:
        raise ValueError("Use positive quotas and full, matched batches")
    members = {group: sorted(key for key, value in pool.items() if value == group) for group in GROUPS}
    hard = {group: [r["patientId"] for r in ranked if r["group"] == group] for group in GROUPS[1:]}
    for group, ids in hard.items():
        if len(ids) != len(members[group]) or set(ids) != set(members[group]):
            raise ValueError("Ranking must contain each training negative exactly once per class")
    if any(len(members[group]) < quota[group] for group in GROUPS):
        raise ValueError("Training group cannot fill fixed quota without replacement")
    plans = {"E4-R": [], "E4-H": []}
    for epoch in range(budget["epochs"]):
        rng = random.Random(f"E4:{budget['seed']}:{epoch}")
        positives = rng.sample(members[GROUPS[0]], quota[GROUPS[0]])
        slots = [group for group in GROUPS for _ in range(quota[group])]
        rng.shuffle(slots)
        for arm in plans:
            indices = {GROUPS[0]: iter(positives)}
            for group in GROUPS[1:]:
                subset = (rng.sample(members[group], quota[group]) if arm == "E4-R"
                          else rng.sample(hard[group][:quota[group]], quota[group]))
                indices[group] = iter(subset)
            plans[arm].append([next(indices[group]) for group in slots])
    return plans


def planned_updates(budget):
    if (budget["amp"] or budget["warmup_epochs"] != 0 or budget["nbs"] != budget["batch"]
            or sum(budget["quota"].values()) % budget["batch"]):
        raise ValueError("Fixed updates require full batches, no AMP skips or warmup, and nbs=batch")
    return budget["epochs"] * (sum(budget["quota"].values()) // budget["batch"])


def save_sampling_plan(mining, output, pool, budget):
    if output.resolve().is_relative_to(REPO) and not output.resolve().is_relative_to(REPO / "_inbox"):
        raise ValueError("Keep sampling plans in private storage")
    files = ["hardness.json", "predictions.jsonl", "predictions_manifest.json"]
    if not verified_receipt(mining, "mining_manifest.json", required=files):
        raise ValueError("Invalid private mining receipt")
    if read_json(mining / "mining_manifest.json")["settings"].get("scope") == "smoke-only":
        raise ValueError("Smoke ranking cannot become a formal sampling plan")
    ranked = ranking(pool, [json.loads(line) for line in
                            (mining / "predictions.jsonl").read_text(encoding="utf8").splitlines()])
    if ranked != read_json(mining / "hardness.json"):
        raise ValueError("Hardness ranking differs from verified predictions")
    plans = sampling_plan(pool, ranked, budget)
    settings = {"mining_manifest_sha256": sha256(mining / "mining_manifest.json"),
                "budget": budget, "planned_optimizer_updates": planned_updates(budget)}
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "sampling_plan.json", plans)
    publish_receipt(output, "sampling_manifest.json", [output / "sampling_plan.json"], settings)


def trainer_type(plan, train_ids, batch):
    """Bind frozen per-epoch patient lists to the actual detection train loader."""
    import ultralytics
    from torch.utils.data import DataLoader, Sampler
    from ultralytics.models.yolo.detect import DetectionTrainer

    if ultralytics.__version__ != "8.3.40":
        raise RuntimeError("E4 sampler is verified for Ultralytics 8.3.40")
    size = len(plan[0])
    if not size or size % batch or any(len(ids) != size or len(set(ids)) != size
                                      or not set(ids) <= train_ids for ids in plan):
        raise ValueError("Invalid frozen training plan")

    class PlannedTrainer(DetectionTrainer):
        def get_dataloader(self, dataset_path, batch_size=16, rank=0, mode="train"):
            if mode == "val":
                return super().get_dataloader(dataset_path, batch_size, rank, mode)
            if mode != "train" or rank != -1 or batch_size != batch or self.args.workers != 0:
                raise ValueError("Use the fixed single-device, workers=0 training budget")
            dataset = self.build_dataset(dataset_path, mode, batch_size)
            index = {Path(file).stem: i for i, file in enumerate(dataset.im_files)}
            if len(index) != len(dataset.im_files) or index.keys() != train_ids:
                raise ValueError("Trainer dataset differs from verified training inventory")
            trainer = self

            class EpochSampler(Sampler):
                def __len__(self):
                    return size

                def __iter__(self):
                    return (index[key] for key in plan[trainer.epoch])

            return DataLoader(dataset, batch_size=batch, sampler=EpochSampler(),
                              collate_fn=dataset.collate_fn, num_workers=0)

    return PlannedTrainer


def mine(project, work, output, *, confirmed=False):
    """Later GPU entry point. Writes only to the project's private E4 mining tree."""
    if not confirmed:
        raise ValueError("GPU mining requires explicit authorization")
    if not output.resolve().is_relative_to((project / "E4").resolve()) or project.resolve().is_relative_to(REPO):
        raise ValueError("Use an external private project and dedicated E4 output")
    import torch
    import torchvision
    import ultralytics
    from torchvision.ops import nms

    if (not torch.cuda.is_available() or ultralytics.__version__ != "8.3.40"
            or not work.resolve().is_relative_to(Path("/content"))
            or work.resolve().is_relative_to(Path("/content/drive"))):
        raise ValueError("Use the pinned Ultralytics runtime and Colab CUDA local SSD")
    boxes = torch.tensor([[0., 0., 1., 1.]], device="cuda:0")
    if nms(boxes, boxes[:, 2], .70).tolist() != [0]:
        raise ValueError("CUDA NMS preflight failed")
    from .e1 import verify_evaluation_runtime
    verify_evaluation_runtime()
    pool, weight, archive, sidecar, split, provenance = verified_inputs(project)
    yaml = stage_cache(archive, sidecar, split, work / "dataset")
    mine_pool(pool, weight, yaml, output, provenance)


def verified_inputs(project):
    _, split = layout(project)
    raw = project / "stage_2"
    groups, source = verified_split(split, read_json(REPO / "configs/E0.json")["rerun"], raw)
    pool = training_pool(split, groups)
    report = read_json(REPO / "results/E1/report-manifest.json")
    weight = receipt_file(project / "E1/runs" / report["run_id"] / "weights/best.pt",
                          report["local_audit"]["checkpoint_sha256"], "weights/best.pt")
    archive, sidecar = cache_paths(project)
    _, cache, _ = inspect_cache(archive, sidecar, split)
    check_e1_cache(project, {"receipts": report["source_receipts_sha256"]}, cache)
    return pool, weight, archive, sidecar, split, {
        "teacher_run": report["run_id"], "weight_sha256": sha256(weight), "sources": source,
        "cache": cache, "sidecar_sha256": sha256(sidecar)}


def mine_pool(pool, weight, yaml, output, provenance):
    import torch
    import torchvision
    import ultralytics
    from ultralytics import YOLO

    settings = {**provenance, "pool_sha256": hashlib.sha256(
                    json.dumps(pool, sort_keys=True).encode()).hexdigest(),
                "inference": MINING, "torch": str(torch.__version__),
                "torchvision": torchvision.__version__, "ultralytics": ultralytics.__version__,
                "gpu": torch.cuda.get_device_name(0), "implementation_sha256": sha256(Path(__file__))}
    files = ["hardness.json", "predictions.jsonl", "predictions_manifest.json"]
    if verified_receipt(output, "mining_manifest.json", settings, files):
        return
    output.mkdir(parents=True, exist_ok=True)
    protocol = output / "mining_protocol.json"
    if protocol.exists() and read_json(protocol) != settings:
        raise ValueError("Mining settings changed; use a new private run")
    write_json(protocol, settings)
    detector = None
    ids = sorted(key for key, group in pool.items() if group in GROUPS[1:])

    def predict(batch):
        nonlocal detector
        if detector is None:
            detector = YOLO(str(weight))
        if any(key not in pool or pool[key] not in GROUPS[1:] for key in batch):
            raise ValueError("Attempt to mine outside training negatives")
        paths = [str(yaml.parent / "images/train" / f"{key}.png") for key in batch]
        outputs = detector.predict(paths, device=0, verbose=False, **MINING)
        rows = []
        for key, result in zip(batch, outputs, strict=True):
            if Path(result.path).stem != key:
                raise ValueError("Mining returned a different image")
            boxes = [[score, int(label), x, y, right-x, bottom-y]
                     for score, label, (x, y, right, bottom) in zip(
                         result.boxes.conf.tolist(), result.boxes.cls.tolist(), result.boxes.xyxy.tolist(), strict=True)
                     if score > MINING["conf"]]
            rows.append({"patientId": key, "group": pool[key], "gt": [], "predictions": boxes})
        return rows

    rows = prediction_evidence(output, ids, settings, predict)
    write_json(output / "hardness.json", ranking(pool, rows))
    publish_receipt(output, "mining_manifest.json", [output / name for name in files], settings)

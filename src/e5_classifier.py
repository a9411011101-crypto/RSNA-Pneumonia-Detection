"""Train-only E5 classifier and independent frozen-score export."""
import csv
import json
import math
import platform
import random
import time
from collections import Counter
from pathlib import Path

from .analysis import read_csv, read_json
from .dataset import LABEL_FILES, atomic_output, inspect_cache, sha256, stage_cache, write_json
from .e1 import REPO, cache_paths, implementation_digest, layout, verified_split
from .e2 import check_e1_cache
from .progress import event, remaining_time, work_progress

CONFIG = {
    "seed": 42, "development_fraction": 0.20, "input": 224, "batch": 64,
    "epochs": 12, "patience": 3, "lr": 0.0003, "weight_decay": 0.0001,
    "initializer": "IMAGENET1K_V1", "rotation": 7, "diagnostic_threshold": 0.5,
    "preprocessing": "e5-png-square224-bilinear-imagenet-v1",
}
CLASSES = {"Normal": 0, "No Lung Opacity / Not Normal": 0, "Lung Opacity": 1}
REPORT = REPO / "results/E1/report-manifest.json"
ORIGINAL_RUN = "resnet18-train-only-v1"


def implementation():
    return implementation_digest(REPO, ("src/e5_classifier.py", "src/progress.py"))


def require_current_run(output):
    if output.name == ORIGINAL_RUN:
        raise ValueError("Original E5-B run is reserved for e543a34; use that version or read-only verify_run")
    manifest = output / "split_manifest.json"
    if manifest.exists() and read_json(manifest).get("implementation") != implementation():
        raise ValueError("E5-B run uses a different implementation; resume with its original ZIP")


def split_plan(groups, class_rows, label_rows, *, diagnostics=None):
    from sklearn.model_selection import train_test_split

    population = groups["train"] | groups["val"]
    if groups["train"] & groups["val"]:
        raise ValueError("Train/Validation IDs overlap")
    classes = annotation_index(class_rows, "class", CLASSES, population, diagnostics)
    targets = annotation_index(label_rows, "Target", {"0", "1"}, population, diagnostics)
    targets = {pid: int(value) for pid, value in targets.items()}
    mismatch = sum(CLASSES[group] != targets[pid] for pid, group in classes.items())
    if mismatch:
        raise ValueError(f"Class/Target labels disagree for {mismatch} IDs")
    ordered = sorted(groups["train"])
    train, dev = train_test_split(ordered, test_size=CONFIG["development_fraction"],
                                  random_state=CONFIG["seed"], stratify=[targets[p] for p in ordered])
    if set(train) & set(dev) or set(train) | set(dev) != groups["train"]:
        raise ValueError("Classifier split does not partition Train")
    return {role: [(pid, classes[pid], targets[pid]) for pid in ids]
            for role, ids in (("training", sorted(train)), ("development", sorted(dev)))}


def annotation_index(rows, field, allowed, population, diagnostics):
    indexed, conflicts = {}, set()
    duplicates = invalid = 0
    for row in rows:
        pid, value = row["patientId"], str(row[field])
        invalid += value not in allowed
        if pid in indexed:
            if indexed[pid] == value:
                duplicates += 1
            else:
                conflicts.add(pid)
        else:
            indexed[pid] = value
    summary = {"rows": len(rows), "unique_ids": len(indexed), "identical_repeats": duplicates,
               "conflicting_ids": len(conflicts), "invalid_values": invalid,
               "missing": len(population - indexed.keys()), "extra": len(indexed.keys() - population)}
    if diagnostics is not None:
        diagnostics[field] = summary
        print(f"Stage 2 {field}: {summary}", flush=True)
    if invalid or conflicts or summary["missing"] or summary["extra"]:
        raise ValueError(f"Stage 2 {field} validation failed: {summary}")
    return indexed


def prepare(project, work, output):
    require_current_run(output)
    _, split = layout(project)
    raw = project / "stage_2"
    groups, source = verified_split(split, read_json(REPO / "configs/E0.json")["rerun"], raw)
    report = read_json(REPORT)
    if source["splits"] != report["split_hashes"] or source["inputs"] != report["source_csv_hashes"]:
        raise ValueError("Split or annotation digest differs from E1")
    diagnostics = {}
    plan = split_plan(groups, read_csv(raw / LABEL_FILES[1]), read_csv(raw / LABEL_FILES[0]),
                      diagnostics=diagnostics)
    archive, sidecar = cache_paths(project)
    _, provenance, _ = inspect_cache(archive, sidecar, split)
    check_e1_cache(project, {"receipts": report["source_receipts_sha256"]}, provenance)
    dataset = stage_cache(archive, sidecar, split, work / "dataset").parent
    from PIL import Image

    for partition, ids in groups.items():
        for pid in sorted(ids):
            try:
                with Image.open(dataset / "images" / partition / f"{pid}.png") as image:
                    if image.format != "PNG" or image.size != (512, 512):
                        raise ValueError("Unexpected PNG format or size")
                    image.load()
            except (OSError, ValueError) as error:
                raise ValueError(f"Unreadable or invalid SSD PNG in {partition}; check the verified cache") from error
    identity = {"configuration": CONFIG, "source": source, "cache": provenance,
                "sidecar_sha256": sha256(sidecar),
                "implementation": implementation()}
    roles = output / "classifier_split.json"
    manifest = output / "split_manifest.json"
    existing = roles.is_file()
    if existing and read_json(roles) != json.loads(json.dumps(plan)):
        raise ValueError("Existing classifier role lists differ")
    if not existing:
        if manifest.exists():
            raise ValueError("Missing role lists for existing split manifest")
        write_json(roles, plan)
    receipt = {**identity, "roles_sha256": sha256(roles), "annotations": diagnostics,
               "counts": {k: dict(Counter(r[1] for r in v)) for k, v in plan.items()}}
    if manifest.exists() and read_json(manifest) != receipt:
        raise ValueError("Existing E5 run has different source or configuration")
    if not manifest.exists():
        write_json(manifest, receipt)
    print("Verified classifier role counts:", receipt["counts"], flush=True)
    return dataset, plan, groups


def model_and_loader(dataset, rows, partition, *, augment=False, weights=False, make_model=True):
    import torch
    from PIL import Image
    from torchvision import transforms as T
    from torchvision.models import ResNet18_Weights, resnet18

    transforms = [T.Resize((CONFIG["input"], CONFIG["input"]), antialias=True)]
    if augment:
        transforms.append(T.RandomRotation(CONFIG["rotation"], interpolation=T.InterpolationMode.BILINEAR))
    transform = T.Compose([*transforms, T.ToTensor(),
                           T.Normalize([.485, .456, .406], [.229, .224, .225])])

    class Images(torch.utils.data.Dataset):
        def __len__(self):
            return len(rows)

        def __getitem__(self, i):
            pid, _, label = rows[i]
            with Image.open(dataset / "images" / partition / f"{pid}.png") as image:
                return transform(image.convert("RGB")), float(label), pid

    loader = torch.utils.data.DataLoader(Images(), batch_size=CONFIG["batch"], shuffle=augment,
                                        num_workers=0, pin_memory=torch.cuda.is_available())
    model = None
    if make_model:
        model = resnet18(weights=ResNet18_Weights[CONFIG["initializer"]] if weights else None)
        model.fc = torch.nn.Linear(model.fc.in_features, 1)
    return model, loader


def evaluate_model(model, loader, device, loss=None, *, progress_label=None):
    import torch

    model.eval()
    rows, total = [], 0.0
    with torch.inference_mode():
        with work_progress(progress_label, len(loader), enabled=progress_label is not None) as advance:
            for images, targets, ids in loader:
                logits = model(images.to(device)).flatten().float()
                if loss is not None:
                    total += loss(logits, targets.to(device=device, dtype=torch.float32)).item() * len(ids)
                rows.extend(zip(ids, targets.tolist(), logits.cpu().tolist(), logits.sigmoid().cpu().tolist()))
                advance(images=f"{len(rows)}/{len(loader.dataset)}")
    return rows, total / len(rows)


def metrics(rows):
    from sklearn.metrics import (average_precision_score, brier_score_loss, confusion_matrix,
                                 f1_score, precision_score, recall_score, roc_auc_score)

    _, truth, logits, scores = zip(*rows)
    if not all(math.isfinite(v) for v in logits) or not all(0 <= v <= 1 for v in scores):
        raise ValueError("Invalid classifier scores")
    predicted = [p >= CONFIG["diagnostic_threshold"] for p in scores]
    tn, fp, fn, tp = confusion_matrix(truth, predicted, labels=[0, 1]).ravel()
    return {"roc_auc": roc_auc_score(truth, scores), "pr_auc": average_precision_score(truth, scores),
            "precision": precision_score(truth, predicted, zero_division=0),
            "recall": recall_score(truth, predicted), "specificity": float(tn / (tn + fp)),
            "f1": f1_score(truth, predicted), "brier": brier_score_loss(truth, scores),
            "confusion": [[int(tn), int(fp)], [int(fn), int(tp)]]}


def plot_development(output, rows, history):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from sklearn.calibration import calibration_curve
    from sklearn.metrics import precision_recall_curve, roc_curve

    _, truth, _, scores = zip(*rows)
    fpr, tpr, _ = roc_curve(truth, scores)
    precision, recall, _ = precision_recall_curve(truth, scores)
    observed, predicted = calibration_curve(truth, scores, n_bins=10)
    fig, axes = plt.subplots(2, 3, figsize=(14, 8), layout="constrained")
    for ax, x, y, title, xl, yl in (
        (axes[0, 0], fpr, tpr, "ROC", "FPR", "TPR"),
        (axes[0, 1], recall, precision, "Precision–Recall", "Recall", "Precision"),
        (axes[1, 0], predicted, observed, "Reliability", "Mean sigmoid score", "Observed fraction"),
    ):
        ax.plot(x, y)
        ax.set(title=title, xlabel=xl, ylabel=yl)
    axes[1, 0].plot([0, 1], [0, 1], "--", color="gray")
    for field in ("train_loss", "development_loss"):
        axes[1, 1].plot([r["epoch"] for r in history], [r[field] for r in history], label=field)
    axes[1, 1].set(xlabel="Epoch", ylabel="Weighted BCE")
    axes[1, 1].legend()
    for field, label in (("roc_auc", "ROC-AUC"), ("pr_auc", "Average precision")):
        axes[0, 2].plot([r["epoch"] for r in history], [r[field] for r in history], "o-", label=label)
    axes[0, 2].set(xlabel="Epoch", ylabel="Development score", ylim=(0, 1.05))
    axes[0, 2].legend()
    matrix = metrics(rows)["confusion"]
    axes[1, 2].imshow(matrix, cmap="Blues", alpha=.55)
    for i, line in enumerate(matrix):
        for j, count in enumerate(line):
            axes[1, 2].text(j, i, str(count), ha="center", va="center")
    axes[1, 2].set(title="Confusion matrix (score ≥ 0.50)", xlabel="Predicted", ylabel="Observed",
                   xticks=[0, 1], yticks=[0, 1])
    fig.suptitle("E5-B · Train-only Development")
    fig.savefig(output / "development_curves.png", dpi=180)
    plt.close(fig)


def save_checkpoint(torch, path, data):
    with atomic_output(path) as pending:
        torch.save(data, pending)


def epoch_trend(history):
    """Return an in-memory PNG for notebook display without touching run artifacts."""
    from io import BytesIO
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    figure = Figure(figsize=(8, 3), layout="constrained")
    loss, scores = figure.subplots(1, 2)
    epoch = [r["epoch"] for r in history]
    for axis, fields in (
        (loss, (("train_loss", "Training"), ("development_loss", "Development"))),
        (scores, (("roc_auc", "ROC-AUC"), ("pr_auc", "Average precision"))),
    ):
        for key, label in fields:
            axis.plot(epoch, [row[key] for row in history], "o-", label=label)
        axis.set(xlabel="Epoch", xticks=epoch)
        axis.legend()
    loss.set_ylabel("Weighted BCE")
    scores.set_ylim(0, 1.05)
    buffer = BytesIO()
    FigureCanvasAgg(figure).print_png(buffer)
    return buffer.getvalue()


def selection(history, best_epoch, stale):
    if not best_epoch or history[-1]["pr_auc"] > history[best_epoch - 1]["pr_auc"]:
        return history[-1]["epoch"], 0
    return best_epoch, stale + 1


def verify_frozen(output):
    receipt = read_json(output / "training_manifest.json")
    if receipt["status"] != "FROZEN" or receipt["configuration"] != CONFIG:
        raise ValueError("Training is not frozen under the current protocol")
    if not {"best.pt", "classifier_split.json", "split_manifest.json"} <= receipt["files"].keys():
        raise ValueError("Incomplete frozen classifier receipt")
    for name, expected in receipt["files"].items():
        if Path(name).name != name or name in (".", ".."):
            raise ValueError("Invalid frozen artifact name")
        if sha256(output / name) != expected:
            raise ValueError(f"Frozen artifact does not match its receipt: {name}")
    return receipt


def verify_run(output, private_split=None):
    """Read either E5-B receipt generation without loading checkpoints or writing files."""
    frozen = verify_frozen(output)
    source = output / "split_manifest.json"
    if sha256(source) != frozen["protocol"]["split_sha256"]:
        raise ValueError("Frozen protocol is not bound to this split manifest")
    result = {"training": "VERIFIED", "implementation": read_json(source)["implementation"],
              "best_epoch": frozen["best_epoch"], "scores": "NOT CHECKED"}
    if private_split is None:
        return result
    expected_split = read_json(REPO / "results/E3/manifest.json")["settings"]["private_split_sha256"]
    if sha256(private_split) != expected_split:
        raise ValueError("Private E3 split differs from the official receipt")
    split = read_json(private_split)
    roles = {pid: role for key, role in (("calibration", "calibration"), ("held_out", "holdout"))
             for pid in split[key]}
    scores = output / "classification_scores.csv"
    receipt = read_json(output / "prediction_manifest.json")
    expected = {"checkpoint_sha256": frozen["files"]["best.pt"], "preprocessing": CONFIG["preprocessing"],
                "training_manifest_sha256": sha256(output / "training_manifest.json"),
                "e1_evaluation_manifest_sha256": read_json(REPORT)["source_receipts_sha256"]["evaluation_manifest.json"],
                "e3_split_sha256": expected_split, "rows": 5337, "inference": "FP32",
                "scores_sha256": sha256(scores)}
    if len(roles) != 5337 or any(receipt.get(key) != value for key, value in expected.items()):
        raise ValueError("Prediction provenance differs from the frozen classifier or official split")
    rows = read_csv(scores)
    if any(row["split"] != roles.get(row["patientId"])
           or row["checkpoint_sha256"] != expected["checkpoint_sha256"]
           or row["preprocessing_id"] != expected["preprocessing"] for row in rows):
        raise ValueError("Prediction rows differ from the frozen provenance")
    validate_scores([(row["patientId"], None, float(row["logit"]), float(row["lung_opacity_score"]))
                     for row in rows], roles)
    return {**result, "scores": "VERIFIED", "validation_images": len(rows)}


def train(dataset, plan, output, *, device="cuda", pretrained=True, smoke=False, on_epoch=None):
    import sklearn
    import torch
    import torchvision
    from torchvision.models import ResNet18_Weights

    if not smoke:
        require_current_run(output)
        if device != "cuda" or not torch.cuda.is_available() or not pretrained:
            raise RuntimeError("Formal E5-B requires CUDA and ImageNet initialization")
    if (output / "training_manifest.json").exists():
        return verify_frozen(output)
    random.seed(CONFIG["seed"])
    torch.manual_seed(CONFIG["seed"])
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    resume = output / "resume.pt"
    model, training = model_and_loader(dataset, plan["training"], "train", augment=True,
                                       weights=pretrained and not resume.exists())
    _, development = model_and_loader(dataset, plan["development"], "train", make_model=False)
    model.to(device)
    positive = sum(r[2] for r in plan["training"])
    loss = torch.nn.BCEWithLogitsLoss(pos_weight=torch.tensor((len(plan["training"]) - positive) / positive,
                                                            device=device))
    optimizer = torch.optim.AdamW(model.parameters(), lr=CONFIG["lr"], weight_decay=CONFIG["weight_decay"])
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=CONFIG["epochs"])
    scaler = torch.amp.GradScaler(device, enabled=device == "cuda")
    protocol = {"split_sha256": sha256(output / "split_manifest.json"), "device": device,
                "python": platform.python_version(), "torch": str(torch.__version__),
                "torchvision": torchvision.__version__, "sklearn": sklearn.__version__, "cuda": torch.version.cuda,
                "gpu": torch.cuda.get_device_name() if device == "cuda" else None,
                "initialization": CONFIG["initializer"] if pretrained else "random-smoke",
                "smoke": smoke}
    history, best, best_epoch, stale = [], None, 0, 0
    if resume.exists():
        state = torch.load(resume, map_location="cpu", weights_only=True)
        protocol["initializer_sha256"] = state["protocol"]["initializer_sha256"]
        if state["protocol"] != protocol:
            raise ValueError("Resume protocol differs from the original run")
        model.load_state_dict(state["model"])
        optimizer.load_state_dict(state["optimizer"])
        scheduler.load_state_dict(state["scheduler"])
        scaler.load_state_dict(state["scaler"])
        history, best, best_epoch, stale = (state[k] for k in ("history", "best", "best_epoch", "stale"))
        random.setstate(state["python_rng"])
        torch.set_rng_state(state["cpu_rng"])
        if device == "cuda":
            torch.cuda.set_rng_state_all(state["cuda_rng"])
    else:
        url = ResNet18_Weights[CONFIG["initializer"]].url
        initial_weights = Path(torch.hub.get_dir()) / "checkpoints" / url.rsplit("/", 1)[-1]
        protocol["initializer_sha256"] = sha256(initial_weights) if pretrained else None
    epochs = 1 if smoke else CONFIG["epochs"]
    for epoch in range(len(history) + 1, epochs + 1):
        if stale >= CONFIG["patience"]:
            break
        start = time.perf_counter()
        if device == "cuda":
            torch.cuda.reset_peak_memory_stats()
        model.train()
        total = 0.0
        lr = optimizer.param_groups[0]["lr"]
        seen = 0
        with work_progress(f"Training {epoch}/{epochs}", len(training)) as advance:
            for images, targets, _ in training:
                optimizer.zero_grad(set_to_none=True)
                images = images.to(device)
                targets = targets.to(device=device, dtype=torch.float32)
                with torch.autocast(device, dtype=torch.float16, enabled=device == "cuda"):
                    error = loss(model(images).flatten(), targets)
                if not torch.isfinite(error).item():
                    raise ValueError(f"Nonfinite Training loss at epoch {epoch}")
                scaler.scale(error).backward()
                if not scaler.is_enabled() and not all(
                        torch.isfinite(p.grad).all().item() for p in model.parameters() if p.grad is not None):
                    raise ValueError(f"Nonfinite gradients at epoch {epoch}")
                scaler.step(optimizer)
                scaler.update()
                total += error.item() * len(images)
                seen += len(images)
                advance(loss=f"{total / seen:.4f}", lr=f"{lr:.2g}", images=f"{seen}/{len(training.dataset)}")
        if not math.isfinite(total):
            raise ValueError("Nonfinite training loss")
        scheduler.step()
        rows, dev_loss = evaluate_model(model, development, device, loss, progress_label=f"Development {epoch}/{epochs}")
        if not math.isfinite(dev_loss):
            raise ValueError(f"Nonfinite Development loss at epoch {epoch}")
        result = metrics(rows)
        seconds = time.perf_counter() - start
        history.append({"epoch": epoch, "train_loss": total / len(training.dataset), "lr": lr,
                        "development_loss": dev_loss, "seconds": seconds, **result,
                        "peak_gpu_bytes": torch.cuda.max_memory_allocated() if device == "cuda" else 0})
        best_epoch, stale = selection(history, best_epoch, stale)
        if best_epoch == epoch:
            best = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        checkpoint_start = time.perf_counter()
        save_checkpoint(torch, resume, {"protocol": protocol, "model": model.state_dict(), "best": best,
                        "optimizer": optimizer.state_dict(), "scheduler": scheduler.state_dict(),
                        "scaler": scaler.state_dict(), "history": history, "best_epoch": best_epoch,
                        "stale": stale, "cpu_rng": torch.get_rng_state(), "python_rng": random.getstate(),
                        "cuda_rng": torch.cuda.get_rng_state_all() if device == "cuda" else []})
        backup = time.perf_counter() - checkpoint_start
        eta = remaining_time([r["seconds"] for r in history], epochs - epoch)
        event(f"[E5-B] epoch {epoch}/{epochs} | loss {total/seen:.4f}/{dev_loss:.4f} "
              f"| ROC-AUC {result['roc_auc']:.4f} | AP {result['pr_auc']:.4f} "
              f"| peak {history[-1]['peak_gpu_bytes']/2**30:.2f} GiB | best epoch {best_epoch} "
              f"| patience {stale}/{CONFIG['patience']} | checkpoint saved in {backup:.1f}s "
              f"| compute ETA to epoch cap {eta:.0f}s")
        if on_epoch is not None:
            try:
                on_epoch(history)
            except Exception as error:
                event(f"[E5-B] Live trend unavailable: {error}")
    save_checkpoint(torch, output / "best.pt", best)
    write_json(output / "training_history.json", history)
    model.load_state_dict(best)
    rows, _ = evaluate_model(model, development, device)
    write_json(output / "development_metrics.json", metrics(rows))
    plot_development(output, rows, history)
    names = ("best.pt", "resume.pt", "split_manifest.json", "classifier_split.json",
             "training_history.json", "development_metrics.json", "development_curves.png")
    receipt = {"status": "SMOKE" if smoke else "FROZEN", "configuration": CONFIG,
               "best_epoch": best_epoch, "epochs": len(history), "protocol": protocol,
               "files": {name: sha256(output / name) for name in names}}
    write_json(output / "training_manifest.json", receipt)
    return receipt


def validate_scores(rows, roles):
    if len(rows) != len(roles) or {r[0] for r in rows} != roles.keys():
        raise ValueError("Prediction IDs do not match the unique Validation inventory")
    for _, _, logit, prob in rows:
        if not math.isfinite(logit) or not 0 <= prob <= 1:
            raise ValueError("Nonfinite or out-of-range classifier score")
        exp = math.exp(-abs(logit))
        expected = 1 / (1 + exp) if logit >= 0 else exp / (1 + exp)
        if not math.isclose(prob, expected, abs_tol=1e-7):
            raise ValueError("Classifier score does not match the raw logit")


def publish_scores(output, rows, roles, provenance):
    validate_scores(rows, roles)
    scores = output / "classification_scores.csv"
    marker = output / "prediction_manifest.json"
    from io import StringIO

    stream = StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["patientId", "logit", "lung_opacity_score", "split",
                     "checkpoint_sha256", "preprocessing_id"])
    writer.writerows((pid, logit, prob, roles[pid], provenance["checkpoint_sha256"],
                      provenance["preprocessing"]) for pid, _, logit, prob in rows)
    payload = stream.getvalue().encode("utf-8")
    if scores.exists():
        if scores.read_bytes() != payload:
            raise ValueError("Unreceipted scores differ from frozen inference; preserve for private inspection")
    else:
        with atomic_output(scores) as path:
            path.write_bytes(payload)
    result = {**provenance, "scores_sha256": sha256(scores)}
    write_json(marker, result)
    return result


def predict(project, dataset, groups, output, *, archive=None, receipt=None):
    import torch
    from .leaderboard_audit import load_reference
    from .s2_scaling import split_rows

    require_current_run(output)
    frozen = verify_frozen(output)
    split_manifest = read_json(output / "split_manifest.json")
    if split_manifest["implementation"] != implementation():
        raise ValueError("Inference code differs from the frozen classifier protocol")
    model_run, _ = layout(project)
    upper = receipt if archive is not None else model_run / "evaluation_manifest.json"
    reference, best = load_reference(project, archive, upper)
    if {r["patientId"] for r in reference} != groups["val"]:
        raise ValueError("E1 candidate archive does not match Validation")
    split = project / "E3/runs/e3_confidence_phase1_v1/private_split.json"
    calibration, holdout = split_rows(reference, split, upper, best)
    roles = {r["patientId"]: role for role, rows in (("calibration", calibration), ("holdout", holdout))
             for r in rows}
    scores = output / "classification_scores.csv"
    marker = output / "prediction_manifest.json"
    provenance = {"checkpoint_sha256": frozen["files"]["best.pt"], "preprocessing": CONFIG["preprocessing"],
                  "training_manifest_sha256": sha256(output / "training_manifest.json"),
                  "e1_evaluation_manifest_sha256": sha256(upper), "e3_split_sha256": sha256(split),
                  "rows": len(roles), "inference": "FP32", "torch": str(torch.__version__),
                  "gpu": torch.cuda.get_device_name()}
    if marker.exists():
        if read_json(marker) != {**provenance, "scores_sha256": sha256(scores)}:
            raise ValueError("Existing scores fail provenance verification")
        return read_json(marker)
    model, loader = model_and_loader(dataset, [(pid, "", 0) for pid in sorted(roles)], "val")
    model.load_state_dict(torch.load(output / "best.pt", map_location="cpu", weights_only=True))
    rows, _ = evaluate_model(model.cuda(), loader, "cuda", progress_label="Frozen Validation")
    return publish_scores(output, rows, roles, provenance)

"""Read-only paired review of the saved formal E4 Validation predictions."""
import argparse
import io
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

from .analysis import GROUPS, publish_receipt, read_csv, read_json, read_predictions, verified_receipt
from .dataset import LABEL_FILES, inspect_cache, sha256, write_json
from .e1 import REPO, cache_paths, layout, verified_split
from .e3 import operation
from .run import box_assignments

ARMS = ("E4-R", "E4-H")
RUN = "formal-e4-v1"
CASES = ("background_fp_removed", "new_missed_gt", "localization_improved",
         "fewer_duplicate_fp", "both_good", "both_fail")


def diagnose(row):
    predictions = [(p[0], p[2:]) for p in row["predictions"] if p[0] > .10]
    targets = row["gt"]
    assignments = box_assignments(predictions, targets, .50)
    ious = {target: iou for _, target, iou in assignments if target is not None}
    # Count unmatched predictions overlapping an already matched GT.
    duplicates = sum(any(box_assignments([predictions[p]], [targets[t]], .50)[0][1] is not None
                         for t in ious) for p, t, _ in assignments if t is None)
    return {"predictions": predictions, "assignments": assignments, "gt_iou": ious,
            "tp": len(ious), "fp": len(predictions)-len(ious), "fn": len(targets)-len(ious),
            "duplicate_fp": duplicates}


def paired_rows(random_rows, hard_rows):
    if len({r["patientId"] for r in random_rows}) != len(random_rows):
        raise ValueError("Duplicate Validation ID")
    for r, h in zip(random_rows, hard_rows, strict=True):
        if any(r[k] != h[k] for k in ("patientId", "group", "gt")):
            raise ValueError("Arm Validation IDs, groups or GT differ")
        rd, hd = diagnose(r), diagnose(h)
        rgt, hgt = rd["gt_iou"], hd["gt_iou"]
        got, lost = sorted(hgt.keys()-rgt.keys()), sorted(rgt.keys()-hgt.keys())
        localization = {t: hgt[t]-rgt[t] for t in sorted(rgt.keys() & hgt.keys())}
        flags = {
            "fp_improved": hd["fp"] < rd["fp"], "fp_worsened": hd["fp"] > rd["fp"],
            "fn_improved": hd["fn"] < rd["fn"], "fn_worsened": hd["fn"] > rd["fn"],
            "new_detected_gt": bool(got), "new_missed_gt": bool(lost),
            "background_fp_removed": not r["gt"] and rd["fp"] > 0 and hd["fp"] == 0,
            "localization_improved": any(delta >= .05 for delta in localization.values()),
            "fewer_duplicate_fp": hd["duplicate_fp"] < rd["duplicate_fp"],
            "both_good": bool(r["gt"]) and not any(d["fp"] or d["fn"] for d in (rd, hd)),
            "both_fail": bool(r["gt"]) and rd["tp"] == hd["tp"] == 0,
        }
        for event, r_flag, h_flag in (
                ("fp", rd["fp"] > 0, hd["fp"] > 0),
                ("fn", rd["fn"] > 0, hd["fn"] > 0),
                ("background_fp", not r["gt"] and rd["fp"] > 0, not r["gt"] and hd["fp"] > 0),
                ("positive_no_prediction", bool(r["gt"]) and not rd["predictions"],
                 bool(r["gt"]) and not hd["predictions"])):
            flags.update({f"{event}_both": r_flag and h_flag,
                          f"{event}_r_only": r_flag and not h_flag,
                          f"{event}_h_only": h_flag and not r_flag})
        yield {"patientId": r["patientId"], "group": r["group"], "gt": r["gt"],
               "E4-R": rd, "E4-H": hd, "flags": flags, "new_detected_gt_indices": got,
               "new_missed_gt_indices": lost, "shared_gt_iou_delta": localization}


def aggregate(rows):
    groups = {group: Counter() for group in ("all", *GROUPS)}
    for row in rows:
        values = {"images": 1, "new_missed_gt_boxes": len(row["new_missed_gt_indices"]),
                  "new_detected_gt_boxes": len(row["new_detected_gt_indices"]), **row["flags"]}
        values.update({f"{arm}_{key}": row[arm][key] for arm in ARMS
                       for key in ("tp", "fp", "fn", "duplicate_fp")})
        for group in ("all", row["group"]):
            groups[group].update(values)
    return groups


def select_cases(rows):
    selected = {}
    for category in CASES:
        # One example per category, in stable patient order; no repeated examples.
        example = next((row for row in rows if row["flags"][category]
                        and row["patientId"] not in selected), None)
        if example:
            selected[example["patientId"]] = (category, example)
    return list(selected.values())


def draw_case(data, row, label, destination):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from PIL import Image

    with Image.open(io.BytesIO(data)) as image:
        if image.format != "PNG" or image.size != (512, 512):
            raise ValueError("Unexpected cached Validation image geometry")
        pixels = image.convert("L")
    fig, axes = plt.subplots(1, 3, figsize=(15, 5.6), layout="constrained")
    try:
        for ax, name in zip(axes, ("Ground Truth", *ARMS), strict=True):
            ax.imshow(pixels, cmap="gray", extent=(0, 1024, 1024, 0), vmin=0, vmax=255)
            ax.set(title=name, xlim=(0, 1024), ylim=(1024, 0))
            ax.axis("off")

            def mark(box, color, caption, dashed=False):
                x, y, w, h = box
                ax.add_patch(Rectangle((x, y), w, h, fill=False, color=color,
                                       linestyle="--" if dashed else "-", linewidth=1.4, clip_on=True))
                ax.text(x, max(14, y), caption, fontsize=7, color=color,
                        clip_on=True, bbox={"facecolor": "black", "alpha": .75, "pad": 1})

            if name == "Ground Truth":
                for box in row["gt"]:
                    mark(box, "cyan", "GT")
                continue
            model = row[name]
            for i, box in enumerate(row["gt"]):
                if i not in model["gt_iou"]:
                    mark(box, "gold", "FN (GT)", dashed=True)
            for index, target, iou in model["assignments"]:
                score, box = model["predictions"][index]
                if target is None:
                    mark(box, "salmon", f"FP {score:.3f}")
                else:
                    mark(box, "springgreen", f"TP {score:.3f} | IoU {iou:.2f}")
        fig.suptitle(f"{label} | Internal Validation | conf > .10, NMS .70, match IoU ≥ .50")
        fig.savefig(destination, dpi=180)
    finally:
        plt.close(fig)


def verified_rows(folder, settings, arm, ids, groups, truth, formal):
    if not verified_receipt(folder, "predictions_manifest.json",
                            {"evaluation": settings, "arm": arm}, ["predictions.jsonl"]):
        raise ValueError(f"{arm}: missing or invalid predictions.jsonl / predictions_manifest.json")
    rows = read_predictions(folder / "predictions.jsonl", ids)
    for row in rows:
        key = row["patientId"]
        candidates = row["predictions"]
        if row["group"] != groups[key] or row["gt"] != truth.get(key, []):
            raise ValueError(f"{arm}: group or GT differs from verified Stage 2 annotations")
        if len(candidates) > 300 or any(p[0] <= .001 or p[2] < 0 or p[3] < 0
                                      or p[2]+p[4] > 1024.001 or p[3]+p[5] > 1024.001
                                      for p in candidates):
            raise ValueError(f"{arm}: invalid XYWH bounds or saved candidate policy")
    metrics = operation(rows, .10, floor=.001, nms_iou=.70)
    metrics["background_fp_images"] = sum(not r["gt"] and any(p[0] > .10 for p in r["predictions"])
                                          for r in rows)
    if metrics != formal:
        raise ValueError(f"{arm}: reconstructed diagnostics differ from formal summary")
    return rows


def review(project, name, counts_only=False):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", name):
        raise ValueError("Use a simple private review directory name")
    output = (project / "E4/case_review" / name).resolve()
    if (output.parent != project / "E4/case_review" or output.is_relative_to(REPO)
            or output.exists()):
        raise ValueError("Choose a new private output directory outside the repository")
    root = project / "E4/training" / RUN
    formal = root / "evaluation"
    settings = read_json(formal / "protocol.json")
    public = read_json(REPO / "results/E4/report-manifest.json")
    policy = read_json(REPO / "configs/E4.json")["evaluation"]
    if (public["run_id"] != RUN or settings["protocol"] != policy
            or any(policy[key] != value for key, value in {
                "primary_confidence_strictly_above": .10, "nms_iou": .70,
                "diagnostic_match_iou_minimum_inclusive": .50, "saved_candidate_floor": .001,
                "max_det": 300}.items())
            or not verified_receipt(formal, "manifest.json", settings, ["summary.json"])
            or sha256(formal / "summary.json") != public["source_summary_sha256"]):
        raise ValueError("Formal E4 summary or frozen protocol mismatch")
    summary = read_json(formal / "summary.json")["models"]
    _, split = layout(project)
    raw = project / "stage_2"
    membership, split_receipt = verified_split(split, read_json(REPO / "configs/E0.json")["rerun"], raw)
    if any(settings["baseline"][arm]["splits"] != split_receipt["splits"] for arm in ("E1", "E2")):
        raise ValueError("Baseline splits differ from the verified Stage 2 split")
    groups = {r["patientId"]: r["class"] for r in read_csv(split / "val_split.csv")}
    if len(groups) != 5337 or groups.keys() != membership["val"]:
        raise ValueError("Unexpected Validation membership")
    truth = defaultdict(list)
    for row in read_csv(raw / LABEL_FILES[0]):
        if row["Target"] == "1" and row["patientId"] in groups:
            truth[row["patientId"]].append([float(row[k]) for k in ("x", "y", "width", "height")])
    if sum(map(len, truth.values())) != 1898 or any((key in truth) != (group == GROUPS[0])
                                                   for key, group in groups.items()):
        raise ValueError("Unexpected Validation GT inventory")
    sources = [formal / file for file in ("protocol.json", "manifest.json", "summary.json")]
    sources += [split / name for name in ("manifest.json", "train_split.csv", "val_split.csv")]
    sources += [raw / name for name in LABEL_FILES]
    models, training = [], []
    for arm in ARMS:
        path = root / arm / "protocol.json"
        receipt = read_json(path)
        if (receipt["run_id"] != RUN or receipt["arm"] != arm or receipt["formal"] is not True
                or receipt["source"]["sources"] != split_receipt):
            raise ValueError(f"{arm}: training provenance mismatch")
        training.append(receipt["source"])
        models.append(verified_rows(formal / arm, settings, arm, groups, groups, truth,
                                    summary[arm]["diagnostics"]))
        sources.extend((path, formal / arm / "predictions_manifest.json",
                        formal / arm / "predictions.jsonl"))
    if training[0] != training[1]:
        raise ValueError("Training sources differ between arms")
    rows = list(paired_rows(*models))
    selected = select_cases(sorted(rows, key=lambda r: r["patientId"]))
    source_hashes = {p.relative_to(project).as_posix(): sha256(p) for p in sources}
    archive, sidecar = cache_paths(project)
    if not counts_only:
        _, cache, _ = inspect_cache(archive, sidecar, split)
        zip_hash, sidecar_hash = sha256(archive), sha256(sidecar)
        if (cache != training[0]["cache"] or sidecar_hash != training[0]["sidecar_sha256"]
                or zip_hash != cache["zip_sha256"]):
            raise ValueError("Image cache differs from formal training provenance")
        source_hashes.update({archive.relative_to(project).as_posix(): zip_hash,
                              sidecar.relative_to(project).as_posix(): sidecar_hash})
    output.mkdir(parents=True, exist_ok=False)
    with (output / "patients.jsonl").open("x", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, allow_nan=False) + "\n")
    write_json(output / "aggregate.json", aggregate(rows))
    if not counts_only:
        index = []
        with ZipFile(archive) as bundle:
            for i, (category, row) in enumerate(selected, 1):
                label = f"case-{i:02d}"
                draw_case(bundle.read(f"images/val/{row['patientId']}.png"), row,
                          f"{label} | {category.replace('_', ' ')}", output / f"{label}.png")
                index.append({"case": label, "category": category, "patientId": row["patientId"]})
        write_json(output / "private_case_index.json", index)
    publish_receipt(output, "manifest.json", sorted(output.iterdir()),
                    {"run_id": RUN, "policy": policy, "counts_only": counts_only,
                     "source_sha256": source_hashes, "checkpoint_sha256_as_recorded": settings["checkpoints"],
                     "analysis_code_sha256": {file: sha256(REPO / "src" / file) for file in
                                              ("e4_cases.py", "run.py", "e3.py", "analysis.py")}})
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path, help="Private RSNA_Project root")
    parser.add_argument("--name", required=True, help="New directory under E4/case_review")
    parser.add_argument("--counts-only", action="store_true", help="Skip image cache and all case plots")
    args = parser.parse_args()
    try:
        print(review(args.project.resolve(), args.name, args.counts_only))
    except (OSError, KeyError, ValueError) as error:
        parser.exit(1, f"E4 case review stopped: {error}\n")

"""CPU validation and export for the two frozen E7-R2 Soft-NMS candidates."""

import argparse
from collections import defaultdict
from time import perf_counter
from zipfile import ZipFile

from src.e7_round1 import apply_rule, go
from src.leaderboard_audit import load_reference
from src.rsna_ap import IOU_THRESHOLDS, image_precision
from src.s1_localization import describe
from src.s2_scaling import SIZES

from .soft_nms_last import HERE, json, linear_trace, metrics, Path, sha

RESULTS = HERE.parents[1]
FREEZES = {"A": "soft_nms_last_freeze.json", "B": "soft_nms_score_freeze.json"}


def read(path):
    return json.loads(path.read_bytes())


def frozen():
    plan = read(HERE / "soft_nms_dual_protocol.json")
    configs = {}
    for name, filename in FREEZES.items():
        path = HERE / filename
        record = read(path)
        if sha(path.read_bytes()) != plan["freeze_sha256"][name] or any(
            sha((HERE / n).read_bytes()) != h for n,h in record["files"].items()
        ):
            raise ValueError(f"Freeze {name} or its bound sources differ")
        configs[name] = record["inference"]
    return plan, configs


def apply(boxes, config):
    return linear_trace(boxes, config["candidate_entry_confidence_strict_gt"],
                        config["final_confidence_strict_gt"], config["linear_decay_iou_strict_gt"])[0]


def load_holdout(args):
    official = RESULTS / "E3/phase2/manifest.json"
    settings = read(official)["settings"]
    freeze = read(HERE / FREEZES["B"])["source"]
    if sha(official.read_bytes()) != freeze["e3_manifest_sha256"]:
        raise ValueError("E3 official receipt differs")
    raw_split = args.split.read_bytes()
    split = json.loads(raw_split)
    ids, cal = split["held_out"], split["calibration"]
    if (len(ids) != 2669 or len(cal) != 2668 or len(set(ids) | set(cal)) != 5337
            or sha(raw_split) != freeze["phase1_split_sha256"]):
        raise ValueError("Fixed E3 split differs")
    with ZipFile(args.archive) as z:
        prefix = "runs/e3_nms_phase2_v1/held_out/E1/nms_0.70/"
        names = ["config.json", "predictions_manifest.json", "predictions.jsonl"]
        if any(z.namelist().count(prefix + name) != 1 for name in names):
            raise ValueError("Missing or duplicate Holdout archive member")
        config, receipt = [json.loads(z.read(prefix + n)) for n in names[:2]]
        payload = z.read(prefix + names[2])
    entry = receipt["files"][names[2]]
    expected = {"run": settings, "model": "E1", "phase": "held_out", "nms_iou": .70,
                "ordered_ids_sha256": sha("\n".join(ids).encode())}
    if ((settings["floor"], settings["max_det"], settings["image_size"]) != (.001, 300, 512)
            or config != expected or receipt["settings"] != expected
            or entry["bytes"] != len(payload) or entry["sha256"] != sha(payload)):
        raise ValueError("E3 Holdout prediction receipt differs")
    reference, checkpoint = load_reference(None, args.e1, args.e1_receipt)
    gt = {r["patientId"]: (r["gt"], r["group"]) for r in reference}
    rows = [json.loads(line) for line in payload.splitlines()]
    if (set(gt) != set(ids) | set(cal) or [r["patientId"] for r in rows] != ids
            or checkpoint != settings["models"]["E1"]["best_sha256"]
            or any((r["gt"], r["group"]) != gt[r["patientId"]] for r in rows)):
        raise ValueError("Holdout alignment, ground truth or E1 checkpoint differs")
    return rows, {"predictions_sha256": entry["sha256"], "split_sha256": sha(raw_split),
                  "checkpoint_sha256": checkpoint,
                  "predictions_manifest_sha256": sha(json.dumps(receipt, sort_keys=True).encode()),
                  "official_manifest_sha256": sha(official.read_bytes())}


def bootstrap(rows, selected, draws, seed):
    import numpy as np
    groups = defaultdict(list)
    order = sorted(range(len(rows)), key=lambda i: rows[i]["patientId"])
    for i in order:
        row = rows[i]
        values = []
        for key in ("R1", "A", "B"):
            predictions = [(b[0], b[2:]) for _, b in selected[key][i]]
            ap = [image_precision(predictions, row["gt"], t) for t in IOU_THRESHOLDS]
            values.append((0.0, 0) if ap[0] is None else (sum(ap)/len(ap), 1))
        groups[row["group"]].append(values)
    if len(groups) != 3:
        raise ValueError("Expected the three archived study strata")
    arrays = [np.asarray(groups[k]) for k in sorted(groups)]
    rng = np.random.default_rng(seed)
    effects = []
    for _ in range(draws):
        n = sum(a[rng.integers(len(a), size=len(a))].sum(axis=0) for a in arrays)
        ap = n[:, 0]/n[:, 1]
        effects.append(ap[1:] - ap[0])
    return {key: {"ci95": np.quantile(effects, [.025,.975], axis=0)[:, j].tolist(),
                  "ci97_5_bonferroni": np.quantile(effects, [.0125,.9875], axis=0)[:, j].tolist()}
            for j,key in enumerate(("A","B"))}


def holdout(args, plan, configs):
    started = perf_counter()
    rows, sources = load_holdout(args)
    cuts = read(HERE.parent / "round1/calibration.json")["protocol"]["gt_size_cutoffs"]
    published = read(HERE.parent / "round1/confirmation.json")["holdout"]
    selected, reports, hits = {}, {}, {}
    for name in ("E1","R1","A","B"):
        arm_start = perf_counter()
        cfg = configs.get(name)
        threshold = cfg["final_confidence_strict_gt"] if cfg else .10
        if cfg:
            selected[name] = [apply(r["predictions"], cfg) for r in rows]
        else:
            selected[name] = [apply_rule(r["predictions"], None,
                {"suppression": .660 if name == "R1" else None, "rescue": None}) for r in rows]
        reports[name], hits[name] = metrics(rows, selected[name], threshold, cuts)
        if not cfg:
            anchor = published["baseline" if name == "E1" else "selected"]
            for metric in ("ap","ap_by_iou","tp","fp","fn","duplicate_fp","background_fp"):
                if anchor[metric] != reports[name][metric]:
                    raise ValueError(f"{name} Holdout parity failed for {metric}")
        reports[name]["confidences"] = describe([b[0] for row in selected[name] for _,b in row])
        reports[name]["seconds"] = perf_counter()-arm_start
    if any([item for item in a if item[1][0] > .10] != b
           for a,b in zip(selected["A"],selected["B"],strict=True)):
        raise ValueError("A must preserve the B ordered prefix")
    intervals = bootstrap(rows, selected, plan["bootstrap"]["draws"], plan["bootstrap"]["seed"])
    for name in ("A","B"):
        report = reports[name]
        for base in ("E1","R1"):
            delta = report["ap"]-reports[base]["ap"]
            report[f"vs_{base}"] = {"delta_ap":delta,"relative_ap_pct":100*delta/reports[base]["ap"]}
        gain, loss = hits[name]-hits["R1"], hits["R1"]-hits[name]
        report["transitions_vs_R1"] = {"gain":len(gain),"loss":len(loss),"sizes":{
            size:{"gain":sum(i==s for _,_,i in gain),"loss":sum(i==s for _,_,i in loss),
                  "delta_tp":report["by_size"][size]["tp"]-reports["R1"]["by_size"][size]["tp"],
                  "delta_fn":reports["R1"]["by_size"][size]["tp"]-report["by_size"][size]["tp"]}
            for s,size in enumerate(SIZES)}}
        intervals[name]["delta_ap"] = report["vs_R1"]["delta_ap"]
        report["passes_original_numeric_go"] = go(report,reports["R1"])
    summary = {"run_id":plan["run_id"],"sources":sources,"freeze_sha256":plan["freeze_sha256"],
               "implementation_sha256":sha(Path(__file__).read_bytes()),"images":len(rows),
               "bootstrap":{**plan["bootstrap"],"contrasts_vs_R1":intervals},"arms":reports,
               "balanced_research_best":("A" if reports["A"]["passes_original_numeric_go"]
                   and intervals["A"]["ci97_5_bonferroni"][0] > 0 else "R1"),
               "elapsed_seconds":perf_counter()-started}
    with args.output.open("x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(summary, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive","split","e1","e1-receipt","output"):
        parser.add_argument("--"+name, required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose an unused result path")
    holdout(args, *frozen())


if __name__ == "__main__":
    main()

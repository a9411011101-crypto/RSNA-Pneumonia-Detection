"""Validate the original ROI Pilot receipt and publish only aggregate evidence."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path, PurePosixPath
import re
from zipfile import ZipFile

from results.E6.plot_roi_pilot import SERIES, line, render, text, write_svg

COMMIT = "84c531360e615b693c7584dba52f4600ee89b76c"
V1_TOOL_SHA = "b7e6ef61af9051ae720ef5c2d391c9e4d81d497c7447e0712f174f592c0ed9fd"
ARMS = ("A", "B", "C")
DETAIL = ("candidate", "high_iou", "actual_detection", "low_confidence_budget",
          "low_confidence_recall_controls", "geometric_iou_ap", "subgroups")
CANDIDATE_STATS = ("positive","negative","ap","roc_auc","precision_at_strict_050","recall_at_strict_050")


def digest(data):
    return sha256(data).hexdigest()


def checked_archive(archive, manifest):
    names = archive.namelist()
    if (len(names) != len(set(names)) or archive.testzip() is not None
            or any(PurePosixPath(n).is_absolute() or ".." in PurePosixPath(n).parts
                   or "\\" in n or ":" in n for n in names)):
        raise ValueError("Duplicate or corrupt ZIP members")
    if set(names) != set(manifest) | {"export-manifest.json"}:
        raise ValueError("Result ZIP membership differs from the export manifest")
    for name, expected in manifest.items():
        if digest(archive.read(name)) != expected:
            raise ValueError(f"Export hash mismatch: {name}")


def gate_outcomes(summary):
    gate = summary["config"]["pilot_gate"]
    a, b = (summary["arms"][arm] for arm in "AB")
    key = str(gate["primary_fpr"])
    lo_a, lo_b = a["low_confidence_budget"][key], b["low_confidence_budget"][key]
    delta = b["candidate"]["ap"] - a["candidate"]["ap"]
    high = b["high_iou"]["ap"] - a["high_iou"]["ap"]
    low_delta = lo_b["recall"] - lo_a["recall"]
    enough = all(summary[k] >= gate[m] for k, m in (
        ("low_positive", "low_positive_min"), ("low_background", "low_background_min"),
        ("low_small_positive", "low_small_positive_min")))

    def positive_ci(name):
        interval = summary["bootstrap"][name]
        return interval["valid_draws"] >= .95*gate["bootstrap_draws"] and interval["ci95"][0] > 0

    det_a, det_b = a["actual_detection"], b["actual_detection"]
    recall_guard = (det_a["recall"] - det_b["recall"] <= gate["max_overall_recall_drop"] and
                    det_a["size"]["Small"]["recall"] - det_b["size"]["Small"]["recall"] <= gate["max_small_recall_drop"])
    low_improved = enough and low_delta > 0
    path_a = delta >= gate["candidate_ap_gain"] and positive_ci("candidate_ap") and low_improved
    path_b_low = (low_improved and lo_b["hits"] - lo_a["hits"] >= gate["low_rescue_min_gain"] and
                  low_delta >= gate["low_rescue_min_rate_gain"] and positive_ci("low_confidence_budget_recall"))
    path_b_iou = (b["high_iou"]["positive"] >= gate["high_iou_positive_min"] and high >= gate["high_iou_ap_gain"]
                  and positive_ci("high_iou_ap") and delta >= -gate["max_candidate_ap_drop"])
    outcomes = dict(path_a=path_a, path_b_low=path_b_low, path_b_iou=path_b_iou, recall_guard=recall_guard,
                    low_subgroup_sufficient=enough, candidate_ap_delta=delta, high_iou_ap_delta=high)
    if recall_guard and (path_a or path_b_low or path_b_iou):
        outcomes["decision"] = "PILOT_GO"
    elif delta > 0 or high > 0 or low_improved:
        outcomes["decision"] = "RESEARCH_VALUE"
    elif not enough and b["high_iou"]["positive"] < gate["high_iou_positive_min"]:
        outcomes["decision"] = "INDETERMINATE_SMALL_SUBGROUP"
    else:
        outcomes["decision"] = "PILOT_NO_GO"
    if any(summary[k] != value for k, value in outcomes.items()):
        raise ValueError("Reported verdict or delta does not reproduce")
    return outcomes


def model_diagnostics(z, s, receipt):
    models = {}
    for arm, width in zip(ARMS, (10, 522, 512), strict=True):
        name = f"lr-{arm}.json"
        raw = z.read(name)
        if digest(raw) != s["arms"][arm]["serialized_lr_sha256"] or len(raw) != receipt[name]["bytes"]:
            raise ValueError(f"LR receipt mismatch for {arm}")
        model = json.loads(raw)
        if (model["classes"] != [0, 1] or any(len(model[k]) != width for k in ("mean","scale","features","coefficients"))
                or not all(math.isfinite(x) for k in ("mean","scale","coefficients") for x in model[k])
                or not math.isfinite(model["intercept"]) or any(v <= 0 for v in model["scale"])):
            raise ValueError(f"Invalid LR/Scaler for {arm}")
        models[arm] = model
    a,b,c = (models[k] for k in ARMS)
    for field in ("features","mean","scale"):
        if a[field] != b[field][:10] or b[field][10:] != c[field]:
            raise ValueError(f"Shared scaler or feature order differs: {field}")
    if c["features"] != [f"roi_{i}" for i in range(512)]:
        raise ValueError("Unexpected ROI dimensions")
    return {"features":{k:len(v["features"]) for k,v in models.items()},
            "iterations":{k:v["iterations"] for k,v in models.items()},
            "b_legacy_coefficient_l2":math.hypot(*b["coefficients"][:10]),
            "b_roi_coefficient_l2":math.hypot(*b["coefficients"][10:]),
            "roi_scaler_ranges":{"mean":[min(c["mean"]),max(c["mean"])],"scale":[min(c["scale"]),max(c["scale"])]}}


def aggregate_arm(arm):
    report = {key:arm[key] for key in DETAIL}
    report["candidate"] = {key:arm["candidate"][key] for key in
                           (*CANDIDATE_STATS,"pr_curve_recall_grid","pr_curve_precision_envelope")}
    report["high_iou"] = {key:arm["high_iou"][key] for key in CANDIDATE_STATS}
    report["subgroups"] = {group:{key:metrics[key] for key in CANDIDATE_STATS if key in metrics}
                           for group,metrics in arm["subgroups"].items()}
    return report


def accept(result, tool, prior):
    with ZipFile(result) as z, ZipFile(tool) as t, ZipFile(prior) as p:
        export = json.loads(z.read("export-manifest.json"))
        checked_archive(z, export)
        s, run, features, receipt = (json.loads(z.read(n)) for n in
                                    ("summary.json","run-manifest.json","features/manifest.json","result-manifest.json"))
        config = t.read("configs/E6-roi-pilot.json")
        tool_manifest = json.loads(t.read("tool-manifest.json"))
        if (digest(tool.read_bytes()) != V1_TOOL_SHA or t.testzip() is not None or p.testzip() is not None
                or tool_manifest["version"] != "e6-roi-quality-pilot-v1"
                or tool_manifest["source_commit"] != COMMIT or s["run_id"] != run["run_id"]
                or digest(config) != run["config_sha256"] or json.loads(config) != s["config"]
                or s["baseline"] != run["baseline"] or s["config"]["encoder"] != run["encoder"]
                or digest(t.read("src/e6_roi_pilot.py")) != run["code_sha256"]
                or (run["tool_manifest_sha256"] is not None and
                    run["tool_manifest_sha256"] != digest(t.read("tool-manifest.json")))
                or digest(prior.read_bytes()) != run["evidence_sha256"]):
            raise ValueError("Source identity mismatch")
        plan = p.read("pilot_plan/plan_receipt.json")
        prior_summary = json.loads(p.read("quality/summary.json"))
        if (json.loads(plan)["private_roles_sha256"] != run["roles_sha256"] or
                s["baseline"]["historical_dev_ap"] != prior_summary["results"]["full"]["classification"]["candidate_average_precision"] or
                abs(s["baseline"]["reproduced_dev_ap"]-s["baseline"]["historical_dev_ap"]) > s["config"]["historical_ap_tolerance"]):
            raise ValueError("Archived roles or historical baseline differ")
        source_counts = {}
        checkpoint = set()
        for role in ("quality_fit","quality_dev"):
            raw = p.read(f"{role}/predictions_manifest.json")
            m = json.loads(raw)
            settings = m["settings"]
            pred = m["files"]["predictions.jsonl"]
            if (run["sources"][role] != {"manifest_sha256":digest(raw), "predictions_sha256":pred["sha256"]}
                    or settings["cache_zip_sha256"] != run["cache_zip_sha256"]
                    or settings["roles_sha256"] != digest(plan) or settings["role"] != role
                    or settings["coordinates"] != "1024px XYWH"):
                raise ValueError(f"Candidate source receipt mismatch for {role}")
            checkpoint.add(settings["checkpoint_sha256"])
            count = prior_summary["counts"][role]
            source_counts[role] = {"images":count["images"],"boxes":count["candidates"],"tp":count["tp"],
                                   "fp":count["fp"],"predictions_bytes":pred["bytes"]}
        if (checkpoint != {prior_summary["detector"]["checkpoint_sha256"]}
                or s["dev"] != source_counts["quality_dev"]["boxes"]
                or s["fit"] != source_counts["quality_fit"]["tp"] + s["config"]["fit_negative_limit"]):
            raise ValueError("Candidate arms did not share the proxy checkpoint")
        if (features["run_sha256"] != export["run-manifest.json"]
                or receipt["settings"] != {"run_sha256":export["run-manifest.json"],
                                           "features_sha256":export["features/manifest.json"]}
                or features["features"] != s["config"]["encoder"]["features"]
                or features["rows"] != s["fit"] + s["dev"]
                or features["index_sha256"] != features["files"]["index.json"]):
            raise ValueError("Result and feature manifests disagree")
        for name, rec in receipt["files"].items():
            if rec["sha256"] != export[name] or rec["bytes"] != z.getinfo(name).file_size:
                raise ValueError("Result member differs")
        batch_size = s["config"]["encoder"]["batch"]
        batches = math.ceil(features["rows"]/batch_size)
        keys = set()
        expected_paths = {"index.json"}
        for i in range(batches):
            stem = f"batch-{i:05d}"
            marker = stem+".json"
            expected_paths.update((marker,stem+".npy"))
            record = json.loads(z.read("features/"+marker))
            if (features["files"][marker] != export["features/"+marker]
                    or record["sha256"] != features["files"][stem+".npy"]
                    or record["features"] != features["features"] or record["keys_sha256"] in keys
                    or record["rows"] != min(batch_size,features["rows"]-i*batch_size)):
                raise ValueError(f"Invalid batch receipt: {i}")
            keys.add(record["keys_sha256"])
        if (set(features["files"]) != expected_paths or z.read("smoke/batch-00000.json") !=
                z.read("features/batch-00000.json")):
            raise ValueError("Feature manifest coverage or Smoke differs")
        gates = gate_outcomes(s)
        diagnostics = model_diagnostics(z,s,receipt["files"])
        logs = "\n".join(z.read(n).decode("utf8") for n in export if n.endswith(".log"))
        times = dict(re.findall(r"\[E6-ROI-(\w+)\] Completed \| exit 0 \| elapsed ([\d.]+)s", logs))
        if not {"run","preflight"} <= times.keys() or "Smoke passed | ROI 64 | features 512 | receipt reused True" not in logs:
            raise ValueError("Successful preflight, Smoke or run exit not found")
        public = {k:s[k] for k in ("run_id","baseline","fit","dev","low_positive","low_small_positive","low_background",
                                   "bootstrap","changes_vs_A","feature_invocation","wall_seconds")}
        public.update(gates, dev_images=source_counts["quality_dev"]["images"],
                      arms={a:aggregate_arm(s["arms"][a]) for a in ARMS}, model_diagnostics=diagnostics)
        public["provenance"] = {"result_zip_sha256":digest(result.read_bytes()),"summary_sha256":export["summary.json"],
                                "tool_source_commit":COMMIT,"tool_manifest_recorded":run["tool_manifest_sha256"] is not None,
                                "tool_notebook_sha256":digest(t.read("notebooks/RSNA_E6_ROI_Pilot.ipynb")),
                                "members":len(export)+1,"feature_batch_receipts":batches,
                                "feature_manifest_entries":len(expected_paths),"candidates":source_counts,
                                "runtime":run["runtime"],"image_net_weights_sha256":run["encoder"]["sha256"],
                                "logged_seconds":{k:float(v) for k,v in times.items()},
                                "heartbeat_count":logs.count("Heartbeat | monitor alive"),
                                "heartbeat_vram_mib_max":max(map(int,re.findall(r"VRAM (\d+)/\d+ MiB",logs)),default=None)}
        return public


def plot_subgroups(summary, output):
    title = "E6｜候選分離能力按錯誤類型"
    groups = (("low","低信心 (0.05, 0.10]"),("Small_GT_or_background","Small GT 對背景"),
              ("Background_Normal","真命中對 Normal 背景"),("Background_NotNormal","真命中對 Not Normal 背景"),
              ("Duplicate","真命中對重複框"),("Localization","真命中對定位不符"))
    blocks = [text(26,34,title,23),text(26,60,"Train-only quality-dev · 1,067 張影像 · A 為基準"),
              text(317,101,"Candidate AP（0–1）"),text(585,101,"ROC-AUC（0–1）")]
    for j,arm in enumerate(ARMS):
        blocks.extend([line(30+114*j,88,49+114*j,88,SERIES[arm],6),text(55+114*j,93,arm,13)])
    for i,(group,label) in enumerate(groups):
        y = 132+i*53
        each = [summary["arms"][arm]["subgroups"][group] for arm in ARMS]
        blocks.append(text(26,y,label,13))
        blocks.append(text(26,y+17,f'+ {each[0]["positive"]:,} ／ − {each[0]["negative"]:,} 個候選',11))
        for x,metric in ((317,"ap"),(585,"roc_auc")):
            for j,(arm,row) in enumerate(zip(ARMS,each,strict=True)):
                value = row[metric]
                dy = y-12+j*12
                blocks.append(f'<rect x="{x}" y="{dy}" width="{182*value:.2f}" height="7" fill="{SERIES[arm]}"/>')
                blocks.append(text(x+186,dy+7,f"{value:.3f}",9))
    return write_svg(output,"roi-pilot-subgroups.svg",title,840,460,blocks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("result","tool","prior","output"):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    report = accept(args.result,args.tool,args.prior)
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/"roi-pilot-summary.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf8")
    for svg in (*render(report,args.output),plot_subgroups(report,args.output)):
        print(svg)

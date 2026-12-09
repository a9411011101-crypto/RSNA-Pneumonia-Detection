"""Verify the public evidence chain of the packaged v1.2 Train-only Pilot."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import stat
import subprocess
from zipfile import ZipFile

from src.e7_learned_quality import FEATURES, partition
from results.external.update_milestones import svg, text

COMMIT = "2aa025e316f8caf8f3301e72f42661b606ea3ff8"
EXPECTED = {"quality/quality_manifest.json", "quality/summary.json", "pilot_protocol.json",
            "pilot_plan/plan_receipt.json", "smoke/smoke_pass.json", "smoke/smoke_manifest.json",
            "smoke/trained.json", "detector/trained.json", "quality/confidence_only.json",
            "quality/full.json", "quality_fit/predictions_manifest.json",
            "quality_dev/predictions_manifest.json"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def original(name):
    return subprocess.check_output(["git", "show", f"{COMMIT}:{name}"])


def require(test, message):
    if not test:
        raise ValueError(message)


def verify(archive, train_csv):
    with ZipFile(archive) as z:
        names = z.namelist()
        require(set(names) == EXPECTED and len(names) == len(EXPECTED), "Unexpected ZIP members")
        require(not any(stat.S_ISLNK(i.external_attr >> 16) or i.flag_bits & 1
                        or i.file_size > 1_000_000 for i in z.infolist()), "Unsafe ZIP member")
        require(z.testzip() is None, "ZIP CRC verification failed")
        payload = {name:z.read(name) for name in names}
    data = {name:json.loads(content) for name,content in payload.items()}
    for prefix, manifest, files in (("quality", "quality_manifest.json", {"summary.json","full.json","confidence_only.json"}),
                                    ("smoke", "smoke_manifest.json", {"smoke_pass.json","trained.json"})):
        entries = data[f"{prefix}/{manifest}"]["files"]
        require(set(entries) == files, f"Unexpected {prefix} manifest members")
        for name, entry in entries.items():
            raw = payload[f"{prefix}/{name}"]
            require(sha(raw) == entry["sha256"] and len(raw) == entry["bytes"], f"{prefix}/{name} verification failed")
    settings = data["pilot_protocol.json"]
    plan = data["pilot_plan/plan_receipt.json"]
    summary = data["quality/summary.json"]
    config = json.loads(original("configs/E7-pilot.json"))
    prep = json.loads(original("configs/E7-learned-quality.json"))
    baseline = json.loads(original("configs/E0.json"))["rerun"]
    require(all(sha(original(n))==h for n,h in settings["files"].items()), "Source tree differs")
    require(config["run_id"]==summary["run_id"]==settings["protocol"], "Wrong run identity")
    require(settings["plan_sha256"]==sha(payload["pilot_plan/plan_receipt.json"])
            and plan["configuration_sha256"]==sha(original("configs/E7-learned-quality.json"))
            and plan["implementation_sha256"]==sha(original("src/e7_learned_quality.py"))
            and plan["formal_split_sha256"]==baseline["split_hashes"]
            and plan["formal_split_manifest_sha256"]==baseline["split_manifest_sha256"]
            and plan["source_csv_sha256"]==baseline["source_csv_hashes"]==settings["inputs"],
            "Train plan source digest mismatch")
    require(sha(train_csv.read_bytes())==baseline["split_hashes"]["train_split.csv"], "Train CSV digest differs")
    with train_csv.open(encoding="utf-8-sig",newline="") as stream:
        roles, counts = partition(list(csv.DictReader(stream)),[],prep)
    role_bytes = (json.dumps(roles,ensure_ascii=False,indent=2)+"\n").encode()
    require(sha(role_bytes)==plan["private_roles_sha256"] and counts==plan["class_counts"]
            and {k:len(v) for k,v in roles.items()}==plan["role_sizes"]==config["role_sizes"],
            "Deterministic Train role reconstruction differs")
    detector = data["detector/trained.json"]
    require(detector==summary["detector"] and detector["epochs"]==config["train"]["epochs"]==5,
            "Detector summary or training budget differs")
    history = detector["epoch_metrics"]
    require([r["epoch"] for r in history]==list(range(1,6)), "Unexpected epoch sequence")
    best = max(history,key=lambda r:(r["map50_95"],-r["epoch"]))
    require((best["epoch"],best["sha256"])==(detector["selected_epoch"],detector["checkpoint_sha256"])
            and abs(sum(r["seconds"] for r in history)-detector["trained_seconds"])<1e-6,
            "Selected epoch or detector timing differs")
    smoke = data["smoke/smoke_pass.json"]
    require(smoke==summary["gpu_smoke"] and smoke["status"]=="PASS" and smoke["budget_clear"]
            and smoke["resume_start_epoch_verified"]==1, "Smoke receipt differs")
    q = data["quality/quality_manifest.json"]["settings"]
    require(q=={**settings,"candidate_manifest_sha256":summary["candidate_manifest_sha256"]},
            "Quality linkage mismatch")
    expected_batch_counts = {}
    for name in ("quality_fit","quality_dev"):
        candidate_path = f"{name}/predictions_manifest.json"
        candidate = data[candidate_path]["settings"]
        cache_key = data["smoke/smoke_manifest.json"]["settings"]
        require(cache_key=={**settings,"cache_zip_sha256":candidate["cache_zip_sha256"]}
                and candidate=={**cache_key,"roles_sha256":settings["plan_sha256"],"role":name,
                                "checkpoint_sha256":best["sha256"],"inference":config["prediction"],
                                "coordinates":"1024px XYWH","runtime":detector["runtime"]}
                and sha(payload[candidate_path])==summary["candidate_manifest_sha256"][name]
                and set(data[candidate_path]["files"])=={"predictions.jsonl"}, "Candidate archive linkage mismatch")
        counts = summary["counts"][name]
        require(counts["images"]==len(roles[name]) and counts["groups"]==plan["class_counts"][name]
                and counts["tp"]+counts["fp"]==counts["candidates"]==counts["confidence"]["n"], "Candidate count mismatch")
        expected_batch_counts[name]=(len(roles[name])+config["prediction"]["batch"]-1)//config["prediction"]["batch"]
    for arm, expected in (("confidence_only",FEATURES[:1]),("full",FEATURES)):
        path = f"quality/{arm}.json"
        model = data[path]
        require(model["features"]==list(expected) and model["classes"]==[0,1]
                and model["fit_archive_sha256"]==summary["candidate_manifest_sha256"]["quality_fit"]
                and model["config_sha256"]==sha(original("configs/E7-pilot.json"))
                and sha(payload[path])==summary["results"][arm]["model_sha256"], "Quality model linkage mismatch")
    gates = {}
    for name, count in summary["counts"].items():
        minimum = config["minimum"][name]
        small = count["by_size"]["Small"]
        gates[name] = {"tp":count["tp"]>=minimum["tp"],"fp":count["fp"]>=minimum["fp"],
                       "small_gt":small["gt"]>=minimum["small_gt"],
                       "small_coverage":small["covered"]/small["gt"]>=config["minimum"]["small_candidate_coverage"]}
    require({k:all(x.values()) for k,x in gates.items()}==summary["availability"], "Availability mismatch")
    models = summary["results"]
    full, ctrl, raw = (models[n] for n in ("full","confidence_only","raw"))
    delta_ap = full["classification"]["candidate_average_precision"]-ctrl["classification"]["candidate_average_precision"]
    overall_drop = raw["operating_point"]["recall"]-full["operating_point"]["recall"]
    small_drop = raw["operating_point"]["small_recall"]-full["operating_point"]["small_recall"]
    require(summary["gate"]=={"candidate_ap_delta_vs_confidence_only":delta_ap,
                               "overall_recall_drop":overall_drop,"small_recall_drop":small_drop}, "Gate payload mismatch")
    rules = config["quality"]
    passed = all(all(x.values()) for x in gates.values()) and (
        delta_ap>rules["candidate_ap_min_delta"] and overall_drop<=rules["overall_recall_max_drop"]
        and small_drop<=rules["small_recall_max_drop"])
    require(passed==(summary["status"]=="PASS_TRAIN_ONLY_TRANSFER_REQUIRES_AUTHORIZATION"), "Gate verdict mismatch")
    for m in models.values():
        for key in ("classification","operating_point"):
            v = m[key]
            p,r = v["precision"],v["recall"]
            v["f1_derived"] = None if p is None else 2*p*r/(p+r) if p+r else 0.
    return {"source_commit":COMMIT,"zip_sha256":sha(archive.read_bytes()),"zip_members":len(EXPECTED),
            "expected_batches_not_independently_observed":expected_batch_counts,"gate_checks":gates,
            "verdict":"GO_TRAIN_ONLY_TRANSFER_PROPOSAL" if passed else summary["status"],
            "evidence_limit":"Receipt bundle only; no private predictions, batch records, or checkpoints independently inspected",
            "full_standardized_coefficients":dict(zip(FEATURES,data["quality/full.json"]["coefficients"],strict=True)),
            "train_only":summary}


def plot(result, out):
    s = result["train_only"]
    points = [(98+135*i, 254-1550*r["map50_95"]) for i,r in enumerate(s["detector"]["epoch_metrics"])]
    path = " ".join(f"{x:.1f},{y:.1f}" for x,y in points)
    body=[f'<polyline points="{path}" fill="none" stroke="#718d80" stroke-width="3"/>']
    for (x,y),r in zip(points,s["detector"]["epoch_metrics"],strict=True):
        body.extend((f'<circle cx="{x}" cy="{y:.1f}" r="5" fill="#718d80"/>',
                     text(x-24,y-12,f'{r["map50_95"]:.5f}'),text(x-25,277,f'Epoch {r["epoch"]}')))
    svg(out/"pilot-map-learning.svg","Proxy YOLOv8n | detector-dev mAP50–95",
        "Fixed Train-only detector-dev, n=1,708; earliest tie rule. Epoch 5 selected.",760,320,body)
    body = []
    for row,(name,method) in enumerate(s["results"].items()):
        cl,op=method["classification"],method["operating_point"]
        y=93+58*row
        body.extend([text(24,y,name),text(190,y,f'Candidate AP {cl["candidate_average_precision"]:.4f}'),
                     text(370,y,f'Recall {op["recall"]*100:.2f}% | Small {op["small_recall"]*100:.2f}%'),
                     text(190,y+23,f'Background FP {op["background_fp"]} / Duplicate FP {op["duplicate_fp"]}')])
    svg(out/"pilot-quality-tradeoff.svg","Candidate ranking and operating-point trade-offs",
        "Train-only quality-dev. Candidate AP and fixed operating-point recall use different denominators.",760,278,body)
    body = []
    for i,name in enumerate(("Small","Medium","Large")):
        for j,split in enumerate(("quality_fit","quality_dev")):
            item=s["counts"][split]["by_size"][name]
            x=32+i*247
            width=195*item["coverage"]
            y=103+j*65
            body.extend([text(x,y-10,f"{name} {split[8:]}: {item['covered']}/{item['gt']}"),
                         f'<rect x="{x}" y="{y}" width="{width:.2f}" height="11" fill="{("#8194a9","#758d7d")[j]}"/>',
                         text(x,y+30,f'{item["coverage"]*100:.2f}%')])
    svg(out/"pilot-coverage.svg","Candidate coverage by GT size",
        "Any archived box with IoU >= 0.50; diagnostic ceiling, not operating-point recall.",760,245,body)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("train_csv",type=Path)
    parser.add_argument("--output",type=Path,default=Path(__file__).parent)
    args = parser.parse_args()
    result = verify(args.archive,args.train_csv)
    (args.output/"quality-pilot-acceptance.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    plot(result,args.output)
    print(f"{result['verdict']} | {result['zip_sha256']}")

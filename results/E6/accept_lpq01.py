"""Verify LPQ-01 evidence and attribute frozen predictions without fitting."""
import hashlib
import io
import json
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile

import numpy as np
import torch
from sklearn.metrics import average_precision_score

from results.E6.run_p1 import HERE, classify, frozen, read, trace
from results.E6.run_e5_background_gate import summarize
from results.E7.round2.soft_nms_last import size_index
from src.progress import work_progress
from src.rsna_reference import overlap


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canon(value):
    return json.dumps(value, sort_keys=True, allow_nan=False).encode()


def equal(actual, expected):
    if isinstance(expected, dict):
        return all(k in actual and equal(actual[k], v) for k, v in expected.items())
    if isinstance(expected, float):
        return abs(actual-expected) <= 1e-12
    return actual == expected


def check_shapes(ck):
    expected = {"0.weight": (16,1,3,3), "3.weight": (32,16,3,3),
                "6.weight": (64,32,3,3), "10.weight": (1,64)}
    for k, shape in expected.items():
        if tuple(ck["model"][k].shape) != shape:
            raise ValueError(f"Checkpoint architecture differs at {k}")
    if not all(bool(torch.isfinite(v).all()) for v in ck["model"].values()):
        raise ValueError("Nonfinite checkpoint weights")


def attribute(dev, score_by_image, cfg):
    policy = frozen()[1]["A"]
    cuts = read(HERE.parent/"round1/calibration.json")["protocol"]["gt_size_cutoffs"]
    arms = {k: [] for k in ("A","confidence","quality")}
    stats = defaultdict(Counter)
    strata = defaultdict(list)
    truth, confidence, quality = [], [], []
    changed = 0
    with work_progress("Verify frozen LPQ choices", len(dev), unit="image") as tick:
        for i, row in enumerate(dev):
            pred, gt = row["predictions"], row["gt"]
            base = [b for _,b in trace(pred,policy)[0]]
            arms["A"].append(list(enumerate(base)))
            base_matched, base_kinds = classify(arms["A"][-1],gt)
            base_hits = set(base_matched)
            stats["A"].update(base_kinds.values())
            ranks = sorted((j for j,b in enumerate(pred) if cfg["low"][0]<b[0]<=cfg["low"][1]),
                           key=lambda j:(-pred[j][0],j))
            scores = score_by_image.get(i,{})
            if ranks != list(scores):
                raise ValueError("Candidate score coverage or rank sequence differs")
            remaining = set(range(len(gt)))-base_hits
            for j in ranks:
                best,g = max(((overlap(pred[j][2:],gt[g]),g) for g in remaining),default=(0,-1))
                hit = best>.50
                if hit:
                    remaining.remove(g)
                truth.append(hit)
                confidence.append(pred[j][0])
                quality.append(scores[j])
            top = ranks[0] if ranks else None
            chosen = max(ranks,key=lambda j:(scores[j],-j)) if ranks else None
            changed += chosen != top
            values = []
            for arm,j in (("confidence",top),("quality",chosen)):
                donor = [[pred[top][0],*pred[j][1:]]] if j is not None else []
                selected = list(enumerate(base+donor))
                arms[arm].append(selected)
                matched,kinds = classify(selected,gt)
                stats[arm].update(kinds.values())
                if donor:
                    stats[arm]["donor_"+kinds[len(base)]] += 1
                gains, losses = set(matched)-base_hits, base_hits-set(matched)
                stats[arm]["gained"] += len(gains)
                stats[arm]["lost"] += len(losses)
                for l, seq in (("gained",gains),("lost",losses)):
                    for g in seq:
                        stats[arm][f"{l}_size_{size_index(gt[g],cuts)}"] += 1
                values.append(int(bool(donor) and kinds[len(base)]=="TP"))
            strata[row["group"]].append(values[1]-values[0])
            tick()
    reports = {k:summarize(dev,v,cuts)[0] for k,v in arms.items()}
    groups = [np.asarray(strata[k]) for k in sorted(strata)]
    rng = np.random.default_rng(42)
    draws = []
    with work_progress("Paired low-confidence donor TP CI", 20000, unit="draw") as tick:
        for _ in range(20000):
            draws.append(sum(g[rng.integers(len(g),size=len(g))].sum() for g in groups))
            tick()
    return reports, stats, {
        "changed_choices":changed, "eligible_candidates":len(truth), "positive_labels":sum(truth),
        "candidate_ap":{"confidence":average_precision_score(truth,confidence),
                        "quality":average_precision_score(truth,quality)},
        "donor_tp_difference_ci95":np.quantile(draws,[.025,.975]).tolist(),
    }


def main():
    started = perf_counter()
    root = Path("_inbox/E6")
    intake = root/"lpq01-intake.zip"
    digest = sha(intake.read_bytes())
    if digest != intake.with_suffix(".zip.sha256").read_text().split()[0]:
        raise ValueError("Intake SHA differs")
    with ZipFile(intake) as z:
        manifest = json.loads(z.read("intake-manifest.json"))
        names = z.namelist()
        if (z.testzip() or len(names)!=len(set(names))
                or set(names)!=set(manifest["files"])|{"intake-manifest.json"}
                or any(sha(z.read(n))!=h for n,h in manifest["files"].items())):
            raise ValueError("ZIP or member verification failed")
        load = lambda n: json.loads(z.read(n))
        cfg = load("config.json")
        expected = dict(batch=64,context=1.5,crop=64,epochs=3,low=[.05,.10],lr=.001,match=.5,
                        real=True,release="lpq01-v1",seed=42,shard=32,smoke_only=False,
                        tool="rsna-e6-resolution-v1.4")
        if cfg != {**expected,"sources":cfg["sources"]}:
            raise ValueError("Unexpected experiment settings")
        pre = load("evidence/preflight.json")
        if pre["roles"] != {"quality_fit":3202,"quality_dev":1067}:
            raise ValueError("Unexpected role sizes")
        smoke = load("evidence/smoke.json")
        if smoke["status"]!="PASS" or smoke["isolated"] is not True:
            raise ValueError("Missing independent Smoke receipt")
        ck = torch.load(io.BytesIO(z.read("evidence/epoch-3.pt")),map_location="cpu",weights_only=True)
        check_shapes(ck)
        steps = {int(v["step"]) for v in ck["optimizer"]["state"].values()}
        if (ck["scheduler"]["last_epoch"]!=3 or len(steps)!=1 or min(steps)<=3
                or any(g["lr"]!=.001 for g in ck["optimizer"]["param_groups"])):
            raise ValueError("Unexpected optimizer/scheduler state")
        roles = {}
        score_by_image = defaultdict(dict)
        with ZipFile(root/"e6-roi-quality-pilot-v1-private-supplement.zip") as source:
            for role in ("quality_fit","quality_dev"):
                path = f"proxy/{role}/predictions"
                raw = source.read(path+".jsonl")
                source_manifest = source.read(path+"_manifest.json")
                rows = [json.loads(line) for line in raw.splitlines()]
                if cfg["sources"][role] != [len(rows),sha(raw),sha(source_manifest)]:
                    raise ValueError("Proxy source SHA differs")
                roles[role] = {r["patientId"] for r in rows}
                count = 0
                for i, part in enumerate(pre["shards"][role]):
                    block = rows[count:count+32]
                    hashes = part["native_sha256"]
                    if (len(block)!=part["images"] or len(hashes)!=len(block)
                            or any(len(h)!=64 or any(c not in "0123456789abcdef" for c in h) for h in hashes)
                            or part["ordered_ids_sha256"]!=sha(canon([r["patientId"] for r in block]))
                            or part["binding"]!=sha(canon([sha(canon(cfg)),role,block,hashes]))):
                        raise ValueError("Preflight shard binding differs")
                    if role=="quality_dev":
                        for image,rank,value in load(f"evidence/dev-inference-{i:04d}.json"):
                            if not count<=image<count+len(block) or rank in score_by_image[image] or not np.isfinite(value):
                                raise ValueError("Invalid exported dev score")
                            score_by_image[image][rank]=value
                    count += len(block)
                if count!=len(rows) or len(roles[role])!=count:
                    raise ValueError("Incomplete or duplicate role coverage")
        if roles["quality_fit"] & roles["quality_dev"]:
            raise ValueError("Overlapping role membership")
        evaluation = load("evidence/evaluation.json")
        if evaluation["synthetic"] is not False or evaluation["decision"]!="exploratory-only":
            raise ValueError("Expected full historical-dev exploratory run")
    reports, stats, extra = attribute(rows,score_by_image,cfg)
    if any(not equal(reports[k],{n:v for n,v in e.items() if n not in ("interventions","newly_boxed_background")})
           for k,e in evaluation.items() if k in reports):
        raise ValueError("Saved summary differs from fixed-prediction replay")
    result = dict(intake_sha256=digest, members=len(names),roles=pre["roles"],optimizer_steps=next(iter(steps)),
                  evaluation=evaluation, attribution=stats,diagnostics=extra, seconds=perf_counter()-started)
    print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))


if __name__ == "__main__":
    main()

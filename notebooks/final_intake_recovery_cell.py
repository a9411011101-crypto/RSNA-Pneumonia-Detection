"""Paste this entire cell after Smoke CSV generation to recover the Intake."""
import hashlib
import io
import json
import zipfile
from collections import Counter
from contextlib import nullcontext


def package_intake(run, members, stage=None):
    """Hash and archive the same immutable bytes, including the stage log."""
    payloads = {p.name: p.read_bytes() for p in members}
    if len(payloads) != len(members):
        raise ValueError("Intake 成員名稱重複")
    manifest = {n: hashlib.sha256(b).hexdigest() for n, b in payloads.items()}
    manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode()
    archive = run / "final-intake.zip"
    temp = archive.with_suffix(".pending")
    with (stage if stage is not None else nullcontext()), zipfile.ZipFile(temp, "w") as z:
        for name, data in payloads.items():
            z.writestr(name, data)
        z.writestr("intake-manifest.json", manifest_bytes)
    with zipfile.ZipFile(temp) as z:
        if (len(z.namelist()) != len(manifest) + 1
                or set(z.namelist()) != {*manifest, "intake-manifest.json"}
                or z.testzip() is not None
                or z.read("intake-manifest.json") != manifest_bytes
                or any(hashlib.sha256(z.read(n)).hexdigest() != h for n, h in manifest.items())):
            raise RuntimeError("Intake 內容、CRC 或 SHA-256 不符")
    temp.replace(archive)
    digest = sha(archive)
    atomic(run / "intake-manifest.json", manifest_bytes)
    atomic(archive.with_suffix(".zip.sha256"), (digest + "\n").encode())
    if archive.with_suffix(".zip.sha256").read_text().strip() != sha(archive):
        raise RuntimeError("已發布 Intake SHA-256 不符")
    return archive, digest


def smoke_candidate_counts(run, role, ids, weight):
    counts = Counter()
    conf = [[], []]
    seen = []
    for path in sorted((run / "predictions").glob(f"{role}-*.json")):
        sidecar = load(path.with_suffix(path.suffix + ".json"))
        key = sidecar["key"]
        if sha(path) != sidecar["sha256"] or key["weight"] != weight:
            raise ValueError(f"Smoke 封存或模型摘要不符：{path.name}")
        original, flipped = load(path)
        if [r["patientId"] for r in original] != key["ids"]:
            raise ValueError("Smoke 批次 ID 不符")
        for a, b in zip(original, flipped, strict=True):
            if a["patientId"] != b["patientId"]:
                raise ValueError("Smoke 視角 ID 不符")
            seen.append(a["patientId"])
            orig, flip = boxes(a), flipped_xywh1024(b)
            features = match(orig, flip)
            for values, rows in zip(conf, (orig, flip), strict=True):
                values.extend(row[0] for row in rows)
            scores = [arms(row[0], f["r"])["T2"] for row, f in zip(orig, features, strict=True)]
            kept, d3 = final_boxes(a, b)
            counts.update(images=1, matched=sum(f["paired"] for f in features),
                          t2_entry=sum(s > .10 for s in scores), after_soft_nms=len(kept),
                          d3=len(d3), serialized=len(prediction_string(d3, a["size"], .05).split()) // 5)
    if seen != list(ids):
        raise ValueError(f"Smoke {role} 缺少完整逐框批次")
    return {**counts, "raw_original": len(conf[0]), "raw_flip": len(conf[1]),
            "confidence_quantiles_p0_p50_p95_p100": {
                name: np.quantile(values, [0, .5, .95, 1]).tolist() if values else None
                for name, values in zip(("original", "flip"), conf, strict=True)}}


members = [RUN / name for name in (
    "identity.json", "split-receipt.json", "training-complete.json", "results.csv", "args.yaml",
    "evaluation.json", "submission-receipt.json", "performance.png", "size-recall.png",
    "learning-rate.png", "stage-log.jsonl", "best.pt")]
members.append(csv_path)
if MODE == "smoke":
    (RUN / "smoke-pass.json").unlink(missing_ok=True)
    checkpoint = load(RUN / "training-complete.json")
    receipt = load(RUN / "submission-receipt.json")
    if (not SPLIT_OK or load(RUN / "split-receipt.json") != split_sha
            or checkpoint["epochs"] != 1 or checkpoint["best_sha256"] != sha(RUN / "best.pt")
            or receipt["rows"] != 16 or receipt["sha256"] != sha(csv_path)
            or receipt["weight_sha256"] != checkpoint["best_sha256"]
            or load(RUN / "evaluation.json")["total_images"] != 16):
        raise RuntimeError("Smoke 必要驗收不符")
    diagnostics = {role: smoke_candidate_counts(RUN, role, ids, checkpoint["best_sha256"])
                   for role, ids in (("val", val_ids), ("test", test_ids))}
    if (diagnostics["test"]["serialized"] != receipt["boxes"]
            or diagnostics["val"]["d3"] != load(RUN / "evaluation.json")["submitted_boxes"]):
        raise RuntimeError("Smoke 封存重算與正式回執不符")
    print(json.dumps(diagnostics, ensure_ascii=False, indent=2))
    target = RUN / "smoke-candidate-diagnostics.json"
    dump(target, diagnostics)
    members.append(target)
archive, digest = package_intake(RUN, members, monitor("Intake 封裝"))
if MODE == "smoke":
    dump(RUN / "smoke-pass.json", {"split": split_sha, "env": ENV, "contract": identity["contract"]})
    print("Smoke PASS")
print(archive, digest)

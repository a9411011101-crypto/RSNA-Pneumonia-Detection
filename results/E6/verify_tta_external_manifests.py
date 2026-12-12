"""Verify the three locally received E1 flip Manifest files without private rows."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

SIZES = {"calibration":2668,"held_out":2669,"test":3000}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify(folder, split, e1, tool):
    formal = json.loads(Path("results/external/external_evaluation_manifest.json").read_bytes())
    protocol = json.loads(Path("results/E3/phase2/manifest.json").read_bytes())["settings"]
    raw = Path(split).read_bytes()
    official_split = json.loads(Path("results/E7/round2/soft_nms_score_freeze.json").read_bytes())["source"]
    if sha(raw)!=official_split["phase1_split_sha256"]:
        raise ValueError("E3 roles differ")
    roles = json.loads(raw)
    with ZipFile(tool) as z:
        impl = sha(z.read("results/E6/archive_e1_flip.py"))
        proof = sha(z.read("results/E1/report-manifest.json"))
    with ZipFile(e1) as z:
        if sha(z.read("E1/manifest.json"))!=formal["archives"]["E1"]["archive_manifest_sha256"]:
            raise ValueError("Original Test E1 archive differs")
        roles["test"] = [r["patientId"] for k in sorted(z.namelist()) if "batch-" in k
                         for r in json.loads(z.read(k))["rows"]]
    report = {}
    for name,n in SIZES.items():
        payload = (Path(folder)/f"e1-flip-{name}-manifest.json").read_bytes()
        data = json.loads(payload)
        ids = roles[name]
        expected = {"partition":name,"view":"horizontal_flip","batch":16,"floor":.001,
                    "nms_iou":.70,"max_det":300,"image_size":512,"row_schema":"e1-flip-xyxy512-v2",
                    "dtype":"float32","ultralytics":"8.3.40","model":"E1",
                    "checkpoint_sha256":protocol["models"]["E1"]["best_sha256"],
                    "checkpoint_source_receipt_sha256":proof,"implementation_sha256":impl,
                    "ordered_ids_sha256":sha("\n".join(ids).encode())}
        expected.update({"sample":formal["sample_sha256"],"image_source":formal["test_zip_sha256"]}
                        if name=="test" else {"split":sha(raw)})
        if (len(ids)!=n or len(set(ids))!=n or any(data["settings"].get(k)!=v for k,v in expected.items())
            or set(data["files"])!={f"batch-{i:05d}.json" for i in range((n+15)//16)}
            or any(len(e["sha256"])!=64 or e["bytes"]<=0 for e in data["files"].values())):
            raise ValueError(f"{name} Manifest differs from fixed protocol")
        report[name] = {"manifest_sha256":sha(payload),"expected_images":n,
                        "declared_batches":len(data["files"]),"settings":data["settings"]}
    if report["calibration"]["settings"]["image_source"]!=report["held_out"]["settings"]["image_source"]:
        raise ValueError("Validation PNG sources differ")
    return {"manifest_verification":"PASS","flip_batch_payloads":"PENDING","partitions":report}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("folder","split","e1","tool","output"):
        p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    data=verify(a.folder,a.split,a.e1,a.tool)
    with a.output.open("x",encoding="utf-8") as out:
        json.dump(data,out,indent=2)

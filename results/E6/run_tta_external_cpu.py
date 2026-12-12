"""Evaluate and export frozen A + T2 from a private CPU intake bundle."""
import argparse
import json
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile

from results.E6.archive_e1_flip import flipped_xywh1024, validate_flip_rows
from results.E6.export_p1 import boxes
from results.E6.run_p1 import HERE, RESULTS, bootstrap, load_e1, metrics, read, sha, trace, write
from results.E7.round2.soft_nms_dual import frozen, load_holdout
from results.E7.round2.e1_transfer_export import csv_rows
from src import leaderboard as lb
from src.e6_tta import arms, match
from src.leaderboard_batch import batches, csv_bytes, strings
from src.progress import work_progress


def outputs(original, flip, policy, mode):
    if mode=="A":
        return trace(original,policy)[0]
    features=match(original,flipped_xywh1024(flip))
    updated=[[arms(b[0],f["r"])[mode],*b[1:]] for b,f in zip(original,features,strict=True)]
    return trace(updated,policy)[0]


def load_flip(bundle, folder, partition, ids, acceptance):
    receipt=acceptance["partitions"][partition]
    prefix=partition+"/"
    manifest=bundle.read(prefix+"manifest.json")
    if sha(manifest)!=receipt["manifest_sha256"]:
        raise ValueError("Private Manifest differs from accepted receipt")
    data=json.loads(manifest)
    names=["manifest.json",*data["files"]]
    if sorted(n for n in bundle.namelist() if n.startswith(prefix)) != sorted(prefix+n for n in names):
        raise ValueError("Private ZIP members differ")
    folder.mkdir()
    with work_progress(f"Extract {partition} batches",len(names),unit="file") as tick:
        for name in names:
            if Path(name).name!=name:
                raise ValueError("Invalid batch name")
            (folder/name).write_bytes(bundle.read(prefix+name))
            tick()
    return batches(folder,data["settings"],ids,
                   validator=partial(validate_flip_rows,partition=partition))


def run(args):
    start=perf_counter()
    intake_hash=lb.sha256(args.intake,show_progress=True)
    if intake_hash != args.intake.with_suffix(".zip.sha256").read_text().strip().split()[0]:
        raise ValueError("Private intake SHA differs")
    acceptance_path=RESULTS/"E6/tta-external-source-receipt.json"
    acceptance=read(acceptance_path)
    _,policies=frozen()
    policy=policies["A"]
    names=("A","T1","T2")
    official=read(RESULTS/"external/external_evaluation_manifest.json")
    if args.output.exists():
        raise FileExistsError(args.output)
    args.output.mkdir()
    freeze={"candidate":"A+T2","joint_protocol_sha256":sha((RESULTS/"E6/exploratory-external-protocol.json").read_bytes()),
            "accepted_manifest_receipt_sha256":sha(acceptance_path.read_bytes()),"policy":policy,
            "intake_sha256":intake_hash,"weight":.05,"control":"T1 = .95s + .025","matching":"src.e6_tta.match",
            "implementation_sha256":sha(Path(__file__).read_bytes()),
            "matcher_sha256":sha((lb.REPO/"src/e6_tta.py").read_bytes())}
    write(args.output/"tta-freeze.json",freeze)
    cuts=read(HERE.parent/"round1/calibration.json")["protocol"]["gt_size_cutoffs"]
    with ZipFile(args.intake) as bundle, TemporaryDirectory(dir=args.output) as tmp:
        temp=Path(tmp)
        for partition in ("calibration","held_out"):
            rows,source=load_e1(args.archive,args.split) if partition=="calibration" else load_holdout(args)
            flipped=load_flip(bundle,temp/partition,partition,[r["patientId"] for r in rows],acceptance)
            selected={k:[] for k in names}
            with work_progress(f"Fixed A/T1/T2 {partition}",len(rows),unit="image") as tick:
                for row,fl in zip(rows,flipped,strict=True):
                    for mode in names:
                        selected[mode].append(outputs(row["predictions"],fl,policy,mode))
                    tick()
            results={k:metrics(rows,v,policy,cuts,k) for k,v in selected.items()}
            expected=.19429279879979997 if partition=="calibration" else .210057
            if abs(results["A"]["ap"]-expected)>5e-7:
                raise ValueError("Frozen A reference differs")
            write(args.output/f"{partition}.json",{"metrics":results,"source":source,"images":len(rows),
                                                   "paired_bootstrap":bootstrap(rows,selected,names)})
        original=temp/"original"
        original.mkdir()
        with ZipFile(args.test_e1) as z:
            manifest=z.read("E1/manifest.json")
            if sha(manifest)!=official["archives"]["E1"]["archive_manifest_sha256"]:
                raise ValueError("Original Test Manifest differs")
            meta=json.loads(manifest)
            (original/"manifest.json").write_bytes(manifest)
            for name in meta["files"]:
                if Path(name).name!=name:
                    raise ValueError("Invalid original filename")
                (original/name).write_bytes(z.read("E1/"+name))
        if args.sample:
            ids=lb.sample_ids(args.sample)
            if lb.sha256(args.sample)!=official["sample_sha256"]:
                raise ValueError("Official sample identity differs")
        else:
            # Original archive is already bound to the official Sample by its verified Manifest.
            ids=[row["patientId"] for name in sorted(meta["files"])
                 for row in read(original/name)["rows"]]
        if (len(ids)!=3000 or len(set(ids))!=3000 or meta["settings"]["sample_sha256"]!=official["sample_sha256"]
                or sha("\n".join(ids).encode())!=acceptance["partitions"]["test"]["settings"]["ordered_ids_sha256"]):
            raise ValueError("Official Test order differs")
        base=batches(original,meta["settings"],ids)
        if sha(csv_bytes(strings(base,"D0",{"t":.10})))!=official["csvs"]["E1"]["submission_csv_sha256"]:
            raise ValueError("Historical E1 CSV byte parity failed")
        flips=load_flip(bundle,temp/"test","test",ids,acceptance)
        def render(mode):
            with work_progress(f"Serialize {mode}",len(base),unit="image") as tick:
                for raw,fl in zip(base,flips,strict=True):
                    if raw["size"]!=fl["size"]:
                        raise ValueError("Native Test dimensions differ")
                    kept=outputs(boxes(raw),fl,policy,mode)
                    yield raw["patientId"],lb.prediction_string(((b[0],raw["boxes"][i][1:]) for i,b in kept),
                                                                raw["size"],.05)
                    tick()
        prior=read(HERE/"soft_nms_dual_export_receipt.json")["candidates"]["A"]["validation"]["submission_csv_sha256"]
        if sha(csv_bytes(render("A")))!=prior:
            raise ValueError("A Stage 2 byte parity failed")
        encoded=csv_bytes(render("T2"))
        if encoded!=csv_bytes(render("T2")) or sha(encoded)==prior:
            raise ValueError("T2 determinism or baseline duplication failed")
        path=args.output/"E6-A-TTA-consistency-stage2.csv"
        path.write_bytes(encoded)
        result=lb.validate(path,ids,{r["patientId"]:r["size"] for r in base},confidence=.05)
        write(args.output/"export-receipt.json",{"csv_sha256":sha(encoded),"name":path.name,
                                                "freeze_sha256":sha((args.output/"tta-freeze.json").read_bytes()),
                                                "validation":result,"deterministic_recomputation":True,
                                                "sample_order_evidence":"sample CSV" if args.sample else "official archive and E1 byte parity",
                                                "wall_seconds":perf_counter()-start})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("archive","split","e1","e1-receipt","test-e1","sample","intake","output"):
        p.add_argument("--"+key,type=Path,required=key!="sample")
    run(p.parse_args())

"""Frozen T1 and D3 Stage 2 export; no model inference or scoring."""
import argparse
import csv
import io
import json
import subprocess
from pathlib import Path
from zipfile import ZipFile

from results.E6.archive_e1_flip import flipped_xywh1024, validate_flip_rows
from results.E6.export_p1 import boxes
from results.E6.replay_tta_external_test import verified_rows
from results.E6.run_p1 import HERE, RESULTS, read, sha, write
from results.E6.run_tta_external_cpu import outputs
from results.E6.tfm01 import midpoint
from src import leaderboard as lb
from src.dataset import sha256
from src.e6_tta import inverse, match
from src.leaderboard_batch import csv_bytes, strings
from src.progress import work_progress

ROOT = Path("_inbox")
E1 = ROOT/"E7/E1_Test_Archive.zip"
FLIP = ROOT/"E6/tta/e6-tta-flip-v14-cpu-intake.zip"
T2_DIR = ROOT/"E6/tta/external-cpu-v1"
DEST = ROOT/"E6/final-stage2-pair-v1"
FREEZE = RESULTS/"E6/final-stage2-pair-freeze.json"
NAMES = {"T1":"E6-E1-A-T1-stage2.csv", "D3":"E6-TTA-TFM01-D3-stage2.csv"}
CODE = ("results/E6/export_final_pair.py","results/E6/tfm01.py","results/E6/run_tta_external_cpu.py",
        "results/E6/archive_e1_flip.py","results/E6/replay_tta_external_test.py","results/E6/export_p1.py",
        "src/e6_tta.py","src/leaderboard.py","src/leaderboard_batch.py","src/e5_fusion.py",
        "results/E7/round2/e1_transfer_complement.py","results/E6/run_p1.py","src/dataset.py")


def code_sha(path):
    return sha(Path(path).read_bytes().replace(b"\r\n", b"\n"))


def historical():
    path = RESULTS/"external/external_evaluation_summary.csv"
    with path.open(encoding="utf-8-sig",newline="") as stream:
        rows = {r["experiment"]:r["submission_csv_sha256"] for r in csv.DictReader(stream)}
    rows["E7-R1"] = read(RESULTS/"E7/round1/external-acceptance.json")["submission"]["submission_csv_sha256"]
    for name,value in read(HERE/"soft_nms_dual_export_receipt.json")["candidates"].items():
        rows["E7-"+name] = value["validation"]["submission_csv_sha256"]
    rows["E7-LQ"] = read(HERE/"e1-transfer-export-receipt.json")["validation"]["submission_csv_sha256"]
    for key in ("p1","tta"):
        rows["E6-"+key] = read(RESULTS/f"E6/{key}-external-score.json")["csv_sha256"]
    return rows


def create_freeze():
    original = read(RESULTS/"external/external_evaluation_manifest.json")
    accepted = read(RESULTS/"E6/tta-external-source-receipt.json")["partitions"]["test"]
    baseline = read(RESULTS/"E6/tta-external-score.json")
    prior = T2_DIR/"tta-freeze.json"
    if sha256(prior) != baseline["freeze_sha256"]:
        raise ValueError("Historical T2 Freeze differs")
    t2 = read(prior)
    if sha256(FLIP)!=t2["intake_sha256"] or sha256(E1)!=read(HERE/"e1-transfer-export-receipt.json")["archive_zip_sha256"]:
        raise ValueError("Private source ZIP differs")
    return {
        "run_id":"e6-final-stage2-pair-v1","status":"jointly_frozen_pending_manual_submission",
        "base_commit":subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
        "implementation_sha256":{name:code_sha(name) for name in CODE},
        "implementation_hash_encoding":"source bytes with CRLF normalized to LF",
        "source":{"e1_zip":sha256(E1),"flip_zip":t2["intake_sha256"],
                  "e1_manifest":original["archives"]["E1"]["archive_manifest_sha256"],
                  "flip_manifest":accepted["manifest_sha256"],"ordered_ids":accepted["settings"]["ordered_ids_sha256"],
                  "samples":original["sample_sha256"],"t2_freeze":baseline["freeze_sha256"],
                  "t2_csv":baseline["csv_sha256"],"e1_csv":original["csvs"]["E1"]["submission_csv_sha256"]},
        "A_policy":t2["policy"],"order":[
            {"sequence":7,"variant":"T1","name":NAMES["T1"],"score":"0.95*s + 0.025, then A; original boxes"},
            {"sequence":8,"variant":"D3","name":NAMES["D3"],
             "score":"fixed T2: 0.95*s + 0.05*r, then A; scores unchanged by D3",
             "geometry":"same T2 match and retained order; equal center midpoint in 1024 XYWH, fixed width and height; skip unmatched or out-of-frame"}],
        "pairing":"original rank and inverse flipped rank; existing greedy IoU>=0.50; r=IoU*sqrt(min(s,q)/max(s,q))",
        "coordinates":"archives 512 XYXY, native width/height per image; inverse flip & midpoint in 1024 XYWH; final projection back to 512 XYXY",
        "serialization":"historical lb.prediction_string at strict >0.05; native clip, floor start / ceil end; repr score; fixed patient order; UTF-8 CSV CRLF",
        "historical_csv_sha256":historical(),
        "limits":["exploratory external evaluation", "T1 historical control and D3 Research Value unchanged",
                  "shared models and repeated hidden test; no prediction of external gain",
                  "both CSVs must pass before first manual upload; no changes after score",
                  "E0 Historical original CSV SHA unavailable in official ledger; server upload bytes not independently verifiable"],
    }


def render(base, flips, policy, variant):
    for row,flip in zip(base,flips,strict=True):
        orig=boxes(row)
        kept=outputs(orig,flip,policy,"T1" if variant=="T1" else "T2")
        if variant=="D3":
            aligned=flipped_xywh1024(flip)
            pairs=match(orig,aligned,include_source_index=True)
        values=[]
        for candidate,b in kept:
            coords=row["boxes"][candidate][1:]
            if variant=="D3":
                j=pairs[candidate].get("flip_index")
                if j is not None:
                    updated=midpoint(b[2:],inverse(aligned[j])[2:])
                    if updated[2:]!=b[4:]:
                        raise ValueError("D3 changed original dimensions")
                    if updated!=b[2:]:
                        x,y,w,h=updated
                        coords=[x/2,y/2,(x+w)/2,(y+h)/2]
            values.append((b[0],coords))
        yield row["patientId"],lb.prediction_string(values,row["size"],.05)


def csv_rows(raw):
    return list(csv.reader(io.StringIO(raw.decode(),newline="")))[1:]


def differences(old,new):
    changes={"changed_prediction_strings":0,"changed_box_counts":0,
             "newly_boxed_images":0,"newly_empty_images":0,"changed_score_sequences":0}
    for (pid,a),(qid,b) in zip(csv_rows(old),csv_rows(new),strict=True):
        if pid!=qid:
            raise ValueError("Comparison order differs")
        changes["changed_prediction_strings"]+=a!=b
        changes["changed_box_counts"]+=len(a.split())!=len(b.split())
        changes["newly_boxed_images"]+=not a and bool(b)
        changes["newly_empty_images"]+=bool(a) and not b
        changes["changed_score_sequences"]+=a.split()[::5]!=b.split()[::5]
    return changes


def export(output):
    p=read(FREEZE)
    binding=p["source"]
    if any(code_sha(name)!=v for name,v in p["implementation_sha256"].items()):
        raise ValueError("Frozen code SHA mismatch")
    if historical()!=p["historical_csv_sha256"]:
        raise ValueError("Historical duplicate ledger differs")
    for path,key in ((E1,"e1_zip"),(FLIP,"flip_zip"),(T2_DIR/"tta-freeze.json","t2_freeze")):
        if sha256(path)!=binding[key]:
            raise ValueError("Private input SHA differs")
    with ZipFile(E1) as original, ZipFile(FLIP) as flipped:
        for bundle,prefix in ((original,"E1/"),(flipped,"test/")):
            m=read_manifest(bundle,prefix)
            names=[n for n in bundle.namelist() if n.startswith(prefix)]
            if sorted(names)!=sorted([prefix+"manifest.json",*[prefix+n for n in m["files"]]]) or len(m["files"])!=188:
                raise ValueError("Test ZIP inventory differs")
        base=list(verified_rows(original,"E1/",binding["e1_manifest"]))
        flips=list(verified_rows(flipped,"test/",binding["flip_manifest"]))
        m=read_manifest(original,"E1/")["settings"]
        if m["sample_sha256"]!=binding["samples"]:
            raise ValueError("Official sample hash differs")
    ids=[r["patientId"] for r in base]
    if len(ids)!=3000 or len(set(ids))!=3000 or sha("\n".join(ids).encode())!=binding["ordered_ids"]:
        raise ValueError("Unexpected sample inventory")
    for a,b in zip(base,flips,strict=True):
        if (a["patientId"],a["size"])!=(b["patientId"],b["size"]) or len(a["boxes"])>300:
            raise ValueError("Source pairing mismatch")
        boxes(a)
    validate_flip_rows(flips,ids,"test")
    if sha(csv_bytes(strings(base,"D0",{"t":.10})))!=binding["e1_csv"]:
        raise ValueError("Historical E1 replay differs")
    with work_progress("T2 byte replay",1) as tick:
        t2=csv_bytes(render(base,flips,p["A_policy"],"T2"))
        if sha(t2)!=binding["t2_csv"] or t2!=(T2_DIR/"E6-A-TTA-consistency-stage2.csv").read_bytes():
            raise ValueError("Historical T2 replay differs")
        tick()
    encoded={}; comparisons={}
    for variant in NAMES:
        with work_progress(f"Render {variant}",len(ids),unit="image") as tick:
            def rows():
                for row in render(base,flips,p["A_policy"],variant):
                    tick()
                    yield row
            encoded[variant]=csv_bytes(rows())
        if sha(encoded[variant]) in p["historical_csv_sha256"].values():
            raise ValueError(f"{variant} duplicates historical output")
        comparisons[variant]=differences(t2,encoded[variant])
    if encoded["T1"]==encoded["D3"] or any(comparisons["D3"][k]
            for k in ("changed_box_counts","newly_boxed_images","newly_empty_images","changed_score_sequences")):
        raise ValueError("Pair duplicate or D3 invariants failed")
    output.mkdir(parents=True,exist_ok=False)
    sizes={r["patientId"]:r["size"] for r in base}
    validated={}
    for variant,data in encoded.items():
        path=output/NAMES[variant]
        path.write_bytes(data)
        validated[variant]={"name":path.name,**lb.validate(path,ids,sizes,confidence=.05),
                            "vs_t2":comparisons[variant]}
        path.with_suffix(".csv.sha256").write_text(sha(data)+"\n",encoding="ascii")
    write(output/"validation.json",{
        "freeze_sha256":sha256(FREEZE),"T2_byte_replay":"PASS","E1_byte_replay":"PASS",
        "verified_batches_per_view":188,"historical_distinct_hashes_checked":len(set(
            x for x in p["historical_csv_sha256"].values() if x)),
        "history_without_hash":[k for k,v in p["historical_csv_sha256"].items() if not v],
        "results":validated})


def read_manifest(z,prefix):
    return json.loads(z.read(prefix+"manifest.json"))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("freeze","export"))
    parser.add_argument("--output",type=Path,default=DEST)
    args=parser.parse_args()
    if args.action=="freeze":
        write(FREEZE,create_freeze())
    else:
        export(args.output)


if __name__=="__main__":
    main()

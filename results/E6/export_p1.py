"""CPU-only P1 Stage 2 export from verified private E1/E2 batch folders."""
import argparse
from pathlib import Path

from results.E6.run_p1 import HERE, RESULTS, oracle_output, read, select, sha, trace, write
from src import leaderboard as lb
from src.leaderboard_batch import batches, csv_bytes, strings
from src.progress import work_progress

NAME = "E6-P1-B-E2-point-rescue-stage2.csv"


def boxes(row):
    result = []
    for s,x,y,u,v in row["boxes"]:
        if not (0 < s <= 1 and 0 <= x < u <= 512 and 0 <= y < v <= 512):
            raise ValueError("Invalid 512 XYXY candidate")
        result.append([s,0,2*x,2*y,2*(u-x),2*(v-y)])
    return result


def render(rows, donors, policy, include_donor=True):
    for row, donor in zip(rows,donors,strict=True):
        if (row["patientId"],row["size"]) != (donor["patientId"],donor["size"]):
            raise ValueError("Test image identity or size differs")
        raw = boxes(row)
        base,_ = trace(raw,policy)
        item,_ = select(raw,boxes(donor),base) if include_donor else (None,None)
        kept = oracle_output(base,[(item[0]+300,item[1])] if item else [],set())
        yield row["patientId"],lb.prediction_string(
            ((b[0],(b[2]/2,b[3]/2,(b[2]+b[4])/2,(b[3]+b[5])/2)) for _,b in kept),
            row["size"],.10)


def run(args):
    freeze_path = RESULTS/"E6/p1-external-freeze.json"
    freeze = read(freeze_path)
    if sha((RESULTS/"E6/run_p1.py").read_bytes()) != freeze["selection_source_sha256"]:
        raise ValueError("P1 source differs from frozen implementation")
    ids = lb.sample_ids(args.sample)
    cfg = freeze["test_settings"]
    if len(ids)!=3000 or len(set(ids))!=3000 or lb.sha256(args.sample)!=cfg["sample_sha256"]:
        raise ValueError("Stage 2 sample identity differs")
    official = read(RESULTS/"external/external_evaluation_manifest.json")
    rows = []
    for name,path,expected in (("E1",args.e1,official["archives"]["E1"]["archive_manifest_sha256"]),
                               ("E2",args.e2,freeze["E2_test_manifest_sha256"])):
        manifest = path/"manifest.json"
        if lb.sha256(manifest)!=expected:
            raise ValueError(f"{name} manifest SHA differs")
        settings=read(manifest)["settings"]
        if any(settings[k]!=v for k,v in cfg.items() if k!="checkpoint_sha256"):
            raise ValueError(f"{name} candidate contract differs")
        rows.append(batches(path,settings,ids))
    first, second = rows
    if sha(csv_bytes(strings(first,"D0",{"t":.10}))) != official["csvs"]["E1"]["submission_csv_sha256"]:
        raise ValueError("E1 fails byte parity")
    policy=freeze["B_policy"]
    b_hash=read(HERE/"soft_nms_dual_export_receipt.json")["candidates"]["B"]["validation"]["submission_csv_sha256"]
    if sha(csv_bytes(render(first,second,policy,False)))!=b_hash:
        raise ValueError("Frozen B fails byte parity")
    encoded=csv_bytes(render(first,second,policy))
    if encoded!=csv_bytes(render(first,second,policy)):
        raise ValueError("Nondeterministic export")
    if sha(encoded)==b_hash:
        raise ValueError("P1 identical to B, retain submission budget")
    args.output.mkdir(parents=True,exist_ok=False)
    path=args.output/NAME
    path.write_bytes(encoded)
    validated=lb.validate(path,ids,{r["patientId"]:r["size"] for r in first},confidence=.10)
    write(args.output/"p1-export-receipt.json",{"candidate":NAME,"freeze_sha256":sha(freeze_path.read_bytes()),
                                              "csv_sha256":sha(encoded),"validation":validated,
                                              "independently_recomputed_bytes":True,"B_parity":True})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("e1","e2","sample","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    run(parser.parse_args())

"""Rebuild the Test CSV in a separate process without opening Calibration or Holdout."""
import csv
import io
import json
import sys
from pathlib import Path
from zipfile import ZipFile

from results.E6.export_p1 import boxes
from results.E6.run_tta_external_cpu import outputs
from results.E6.run_p1 import RESULTS, read, sha
from src import leaderboard as lb
from src.e5_fusion import digest
from src.progress import work_progress


def verified_rows(bundle,prefix,expected):
    blob=bundle.read(prefix+"manifest.json")
    if sha(blob)!=expected:
        raise ValueError("Manifest SHA mismatch")
    manifest=json.loads(blob)
    for name,entry in sorted(manifest["files"].items()):
        raw=bundle.read(prefix+name)
        if (sha(raw),len(raw))!=(entry["sha256"],entry["bytes"]):
            raise ValueError("Batch bytes mismatch")
        obj=json.loads(raw)
        if obj["provenance"]!=digest(manifest["settings"]) or obj["sha256"]!=digest(obj["rows"]):
            raise ValueError("Batch provenance mismatch")
        yield from obj["rows"]


def verify(e1,intake,output):
    from time import perf_counter
    start=perf_counter()
    freeze=read(output/"tta-freeze.json")
    receipt=read(output/"export-receipt.json")
    official=read(RESULTS/"external/external_evaluation_manifest.json")
    test=read(RESULTS/"E6/tta-external-source-receipt.json")["partitions"]["test"]
    stream=io.StringIO(newline="")
    writer=csv.writer(stream)
    writer.writerow(lb.FIELDS)
    ids=[]
    with ZipFile(e1) as original, ZipFile(intake) as flipped, work_progress("Independent CSV replay",3000,unit="image") as tick:
        a=verified_rows(original,"E1/",official["archives"]["E1"]["archive_manifest_sha256"])
        b=verified_rows(flipped,"test/",test["manifest_sha256"])
        for row,flip in zip(a,b,strict=True):
            if (row["patientId"],row["size"])!=(flip["patientId"],flip["size"]):
                raise ValueError("Independent Test alignment differs")
            kept=outputs(boxes(row),flip,freeze["policy"],"T2")
            values=[(box[0],row["boxes"][i][1:]) for i,box in kept]
            writer.writerow((row["patientId"],lb.prediction_string(values,row["size"],.05)))
            ids.append(row["patientId"])
            tick()
    raw=stream.getvalue().encode()
    if (len(ids)!=3000 or len(set(ids))!=3000 or sha("\n".join(ids).encode())!=test["settings"]["ordered_ids_sha256"]
        or sha(raw)!=receipt["csv_sha256"] or raw!=(output/receipt["name"]).read_bytes()):
        raise ValueError("Independent CSV replay differs")
    print(json.dumps({"independent_process":"PASS","csv_sha256":sha(raw),"elapsed_seconds":perf_counter()-start}))


if __name__=="__main__":
    verify(*(Path(s) for s in sys.argv[1:]))

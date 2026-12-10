"""Build the E6 ROI Colab ZIP exclusively from the approved public Git tree."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from scripts.package_e7_quality_pilot import git

PUBLIC = (
    "configs/E0.json","configs/E7-pilot.json","configs/E7-learned-quality.json","configs/E6-roi-pilot.json",
    "results/E7/round1/calibration.json","results/E7/round2/quality-pilot-acceptance.json",
    "results/E7/round2/soft_nms_last.py","results/E7/round2/soft_nms_dual.py",
    "results/E7/round2/e1_transfer.py","results/E7/round2/e1_transfer_holdout.py",
    "results/E7/round2/e1_transfer_complement.py","results/E7/round2/verify_quality_pilot.py",
    "results/external/update_milestones.py","results/E7/decision_review.py",
    "results/E6/roi-pilot-runbook.md","results/E6/roi-pilot-crop.svg","results/E6/plot_roi_pilot.py",
    "notebooks/RSNA_E6_ROI_Pilot.ipynb","tests/test_e6_roi_pilot.py",
)


def package(commit, output):
    revision=git("rev-parse","--verify",f"{commit}^{{commit}}").decode().strip()
    files=sorted([f for f in git("ls-tree","-r","--name-only",revision,"src").decode().splitlines()
                  if f.startswith("src/") and f.endswith(".py")]+list(PUBLIC))
    manifest={"source_commit":revision,"version":"e6-roi-quality-pilot-v1.1","files":{}}
    output.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(output,"x",ZIP_DEFLATED) as z:
        for name in files:
            raw=git("show",f"{revision}:{name}")
            manifest["files"][name]={"bytes":len(raw),"sha256":sha256(raw).hexdigest()}
            z.writestr(name,raw)
        z.writestr("tool-manifest.json",json.dumps(manifest,indent=2)+"\n")
    with ZipFile(output) as z:
        if z.testzip() is not None or len(z.namelist())!=len(files)+1 or any(
            sha256(z.read(name)).hexdigest()!=detail["sha256"] for name,detail in manifest["files"].items()
        ):
            raise ValueError("Built tool package failed verification")
    digest=sha256(output.read_bytes()).hexdigest()
    with output.with_suffix(".zip.sha256").open("x",encoding="ascii") as stream:
        stream.write(f"{digest}  {output.name}\n")
    print(f"{output} | SHA-256 {digest} | {len(files)+1} members")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit",default="HEAD")
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    package(args.commit,args.output)

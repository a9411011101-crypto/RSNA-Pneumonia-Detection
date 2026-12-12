"""Build the public pilot tool ZIP using only files in a committed Git tree."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


def git(*args):
    return subprocess.check_output(["git", *args])


def package(commit, output):
    revision = git("rev-parse", "--verify", f"{commit}^{{commit}}").decode().strip()
    tracked = git("ls-tree","-r","--name-only",revision,"src").decode().splitlines()
    files = sorted([p for p in tracked if p.startswith("src/") and p.endswith(".py")] + [
        "requirements.txt","configs/E0.json","configs/E7-learned-quality.json","configs/E7-pilot.json",
        "notebooks/RSNA_E7_Quality_Pilot.ipynb","results/E7/round1/calibration.json",
        "results/E7/round2/soft_nms_last.py","results/E7/round2/learned-quality-pilot-runbook.md",
        "tests/test_e7_quality_pilot.py","tests/test_e7_learned_quality.py","tests/test_e7_numpy_ap.py",
    ])
    manifest = {"source_commit":revision,"files":{}}
    output.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(output,"x",ZIP_DEFLATED) as archive:
        for name in files:
            content = git("show",f"{revision}:{name}")
            manifest["files"][name] = {"bytes":len(content),"sha256":hashlib.sha256(content).hexdigest()}
            archive.writestr(ZipInfo(name),content,compress_type=ZIP_DEFLATED)
        archive.writestr(ZipInfo("tool-manifest.json"),json.dumps(manifest,indent=2)+"\n",
                         compress_type=ZIP_DEFLATED)
    with ZipFile(output) as archive:
        if archive.testzip() is not None or any(
                hashlib.sha256(archive.read(name)).hexdigest()!=item["sha256"]
                for name,item in manifest["files"].items()):
            raise ValueError("New tool ZIP failed verification")
    print(f"{ascii(str(output.resolve()))} | {len(files)+1} members | SHA-256 "
          f"{hashlib.sha256(output.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit",default="HEAD")
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    package(args.commit,args.output)

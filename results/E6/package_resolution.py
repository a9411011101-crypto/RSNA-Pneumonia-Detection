"""Build a code-only resolution ZIP with exact historical receipt bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile

def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def build(output):
    selected = {
        "results/E6/resolution_pilot.py", "results/E6/resolution-pilot-protocol.md",
        "results/E6/tta-external-results.json", "results/E1/report-manifest.json",
        "results/E3/phase2/manifest.json", "results/E7/round1/calibration.json",
        "results/E7/round2/soft_nms_dual_protocol.json",
        "results/E7/round2/soft_nms_last_freeze.json",
        "results/E7/round2/soft_nms_score_freeze.json",
    }
    tracked = subprocess.check_output(["git", "ls-files"], text=True).splitlines()
    selected.update(n for n in tracked if n.endswith(".py") and n.startswith(("src/", "results/")))
    payload = {n: Path(n).read_bytes() for n in selected}

    def bind(name, expected):
        raw = Path(name).read_bytes()
        lf = raw.replace(b"\r\n", b"\n")
        for candidate in (raw, lf, lf.replace(b"\n", b"\r\n")):
            if digest(candidate) == expected:
                payload[name] = candidate
                return
        raise ValueError(f"Receipt byte identity differs for {name}")

    prefix = "results/E7/round2/"
    protocol = json.loads(payload[prefix+"soft_nms_dual_protocol.json"])
    for arm, file in (("A", "soft_nms_last_freeze.json"), ("B", "soft_nms_score_freeze.json")):
        bind(prefix+file, protocol["freeze_sha256"][arm])
        record = json.loads(payload[prefix+file])
        for name, expected in record["files"].items():
            bind(prefix+name, expected)
        if arm == "B":
            bind("results/E3/phase2/manifest.json", record["source"]["e3_manifest_sha256"])
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    payload["tool-manifest.json"] = json.dumps({"base_commit": head, "run_id": "e6-e1-resolution-v1",
        "tool_version": "1.3",
        "files": {name: digest(raw) for name, raw in sorted(payload.items())}}, indent=2).encode()
    with ZipFile(output, "x", ZIP_DEFLATED) as archive:
        for name, raw in sorted(payload.items()):
            archive.writestr(name, raw)
    with ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise ValueError("ZIP CRC failure")
    identity = digest(output.read_bytes())
    output.with_suffix(".zip.sha256").write_text(identity+"\n", encoding="ascii")
    print(identity)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)

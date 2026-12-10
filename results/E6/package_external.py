"""Package the frozen E6 external runtime from Git objects without private inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

SOURCE = "d682b5710de3ca6ce491c53c5fb5d0d15fe3cc1b"
ROOT = Path(__file__).resolve().parents[2]
PREFIXES = ("src/", "configs/")
FILES = {
    "results/E6/archive_e1_flip.py", "results/E6/export_p1.py",
    "results/E6/run_p1.py", "results/E6/phase1.py",
    "results/E6/p1-external-freeze.json", "results/E6/p1-calibration.json",
    "results/E6/p1-external-holdout.json", "results/E6/exploratory-external-protocol.json",
    "results/E6/exploratory-external-plan.md", "results/E6/heterogeneous-rescue-proposal.md",
    "results/E6/tta-consistency-protocol.md",
}


def build(output):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)
    names = git("ls-tree", "-r", "--name-only", SOURCE).decode().splitlines()
    paths = [name for name in names if name in FILES or name.startswith(PREFIXES)
             or name.startswith("results/") and name.endswith((".py", ".json", ".csv"))]
    payload = {name: git("show", f"{SOURCE}:{name}") for name in paths}
    if not FILES <= payload.keys():
        raise ValueError("Frozen package inputs missing")
    digest = lambda b: hashlib.sha256(b).hexdigest()
    freeze = json.loads(payload["results/E6/p1-external-freeze.json"])
    selection = "results/E6/run_p1.py"
    # The Freeze was created on a Windows checkout with CRLF for this file.
    # Recover those exact bytes only if they match the immutable Freeze digest.
    if digest(payload[selection]) != freeze["selection_source_sha256"]:
        payload[selection] = payload[selection].replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    if freeze["selection_source_sha256"] != digest(payload[selection]):
        raise ValueError("P1 source bytes differ from Freeze")
    def bind(name, expected):
        raw = payload[name] if name in payload else git("show", f"{SOURCE}:{name}")
        lf = raw.replace(b"\r\n", b"\n")
        for candidate in (raw, lf, lf.replace(b"\n", b"\r\n")):
            if digest(candidate) == expected:
                payload[name] = candidate
                return
        raise ValueError(f"Frozen byte receipt differs: {name}")

    base = "results/E7/round2/"
    protocol = json.loads(payload[base + "soft_nms_dual_protocol.json"])
    for arm, filename in (("A","soft_nms_last_freeze.json"),("B","soft_nms_score_freeze.json")):
        bind(base + filename, protocol["freeze_sha256"][arm])
        for name, expected in json.loads(payload[base + filename])["files"].items():
            bind(base + name, expected)
    joint = json.loads(payload["results/E6/exploratory-external-protocol.json"])
    for name, expected in joint["bindings_sha256"].items():
        bind(name, expected)
    payload["tool-manifest.json"] = json.dumps({
        "source_commit": SOURCE,
        "files": {k: {"sha256": digest(v), "bytes": len(v)} for k, v in sorted(payload.items())},
    }, indent=2).encode()
    with ZipFile(output, "x", ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in sorted(payload.items()):
            info = ZipInfo(name)
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, raw, compresslevel=9)
    sha = digest(output.read_bytes())
    output.with_suffix(".zip.sha256").write_text(sha + "\n", encoding="ascii")
    print(f"{output.name} {sha} ({len(payload)} members)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)

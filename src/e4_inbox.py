"""Package the original E1/E2 evaluation receipts for E4, without changing them."""
import argparse
import json
from pathlib import Path, PurePosixPath
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from .analysis import read_json
from .dataset import sha256
from .e3 import ROOT, RUNS, checked_payload, digest, preflight


def package_run(run, output, report_path, run_id):
    report = read_json(report_path)
    receipt = run / "evaluation_manifest.json"
    if not receipt.is_file():
        raise ValueError(f"Missing original upper manifest: {receipt}")
    raw = receipt.read_bytes()
    if report["run_id"] != run_id or digest(raw) != report["source_receipts_sha256"]["evaluation_manifest.json"]:
        raise ValueError(f"Original Evaluation Manifest SHA-256 or Run ID differs: {receipt}")

    problems = []
    members = json.loads(raw)["files"]
    for name, record in members.items():
        relative = PurePosixPath(name)
        source = run / name
        if (not relative.parts or relative.parts[0] != "evaluation" or ".." in relative.parts
                or "\\" in name or ":" in name or not source.resolve().is_relative_to(run.resolve())):
            raise ValueError(f"Unsafe evaluation member in manifest: {name}")
        if not source.is_file():
            problems.append(f"missing {source}")
        elif (source.stat().st_size, sha256(source)) != (record["bytes"], record["sha256"]):
            problems.append(f"size/SHA-256 mismatch {source}")
    if problems:
        raise ValueError("\n".join(problems))

    output.mkdir()
    archive = output / f"evaluation-{run_id}.zip"
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as zip_file:
        for name in members:
            zip_file.write(run / name, name)
    upper = output / receipt.name
    upper.write_bytes(raw)
    checked_payload(archive, upper, report_path)
    return archive, upper


def prepare(project, inbox):
    project, inbox = project.resolve(), inbox.resolve()
    if (not inbox.is_relative_to(project) or inbox == project
            or inbox.is_relative_to(ROOT)
            or any(inbox.is_relative_to(project / name) for name in RUNS)):
        raise ValueError("Use a separate private Inbox under the Drive project, outside E1/E2 and Git")
    inbox.mkdir(parents=True, exist_ok=True)
    if all((inbox / model).is_dir() and not (inbox / model).is_symlink() for model in RUNS):
        for model in RUNS:
            directory = inbox / model
            if (len(list(directory.rglob("evaluation-*.zip"))) != 1
                    or len(list(directory.rglob("evaluation_manifest.json"))) != 1):
                raise ValueError(f"{directory}: expected one ZIP and one upper manifest; preserve it and use a fresh Inbox")
        preflight(inbox)
        print("Reusing verified private evaluation Inbox")
        return inbox
    pending, errors = [], []
    with TemporaryDirectory(prefix=".e4-inbox-", dir=inbox) as scratch:
        staging = Path(scratch)
        for experiment, run_id in RUNS.items():
            report = ROOT / "results" / experiment / "report-manifest.json"
            destination = inbox / experiment
            try:
                if destination.is_symlink():
                    raise ValueError("Inbox experiment directory may not be a symlink")
                if destination.exists():
                    archives = list(destination.rglob("evaluation-*.zip"))
                    receipts = list(destination.rglob("evaluation_manifest.json"))
                    if len(archives) != 1 or len(receipts) != 1:
                        raise ValueError(f"{destination} must contain exactly one ZIP and one upper manifest; preserve it and use a fresh Inbox")
                    archive, receipt = archives[0], receipts[0]
                    checked_payload(archive, receipt, report)
                    check_folder = staging / experiment
                    check_folder.mkdir()
                    copyfile(archive, check_folder / archive.name)
                    copyfile(receipt, check_folder / receipt.name)
                    print(f"{experiment}: reusing verified Inbox")
                else:
                    package_run(project / experiment / "runs" / run_id, staging / experiment, report, run_id)
                    pending.append(experiment)
            except (OSError, ValueError, KeyError, TypeError, BadZipFile) as error:
                errors.append(f"{experiment} ({run_id}): {error}")
        if errors:
            raise ValueError("Evaluation preparation stopped:\n" + "\n".join(errors))
        preflight(staging)
        for experiment in pending:
            (staging / experiment).rename(inbox / experiment)
    return inbox


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--inbox", type=Path)
    args = parser.parse_args()
    try:
        inbox = prepare(args.project, args.inbox or args.project / "E4/evaluation_inbox")
    except (ValueError, OSError, BadZipFile) as error:
        parser.exit(1, f"{error}\n")
    print(f"Verified private evaluation Inbox: {inbox}")


if __name__ == "__main__":
    main()

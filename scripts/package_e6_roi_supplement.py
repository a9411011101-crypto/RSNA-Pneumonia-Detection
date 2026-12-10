"""Read-only export of the original private ROI v1 inputs. Python standard library only."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import shutil
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
from time import monotonic
from zipfile import ZIP_DEFLATED, ZipFile

RUN_ID = "e6-roi-quality-pilot-v1"
ROI = Path("E6/roi-quality") / RUN_ID
PROXY = Path("E7/learned-quality/e7-quality-pilot-v1.2")
ANCHORS = {
    "summary.json":"eaf8a5d74452f5cd0f8b0030706496eaa39b42ebfba6f280dc7917e9700fb79d",
    "run-manifest.json":"5c069e47129a8df4e9cb1edd7eea4399415e54c779b5f9103d4689a83be3d64b",
    "result-manifest.json":"659e5b1c0015b484b06524bad957f10406ecd9cfa62576b222a9bb2eaa61aa44",
    "features/manifest.json":"49ead35cf5cdbc73b5dd3bb758cb55dd4a6e3f8a0efd4ab715dee4d9a9bfc042",
}
ORIGINAL_LOGS = {
    "logs/20261210T022404Z-dc60a4de.heartbeat.log":"82a3b48778e069a41b2716961b0e691b6b1bc433f19680e5ad9bdf116005547b",
    "logs/20261210T022404Z-dc60a4de.log":"e35b4ea885f483117f567402e79a0abb9c86d957e168fa5cb7ba86a491b64495",
    "logs/20261210T022524Z-ea340543.heartbeat.log":"dda7c5690f5f309c5657e1d37fd0972a4d0ef57869f9a1a20f53f5c5f848218f",
    "logs/20261210T022524Z-ea340543.log":"b3885f32a2ce069a5052c8a0e68d78db22d3dd054e278c3a7b5ccf6672a5fff9",
}
BATCHES = 479
ROWS = 30654
PROXY_RECEIPT = "e7-quality-pilot-v1.2-results.zip"
BUFFER = 1024 * 1024


def hex_digest(raw):
    return sha256(raw).hexdigest()


def receipt(read):
    """Return the allowlist anchored by the accepted original v1 receipts."""
    for name, expected in ANCHORS.items():
        if hex_digest(read("roi/"+name)) != expected:
            raise ValueError(f"Original ROI v1 SHA-256 mismatch: {name}")
    result = json.loads(read("roi/result-manifest.json"))
    run = json.loads(read("roi/run-manifest.json"))
    feature = json.loads(read("roi/features/manifest.json"))
    expected_settings = {"run_sha256":ANCHORS["run-manifest.json"],"features_sha256":ANCHORS["features/manifest.json"]}
    if (run["run_id"] != RUN_ID or result["settings"] != expected_settings or feature["rows"] != ROWS
            or feature["features"] != 512 or feature["run_sha256"] != expected_settings["run_sha256"]):
        raise ValueError("Original ROI run/feature/result linkage mismatch")
    models = {f"lr-{arm}.json" for arm in ("A","B","C")}
    summary = json.loads(read("roi/summary.json"))
    expected = dict(ANCHORS)
    if set(result["files"]) != models | {"summary.json"}:
        raise ValueError("Unexpected ROI receipt members")
    for name in models:
        arm = name[3]
        if result["files"][name]["sha256"] != summary["arms"][arm]["serialized_lr_sha256"]:
            raise ValueError(f"Frozen LR/Scaler linkage mismatch: {name}")
        expected[name] = result["files"][name]["sha256"]
    required = {"index.json"} | {f"batch-{i:05d}.{suffix}" for i in range(BATCHES) for suffix in ("json","npy")}
    if set(feature["files"]) != required or feature["files"]["index.json"] != feature["index_sha256"]:
        raise ValueError("ROI feature manifest does not cover the original index and 479 batches")
    expected.update({f"features/{name}":digest for name,digest in feature["files"].items()})
    expected["smoke/batch-00000.json"] = expected["features/batch-00000.json"]
    expected["smoke/batch-00000.npy"] = expected["features/batch-00000.npy"]
    expected.update(ORIGINAL_LOGS)
    files = {"roi/"+name:digest for name,digest in expected.items()}
    files["proxy/"+PROXY_RECEIPT] = run["evidence_sha256"]
    for role in ("quality_fit","quality_dev"):
        prefix = f"proxy/{role}/"
        raw = read(prefix+"predictions_manifest.json")
        source = run["sources"][role]
        record = json.loads(raw)["files"]["predictions.jsonl"]
        if hex_digest(raw) != source["manifest_sha256"] or record["sha256"] != source["predictions_sha256"]:
            raise ValueError(f"Original prediction source mismatch: {role}")
        files[prefix+"predictions_manifest.json"] = source["manifest_sha256"]
        files[prefix+"predictions.jsonl"] = source["predictions_sha256"]
    return files


def fs_capacity(path):
    try:
        return f"{shutil.disk_usage(path).free / 2**30:.2f} GiB free"
    except OSError:
        return "unavailable"


class Progress:
    """Actual files and bytes, with independent liveness heartbeat."""

    def __init__(self, work, project, log):
        self.work, self.project, self.log = work, project, log
        self.lock = Lock()
        self.state = ("Preflight",0,0,0,0)

    def say(self, message):
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        line = f"{now} | {message}"
        with self.lock:
            print(line,flush=True)
            self.log.write(line+"\n")
            self.log.flush()

    def __enter__(self):
        self.start, self.stop = monotonic(), Event()
        self.thread = Thread(target=self.heartbeat,daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.stop.set()
        self.thread.join()

    def heartbeat(self):
        while not self.stop.wait(20):
            try:
                import psutil
                compute = f"CPU {psutil.cpu_percent():.0f}% | RAM {psutil.virtual_memory().available/2**30:.2f} GiB free"
            except (ImportError, OSError):
                compute = "CPU/RAM unavailable"
            self.report("Heartbeat | monitor alive", compute)

    def set_stage(self, name, total_files, total_bytes):
        self.state = (name,0,total_files,0,total_bytes)
        self.stage_start = monotonic()
        self.report("Running")

    def report(self, status, compute=""):
        stage,files,total,done,size = self.state
        elapsed = monotonic()-self.start
        estimate = ((size-done)*(monotonic()-self.stage_start)/done if 0 < done < size else None)
        eta = f"{estimate:.1f}s" if estimate is not None else "unknown"
        self.say(f"{status} | {stage} {files}/{total or '?'} files | {done:,}/{size or '?'} bytes "
                 f"| elapsed {elapsed:.1f}s | ETA {eta} | {compute} | local {fs_capacity(self.work)} "
                 f"| Drive {fs_capacity(self.project)} | GPU N/A (CPU only)")

    def advance(self, *, files=0, size=0):
        stage,count,total,done,maximum = self.state
        self.state = (stage,count+files,total,done+size,maximum)
        if files and ((count+1) % 100 == 0 or count+1 == total):
            self.report("Running")


def hash_stream(src, progress=None, dst=None):
    h, size = sha256(), 0
    while block := src.read(BUFFER):
        h.update(block)
        size += len(block)
        if dst is not None:
            dst.write(block)
        if progress is not None:
            progress.advance(size=len(block))
    return h.hexdigest(),size


def valid_name(name):
    path = PurePosixPath(name)
    return (not path.is_absolute() and ".." not in path.parts and ":" not in name
            and "\\" not in name and path.as_posix() == name)


def verify_archive(path, progress):
    """Verify CRC and SHA-256 on every member in a single streaming pass."""
    with ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or not all(valid_name(n) for n in names):
            raise ValueError("Duplicate or unsafe ZIP entry")
        manifest = json.loads(archive.read("supplement-manifest.json"))
        if manifest["run_id"] != RUN_ID or manifest["format"] != 1:
            raise ValueError("Unexpected supplement format or Run ID")
        expected = receipt(archive.read)
        entries = manifest["files"]
        if set(entries) != set(expected) or set(names) != set(entries) | {"supplement-manifest.json"}:
            raise ValueError("Supplement member coverage differs")
        if any(entries[k]["sha256"] != v for k,v in expected.items()):
            raise ValueError("Supplement differs from the accepted source hashes")
        progress.set_stage("Verify ZIP CRC and SHA-256",len(entries),sum(v["bytes"] for v in entries.values()))
        for name,value in entries.items():
            with archive.open(name) as stream:
                actual,size = hash_stream(stream,progress)
            if (actual,size) != (value["sha256"],value["bytes"]):
                raise ValueError(f"ZIP entry does not verify: {name}")
            progress.advance(files=1)
    return manifest


def bundle(project, destination, progress):
    if destination.exists():
        progress.say("Resuming | completed local ZIP found, verify before reuse")
        return verify_archive(destination,progress)
    sources = {"roi":(project/ROI).resolve(),"proxy":(project/PROXY).resolve()}
    if any(not folder.is_relative_to(project.resolve()) for folder in sources.values()):
        raise ValueError("Run folder resolves outside the mounted project")

    def source(name):
        role, relative = name.split("/",1)
        path = (sources[role]/relative).resolve()
        if not path.is_relative_to(sources[role]):
            raise ValueError(f"File resolves outside its private Run: {name}")
        return path

    def read(name):
        return source(name).read_bytes()

    expected = receipt(read)
    paths = {name:source(name) for name in sorted(expected)}
    missing = [name for name,path in paths.items() if not path.is_file()]
    if missing:
        raise FileNotFoundError("Missing original members: "+", ".join(missing))
    total = sum(path.stat().st_size for path in paths.values())
    if shutil.disk_usage(destination.parent).free < total+16*1024**2:
        raise OSError(f"Not enough local disk for the expected {total:,} source bytes and 16 MiB overhead")
    progress.set_stage("Read original Drive files and build ZIP",len(paths),total)
    files = {}
    with TemporaryDirectory(prefix=".e6-roi-supplement-",dir=destination.parent) as temp:
        pending = Path(temp)/destination.name
        with ZipFile(pending,"x",ZIP_DEFLATED,compresslevel=3) as archive:
            for name,path in paths.items():
                with path.open("rb") as inp, archive.open(name,"w") as out:
                    digest,size = hash_stream(inp,progress,out)
                if digest != expected[name]:
                    raise ValueError(f"Original member SHA-256 mismatch: {name}")
                files[name] = {"sha256":digest,"bytes":size}
                progress.advance(files=1)
            archive.writestr("supplement-manifest.json",json.dumps(
                {"format":1,"run_id":RUN_ID,"files":files},indent=2)+"\n")
        manifest = verify_archive(pending,progress)
        # An existing completed output cannot be replaced, even by a concurrent invocation.
        destination.hardlink_to(pending)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project",type=Path,default=Path("/content/drive/MyDrive/RSNA_Project"))
    parser.add_argument("--output",type=Path,default=Path("/content/e6-roi-quality-pilot-v1-private-supplement.zip"))
    parser.add_argument("--verify-only",action="store_true")
    args = parser.parse_args(argv)
    destination = args.output.resolve()
    if destination.is_relative_to(args.project.resolve()):
        parser.error("Write the supplement outside the original Drive project; use local Colab SSD")
    if not destination.parent.is_dir():
        parser.error("Output parent directory does not exist")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    log = destination.with_suffix(f".{stamp}.log")
    with log.open("x",encoding="utf8") as stream, Progress(destination.parent,args.project,stream) as progress:
        try:
            manifest = (verify_archive(destination,progress) if args.verify_only
                        else bundle(args.project,destination,progress))
            progress.set_stage("Hash completed package",1,destination.stat().st_size)
            with destination.open("rb") as archive:
                digest,size = hash_stream(archive,progress)
            progress.advance(files=1)
            sidecar = destination.with_suffix(".zip.sha256")
            line = f"{digest}  {destination.name}\n"
            if sidecar.exists():
                if sidecar.read_text(encoding="ascii") != line:
                    raise ValueError("Existing ZIP sidecar SHA-256 differs")
            elif not args.verify_only:
                with sidecar.open("x",encoding="ascii") as output:
                    output.write(line)
            progress.say(f"Completed | {len(manifest['files'])+1} ZIP entries | {size:,} bytes | SHA-256 {digest}")
        except Exception as error:
            progress.say(f"Failed | {type(error).__name__}: {error}")
            raise


if __name__ == "__main__":
    main()

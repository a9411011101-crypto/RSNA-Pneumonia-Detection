"""Fixed E1 Calibration resolution pilot. Separate source, smoke and archive commands."""
import argparse
import functools
import io
import json
import math
import os
from contextlib import contextmanager
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np

from results.E6.run_p1 import HERE, RESULTS, bootstrap, frozen, load_e1, read, sha, trace, write
from results.E6.resolution_resume import pixel_batch
from results.E6.run_e5_background_gate import summarize
from results.E7.round2.soft_nms_last import size_index
from src import leaderboard as lb
from src.analysis import verified_receipt
from src.dataset import atomic_output, require_ssd, sha256, write_json
from src.leaderboard_batch import batches
from src.progress import stage as phase, work_progress
from src.rsna_ap import IOU_THRESHOLDS
from src.rsna_reference import overlap

RUN = "e6-e1-resolution-v1"


def geometry(xyxy, size):
    x, y, u, v = xyxy
    if not all(map(math.isfinite, xyxy)) or not (0 <= x < u <= size and 0 <= y < v <= size):
        raise ValueError("Invalid source-frame box")
    scale = 1024 / size
    return [x*scale, y*scale, (u-x)*scale, (v-y)*scale]


def validate(rows, ids):
    if [r["patientId"] for r in rows] != ids:
        raise ValueError("Batch order differs")
    for row in rows:
        if set(row) != {"patientId", "predictions"} or len(row["predictions"]) > 300:
            raise ValueError("Unexpected row schema or max_det")
        for s, label, x, y, w, h in row["predictions"]:
            if label != 0 or not .001 <= s <= 1:
                raise ValueError("Unexpected class or confidence")
            geometry([x, y, min(x+w, 1024) if x+w <= 1024+1e-9 else x+w,
                      min(y+h, 1024) if y+h <= 1024+1e-9 else y+h], 1024)


def members(z, ids):
    wanted = set(ids)
    selected = {}
    for entry in z.infolist():
        name = entry.filename
        leaf = name.rsplit("/", 1)[-1]
        pid = leaf.removesuffix(".dcm")
        if pid not in wanted or not leaf.endswith(".dcm"):
            continue
        if name not in {leaf, "stage_2_train_images/"+leaf} or pid in selected:
            raise ValueError("Unexpected or repeated native DICOM member")
        selected[pid] = entry
    if set(selected) != wanted:
        raise ValueError("Incomplete native Calibration DICOM coverage")
    return selected


def folder_members(folder, ids):
    wanted = {pid + ".dcm": pid for pid in ids}
    selected = {}

    with os.scandir(folder) as children:
        for entry in children:
            if entry.is_dir(follow_symlinks=False) or entry.is_symlink():
                raise ValueError("Specify the flat original DICOM directory directly")
            if entry.name in wanted and entry.is_file():
                selected[wanted[entry.name]] = Path(entry.path)
    if len(selected) != len(wanted):
        raise ValueError(f"Native DICOM coverage {len(selected)}/{len(wanted)}")
    return selected


@contextmanager
def native_source(path, ids):
    if path.is_dir():
        with phase("DICOM ID and file coverage"):
            selected = folder_members(path, ids)
        yield "directory", lambda pid: selected[pid].read_bytes()
    elif path.is_file():
        with ZipFile(path) as archive:
            with phase("DICOM ID and ZIP member coverage"):
                selected = members(archive, ids)
            yield "zip", lambda pid: archive.read(selected[pid])
    else:
        raise FileNotFoundError(path)


def native_manifest(path, ids, mode, entries):
    return {"mode": mode, "ordered_ids_sha256": sha("\n".join(ids).encode()),
            "files": entries, "source_path_name": path.name}


def stage(args, ids, base_identity):
    from PIL import Image
    from pydicom import dcmread
    from importlib.metadata import version
    if (version("Pillow"), version("pydicom")) != ("11.3.0", "3.0.1"):
        raise ValueError("Use Pillow 11.3.0 and pydicom 3.0.1")
    args.work.mkdir(parents=True, exist_ok=True)
    dest = args.work / "pixels"
    require_ssd(args.work, 4 * 2**30)
    for size in (512, 768):
        (dest / str(size)).mkdir(parents=True, exist_ok=True)
    entries, images = {}, {}
    saved = args.output / "preflight-batches"
    implementation = sha256(Path(__file__))
    legacy = getattr(args, "legacy_work", None)
    legacy_receipt = read(legacy / "pixels/receipt.json") if legacy and (legacy / "pixels/receipt.json").is_file() else None
    if legacy_receipt and legacy_receipt.get("checks") != dict(
            dicom_hash=len(ids), native_decode=len(ids), pixel_parity_512=len(ids)):
        raise ValueError("v1.3 SSD receipt incomplete")
    with native_source(args.native, ids) as (mode, source), ZipFile(args.cache) as cache:
        with phase("Preflight batch verification"), work_progress("Verified images", len(ids), unit="image") as tick:
            for offset in range(0, len(ids), 32):
                group = ids[offset:offset+32]
                raw = {pid: source(pid) for pid in group}
                hashes = {pid: {"bytes": len(data), "sha256": sha(data)} for pid, data in raw.items()}
                binding = {**base_identity, "native": hashes, "mode": mode,
                           "implementation": implementation, "batch_format": 1}

                def build():
                    result = {}
                    for pid in group:
                        png = cache.read(f"images/val/{pid}.png")
                        if legacy_receipt:
                            identity = legacy_receipt["identity"]
                            if (any(identity.get(k) != v for k, v in base_identity.items())
                                    or identity["native_source"]["files"].get(pid) != hashes[pid]):
                                raise ValueError("v1.3 SSD source binding differs")
                            pair = [(legacy / "pixels" / str(size) / (pid + ".png")).read_bytes()
                                    for size in (512, 768)]
                            if pair[0] != png or list(map(sha, pair)) != legacy_receipt["images"][pid]:
                                raise ValueError("v1.3 SSD pixels differ from their receipt")
                        else:
                            pixels = dcmread(io.BytesIO(raw[pid])).pixel_array
                            if pixels.shape != (1024, 1024) or pixels.dtype != np.uint8:
                                raise ValueError("Expected native square 1024 uint8 image")
                            image = Image.fromarray(pixels)
                            with Image.open(io.BytesIO(png)) as original:
                                scaled = image.resize((512, 512), Image.Resampling.BILINEAR)
                                if original.mode != "L" or not np.array_equal(np.asarray(original), np.asarray(scaled)):
                                    raise ValueError("Native-to-512 pixel parity failed")
                            high = io.BytesIO()
                            image.resize((768, 768), Image.Resampling.BILINEAR).save(high, format="PNG")
                            pair = [png, high.getvalue()]
                        for size, data in zip((512, 768), pair, strict=True):
                            result[f"{size}/{pid}.png"] = data
                    return result

                data = pixel_batch(saved / f"batch-{offset//32:05d}.zip", binding, group, sha, build)
                entries.update(hashes)
                for pid in group:
                    images[pid] = [sha(data[f"{size}/{pid}.png"]) for size in (512, 768)]
                    for size in (512, 768):
                        name = f"{size}/{pid}.png"
                        target = dest / name
                        if not target.exists() or sha256(target) != sha(data[name]):
                            target.write_bytes(data[name])
                    tick(ok=len(images), failed=0)
    identity = {**base_identity, "native_source": native_manifest(args.native, ids, mode, entries)}
    write_json(args.output / "preflight.json", {
        "identity": identity, "images": images, "status": "PASS", "implementation": implementation,
        "checks": dict(dicom_hash=len(entries), native_decode=len(images), pixel_parity_512=len(images)),
    })
    return dest, identity


def infer(detector, folder, size, ids):
    paths = [str(folder/str(size)/(pid+".png")) for pid in ids]
    result = detector.predict(paths, imgsz=size, conf=.001, iou=.70, max_det=300,
                              device=0, half=False, augment=False, verbose=False)
    rows = []
    for pid, out in zip(ids, result, strict=True):
        if Path(out.path).stem != pid or tuple(out.orig_shape) != (size, size):
            raise ValueError("Image identity or source coordinate frame differs")
        pred = [[s, int(c), *geometry(b, size)] for b, s, c in zip(
            out.boxes.xyxy.cpu().tolist(), out.boxes.conf.cpu().tolist(),
            out.boxes.cls.cpu().tolist(), strict=True)]
        rows.append({"patientId": pid, "predictions": pred})
    validate(rows, ids)
    return rows


def compare_smoke(expected, actual):
    for old, new in zip(expected, actual, strict=True):
        a, b = np.asarray(old["predictions"]), np.asarray(new["predictions"])
        if old["patientId"] != new["patientId"] or a.shape != b.shape or not np.allclose(a, b, atol=1e-5, rtol=0):
            raise ValueError("Ordered 512 Smoke differs from E3 archive")


def evaluate(rows, prediction, output, binding):
    cuts = read(HERE.parent/"round1/calibration.json")["protocol"]["gt_size_cutoffs"]
    policy = frozen()[1]["A"]
    old, new = [], []
    with phase("Apply frozen A policy"), work_progress("Post-processing", len(rows), unit="image") as tick:
        for left, right in zip(rows, prediction, strict=True):
            old.append(trace(left["predictions"], policy)[0])
            new.append(trace(right["predictions"], policy)[0])
            tick(ok=len(old), failed=0)
    with phase("R512 scoring"):
        a, old_hits, _ = summarize(rows, old, cuts)
    with phase("R768 scoring"):
        b, new_hits, _ = summarize(rows, new, cuts)
    expected = read(RESULTS/"E6/tta-external-results.json")["validation"]["calibration"]["metrics"]["A"]
    if abs(a["ap"]-expected["ap"]) > 1e-12:
        raise ValueError("Frozen A AP parity failed")
    from collections import Counter
    coverage = Counter()
    maxima = {}
    with work_progress("Candidate coverage", len(rows), unit="image") as tick:
        for row, other, left, right in zip(rows, prediction, old, new, strict=True):
            for n, record in ((512, row), (768, other)):
                pred = record["predictions"]
                coverage[f"{n}/boxes"] += len(pred)
                coverage[f"{n}/max_det"] += len(pred) == 300
                maxima.setdefault(n, []).extend(b[0] for b in pred)
            if not row["gt"]:
                coverage[f"background/{bool(left)}/{bool(right)}"] += 1
            for gt in row["gt"]:
                size = size_index(gt, cuts)
                states = []
                for n, record in ((512, row), (768, other)):
                    ious = [(overlap(b[2:], gt), b[0]) for b in record["predictions"]]
                    best = max((i for i, _ in ious), default=0.)
                    passed = any(i >= .5 and s > .10 for i, s in ious)
                    state = "entry" if passed else "weak" if best >= .5 else "localization" if best > 0 else "none"
                    states.append(state)
                    for t in IOU_THRESHOLDS:
                        coverage[f"{n}/{size}/iou>{t}"] += best > t
                coverage[f"transition/{size}/"+"/".join(states)] += 1
            tick()
    from results.E6.run_p1 import classify
    for report, arm in ((a, old), (b, new)):
        report["fp_types"] = dict(sum((Counter(classify(k, r["gt"])[1].values())
                                      for k, r in zip(arm, rows, strict=True)), Counter()))
    with phase("Paired bootstrap", "20,000 draws"):
        intervals = bootstrap(rows, {"base": old, "copy": old, "high": new}, ("base", "copy", "high"),
                              checkpoint=output.with_name("bootstrap.json"), binding=binding)
    write_json(output, {"run_id": RUN, "R512": a, "R768": b, "coverage": dict(coverage),
                   "GT_gained_by_size": dict(Counter(s for _, _, s in new_hits-old_hits)),
                   "GT_lost_by_size": dict(Counter(s for _, _, s in old_hits-new_hits)),
                   "confidence_quantiles": {k: np.quantile(v, [.05,.5,.95]).tolist() if v else []
                                            for k, v in maxima.items()},
                   "paired_intervals": intervals})


def verified_summary(output, binding):
    summary = output / "summary.json"
    receipt = output / "summary-receipt.json"
    return summary.is_file() and receipt.is_file() and read(receipt) == {
        "binding": binding, "sha256": sha256(summary)}


def run(args):
    if args.stage == "export":
        binding = evaluation_binding(args.output)
        if not verified_summary(args.output, binding):
            raise ValueError("Complete and verify evaluation before exporting")
        with phase("Verify R768 archive before export"):
            settings = read(args.output/"smoke.json")["settings"]
            required = [f"batch-{i:05d}.json" for i in range(167)]
            if not verified_receipt(args.output/"R768", "manifest.json", settings, required):
                raise ValueError("R768 archive differs from its verified manifest")
        paths = [args.output/"smoke.json", args.output/"summary.json", args.output/"summary-receipt.json",
                 args.output/"R768/manifest.json", *(args.output/"R768"/n for n in required),
                 *sorted((args.output/"logs").glob("*.log"))]
        # The monitor is writing this invocation's log concurrently.
        paths = [p for p in paths if p.parent.name != "logs" or p.stat().st_size > 0]
        target = args.output/"e6-resolution-private-intake.zip"
        sidecar = target.with_suffix(".zip.sha256.json")
        if sidecar.is_file() and target.is_file() and read(sidecar) == {
                "binding": binding, "sha256": sha256(target, show_progress=True)}:
            print(f"Verified existing Intake: {target}", flush=True)
            return
        with phase("Intake ZIP packing"), atomic_output(target) as pending:
            with ZipFile(pending, "w", ZIP_DEFLATED) as bundle, work_progress(
                    "Intake members", len(paths), unit="file") as tick:
                for index, path in enumerate(paths, 1):
                    name = path.relative_to(args.output).as_posix()
                    if path.parent.name == "logs":
                        bundle.writestr(name, path.read_bytes())
                    else:
                        bundle.write(path, name)
                    tick(ok=index, failed=0)
            with phase("Intake ZIP CRC and SHA-256"):
                with ZipFile(pending) as bundle:
                    if bundle.testzip() is not None:
                        raise ValueError("Intake ZIP CRC differs")
                digest = sha256(pending, show_progress=True)
        write_json(sidecar, {"binding": binding, "sha256": digest})
        print(f"Private Intake SHA-256 {digest}", flush=True)
        return
    with phase("Frozen policies"):
        frozen()
    with phase("E3 Calibration archive and fixed split"):
        rows, sources = load_e1(args.archive, args.split)
    ids = [r["patientId"] for r in rows]
    marker = args.output/"smoke.json"
    folder = args.output/"R768"
    if args.stage == "evaluate":
        receipt = read(marker)
        settings = receipt["settings"]
        if (receipt.get("status") != "PASS" or receipt.get("count") != 16
                or settings["run_id"] != RUN or settings["size"] != 768
                or settings["implementation"] != sha256(Path(__file__))
                or any(settings[k] != v for k, v in sources.items())):
            raise ValueError("CPU Intake is not bound to verified Calibration/Smoke")
        with phase("Verify archived batches"):
            predictions = batches(folder, settings, ids, validator=validate)
        with phase("CPU score / coverage / paired bootstrap"):
            binding = evaluation_binding(args.output)
            if not verified_summary(args.output, binding):
                evaluate(rows, predictions, args.output/"summary.json", binding)
                write_json(args.output/"summary-receipt.json", {
                    "binding": binding, "sha256": sha256(args.output/"summary.json")})
        return
    expected = read(RESULTS/"E3/phase2/manifest.json")["settings"]["cache"]["zip_sha256"]
    with phase("Formal PNG cache SHA-256"):
        if sha256(args.cache, show_progress=True) != expected:
            raise ValueError("Formal PNG cache digest differs")
    with phase("E1 checkpoint verification"):
        weight, proof = lb.checkpoint_source(args.project, "E1")
        if proof["checkpoint_sha256"] != sources["E1_checkpoint"]:
            raise ValueError("Checkpoint receipts disagree")
    if args.native.is_file():
        with phase("Independent original DICOM ZIP SHA-256"):
            if not args.native_sha256 or args.native_sha256 != sha256(args.native, show_progress=True):
                raise ValueError("Native ZIP requires a matching independent SHA-256")
    pixels, identity = stage(args, ids, {**sources, "cache": expected})
    if args.stage == "preflight":
        with phase("Final source acceptance", f"{len(ids)} images verified"):
            print("Directory hashes record current bytes; independent historical provenance requires separate evidence."
                  if args.native.is_dir() else "Independent original ZIP digest matched.", flush=True)
        return
    import torch
    import ultralytics
    if not torch.cuda.is_available() or ultralytics.__version__ != "8.3.40":
        raise RuntimeError("Expected CUDA and Ultralytics 8.3.40")
    settings = {**identity, "run_id": RUN, "model": "E1", "batch": 16, "size": 768,
                "torch": torch.__version__, "gpu": torch.cuda.get_device_name(),
                "ultralytics": ultralytics.__version__, "implementation": sha256(Path(__file__))}
    args.output.mkdir(parents=True, exist_ok=True)
    if args.stage == "smoke":
        if marker.exists():
            if read(marker) != {"settings": settings, "count": 16, "status": "PASS"}:
                raise ValueError("Existing Smoke receipt is incompatible")
            print("Verified existing Smoke receipt", flush=True)
            return
        detector = ultralytics.YOLO(str(weight))
        with phase("512 GPU Smoke", "batch 1/1, 16 images"):
            compare_smoke(rows[:16], infer(detector, pixels, 512, ids[:16]))
        with phase("768 GPU Smoke", "batch 1/1, 16 images"):
            high = infer(detector, pixels, 768, ids[:16])
        write_json(marker, {"settings": settings, "count": len(high), "status": "PASS"})
        return
    if read(marker) != {"settings": settings, "count": 16, "status": "PASS"}:
        raise ValueError("A compatible 512/768 Smoke receipt is required")
    folder.mkdir(exist_ok=True)
    predictor = functools.partial(infer, ultralytics.YOLO(str(weight)), pixels, 768)
    with phase("R768 inference and verified batch resume"):
        batches(folder, settings, ids, predictor, validator=validate)


def evaluation_binding(output):
    return {name: sha256(output / name) for name in ("smoke.json", "R768/manifest.json")} | {
        "implementation": sha256(Path(__file__)),
        "bootstrap_implementation": sha256(Path(__file__).with_name("run_p1.py"))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("preflight", "smoke", "archive", "evaluate", "export"))
    for arg in ("archive", "split", "output"):
        parser.add_argument("--"+arg, type=Path, required=True)
    for arg in ("project", "native", "cache", "work"):
        parser.add_argument("--"+arg, type=Path)
    parser.add_argument("--native-sha256")
    parser.add_argument("--legacy-work", type=Path)
    run(parser.parse_args())

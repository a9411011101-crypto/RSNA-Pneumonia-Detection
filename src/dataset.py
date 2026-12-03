"""Fixed split, YOLO preparation and verified Colab dataset staging."""
import csv
import hashlib
import json
import shutil
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile, TemporaryDirectory
from zipfile import ZipFile

from .progress import event, stage

SPLIT_FILES = ("train_split.csv", "val_split.csv")
LABEL_FILES = ("stage_2_train_labels.csv", "stage_2_detailed_class_info.csv")


def sha256(path, *, show_progress=False):
    path = Path(path)
    with path.open("rb") as stream:
        if not show_progress:
            return hashlib.file_digest(stream, "sha256").hexdigest()
        from tqdm import tqdm

        digest = hashlib.sha256()
        with tqdm(total=path.stat().st_size, unit="B", unit_scale=True, mininterval=1,
                  desc="ZIP Hash Verification", disable=False) as bar:
            while block := stream.read(8 * 1024 * 1024):
                digest.update(block)
                bar.update(len(block))
        return digest.hexdigest()


@contextmanager
def atomic_output(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        pending = Path(handle.name)
    try:
        yield pending
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)


def write_json(path, data):
    with atomic_output(path) as pending:
        pending.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_split(folder, labels=None, counts=(21347, 5337)):
    folder = Path(folder)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    groups = {}
    for group, name, expected in zip(("train", "val"), SPLIT_FILES, counts, strict=True):
        path = folder / name
        if sha256(path) != manifest["splits"][name]:
            raise ValueError(f"Split digest mismatch: {name}")
        with path.open(newline="", encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
        ids = {row["patientId"] for row in rows}
        if len(ids) != len(rows) or len(rows) != expected or any(
            not pid or Path(pid).name != pid or "/" in pid or "\\" in pid or pid in {".", ".."} for pid in ids
        ):
            raise ValueError(f"Invalid or repeated IDs in {name}")
        groups[group] = ids
    if groups["train"] & groups["val"]:
        raise ValueError("Train and validation IDs overlap")
    if labels is not None:
        labels = Path(labels)
        for name in LABEL_FILES:
            if sha256(labels / name) != manifest["inputs"][name]:
                raise ValueError(f"Source CSV digest mismatch: {name}")
        with (labels / LABEL_FILES[1]).open(newline="", encoding="utf-8-sig") as stream:
            population = {row["patientId"] for row in csv.DictReader(stream)}
        if groups["train"] | groups["val"] != population:
            raise ValueError("Split does not cover the source population")
    return groups, manifest


def dataset_members(groups):
    return {"data.yaml"} | {
        f"{kind}/{group}/{pid}.{extension}"
        for group, ids in groups.items()
        for kind, extension in (("images", "png"), ("labels", "txt"))
        for pid in ids
    }


def copy_progress(source, target, description):
    from tqdm import tqdm

    with Path(source).open("rb") as reader, Path(target).open("wb") as writer:
        with tqdm(total=Path(source).stat().st_size, unit="B", unit_scale=True, mininterval=1,
                  desc=description, disable=False) as bar:
            while block := reader.read(8 * 1024 * 1024):
                writer.write(block)
                bar.update(len(block))


def write_yolo_yaml(root, yaml_root=None):
    import yaml

    root = Path(root)
    data = {"path": str(Path(yaml_root or root).resolve()), "train": "images/train",
            "val": "images/val", "names": {0: "opacity"}}
    with atomic_output(root / "data.yaml") as pending:
        pending.write_text(yaml.safe_dump(data), encoding="utf-8")


def verify_dataset(root, groups):
    import yaml

    if set(groups) != {"train", "val"} or not all(groups.values()) or groups["train"] & groups["val"]:
        raise ValueError("Invalid or overlapping train and validation groups")
    root = Path(root).resolve()
    config = yaml.safe_load((root / "data.yaml").read_text(encoding="utf-8"))
    if (
        not isinstance(config, dict)
        or not isinstance(config.get("path"), str)
        or Path(config["path"]).resolve() != root
        or config.get("names") != {0: "opacity"}
    ):
        raise ValueError("Unexpected YOLO root or class mapping")
    resolved = []
    for group, ids in groups.items():
        images = root / "images" / group
        labels = root / "labels" / group
        if config.get(group) != f"images/{group}" or images.resolve() != images or labels.resolve() != labels:
            raise ValueError("Unexpected YOLO split path")
        resolved.append(images.resolve())
        if {p.stem for p in images.glob("*.png")} != ids or {p.stem for p in labels.glob("*.txt")} != ids:
            raise ValueError(f"Prepared {group} data does not match the split")
    if len(set(resolved)) != len(resolved):
        raise ValueError("YOLO image directories overlap")


def prepare_dataset(data, destination, split_dir, image_size=512):
    """Reuse the source Notebook's bilinear DICOM conversion and YOLO boxes."""
    import pydicom
    from PIL import Image
    from tqdm.auto import tqdm

    data, destination = Path(data), Path(destination)
    groups, manifest = read_split(split_dir, data)
    marker = destination / "prepared_manifest.json"
    provenance = {"splits": manifest["splits"], "inputs": manifest["inputs"],
                  "image_size": image_size, "resize": "Pillow bilinear"}
    if destination.exists() and not marker.exists():
        raise FileExistsError(f"Use a fresh directory or a verified dataset ZIP: {destination}")
    if marker.exists() and json.loads(marker.read_text()) != provenance:
        raise ValueError("Prepared dataset settings changed")
    if not marker.exists():
        write_json(marker, provenance)
    box_rows = {}
    with (data / LABEL_FILES[0]).open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            if row["Target"] != "1":
                continue
            x, y, w, h = (float(row[field]) for field in ("x", "y", "width", "height"))
            if not (0 <= x < x+w <= 1024 and 0 <= y < y+h <= 1024):
                raise ValueError("Invalid ground-truth box")
            values = ((x+w/2)/1024, (y+h/2)/1024, w/1024, h/1024)
            box_rows.setdefault(row["patientId"], []).append("0 " + " ".join(f"{v:.6f}" for v in values))
    for group, ids in groups.items():
        for pid in tqdm(sorted(ids), desc=f"Prepare {group}", unit="image"):
            image = destination / "images" / group / f"{pid}.png"
            label = destination / "labels" / group / f"{pid}.txt"
            if not image.exists():
                pixels = pydicom.dcmread(data / "stage_2_train_images" / f"{pid}.dcm").pixel_array
                if pixels.shape != (1024, 1024):
                    raise ValueError("Unexpected DICOM size")
                resized = Image.fromarray(pixels).resize((image_size, image_size), Image.Resampling.BILINEAR)
                with atomic_output(image) as pending:
                    resized.save(pending, format="PNG")
            if not label.exists():
                with atomic_output(label) as pending:
                    pending.write_text("\n".join(box_rows.get(pid, ())), encoding="utf-8")
    write_yolo_yaml(destination)
    verify_dataset(destination, groups)
    return destination / "data.yaml"


def inspect_cache(archive, metadata, split_dir, counts=(21347, 5337)):
    """Validate metadata and archive members without copying the Drive archive."""
    archive, metadata, split_dir = map(Path, (archive, metadata, split_dir))
    groups, manifest = read_split(split_dir, counts=counts)
    info = json.loads(metadata.read_text(encoding="utf-8"))
    checks = {"split_manifest_sha256": sha256(split_dir / "manifest.json"),
              "train_split_sha256": manifest["splits"][SPLIT_FILES[0]],
              "val_split_sha256": manifest["splits"][SPLIT_FILES[1]],
              "zip_filename": archive.name, "zip_size_bytes": archive.stat().st_size}
    if any(info.get(key) != value for key, value in checks.items()):
        raise ValueError("Cache does not match fixed split or archive")
    if not isinstance(info.get("zip_sha256"), str) or len(info["zip_sha256"]) != 64:
        raise ValueError("Cache sidecar has no SHA-256")
    with ZipFile(archive) as bundle:
        members = archive_members(bundle, groups)
    return groups, {**checks, "zip_sha256": info["zip_sha256"], "image_size": 512}, members


def archive_members(bundle, groups):
    members = [item for item in bundle.infolist() if not item.is_dir()]
    names = {item.filename: item.file_size for item in members}
    if len(names) != len(members) or set(names) != dataset_members(groups):
        raise ValueError("Unexpected, missing or duplicate ZIP members")
    return names


def require_ssd(path, required):
    free = shutil.disk_usage(path).free
    if free < required:
        raise OSError(f"Insufficient SSD space before transfer: need {required:,} bytes; have {free:,}")


def stage_cache(archive, metadata, split_dir, destination, counts=(21347, 5337), image_size=512,
                *, subset_dir=None, subset_counts=None, reserve=2**30):
    """Stage the full archive or extract only a verified subset for a smoke run."""
    from tqdm import tqdm

    if image_size != 512:
        raise ValueError("This cache is the source Notebook's 512px dataset")
    archive, destination = map(Path, (archive, destination))
    with stage("Dataset Check", "cache sidecar, manifest and ZIP index"):
        source_groups, provenance, members = inspect_cache(archive, metadata, split_dir, counts)
    groups = source_groups
    if subset_dir is not None:
        groups, subset = read_split(subset_dir, counts=subset_counts)
        if any(not ids <= source_groups[group] for group, ids in groups.items()):
            raise ValueError("Smoke subset does not belong to the verified full split")
        provenance.update(source_manifest_sha256=provenance["split_manifest_sha256"],
                          split_manifest_sha256=sha256(Path(subset_dir) / "manifest.json"),
                          train_split_sha256=subset["splits"][SPLIT_FILES[0]],
                          val_split_sha256=subset["splits"][SPLIT_FILES[1]])
    if destination.exists():
        marker = destination / "cache_manifest.json"
        if not marker.is_file() or json.loads(marker.read_text()) != provenance:
            raise FileExistsError(f"Existing SSD dataset has different provenance: {destination}")
        with stage("Dataset Check", f"reuse SSD cache {destination}"):
            verify_dataset(destination, groups)
        event("[ZIP Copy] SKIP | SSD cache already verified")
        return destination / "data.yaml"

    selected = sorted(dataset_members(groups))
    destination.parent.mkdir(parents=True, exist_ok=True)
    extraction_size = sum(members[name] for name in selected) + 4096 * len(selected)
    copy_size = archive.stat().st_size if subset_dir is None else 0
    with stage("Preflight", f"SSD space required: {extraction_size + copy_size + reserve:,} bytes"):
        require_ssd(destination.parent, extraction_size + copy_size + reserve)
    with TemporaryDirectory(dir=destination.parent) as temp:
        temp = Path(temp)
        staged = archive
        if subset_dir is None:
            staged = temp / "dataset.zip"
            with stage("ZIP Copy", f"{copy_size:,} bytes, Drive to SSD"):
                copy_progress(archive, staged, "ZIP Copy")
        else:
            event("[ZIP Copy] SKIP | Smoke reads the archive without a full copy")
        with stage("ZIP Hash Verification", f"{staged.stat().st_size:,} bytes"):
            if sha256(staged, show_progress=True) != provenance["zip_sha256"]:
                raise ValueError("Dataset ZIP digest mismatch")
        prepared = temp / "dataset"
        with stage("SSD Extraction", f"{len(selected):,} ZIP members"):
            with ZipFile(staged) as bundle:
                if archive_members(bundle, source_groups) != members:
                    raise ValueError("ZIP member sizes changed during staging")
                for name in tqdm(selected, desc="SSD Extraction", unit="file", mininterval=1, disable=False):
                    target = prepared.joinpath(*PurePosixPath(name).parts)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with bundle.open(name) as reader, target.open("wb") as writer:
                        shutil.copyfileobj(reader, writer)
        write_yolo_yaml(prepared, destination)
        write_json(prepared / "cache_manifest.json", provenance)
        prepared.rename(destination)
    with stage("Dataset Check", f"SSD images, labels and YAML: {destination}"):
        verify_dataset(destination, groups)
    return destination / "data.yaml"


def build_cache(prepared, split_dir, archive, metadata, local_work, counts=(21347, 5337)):
    """Publish the Notebook-compatible ZIP and sidecar from a verified 512px dataset."""
    from zipfile import ZIP_STORED

    from tqdm.auto import tqdm

    prepared, split_dir, archive, metadata, local_work = map(
        Path, (prepared, split_dir, archive, metadata, local_work)
    )
    groups, manifest = read_split(split_dir, counts=counts)
    verify_dataset(prepared, groups)
    if archive.exists() or metadata.exists():
        raise FileExistsError("Preserve the existing cache; choose a new cache filename")
    members = sorted(dataset_members(groups))
    local_work.mkdir(parents=True, exist_ok=True)
    require_ssd(local_work, sum((prepared / name).stat().st_size for name in members)
                + 4096 * len(members) + 2**30)
    with TemporaryDirectory(dir=local_work) as temporary:
        local_zip = Path(temporary) / archive.name
        with ZipFile(local_zip, "w", compression=ZIP_STORED, allowZip64=True) as bundle:
            for name in tqdm(members, desc="Build dataset ZIP", unit="file"):
                bundle.write(prepared / name, name)
        digest = sha256(local_zip)
        with atomic_output(archive) as pending:
            copy_progress(local_zip, pending, "SSD → Drive")
            if sha256(pending) != digest:
                raise ValueError("Drive copy digest mismatch")
        write_json(metadata, {
            "zip_filename": archive.name, "zip_size_bytes": archive.stat().st_size,
            "zip_sha256": digest, "split_manifest_sha256": sha256(split_dir / "manifest.json"),
            "train_split_sha256": manifest["splits"][SPLIT_FILES[0]],
            "val_split_sha256": manifest["splits"][SPLIT_FILES[1]],
        })

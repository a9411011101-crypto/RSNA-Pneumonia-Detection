"""Fixed split, YOLO preparation and verified Colab dataset staging."""
import csv
import hashlib
import json
import shutil
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile, TemporaryDirectory
from zipfile import ZipFile

SPLIT_FILES = ("train_split.csv", "val_split.csv")
LABEL_FILES = ("stage_2_train_labels.csv", "stage_2_detailed_class_info.csv")


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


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
    from tqdm.auto import tqdm

    with Path(source).open("rb") as reader, Path(target).open("wb") as writer:
        with tqdm(total=Path(source).stat().st_size, unit="B", unit_scale=True, desc=description) as bar:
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


def stage_cache(archive, metadata, split_dir, destination, counts=(21347, 5337), image_size=512):
    """Copy an existing Drive cache to SSD, validate it and publish local data together."""
    from tqdm.auto import tqdm

    if image_size != 512:
        raise ValueError("This cache is the source Notebook's 512px dataset")
    archive, split_dir, destination = map(Path, (archive, split_dir, destination))
    groups, manifest = read_split(split_dir, counts=counts)
    info = json.loads(Path(metadata).read_text(encoding="utf-8"))
    checks = {"split_manifest_sha256": sha256(split_dir / "manifest.json"),
              "train_split_sha256": manifest["splits"][SPLIT_FILES[0]],
              "val_split_sha256": manifest["splits"][SPLIT_FILES[1]],
              "zip_filename": archive.name, "zip_size_bytes": archive.stat().st_size}
    if any(info.get(key) != value for key, value in checks.items()):
        raise ValueError("Cache does not match fixed split or archive")
    provenance = {**checks, "zip_sha256": info["zip_sha256"], "image_size": image_size}
    if destination.exists():
        marker = destination / "cache_manifest.json"
        if not marker.is_file() or json.loads(marker.read_text()) != provenance:
            raise FileExistsError(f"Existing SSD dataset has different provenance: {destination}")
        verify_dataset(destination, groups)
        return destination / "data.yaml"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as temp:
        temp = Path(temp)
        local_zip = temp / "dataset.zip"
        if shutil.disk_usage(temp).free < archive.stat().st_size:
            raise OSError("Insufficient SSD space for the dataset ZIP")
        copy_progress(archive, local_zip, "Drive → SSD")
        if sha256(local_zip) != info["zip_sha256"]:
            raise ValueError("Dataset ZIP digest mismatch")
        prepared = temp / "dataset"
        with ZipFile(local_zip) as bundle:
            members = [item for item in bundle.infolist() if not item.is_dir()]
            names = {item.filename for item in members}
            if len(names) != len(members) or names != dataset_members(groups):
                raise ValueError("Unexpected, missing or duplicate ZIP members")
            if shutil.disk_usage(temp).free < sum(item.file_size for item in members):
                raise OSError("Insufficient SSD space for extraction")
            for item in tqdm(members, desc="Extract dataset", unit="file"):
                target = prepared.joinpath(*PurePosixPath(item.filename).parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(item) as reader, target.open("wb") as writer:
                    shutil.copyfileobj(reader, writer)
        write_yolo_yaml(prepared, destination)
        write_json(prepared / "cache_manifest.json", provenance)
        prepared.rename(destination)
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

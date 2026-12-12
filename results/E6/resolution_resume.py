"""Immutable batch commitments for the resolution pilot."""
import json
from zipfile import BadZipFile, ZipFile

from src.dataset import atomic_output


def pixel_batch(path, binding, ids, digest, build):
    """Verify a committed batch or rebuild it from validated inputs."""
    def unpack(bundle):
        meta = json.loads(bundle.read("receipt.json"))
        if meta["binding"] != binding or meta["ids"] != ids or meta["status"] != "PASS":
            raise ValueError("Incompatible pixel batch")
        names = [f"{size}/{pid}.png" for pid in ids for size in (512, 768)]
        if sorted(bundle.namelist()) != sorted(["receipt.json", *names]):
            raise ValueError("Unexpected pixel batch inventory")
        data = {name: bundle.read(name) for name in names}
        if meta["sha256"] != {name: digest(raw) for name, raw in data.items()}:
            raise ValueError("Pixel batch digest differs")
        return data

    if path.exists():
        try:
            with ZipFile(path) as bundle:
                return unpack(bundle)
        except (ValueError, KeyError, OSError, BadZipFile) as error:
            print(f"Warning: rejecting saved batch {path.name}: {error}", flush=True)
    data = build()
    meta = {"binding": binding, "ids": ids, "status": "PASS",
            "sha256": {name: digest(raw) for name, raw in data.items()}}
    with atomic_output(path) as pending:
        with ZipFile(pending, "w") as bundle:
            bundle.writestr("receipt.json", json.dumps(meta))
            for name, raw in data.items():
                bundle.writestr(name, raw)
        with ZipFile(pending) as bundle:
            unpack(bundle)
    return data

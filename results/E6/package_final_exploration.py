"""Add final-exploration shared receipts to the verified v1.4 helper bundle."""
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path("_inbox/E6")
BASE_SHA = "594189eb373cbbb843191549b6cef4058caded8cf651475ec259a8dd1d64548a"
EXTRA = ("results/E6/tta-external-source-receipt.json", "configs/E0.json",
         "configs/E7-pilot.json", "results/E7/round2/quality-pilot-acceptance.json")


def digest(value):
    return hashlib.sha256(value).hexdigest()


def main():
    base = ROOT/"rsna-e6-resolution-pilot-v1.4.zip"
    output = ROOT/"rsna-e6-final-exploration-tools-v1.zip"
    if digest(base.read_bytes()) != BASE_SHA:
        raise ValueError("Resolution helper bundle differs")
    with ZipFile(base) as source:
        info = json.loads(source.read("tool-manifest.json"))
        payload = {name:source.read(name) for name in info["files"]}
        if any(digest(raw)!=info["files"][name] for name,raw in payload.items()):
            raise ValueError("Shared member SHA differs")
    payload.update({name:Path(name).read_bytes() for name in EXTRA})
    info.update(tool_version="final-exploration-v1", base_bundle_sha256=BASE_SHA,
                files={name:digest(raw) for name,raw in sorted(payload.items())})
    payload["tool-manifest.json"] = json.dumps(info,sort_keys=True).encode()
    with ZipFile(output,"x",ZIP_DEFLATED) as target:
        for name,raw in sorted(payload.items()):
            target.writestr(name,raw)
    with ZipFile(output) as target:
        if target.testzip() is not None:
            raise ValueError("Final exploration ZIP CRC differs")
    checksum=digest(output.read_bytes())
    output.with_suffix(".zip.sha256").write_text(checksum+"\n",encoding="ascii")
    print(checksum)


if __name__ == "__main__":
    main()

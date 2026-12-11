"""Source to embed in the final Colab split cell, not a runtime dependency."""

import hashlib
import io
from pathlib import Path


def reconstruct_e1_split(data_dir):
    """Rebuild the E0 Rerun Cell 5 split and return the two verified CSV payloads."""
    import numpy as np
    import pandas as pd
    import sklearn
    from sklearn.model_selection import train_test_split

    actual_versions = (np.__version__, pd.__version__, sklearn.__version__)
    if actual_versions != ("2.4.6", "2.2.3", "1.6.1"):
        raise ValueError(f"Unexpected split environment: {actual_versions}")
    inputs = {
        "stage_2_train_labels.csv": "bb40b7e956e9922a6b275ed4a158197568cf9ab618017d53db6159b1b624bb65",
        "stage_2_detailed_class_info.csv": "c004c12dea2042cc23e3b848f65e8cb2e725799afaa90f13ee81f854bcc9614d",
    }
    expected_splits = {
        "train_split.csv": "16eea941556340fc1e0c098db1b96fb3a72f30e113d5d29d0e5ef25083861040",
        "val_split.csv": "4819a8794365550553750ca9c93c8e0a575adce581f90426ef16705bba44afb2",
    }

    tables = []
    for name, digest in inputs.items():
        path = Path(data_dir) / name
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"Stage 2 source SHA-256 mismatch: {path}")
        tables.append(pd.read_csv(io.BytesIO(raw)))
    labels, classes = tables
    classes = classes[["patientId", "class"]]
    if not (classes.notna().all().all() and classes.groupby("patientId")["class"].nunique().eq(1).all()):
        raise ValueError("Invalid patient classes")
    per_image = classes.drop_duplicates("patientId").copy()
    per_image["Target"] = per_image["class"].eq("Lung Opacity").astype(int)
    targets = labels.groupby("patientId").Target.max()
    positives = labels.loc[labels.Target.eq(1)]
    if (set(targets.index) != set(per_image.patientId)
            or not per_image.patientId.map(targets).eq(per_image.Target).all()
            or (len(per_image), int(per_image.Target.sum()), len(positives)) != (26684, 6012, 9555)):
        raise ValueError("Unexpected Stage 2 labels or patient coverage")
    valid_boxes = (positives.x.ge(0) & positives.y.ge(0) & positives.width.gt(0)
                   & positives.height.gt(0) & (positives.x + positives.width).le(1024)
                   & (positives.y + positives.height).le(1024))
    if not valid_boxes.all():
        raise ValueError("Invalid Stage 2 bounding boxes")

    train, val = train_test_split(
        per_image, test_size=0.2, random_state=42, shuffle=True, stratify=per_image["class"]
    )
    train_ids, val_ids = set(train.patientId), set(val.patientId)
    if (len(train) != 21347 or len(val) != 5337 or len(train_ids) != len(train)
            or len(val_ids) != len(val) or not train_ids.isdisjoint(val_ids)
            or (train_ids | val_ids) != set(per_image.patientId)
            or positives.patientId.isin(val_ids).sum() != 1898
            or val["class"].value_counts().to_dict() != {
                "No Lung Opacity / Not Normal": 2364, "Normal": 1770, "Lung Opacity": 1203
            }):
        raise ValueError("Historical split invariants differ")

    payloads = {}
    for name, subset in zip(expected_splits, (train, val), strict=True):
        raw = subset.to_csv(index=False, lineterminator="\n").encode("utf-8")
        if hashlib.sha256(raw).hexdigest() != expected_splits[name]:
            raise ValueError(f"Historical split SHA-256 mismatch: {name}")
        payloads[name] = raw
    return payloads

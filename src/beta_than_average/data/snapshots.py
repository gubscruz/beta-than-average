"""Deterministic local snapshots and manifests for unversioned source data."""

from __future__ import annotations

import gzip
import hashlib
import json
import shutil
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pandas as pd


class SnapshotExistsError(FileExistsError):
    """Raised when a snapshot would be overwritten without explicit permission."""


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_csv_snapshot(
    frame: pd.DataFrame,
    output: Path,
    manifest: Mapping[str, Any],
    *,
    compress: bool,
    overwrite: bool = False,
) -> tuple[Path, Path]:
    """Write a deterministic CSV snapshot and JSON manifest atomically."""

    manifest_path = output.with_suffix(f"{output.suffix}.manifest.json")
    existing = [path for path in (output, manifest_path) if path.exists()]
    if existing and not overwrite:
        raise SnapshotExistsError(f"Snapshot already exists: {', '.join(map(str, existing))}.")

    output.parent.mkdir(parents=True, exist_ok=True)
    csv_temp = output.parent / f".{output.name}.uncompressed.tmp"
    output_temp = output.parent / f".{output.name}.tmp"
    manifest_temp = output.parent / f".{manifest_path.name}.tmp"

    try:
        frame.to_csv(csv_temp, index=False, lineterminator="\n")
        data_sha256 = sha256_file(csv_temp)

        if compress:
            with (
                csv_temp.open("rb") as source,
                output_temp.open("wb") as destination,
                gzip.GzipFile(filename="", mode="wb", fileobj=destination, mtime=0) as archive,
            ):
                shutil.copyfileobj(source, archive)
        else:
            shutil.copyfile(csv_temp, output_temp)

        complete_manifest = {**manifest, "data_sha256": data_sha256}
        manifest_temp.write_text(
            json.dumps(complete_manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        output_temp.replace(output)
        manifest_temp.replace(manifest_path)
    finally:
        for temporary_path in (csv_temp, output_temp, manifest_temp):
            temporary_path.unlink(missing_ok=True)

    return output, manifest_path

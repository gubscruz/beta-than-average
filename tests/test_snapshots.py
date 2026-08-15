import gzip
import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest

from beta_than_average.data.snapshots import SnapshotExistsError, write_csv_snapshot


def test_csv_snapshot_has_deterministic_content_hash(tmp_path: Path) -> None:
    frame = pd.DataFrame({"symbol": ["A", "B"], "value": [1.0, 2.0]})
    output = tmp_path / "snapshot.csv.gz"

    snapshot_path, manifest_path = write_csv_snapshot(
        frame, output, {"dataset": "test"}, compress=True
    )

    payload = gzip.decompress(snapshot_path.read_bytes())
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["data_sha256"] == hashlib.sha256(payload).hexdigest()
    assert payload.decode("utf-8") == "symbol,value\nA,1.0\nB,2.0\n"


def test_snapshot_refuses_silent_overwrite(tmp_path: Path) -> None:
    output = tmp_path / "snapshot.csv"
    write_csv_snapshot(pd.DataFrame({"x": [1]}), output, {}, compress=False)

    with pytest.raises(SnapshotExistsError):
        write_csv_snapshot(pd.DataFrame({"x": [2]}), output, {}, compress=False)

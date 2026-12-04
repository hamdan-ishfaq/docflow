import hashlib

import pytest

from docflow.ingest.download import Dataset, fetch


def _dataset(tmp_path, content: bytes, md5: str) -> Dataset:
    src = tmp_path / "source.bin"
    src.write_bytes(content)
    return Dataset("file.bin", src.as_uri(), md5)


def test_fetch_keeps_file_when_md5_matches(tmp_path):
    content = b"event log"
    ds = _dataset(tmp_path, content, hashlib.md5(content).hexdigest())

    path = fetch(ds, raw_dir=tmp_path / "raw")

    assert path.read_bytes() == content


def test_fetch_rejects_and_removes_file_on_md5_mismatch(tmp_path):
    ds = _dataset(tmp_path, b"tampered", "0" * 32)
    raw = tmp_path / "raw"

    with pytest.raises(ValueError, match="does not match"):
        fetch(ds, raw_dir=raw)

    assert list(raw.iterdir()) == []

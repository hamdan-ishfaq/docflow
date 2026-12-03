"""Download the public event logs into data/raw/ and verify the publisher's MD5.

Run: uv run python -m docflow.ingest.download
"""

import hashlib
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parents[3] / "data" / "raw"
CHUNK = 1 << 20


@dataclass(frozen=True)
class Dataset:
    filename: str
    url: str
    md5: str  # as published by the data host


DATASETS = [
    # BPI Challenge 2019, 4TU.ResearchData, CC BY 4.0
    Dataset(
        "BPI_Challenge_2019.xes",
        "https://data.4tu.nl/file/35ed7122-966a-484e-a0e1-749b64e3366d/"
        "864493d1-3a58-47f6-ad6f-27f95f995828",
        "4eb909242351193a61e1c15b9c3cc814",
    ),
    # Order Management OCEL 2.0, Zenodo 8428112, CC BY 4.0
    Dataset(
        "order-management.sqlite",
        "https://zenodo.org/api/records/8428112/files/order-management.sqlite/content",
        "4635d8689ce03687866210afa41457b2",
    ),
]


def md5_of(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as f:
        while chunk := f.read(CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def fetch(ds: Dataset, raw_dir: Path = RAW_DIR) -> Path:
    target = raw_dir / ds.filename
    if target.exists() and md5_of(target) == ds.md5:
        print(f"ok (cached)  {ds.filename}")
        return target

    raw_dir.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    print(f"downloading  {ds.filename}")
    with urllib.request.urlopen(ds.url) as resp, partial.open("wb") as out:
        while chunk := resp.read(CHUNK):
            out.write(chunk)

    actual = md5_of(partial)
    if actual != ds.md5:
        partial.unlink()
        raise ValueError(f"{ds.filename}: md5 {actual} does not match published {ds.md5}")
    partial.replace(target)
    print(f"ok           {ds.filename}")
    return target


def main() -> int:
    for ds in DATASETS:
        fetch(ds)
    return 0


if __name__ == "__main__":
    sys.exit(main())

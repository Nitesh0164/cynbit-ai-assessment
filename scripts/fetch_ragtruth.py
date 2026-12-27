"""Download the RAGTruth dataset (MIT licence) into data/raw/ragtruth and verify checksums.

Source: https://github.com/ParticleMedia/RAGTruth (Niu et al., 2024).
The files are not committed to this repository.
"""

from __future__ import annotations

import hashlib
import sys
import urllib.request
from pathlib import Path

COMMIT = "c103204b9ce28d6bbad859304bf30de72b8ed8fe"
BASE = f"https://raw.githubusercontent.com/ParticleMedia/RAGTruth/{COMMIT}/dataset/"
FILES = {
    "response.jsonl": "e4c2e4ac24fff676d8984cc61c35d791612fadc58015335d97dd632375e18073",
    "source_info.jsonl": "0dffc26ea9f3c1c3d7c7e8336b56ef1646e3cec876edffcca3c9c624d12d578b",
}
TARGET = Path(__file__).resolve().parents[1] / "data" / "raw" / "ragtruth"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    TARGET.mkdir(parents=True, exist_ok=True)
    for name, expected in FILES.items():
        path = TARGET / name
        if not path.exists():
            print(f"Downloading {name} ...")
            urllib.request.urlretrieve(BASE + name, path)  # noqa: S310 - fixed https URL
        actual = sha256(path)
        if actual != expected:
            print(f"Checksum mismatch for {name}: got {actual}")
            return 1
        print(f"{name}: ok ({path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

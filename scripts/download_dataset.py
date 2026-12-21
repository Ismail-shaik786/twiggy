"""Download or extract the official Twiggy Genie v1 dataset into dataset/raw/.

Never fabricates or substitutes mock data when the archive is unavailable.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_URL = os.getenv(
    "TWIGGY_DATASET_URL",
    "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip",
)
RAW_DIR = ROOT_DIR / "dataset" / "raw"
REQUIRED_FILES = [
    "restaurants.json",
    "restaurants.csv",
    "dishes.json",
    "dishes.csv",
    "intents.json",
    "README.md",
]


def _copy_extracted(src_root: Path, dest_dir: Path) -> list[str]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for req in REQUIRED_FILES:
        matches = list(src_root.rglob(req))
        if not matches:
            continue
        shutil.copy2(matches[0], dest_dir / req)
        copied.append(req)
    return copied


def main() -> int:
    parser = argparse.ArgumentParser(description="Download/extract Twiggy Genie v1 dataset.")
    parser.add_argument("--url", default=DEFAULT_URL, help="Dataset ZIP URL.")
    parser.add_argument("--local-zip", default=None, help="Path to a local ZIP archive.")
    parser.add_argument("--local-dir", default=None, help="Path to an already extracted dataset folder.")
    parser.add_argument("--dest", default=str(RAW_DIR), help="Destination directory (default: dataset/raw).")
    args = parser.parse_args()

    dest_dir = Path(args.dest)
    if args.local_dir:
        src = Path(args.local_dir)
        if not src.exists():
            print(f"ERROR: Local dataset directory not found: {src}", file=sys.stderr)
            return 1
        copied = _copy_extracted(src, dest_dir)
    elif args.local_zip:
        zp = Path(args.local_zip)
        if not zp.exists():
            print(f"ERROR: Local ZIP not found: {zp}", file=sys.stderr)
            return 1
        with tempfile.TemporaryDirectory() as tmp:
            with zipfile.ZipFile(zp, "r") as zf:
                zf.extractall(tmp)
            copied = _copy_extracted(Path(tmp), dest_dir)
    else:
        print(f"Downloading dataset from {args.url} ...")
        try:
            with tempfile.TemporaryDirectory() as tmp:
                zip_path = Path(tmp) / "twiggy_genie_v1.zip"
                urllib.request.urlretrieve(args.url, zip_path)
                extract_dir = Path(tmp) / "extracted"
                with zipfile.ZipFile(zip_path, "r") as zf:
                    zf.extractall(extract_dir)
                copied = _copy_extracted(extract_dir, dest_dir)
        except (urllib.error.URLError, zipfile.BadZipFile, OSError) as exc:
            print(
                f"ERROR: Failed to download or extract dataset from {args.url}: {exc}\n"
                "Provide a local copy with --local-zip <path> or --local-dir <path>.\n"
                "Refusing to substitute mock data.",
                file=sys.stderr,
            )
            return 1

    missing = [f for f in REQUIRED_FILES if f not in copied]
    if missing:
        print(f"ERROR: Dataset incomplete. Missing files: {missing}", file=sys.stderr)
        return 1

    print(f"SUCCESS: Dataset ready in {dest_dir} with files: {', '.join(copied)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

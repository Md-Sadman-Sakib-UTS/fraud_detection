#!/usr/bin/env python3
"""Download the credit card fraud dataset into `data/raw/creditcard.csv`.

Usage examples:
    python scripts/download_creditcard.py              # Kaggle (requires API token)
    python scripts/download_creditcard.py --source mirror

When using Kaggle make sure `~/.kaggle/kaggle.json` exists and the `kaggle`
package is installed in the active environment.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path
from typing import Final

DATASET: Final[str] = "mlg-ulb/creditcardfraud"
FILENAME: Final[str] = "creditcard.csv"
DATA_DIR: Final[Path] = Path("data/raw")
DEST_PATH: Final[Path] = DATA_DIR / FILENAME
MIRROR_URL: Final[str] = "https://storage.googleapis.com/download.tensorflow.org/data/creditcard.csv"


class DownloadError(RuntimeError):
    """Raised when a download or extraction step fails."""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing file if present.",
    )
    parser.add_argument(
        "--source",
        choices=("kaggle", "mirror"),
        default="kaggle",
        help="Where to pull the dataset from.",
    )
    return parser.parse_args()


def ensure_directory() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def prepare_destination(force: bool) -> None:
    if DEST_PATH.exists():
        if force:
            DEST_PATH.unlink()
        else:
            print(f"Dataset already exists at {DEST_PATH}. Use --force to overwrite.")
            sys.exit(0)


def download_from_kaggle(force: bool) -> Path:
    from kaggle.api.kaggle_api_extended import KaggleApi

    api = KaggleApi()
    api.authenticate()

    download_target = DATA_DIR / FILENAME
    if download_target.exists():
        download_target.unlink()

    print(f"Downloading {FILENAME} from Kaggle dataset {DATASET}...")
    api.dataset_download_file(
        dataset=DATASET,
        file_name=FILENAME,
        path=str(DATA_DIR),
        force=True if force else False,
        quiet=False,
    )

    if not download_target.exists():
        raise DownloadError("Kaggle download completed but file is missing.")

    return download_target


def extract_if_needed(downloaded_path: Path) -> Path:
    import zipfile

    if not zipfile.is_zipfile(downloaded_path):
        return downloaded_path

    print("Downloaded file is a zip archive; extracting the CSV contents...")
    tmp_path = DEST_PATH.with_suffix(".tmp")
    if tmp_path.exists():
        tmp_path.unlink()

    with zipfile.ZipFile(downloaded_path, "r") as archive:
        members = archive.namelist()
        if not members:
            raise DownloadError("Zip archive is empty.")
        member = members[0]
        with archive.open(member) as source, tmp_path.open("wb") as target:
            shutil.copyfileobj(source, target)
    downloaded_path.unlink()
    tmp_path.replace(DEST_PATH)
    return DEST_PATH


def download_from_mirror(force: bool) -> Path:
    import urllib.request

    tmp_path = DEST_PATH.with_suffix(".tmp")
    if tmp_path.exists():
        tmp_path.unlink()

    print(f"Downloading {FILENAME} from public mirror {MIRROR_URL}...")
    with urllib.request.urlopen(MIRROR_URL) as response, tmp_path.open("wb") as target:
        shutil.copyfileobj(response, target)
    tmp_path.replace(DEST_PATH)
    return DEST_PATH



def main() -> None:
    args = parse_args()
    ensure_directory()
    prepare_destination(force=args.force)

    if args.source == "kaggle":
        downloaded_path = download_from_kaggle(force=args.force)
        final_path = extract_if_needed(downloaded_path)
    else:
        final_path = download_from_mirror(force=args.force)

    size_mb = final_path.stat().st_size / (1024 ** 2)
    print(f"Dataset available at {final_path} (size: {size_mb:.2f} MB)")


if __name__ == "__main__":
    try:
        main()
    except DownloadError as exc:
        print(f"Download failed: {exc}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:  # pragma: no cover - safety net
        print(f"Unexpected error: {exc}", file=sys.stderr)
        sys.exit(1)

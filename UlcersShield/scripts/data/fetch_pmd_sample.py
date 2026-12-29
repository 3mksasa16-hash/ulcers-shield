"""Fetch only one public record and its provenance; never overwrite local files."""

import argparse
import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://physionet.org/files/pmd/1.0.0/"
RECORD = "experiment-i/S1/1.txt"


def fetch(output_directory):
    output = Path(output_directory)
    if output.exists():
        raise FileExistsError(
            "Choose a new directory; existing originals are never overwritten"
        )
    files = {
        "SHA256SUMS.txt": BASE + "SHA256SUMS.txt",
        "experiment-info.docx": BASE + "experiment-info.docx",
        RECORD: BASE + RECORD,
        "license.html": "https://physionet.org/content/pmd/view-license/1.0.0/",
    }
    downloaded = {}
    for name, url in files.items():
        with urllib.request.urlopen(url, timeout=30) as response:
            data = response.read(2_000_001)
        if len(data) > 2_000_000:
            raise ValueError("Unexpected oversized file; sample download stopped")
        downloaded[name] = data
    checksums = dict(
        line.split(maxsplit=1)[::-1]
        for line in downloaded["SHA256SUMS.txt"].decode().splitlines()
        if line.strip()
    )
    for name in (RECORD, "experiment-info.docx"):
        if hashlib.sha256(downloaded[name]).hexdigest() != checksums[name]:
            raise ValueError("Official SHA256 verification failed: " + name)
    output.mkdir(parents=True, exist_ok=False)
    for name, data in downloaded.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    manifest = {
        "dataset_id": "physionet_pmd",
        "version": "1.0.0",
        "source": "public_pressure_mat",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "verified_record_sha256": checksums[RECORD],
        "attribution": "PhysioNet PMD; Pouyan et al., BHI 2017, DOI 10.1109/BHI.2017.7897206",
        "license_uri": files["license.html"],
        "files": {
            name: {
                "url": url,
                "sha256": hashlib.sha256(downloaded[name]).hexdigest(),
                "bytes": len(downloaded[name]),
            }
            for name, url in files.items()
        },
    }
    (output / "download_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Download and checksum-verify a small open-access PMD sample"
    )
    parser.add_argument("output_directory", help="New separate public-data directory")
    print(json.dumps(fetch(parser.parse_args().output_directory), indent=2))

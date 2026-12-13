"""Check the named QEMU images without moving them or exposing their contents."""

import argparse
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="QEMU image staging or GNS3 images/QEMU directory")
    args = parser.parse_args()
    if not args.directory.is_dir():
        parser.error("The image directory does not exist")

    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    failures = 0
    for image in manifest["artifacts"]:
        if image["kind"] != "qemu":
            continue
        path = args.directory / image["file"]
        if not path.is_file():
            status = "ONTBREEKT"
            failures += 1
        else:
            with path.open("rb") as stream:
                header = stream.read(20)
                stream.seek(0)
                actual = hashlib.file_digest(stream, "sha256").hexdigest()
            if len(header) < 20 or header[:4] != b"QFI\xfb":
                status = "ONGELDIG QCOW2-bestand"
                failures += 1
            elif any(header[8:20]):
                status = "BACKING FILE AANWEZIG, lever een zelfstandige image aan"
                failures += 1
            elif image["sha256"] and actual != image["sha256"]:
                status = f"SHA-256 WIJKT AF ({actual})"
                failures += 1
            elif image["sha256"]:
                status = "SHA-256 correct"
            else:
                status = f"lokale build, SHA-256 {actual}"
        print(f"{image['file']} | {status}")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())

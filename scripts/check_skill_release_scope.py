"""Fail closed for a Floralia factual botany skill ZIP; other variants need review."""
import argparse
from pathlib import Path
import stat
from zipfile import ZipFile

ALLOWED = {"SKILL.md", "README.md", "RIGHTS.md", "LICENSE", "scripts/query.py",
           "references/plants.json", "references/folios.json"}
AGENSI_ALLOWED = ALLOWED - {"references/plants.json", "references/folios.json"}
PRIVATE_MARKERS = (b"internal_noncommercial_only", b"floralia-field-v3-internal-nc",
                   b"cc-by-nc", b"creativecommons.org/licenses/by-nc")

def check_zip(path, *, agensi=False):
    maximum = 5_000_000 if agensi else 50_000_000
    if path.stat().st_size > maximum:
        raise ValueError(f"ZIP exceeds {maximum:,} bytes")
    with ZipFile(path) as archive:
        files = archive.infolist()
        names = [f.filename for f in files if not f.is_dir()]
        allowlist = AGENSI_ALLOWED if agensi else ALLOWED
        if len(names) != len(set(names)) or set(names) != allowlist:
            raise ValueError("ZIP entries do not exactly match approved factual-skill allowlist")
        if sum(f.file_size for f in files) > 50_000_000:
            raise ValueError("Uncompressed payload exceeds 50 MB")
        text_characters = 0
        for f in files:
            if stat.S_ISLNK(f.external_attr >> 16) or (f.is_dir() and f.filename not in {"scripts/", "references/"}):
                raise ValueError("Unsafe ZIP entry")
            if not f.is_dir():
                raw = archive.read(f)
                text_characters += len(raw.decode("utf-8"))
                if any(marker in raw.lower() for marker in PRIVATE_MARKERS):
                    raise ValueError("Noncommercial evaluation content must not enter a skill")
        if agensi and text_characters > 6_000_000:
            raise ValueError("Skill exceeds Agensi's text delivery limit")
    return True

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("zip",type=Path)
    p.add_argument("--agensi", action="store_true")
    args = p.parse_args()
    check_zip(args.zip, agensi=args.agensi)
    print("Factual botany skill release scope: PASS")

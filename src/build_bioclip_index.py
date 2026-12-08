"""Validate reference photos and build an offline CPU BioCLIP index."""

import argparse
import hashlib
import io
import json
import re
import tempfile
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import torch

from bioclip_gallery import DEFAULT_ENCODER, DEFAULT_GALLERY, DEFAULT_INDEX, EMBEDDING_DIM, INDEX_SCHEMA
from bioclip_gallery import Encoder, gallery_entries, reference_file, reference_row, valid_vectors
from floralia_model import InvalidPhoto, read_photo


VIEWS = {"front", "side", "cluster", "whole-plant"}
LIGHTING = {"direct", "diffuse"}


def provenance(row):
    url = urlsplit(row.get("source_url") or row.get("source") or "")
    source_id = row.get("source_id") or ""
    photographer_id = row.get("photographer_id") or ""
    if url.hostname in {"www.inaturalist.org", "inaturalist.org"}:
        observation = re.fullmatch(r"/observations/(\d+)/?", url.path)
        if observation:
            source_id = source_id or f"inaturalist:observation:{observation[1]}"
        if row.get("observer_id"):
            photographer_id = photographer_id or f"inaturalist:user:{row['observer_id']}"
    return {
        "source_id": str(source_id).strip().casefold(),
        "source_url": url.hostname.removeprefix("www.") + url.path.rstrip("/")
        if url.hostname and url.scheme in {"http", "https"} else "",
        "photographer_id": str(photographer_id).strip().casefold(),
        "sha256": str(row.get("sha256") or "").lower(),
    }


def evaluation_records(path):
    """Validate manifest metadata against the actual image files."""
    records = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(records, dict):
        records = records.get("photos")
    if not isinstance(records, list) or not records:
        raise ValueError(f"{path}: expected a nonempty list of evaluation photos.")
    directory = path.parent.resolve()
    used = defaultdict(set)
    for number, photo in enumerate(records, 1):
        context = f"{path}, row {number}"
        if not isinstance(photo, dict):
            raise ValueError(f"{context}: expected a photo metadata object.")
        ids = provenance(photo)
        if not all(ids.values()) or not re.fullmatch(r"[0-9a-f]{64}", ids["sha256"]):
            raise ValueError(f"{context}: missing source, photographer or photo SHA-256.")
        name = photo.get("path")
        if not isinstance(name, str) or not name:
            raise ValueError(f"{context}: missing photo path.")
        image = (directory / name).resolve()
        if not image.is_relative_to(directory) or not image.is_file():
            raise ValueError(f"{context}: invalid photo path: {name}")
        with image.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        if digest != ids["sha256"]:
            raise ValueError(f"{context}: actual photo SHA-256 does not match manifest.")
        for field, value in ids.items():
            if field != "photographer_id" and value in used[field]:
                raise ValueError(f"{context}: repeated {field}: {value}")
            used[field].add(value)
    return records, dict(used)


def require_disjoint(left, right, *, context):
    for field in ("source_id", "source_url", "photographer_id", "sha256"):
        shared = sorted(left.get(field, set()) & right.get(field, set()))
        if shared:
            raise ValueError(f"{context}: overlap on {field} ({len(shared)}): {', '.join(shared[:5])}")


def validate(gallery, evaluation_manifests):
    manifest = json.loads((gallery / "manifest.json").read_text(encoding="utf-8-sig"))
    refs_by_species = defaultdict(list)
    used = defaultdict(set)
    rows = []
    for item, name, credit in gallery_entries(manifest):
        row = reference_row(item, name, credit)
        if not isinstance(row["en_name"], str) or not row["en_name"].strip():
            raise ValueError(f"{name}: en_name is required for the BioCLIP prompt.")
        for field in ("source_id", "photographer_id"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise ValueError(f"{name}: {field} is required.")
        if row.get("view") not in VIEWS or row.get("lighting") not in LIGHTING:
            raise ValueError(f"{name}: invalid or missing view or lighting.")
        raw = reference_file(gallery, name).read_bytes()
        try:
            read_photo(raw)
        except InvalidPhoto as exc:
            raise ValueError(f"{name}: invalid reference photo.") from exc
        row["sha256"] = hashlib.sha256(raw).hexdigest()
        ids = provenance(row)
        for field in ("source_id", "source_url", "sha256"):
            if ids[field] in used[field]:
                raise ValueError(f"{name}: duplicate reference {field}: {ids[field]}")
        for field, value in ids.items():
            used[field].add(value)
        refs_by_species[item["species_id"]].append(row)
        rows.append(row)

    for species, refs in refs_by_species.items():
        if not 3 <= len(refs) <= 5:
            raise ValueError(f"{species}: supply 3 to 5 reference images.")
        if len({provenance(ref)["photographer_id"] for ref in refs}) != len(refs):
            raise ValueError(f"{species}: use a different photographer for each reference image.")
        if len({ref["view"] for ref in refs}) < 2 or len({ref["lighting"] for ref in refs}) < 2:
            raise ValueError(f"{species}: supply at least two views and two lighting conditions.")

    for evaluation in evaluation_manifests:
        _, ids = evaluation_records(evaluation)
        require_disjoint(used, ids, context=f"Gallery vs {evaluation}")
    return rows


def write_atomically(path, blob):
    pending = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
            pending = Path(temp.name)
            temp.write(blob)
        pending.replace(path)
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)


def build(gallery, index, encoder_dir, rows):
    encoder = Encoder(encoder_dir)
    torch.set_num_threads(min(4, torch.get_num_threads()))
    vectors = []
    for row in rows:
        raw = reference_file(gallery, row["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError(f"{row['path']}: image changed during build. Retry after curation is complete.")
        try:
            vectors.append(encoder.encode(raw))
        except InvalidPhoto as exc:
            raise ValueError(f"Could not encode {row['path']}: {exc}") from exc
    matrix = np.stack(vectors).astype(np.float32, copy=False)
    if not valid_vectors(matrix, len(rows)):
        raise ValueError("Expected 512-dimensional BioCLIP ViT-B/16 embeddings.")
    species = {row["species_id"]: row for row in rows}
    text_vectors = encoder.encode_species(list(species.values()))
    with io.BytesIO() as buffer:
        np.savez_compressed(buffer, vectors=matrix, text_vectors=text_vectors)
        blob = buffer.getvalue()
    digest = hashlib.sha256(blob).hexdigest()
    matrix_file = f"{index.stem}-{digest[:16]}.npz"
    metadata = {"schema": INDEX_SCHEMA, "encoder": encoder.fingerprint,
                "matrix": {"file": matrix_file, "sha256": digest, "shape": list(matrix.shape), "dtype": "float32"},
                "references": rows, "text_species": list(species)}
    index.parent.mkdir(parents=True, exist_ok=True)
    # Publish the metadata after the immutable matrix so existing metadata remains usable on failure.
    write_atomically(index.with_name(matrix_file), blob)
    write_atomically(index, (json.dumps(metadata, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return index.with_name(matrix_file)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gallery", type=Path, default=DEFAULT_GALLERY)
    parser.add_argument("--index", "--cache", type=Path, default=DEFAULT_INDEX, help="JSON index metadata path")
    parser.add_argument("--encoder", type=Path, default=DEFAULT_ENCODER)
    parser.add_argument("--evaluation-manifest", type=Path, action="append", default=[])
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    index = args.index.with_suffix(".json") if args.index.suffix == ".npz" else args.index
    if index.suffix != ".json":
        parser.error("The index metadata path must end in .json.")
    gallery = args.gallery.resolve()
    try:
        rows = validate(gallery, args.evaluation_manifest)
        print(f"Validated {len({row['species_id'] for row in rows})} species and {len(rows)} reference photos.", flush=True)
        if not args.validate_only:
            matrix = build(gallery, index, args.encoder, rows)
            print(f"CPU index ready: {index} + {matrix} ({matrix.stat().st_size:,} bytes)")
    except (OSError, ValueError, ImportError, RuntimeError) as exc:
        parser.exit(1, f"BioCLIP index build failed: {exc}\n")


if __name__ == "__main__":
    main()

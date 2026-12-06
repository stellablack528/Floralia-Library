"""Match uploads against an in-memory BioCLIP reference index."""

import hashlib
import io
import json
import re
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit
from zipfile import BadZipFile

import numpy as np
import torch

from floralia_model import ROOT, read_photo


DEFAULT_GALLERY = ROOT / "data/bioclip_gallery"
DEFAULT_INDEX = ROOT / "models/bioclip/index.json"
DEFAULT_CACHE = ROOT / "models/bioclip/gallery.npz"  # Index format used by 82b6251.
DEFAULT_ENCODER = ROOT / "models/bioclip/encoder"
REFERENCE_PATH = "/api/bioclip/reference/"
SCHEMA = 1
INDEX_SCHEMA = 1
EMBEDDING_DIM = 512
SPECIES_FIELDS = ("species_id", "zh_name", "en_name", "scientific_name", "page_slug")
IMAGE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
IMAGE_NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*\.(?:jpe?g|png|webp)")


def gallery_entries(manifest):
    if not isinstance(manifest, dict) or manifest.get("schema") != SCHEMA:
        raise ValueError("Unsupported BioCLIP gallery manifest version.")
    species = manifest.get("species")
    if not isinstance(species, list) or not species:
        raise ValueError("The BioCLIP gallery needs at least one species.")
    used = set()
    entries = []
    for item in species:
        if not isinstance(item, dict):
            raise ValueError("Invalid BioCLIP species entry.")
        species_id = item.get("species_id")
        if not isinstance(species_id, str) or not SLUG.fullmatch(species_id) or species_id in used:
            raise ValueError("Missing, invalid or duplicate BioCLIP species_id.")
        used.add(species_id)
        for field in ("zh_name", "scientific_name"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                raise ValueError(f"{species_id}: missing {field}.")
        page_slug = item.get("page_slug")
        if page_slug is not None and (not isinstance(page_slug, str) or not SLUG.fullmatch(page_slug)):
            raise ValueError(f"{species_id}: invalid page_slug.")
        names = item.get("ref_images")
        credits = item.get("image_credits", {})
        if not isinstance(names, list) or not names or not isinstance(credits, dict):
            raise ValueError(f"{species_id}: missing reference images or credits.")
        seen = set()
        for name in names:
            prefix = species_id + "/"
            if (not isinstance(name, str) or not name.startswith(prefix)
                    or not IMAGE_NAME.fullmatch(name[len(prefix):]) or name.casefold() in seen):
                raise ValueError(f"{species_id}: invalid or duplicate reference image path.")
            seen.add(name.casefold())
            credit = credits.get(name)
            if not isinstance(credit, dict) or any(not isinstance(credit.get(key), str) or not credit[key].strip()
                                                   for key in ("credit", "license", "source_url")):
                raise ValueError(f"{name}: reference image needs credit, license and source_url.")
            url = urlsplit(credit["source_url"])
            if url.scheme != "https" or not url.hostname or url.username or url.password:
                raise ValueError(f"{name}: invalid reference image source_url.")
            entries.append((item, name, credit))
    return entries


def reference_file(gallery, name):
    path = (gallery / name).resolve()
    if not path.is_relative_to(gallery) or not path.is_file():
        raise ValueError(f"Reference image is missing or outside the gallery: {name}")
    return path


def reference_row(item, name, credit):
    return {**credit, **{field: item.get(field) for field in SPECIES_FIELDS}, "path": name}


class Encoder:
    def __init__(self, directory):
        self.directory = directory.resolve()
        config = self.directory / "open_clip_config.json"
        weights = next((path for path in (self.directory / "open_clip_model.safetensors",
                                          self.directory / "open_clip_pytorch_model.bin") if path.is_file()), None)
        if not config.is_file() or weights is None:
            raise ValueError(f"BioCLIP weights and open_clip_config.json are required in {self.directory}")
        with weights.open("rb") as file:
            fingerprint = hashlib.file_digest(file, "sha256")
        fingerprint.update(config.read_bytes())
        self.fingerprint = fingerprint.hexdigest()
        self.model = None

    def encode(self, raw):
        photo = read_photo(raw)
        if self.model is None:
            import open_clip

            self.model, _, self.preprocess = open_clip.create_model_and_transforms(
                f"local-dir:{self.directory.as_posix()}", pretrained=None, device="cpu",
                precision="fp32", require_pretrained=True,
            )
            self.model.eval()
        with torch.inference_mode():
            vector = self.model.encode_image(self.preprocess(photo).unsqueeze(0), normalize=True)[0].numpy()
        if not np.isfinite(vector).all() or not np.isclose(np.linalg.norm(vector), 1, atol=1e-4):
            raise RuntimeError("BioCLIP returned an invalid reference vector.")
        return vector


class ReferenceGallery:
    def __init__(self, gallery, index, encoder):
        self.encoder = Encoder(encoder)
        self.lock = Lock()
        self.rows, self.vectors = self.load_index(index)
        self.vectors.flags.writeable = False
        self.files = {}
        gallery = gallery.resolve()
        for row in self.rows:
            path = row["path"]
            prefix = row["species_id"] + "/"
            if not path.startswith(prefix) or not IMAGE_NAME.fullmatch(path[len(prefix):]) or path in self.files:
                raise ValueError(f"Invalid reference path in BioCLIP index: {path}")
            self.files[path] = (reference_file(gallery, path), row.get("sha256"))

    def load_index(self, index):
        try:
            if index.suffix == ".npz":
                with np.load(index, allow_pickle=False) as archive:
                    encoder = str(archive["encoder"].item())
                    manifest = json.loads(str(archive["manifest"].item()))
                    rows = [reference_row(*entry) for entry in gallery_entries(manifest)]
                    vectors = archive["vectors"]
            else:
                metadata = json.loads(index.read_text(encoding="utf-8"))
                if metadata["schema"] != INDEX_SCHEMA:
                    raise ValueError("Unsupported BioCLIP index version.")
                encoder, rows, matrix = (metadata[key] for key in ("encoder", "references", "matrix"))
                digest = matrix["sha256"]
                expected_file = f"{index.stem}-{digest[:16]}.npz"
                if (not re.fullmatch(r"[0-9a-f]{64}", digest) or matrix["file"] != expected_file
                        or matrix["shape"] != [len(rows), EMBEDDING_DIM] or matrix["dtype"] != "float32"):
                    raise ValueError("Invalid BioCLIP index matrix metadata.")
                blob = index.with_name(expected_file).read_bytes()
                if hashlib.sha256(blob).hexdigest() != digest:
                    raise ValueError("BioCLIP index matrix checksum failed.")
                with np.load(io.BytesIO(blob), allow_pickle=False) as archive:
                    vectors = archive["vectors"]
        except (BadZipFile, EOFError, KeyError, TypeError, AttributeError) as exc:
            raise ValueError("BioCLIP index could not be read.") from exc
        if encoder != self.encoder.fingerprint:
            raise ValueError("Rebuild the BioCLIP index with the current encoder.")
        if (not rows or vectors.shape != (len(rows), EMBEDDING_DIM) or vectors.dtype != np.float32
                or not np.isfinite(vectors).all() or not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4)):
            raise ValueError("BioCLIP index has invalid or unnormalized vectors.")
        return rows, vectors

    def match(self, raw, limit=3):
        with self.lock:
            vector = self.encoder.encode(raw)
        return self.search(vector, limit)

    def search(self, vector, limit=3):
        scores = (self.vectors @ vector).clip(-1, 1)
        best = {}
        for row, score in zip(self.rows, scores):
            key = row["species_id"]
            # Use the closest image of each species, and show that exact image to the user.
            if key not in best or score > best[key]["score"]:
                best[key] = {field: row.get(field) for field in SPECIES_FIELDS}
                best[key].update(score=float(score), ref_image_path=row["path"],
                                 ref_image_url=REFERENCE_PATH + row["path"], ref_credit=row["credit"],
                                 ref_license=row["license"], ref_source_url=row["source_url"])
        return sorted(best.values(), key=lambda row: -row["score"])[:limit]

    def image(self, name):
        if name not in self.files:
            return None
        path, digest = self.files[name]
        raw = path.read_bytes()
        if digest and hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Reference image changed; rebuild the BioCLIP index.")
        return raw, IMAGE_TYPES[Path(name).suffix]


if __name__ == "__main__":
    from build_bioclip_index import main

    main()

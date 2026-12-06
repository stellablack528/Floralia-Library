"""Build a reference gallery and match photos with the official BioCLIP encoder."""

import argparse
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit
from zipfile import BadZipFile

import numpy as np
import torch

from floralia_model import ROOT, InvalidPhoto, read_photo


DEFAULT_GALLERY = ROOT / "data/bioclip_gallery"
DEFAULT_CACHE = ROOT / "models/bioclip/gallery.npz"
DEFAULT_ENCODER = ROOT / "models/bioclip/encoder"
REFERENCE_PATH = "/api/bioclip/reference/"
SCHEMA = 1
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
    def __init__(self, gallery, cache, encoder):
        self.gallery = gallery.resolve()
        self.cache = cache
        self.encoder_dir = encoder
        self.encoder = None
        self.lock = Lock()
        self.version = None

    def reload(self):
        # Open first so the stat and array both refer to the same snapshot during refresh.
        with self.cache.open("rb") as file:
            stat = os.fstat(file.fileno())
            version = (stat.st_mtime_ns, stat.st_size, stat.st_ino)
            if version == self.version:
                return
            if self.encoder is None:
                self.encoder = Encoder(self.encoder_dir)
            try:
                with np.load(file, allow_pickle=False) as cache:
                    if str(cache["encoder"].item()) != self.encoder.fingerprint:
                        raise ValueError("BioCLIP gallery cache needs to be rebuilt with the current encoder.")
                    entries = gallery_entries(json.loads(str(cache["manifest"].item())))
                    vectors = cache["vectors"]
            except (BadZipFile, EOFError) as exc:
                raise ValueError("BioCLIP gallery cache is unreadable.") from exc
            if (vectors.ndim != 2 or vectors.shape[0] != len(entries) or not np.isfinite(vectors).all()
                    or not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4)):
                raise ValueError("BioCLIP gallery cache contains invalid reference vectors.")
            self.entries = entries
            self.vectors = vectors
            self.files = {name: reference_file(self.gallery, name) for _, name, _ in entries}
            self.version = version

    def match(self, raw, limit=3):
        with self.lock:
            self.reload()
            vector = self.encoder.encode(raw)
            scores = (self.vectors @ vector).clip(-1, 1)
            entries = self.entries
        best = {}
        for (item, name, credit), score in zip(entries, scores):
            key = item["species_id"]
            # Use the closest image of each species, and show that exact image to the user.
            if key not in best or score > best[key]["score"]:
                best[key] = {field: item.get(field) for field in ("species_id", "zh_name", "en_name",
                                                                 "scientific_name", "page_slug")}
                best[key].update(score=float(score), ref_image_url=REFERENCE_PATH + name,
                                 ref_credit=credit["credit"], ref_license=credit["license"],
                                 ref_source_url=credit["source_url"])
        return sorted(best.values(), key=lambda row: -row["score"])[:limit]

    def image(self, name):
        with self.lock:
            self.reload()
            path = self.files.get(name)
        if path is not None:
            return path.read_bytes(), IMAGE_TYPES[Path(name).suffix]


def refresh(gallery, cache, encoder_dir):
    gallery = gallery.resolve()
    manifest = json.loads((gallery / "manifest.json").read_text(encoding="utf-8-sig"))
    entries = gallery_entries(manifest)
    encoder = Encoder(encoder_dir)
    torch.set_num_threads(min(4, torch.get_num_threads()))
    vectors = []
    for _, name, _ in entries:
        try:
            vectors.append(encoder.encode(reference_file(gallery, name).read_bytes()))
        except InvalidPhoto as exc:
            raise ValueError(f"Could not encode {name}: {exc}") from exc
    cache.parent.mkdir(parents=True, exist_ok=True)
    # Replacing the entire cache prevents requests from reading a partial update.
    with tempfile.NamedTemporaryFile(dir=cache.parent, delete=False) as temp:
        temp_path = Path(temp.name)
    try:
        with temp_path.open("wb") as file:
            np.savez_compressed(file, encoder=encoder.fingerprint,
                                manifest=json.dumps(manifest, ensure_ascii=False), vectors=np.stack(vectors))
        temp_path.replace(cache)
    finally:
        temp_path.unlink(missing_ok=True)
    return len(manifest["species"]), len(entries)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gallery", type=Path, default=DEFAULT_GALLERY)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--encoder", type=Path, default=DEFAULT_ENCODER)
    args = parser.parse_args()
    try:
        species, images = refresh(args.gallery, args.cache, args.encoder)
    except (OSError, ValueError, ImportError, RuntimeError) as exc:
        parser.exit(1, f"BioCLIP cache build failed: {exc}\n")
    print(f"BioCLIP gallery refreshed: {species} species, {images} images -> {args.cache}")


if __name__ == "__main__":
    main()

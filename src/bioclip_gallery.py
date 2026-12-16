"""Match uploads against an in-memory BioCLIP reference index."""

import hashlib
import io
import json
import logging
import re
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit
from zipfile import BadZipFile

import numpy as np
import torch
from torch.nn.functional import normalize

from floralia_model import ROOT, read_photo


DEFAULT_GALLERY = ROOT / "data/bioclip_gallery"
DEFAULT_INDEX = ROOT / "models/bioclip/index.json"
DEFAULT_CACHE = ROOT / "models/bioclip/gallery.npz"  # Index format used by 82b6251.
DEFAULT_ENCODER = ROOT / "models/bioclip/encoder"
REFERENCE_PATH = "/api/bioclip/reference/"
SCHEMA = 1
INDEX_SCHEMA = 2
EMBEDDING_DIM = 512
IMAGE_WEIGHT = 0.75
CROP_SCALE = 0.8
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
        self.query_runtime = None

    def load(self):
        if self.model is None:
            import open_clip

            self.model, _, self.preprocess = open_clip.create_model_and_transforms(
                f"local-dir:{self.directory.as_posix()}", pretrained=None, device="cpu",
                precision="fp32", require_pretrained=True,
            )
            self.model.eval()

    @property
    def query_backend(self):
        return "openvino-fp32" if self.query_runtime is not None else "pytorch-fp32"

    def prepare_query(self, dual_scale):
        if self.query_runtime is not None:
            return
        self.load()
        if not dual_scale:
            return
        try:
            import openvino as ov

            size = self.model.visual.image_size
            height, width = (size, size) if isinstance(size, int) else size
            shape = [2, 3, height, width]
            with torch.inference_mode():
                graph = ov.convert_model(self.model.visual, example_input=torch.zeros(shape), share_weights=False)
            graph.reshape(shape)
            compiled = ov.Core().compile_model(graph, "CPU", {
                "INFERENCE_NUM_THREADS": torch.get_num_threads(), "NUM_STREAMS": 1,
                "PERFORMANCE_HINT": "LATENCY", "INFERENCE_PRECISION_HINT": "f32",
            })
            self.query_runtime = compiled.create_infer_request()
            self.model = None
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            logging.warning("BioCLIP is using PyTorch FP32 on CPU. OpenVINO initialization: %s", exc)

    def encode(self, raw, *, dual_scale=False):
        photo = read_photo(raw)
        accelerated = dual_scale and self.query_runtime is not None
        if not accelerated:
            self.load()
        images = [photo]
        if dual_scale:
            # Crop the same central square that CenterCrop would see, at 80% of its side.
            side = max(1, round(min(photo.size) * CROP_SCALE))
            left, top = (photo.width - side) // 2, (photo.height - side) // 2
            images.append(photo.crop((left, top, left + side, top + side)))
        batch = torch.stack([self.preprocess(image) for image in images])
        with torch.inference_mode():
            if accelerated:
                features = torch.from_numpy(self.query_runtime.infer([batch.numpy()])[0])
            else:
                features = self.model.encode_image(batch)
            vector = normalize(normalize(features, dim=1).mean(dim=0), dim=0).numpy()
        if not np.isfinite(vector).all() or not np.isclose(np.linalg.norm(vector), 1, atol=1e-4):
            raise RuntimeError("BioCLIP returned an invalid image vector.")
        return vector

    def encode_species(self, species):
        prompts = []
        for row in species:
            latin, common = row["scientific_name"], row["en_name"]
            prompts.append((f"a photograph of the flowering plant {latin} ({common}).",
                            f"a close-up photograph of a {common} flower, {latin}."))
        return self.encode_prompt_groups(prompts)

    def encode_prompt_groups(self, groups):
        import open_clip

        self.load()
        tokenizer = open_clip.get_tokenizer("ViT-B-16")
        prompt_count = len(groups[0])
        prompts = [prompt for group in groups for prompt in group]
        with torch.inference_mode():
            vectors = [self.model.encode_text(tokens, normalize=True) for tokens in tokenizer(prompts).split(32)]
            result = normalize(torch.cat(vectors).reshape(len(groups), prompt_count, EMBEDDING_DIM).mean(dim=1), dim=1).numpy()
        if not valid_vectors(result, len(groups)):
            raise RuntimeError("BioCLIP returned invalid text prototypes.")
        return result


def valid_vectors(vectors, count):
    return (count > 0 and vectors.shape == (count, EMBEDDING_DIM) and vectors.dtype == np.float32
            and np.isfinite(vectors).all() and np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4))


def reference_decision(candidates, routing):
    rejected = not candidates or candidates[0]["score"] < routing["T_abs"]
    margin = candidates[0]["score"] - candidates[1]["score"] if len(candidates) >= 2 else None
    return {"reference_rejected": rejected, "score_margin": margin,
            "ambiguous_pair": not rejected and margin is not None and margin < routing["T_margin"]}


def arbitrate_reference(candidates, routing, broad=None, paired_score=None, override_margin=None, override_min=-1):
    decision = reference_decision(candidates, routing)
    result = {"source": None if decision["reference_rejected"] else "curated_gallery"}
    if broad is not None and decision["reference_rejected"]:
        result = broad
    elif (broad is not None and override_margin is not None and paired_score is not None
          and broad["taxa_status"] in {"high_match", "near_match"}):
        different = broad["taxa_candidates"][0]["latin_name"].casefold() != candidates[0]["scientific_name"].casefold()
        gap = broad["taxa_score"] - paired_score
        if different and broad["taxa_status"] == "high_match" and broad["taxa_score"] >= override_min and gap >= override_margin:
            result = {**broad, "gallery_overridden": True}
        elif different and gap > 0:
            result["atlas_alternative"] = broad["taxa_candidates"][0]
    return {**decision, **result}


class ReferenceGallery:
    def __init__(self, gallery, index, encoder):
        self.encoder = Encoder(encoder)
        self.lock = Lock()
        self.rows, self.vectors, self.text_vectors, self.digest = self.load_index(index)
        self.vectors.flags.writeable = False
        self.groups = {}
        for row_index, row in enumerate(self.rows):
            self.groups.setdefault(row["species_id"], []).append(row_index)
        if self.text_vectors is not None:
            self.text_vectors.flags.writeable = False
        self.files = {}
        gallery = gallery.resolve()
        for row in self.rows:
            path = row["path"]
            prefix = row["species_id"] + "/"
            if not path.startswith(prefix) or not IMAGE_NAME.fullmatch(path[len(prefix):]) or path in self.files:
                raise ValueError(f"Invalid reference path in BioCLIP index: {path}")
            self.files[path] = (reference_file(gallery, path), row.get("sha256"))

    def load_index(self, index):
        text_vectors = None
        try:
            if index.suffix == ".npz":
                blob = index.read_bytes()
                digest = hashlib.sha256(blob).hexdigest()
                with np.load(io.BytesIO(blob), allow_pickle=False) as archive:
                    encoder = str(archive["encoder"].item())
                    manifest = json.loads(str(archive["manifest"].item()))
                    rows = [reference_row(*entry) for entry in gallery_entries(manifest)]
                    vectors = archive["vectors"]
            else:
                metadata = json.loads(index.read_text(encoding="utf-8"))
                if metadata["schema"] not in (1, INDEX_SCHEMA):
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
                    if metadata["schema"] == INDEX_SCHEMA:
                        species = list(dict.fromkeys(row["species_id"] for row in rows))
                        text_vectors = archive["text_vectors"]
                        if metadata["text_species"] != species or not valid_vectors(text_vectors, len(species)):
                            raise ValueError("BioCLIP text prototypes do not match the reference species.")
        except (BadZipFile, EOFError, KeyError, TypeError, AttributeError) as exc:
            raise ValueError("BioCLIP index could not be read.") from exc
        if encoder != self.encoder.fingerprint:
            raise ValueError("Rebuild the BioCLIP index with the current encoder.")
        if not valid_vectors(vectors, len(rows)):
            raise ValueError("BioCLIP index has invalid or unnormalized vectors.")
        return rows, vectors, text_vectors, digest

    def encode_query(self, raw):
        return self.encoder.encode(raw, dual_scale=self.text_vectors is not None)

    def prepare(self):
        self.encoder.prepare_query(self.text_vectors is not None)

    def match(self, raw, limit=3):
        with self.lock:
            return self.search(self.encode_query(raw), limit)

    def search(self, vector, limit=3):
        image_scores = (self.vectors @ vector).clip(-1, 1)
        text_scores = (self.text_vectors @ vector).clip(-1, 1) if self.text_vectors is not None else None
        candidates = []
        for species_index, indices in enumerate(self.groups.values()):
            best = indices[int(np.argmax(image_scores[indices]))]
            row = self.rows[best]
            image_score = float(image_scores[best])
            text_score = float(text_scores[species_index]) if text_scores is not None else None
            score = image_score if text_score is None else IMAGE_WEIGHT * image_score + (1 - IMAGE_WEIGHT) * text_score
            candidate = {field: row.get(field) for field in SPECIES_FIELDS}
            candidate.update(score=score, image_score=image_score, text_score=text_score,
                             ref_image_path=row["path"], ref_image_url=REFERENCE_PATH + row["path"],
                             ref_credit=row["credit"], ref_license=row["license"], ref_source_url=row["source_url"])
            candidates.append(candidate)
        return sorted(candidates, key=lambda row: -row["score"])[:limit]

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

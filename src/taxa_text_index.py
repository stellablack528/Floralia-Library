"""Read and search the locally built BioCLIP text-only plant index."""

from hashlib import sha256
from io import BytesIO
import json
import re
from urllib.parse import urlsplit

import numpy as np

from bioclip_gallery import ROOT, valid_vectors


DEFAULT_CATALOG = ROOT / "data/taxa/common_plants.json"
DEFAULT_TAXA_INDEX = ROOT / "models/bioclip/taxa_text_index.npz"
DEFAULT_TAXA_ROUTING = ROOT / "config/taxa_routing.json"
FIELDS = ("species_id", "latin_name", "zh_name", "en_name", "family", "genus", "source")


def validate_taxa(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Plant catalog must be a nonempty JSON array.")
    species, names = set(), set()
    for row in rows:
        if not isinstance(row, dict) or any(not isinstance(row.get(key), str) or not row[key].strip() for key in FIELDS):
            raise ValueError("Every taxon needs an ID, names, family, genus and source.")
        taxon_id, species_id, name = row.get("taxon_id"), row["species_id"], row["latin_name"].casefold()
        expected_source = f"/taxa/{taxon_id}"
        url = urlsplit(row["source"])
        if (type(taxon_id) is not int or taxon_id < 1 or species_id != f"inat-{taxon_id}"
                or url.scheme != "https" or url.netloc != "www.inaturalist.org" or url.path != expected_source
                or not re.search(r"[\u3400-\u9fff]", row["zh_name"]) or not re.search(r"[a-zA-Z]", row["en_name"])
                or species_id in species or name in names):
            raise ValueError(f"Invalid or duplicate taxon: {species_id} ({name})")
        species.add(species_id)
        names.add(name)
    return rows


def load_taxa_routing(path):
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    if (not isinstance(config, dict) or set(config) != {"confirm_min", "reject_min"}
            or any(type(value) not in (int, float) for value in config.values())
            or not -1 <= config["reject_min"] <= config["confirm_min"] <= 1):
        raise ValueError("Expected -1 <= reject_min <= confirm_min <= 1.")
    return config


class TaxaTextIndex:
    def __init__(self, path, encoder_digest, routing):
        metadata = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        blob = path.read_bytes()
        if (not isinstance(metadata, dict) or metadata.get("schema") != 1 or metadata.get("encoder_sha256") != encoder_digest
                or metadata.get("matrix_sha256") != sha256(blob).hexdigest()):
            raise ValueError("Taxa text index metadata or encoder fingerprint does not match.")
        self.rows = validate_taxa(metadata["taxa"])
        with np.load(BytesIO(blob), allow_pickle=False) as data:
            self.vectors = data["vectors"]
        if not valid_vectors(self.vectors, len(self.rows)):
            raise ValueError("Invalid taxa text vectors.")
        self.vectors.flags.writeable = False
        self.routing = routing
        self.by_id = {row["species_id"]: row for row in self.rows}

    def search(self, vector):
        # This small matrix uses a single-threaded dot product to avoid BLAS dispatch overhead.
        scores = np.einsum("ij,j->i", self.vectors, vector).clip(-1, 1)
        top = scores.argsort(kind="stable")[-3:][::-1]
        maximum = float(scores[top[0]])
        above_minimum = maximum >= self.routing["reject_min"]
        status = "high_match" if maximum >= self.routing["confirm_min"] else "near_match"
        return {
            "source": "open_taxa" if above_minimum else None,
            "taxa_status": status if above_minimum else "unrecognized",
            "taxa_candidates": [{**self.rows[i], "score": float(scores[i])} for i in top] if above_minimum else [],
            "taxa_score": maximum,
        }

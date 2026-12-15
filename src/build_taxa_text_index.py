"""Encode the bilingual plant catalog into a CPU BioCLIP text index."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
import torch

from bioclip_gallery import DEFAULT_ENCODER, Encoder
from build_bioclip_index import write_atomically
from taxa_text_index import DEFAULT_CATALOG, DEFAULT_TAXA_INDEX, validate_taxa


def prompts(row):
    latin, common = row["latin_name"], row["en_name"]
    genus, family = row["genus"], row["family"]
    return (f"a photo of {latin}",
            f"a photo of the plant {latin} ({common})",
            f"Plantae {family} {genus} {latin}",
            f"a photo of {common}, {latin}, family {family}")


def build(catalog, output, encoder_path):
    source = catalog.read_bytes()
    rows = validate_taxa(json.loads(source))
    encoder = Encoder(encoder_path)
    torch.set_num_threads(4)
    matrix = encoder.encode_prompt_groups([prompts(row) for row in rows])
    with BytesIO() as buffer:
        np.savez_compressed(buffer, vectors=matrix)
        blob = buffer.getvalue()
    metadata = {"schema": 1, "encoder_sha256": encoder.fingerprint, "catalog_sha256": sha256(source).hexdigest(),
                "matrix_sha256": sha256(blob).hexdigest(), "taxa": rows}
    output.parent.mkdir(parents=True, exist_ok=True)
    write_atomically(output, blob)
    write_atomically(output.with_suffix(".json"), (json.dumps(metadata, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(f"Built {len(rows)} text prototypes, {len(blob):,} bytes: {output}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--output", type=Path, default=DEFAULT_TAXA_INDEX)
    parser.add_argument("--encoder", type=Path, default=DEFAULT_ENCODER)
    args = parser.parse_args()
    if args.output.suffix != ".npz":
        parser.error("--output must be an .npz file")
    try:
        build(args.catalog, args.output, args.encoder)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"Text index build failed: {exc}\n")


if __name__ == "__main__":
    main()

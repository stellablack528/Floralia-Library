"""Measure warm CPU encoding and retrieval against a prebuilt BioCLIP index."""

import argparse
from pathlib import Path
from time import perf_counter_ns

import numpy as np
import torch

from bioclip_gallery import DEFAULT_ENCODER, DEFAULT_GALLERY, DEFAULT_INDEX, ReferenceGallery


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--gallery", type=Path, default=DEFAULT_GALLERY)
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    parser.add_argument("--encoder", type=Path, default=DEFAULT_ENCODER)
    parser.add_argument("--repeats", type=int, default=20)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive.")
    torch.set_num_threads(min(4, torch.get_num_threads()))
    raw = args.image.read_bytes()
    gallery = ReferenceGallery(args.gallery, args.index, args.encoder)
    gallery.match(raw)  # Load the encoder and warm up kernels before timing.
    timings = []
    for _ in range(args.repeats):
        start = perf_counter_ns()
        vector = gallery.encoder.encode(raw)
        encoded = perf_counter_ns()
        result = gallery.search(vector)
        end = perf_counter_ns()
        timings.append(((encoded - start) / 1e6, (end - encoded) / 1e6, (end - start) / 1e6))
    print(f"CPU threads: {torch.get_num_threads()}; references: {len(gallery.rows)}; runs: {args.repeats}")
    for label, median, p95 in zip(("Decode + encode", "Dot product + ranking", "Total"),
                                   np.median(timings, axis=0), np.percentile(timings, 95, axis=0)):
        print(f"{label}: median {median:.3f} ms, P95 {p95:.3f} ms")
    print("Top 3: " + ", ".join(f"{row['scientific_name']} ({row['score']:.3f})" for row in result))


if __name__ == "__main__":
    main()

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
    parser.add_argument("--budget-ms", type=float, default=500)
    args = parser.parse_args()
    if args.repeats < 1 or not np.isfinite(args.budget_ms) or args.budget_ms <= 0:
        parser.error("--repeats and --budget-ms must be positive.")
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    raw = args.image.read_bytes()
    gallery = ReferenceGallery(args.gallery, args.index, args.encoder)
    gallery.prepare()
    gallery.match(raw)  # Load the encoder and warm up kernels before timing.
    timings = []
    for _ in range(args.repeats):
        start = perf_counter_ns()
        vector = gallery.encode_query(raw)
        encoded = perf_counter_ns()
        result = gallery.search(vector)
        end = perf_counter_ns()
        timings.append(((encoded - start) / 1e6, (end - encoded) / 1e6, (end - start) / 1e6))
    mode = "dual-scale image + text" if gallery.text_vectors is not None else "legacy single-scale image"
    print(f"{mode}; {gallery.encoder.query_backend}; CPU threads: {torch.get_num_threads()}; "
          f"references: {len(gallery.rows)}; runs: {args.repeats}")
    medians = np.median(timings, axis=0)
    for label, median, p95 in zip(("Decode + encode", "Similarity + ranking", "Total"),
                                  medians, np.percentile(timings, 95, axis=0)):
        print(f"{label}: median {median:.3f} ms, P95 {p95:.3f} ms")
    print("Top 3: " + ", ".join(f"{row['scientific_name']} ({row['score']:.3f})" for row in result))
    if medians[-1] > args.budget_ms:
        parser.exit(1, f"Median CPU query exceeded the {args.budget_ms:g} ms budget.\n")


if __name__ == "__main__":
    main()

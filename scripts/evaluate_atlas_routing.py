"""Compare the atlas arbitration on the existing disjoint photo sets."""

import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import statistics
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import torch
from PIL import Image, ImageOps

from bioclip_gallery import DEFAULT_ENCODER, DEFAULT_GALLERY, DEFAULT_INDEX, ReferenceGallery, arbitrate_reference
from calibrate_routing import HISTORICAL, HISTORICAL_SLUGS, check_slices
from floralia_model import EXPANDED_CHECKPOINT, identify, load_model
from migrate_unified_db import read_folios
from serve_floralia import DEFAULT_ROUTING, load_routing
from taxa_text_index import DEFAULT_TAXA_INDEX, DEFAULT_TAXA_ROUTING, TaxaTextIndex, load_taxa_routing


def scaled_photo(raw):
    with Image.open(io.BytesIO(raw)) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
        if max(image.size) <= 1280:
            return raw
        image.thumbnail((1280, 1280))
        with io.BytesIO() as output:
            image.save(output, "JPEG", quality=88)
            return output.getvalue()


def score(row, path, model, classes, gallery, taxa):
    raw = (path.parent / row["path"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError(f"Photo checksum mismatch: {row['path']}")
    raw = scaled_photo(raw)
    bloom = identify(raw, model, classes)["candidates"][0]
    start = perf_counter()
    vector = gallery.encode_query(raw)
    curated = gallery.search(vector)
    old_ms = (perf_counter() - start) * 1000
    broad = taxa.search(vector)
    paired = taxa.comparison_score(curated[0]["scientific_name"], vector)
    return row, bloom, curated, broad, paired, old_ms, (perf_counter() - start) * 1000


def measure(scores, routing, margin, catalog, minimum=-1):
    counts = {group: Counter() for group in ("curated", "catalog_only", "outside")}
    changed, examples = 0, []
    for row, bloom, curated, broad, paired, _, _ in scores:
        latin = (row.get("scientific_name") or "").casefold()
        expected = catalog.get(latin)
        key = HISTORICAL_SLUGS.get(row["key"], row["key"])
        group = "curated" if key in catalog.values() else "catalog_only" if latin in catalog else "outside"
        result = arbitrate_reference(curated, routing, broad, paired, margin, minimum)
        routed = bloom["score"] < routing["bloom_route_min"]
        if not routed:
            predicted = bloom["key"]
        elif result["source"] == "open_taxa" and result["taxa_status"] == "high_match":
            name = result["taxa_candidates"][0]["latin_name"].casefold()
            predicted = catalog.get(name) or name
        elif result["source"] == "curated_gallery" and not result["ambiguous_pair"]:
            predicted = curated[0]["page_slug"]
        else:
            predicted = None
        correct = predicted is not None and ((group == "curated" and (predicted == key or predicted == expected))
                                              or (group == "catalog_only" and predicted == latin))
        counts[group].update(["correct" if correct else "unconfirmed" if predicted is None else "wrong"])
        changed += bool(routed and result.get("gallery_overridden"))
        examples.append({"photo": row.get("photo_id"), "expected": latin, "prediction": predicted,
                         "routed": routed, "override": bool(routed and result.get("gallery_overridden")),
                         "broad_score": broad["taxa_score"], "paired_score": paired,
                         "gallery": curated[0]["scientific_name"],
                         "atlas": broad["taxa_candidates"][0]["latin_name"] if broad["taxa_candidates"] else None})
    return {"counts": counts, "overrides": changed}, examples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = ROOT / "data/raw/bioclip-routing"
    parser.add_argument("--output", type=Path, default=source / "atlas-arbitration.json")
    parser.add_argument("--checkpoint", type=Path, default=EXPANDED_CHECKPOINT)
    args = parser.parse_args()
    files = {"独立校准": source / "calibration.json", "独立终验": source / "holdout.json", "历史回归": HISTORICAL}
    splits, _ = check_slices(files, DEFAULT_GALLERY)
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    model, classes = load_model(args.checkpoint)
    gallery = ReferenceGallery(DEFAULT_GALLERY, DEFAULT_INDEX, DEFAULT_ENCODER)
    gallery.prepare()
    taxa = TaxaTextIndex(DEFAULT_TAXA_INDEX, gallery.encoder.fingerprint, load_taxa_routing(DEFAULT_TAXA_ROUTING))
    taxa.prepare_comparison(gallery, read_folios(ROOT / "js/data.js"))
    catalog = {row["latin_name"].casefold(): None for row in taxa.rows}
    catalog.update({row["scientific_name"].casefold(): row["page_slug"] for row in gallery.rows})
    routing = load_routing(DEFAULT_ROUTING)
    report = {}
    margin = None
    minimum = taxa.routing["confirm_min"]
    trials = []
    for label, path in files.items():
        rows = splits[label]
        results = [score(row, path, model, classes, gallery, taxa) for row in rows]
        before, _ = measure(results, routing, None, catalog)
        if label == "独立校准":
            proposals = []
            for candidate in (0.005, 0.01, 0.02, 0.03, 0.04, 0.06, 0.08, 0.10, 0.12, 0.16):
                for confidence in (minimum, 0.35, 0.37, 0.4, 0.42, 0.45, 0.5):
                    if confidence < minimum:
                        continue
                    result, _ = measure(results, routing, candidate, catalog, confidence)
                    old, new = before["counts"], result["counts"]
                    if (new["curated"]["correct"] >= old["curated"]["correct"]
                            and all(new[group]["wrong"] <= old[group]["wrong"] for group in old)):
                        improvement = sum(new[group]["correct"] - old[group]["correct"] for group in old)
                        proposals.append((improvement, -confidence, -candidate))
                    trials.append({"margin": candidate, "minimum": confidence, **result})
            if proposals:
                _, reverse_minimum, reverse_margin = max(proposals)
                margin, minimum = -reverse_margin, -reverse_minimum
        after, examples = measure(results, routing, margin, catalog, minimum)
        report[label] = {"before": before, "after": after, "examples": examples,
                         "bio_clip_gallery_median_ms": round(statistics.median(x[5] for x in results), 2),
                         "bio_clip_joint_median_ms": round(statistics.median(x[6] for x in results), 2)}
        print(f"{label}: {len(results)} scored, provisional margin {margin}", flush=True)
    examples = []
    for name in ("Plumbago_auriculata", "Bougainvillea_glabra", "Tagetes_erecta"):
        for photo in sorted((ROOT / "data/raw/taxa-smoke").glob(f"{name}-*.jpg")):
            vector = gallery.encode_query(scaled_photo(photo.read_bytes()))
            curated, broad = gallery.search(vector), taxa.search(vector)
            paired = taxa.comparison_score(curated[0]["scientific_name"], vector)
            result = arbitrate_reference(curated, routing, broad, paired, margin, minimum)
            examples.append({"file": photo.name, "gallery": curated[0]["scientific_name"],
                             "gallery_score": curated[0]["score"], "paired_score": paired,
                             "atlas_score": broad["taxa_score"], "atlas": broad["taxa_candidates"][0]["latin_name"] if broad["taxa_candidates"] else None,
                             "selected_source": result["source"]})
    args.output.write_text(json.dumps({"margin": margin, "minimum": minimum, "slices": report,
                                      "trials": trials, "examples": examples}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

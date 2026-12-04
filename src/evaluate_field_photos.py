"""Compare Bloom checkpoints on a locked manifest of attributed field photos."""

import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

from PIL import Image, ImageOps

from floralia_model import LOW_SCORE_THRESHOLD, identify, load_model, read_photo
from flower_catalog import BLOOM30_KEYS, catalog


KNOWN_GROUPS = {"old", "new"}
NEGATIVE_GROUPS = {"out_of_scope", "nonflower"}


def read_manifest(manifest):
    data = manifest.read_bytes()
    rows = json.loads(data)
    classes = {row["key"] for row in catalog()}
    unique = {field: set() for field in ("photo_id", "observation_id", "observer_id", "sha256")}
    photos = []
    for row in rows:
        key, group = row["key"], row["group"]
        expected = "new" if key in BLOOM30_KEYS else "old"
        if (group not in KNOWN_GROUPS | NEGATIVE_GROUPS or (group in KNOWN_GROUPS) != (key in classes)
                or (group in KNOWN_GROUPS and group != expected)):
            raise ValueError(f"Inconsistent category and group: {key}, {group}")
        for field, seen in unique.items():
            value = row[field]
            if not value or value in seen:
                raise ValueError(f"Missing or repeated {field} for photo {row.get('photo_id')}")
            seen.add(value)
        if not all(row.get(name) for name in ("source", "credit", "license")):
            raise ValueError(f"Missing provenance: {row['photo_id']}")
        directory = manifest.parent.resolve()
        path = (directory / row["path"]).resolve()
        if not path.is_relative_to(directory):
            raise ValueError(f"Photo path leaves the manifest directory: {row['photo_id']}")
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError(f"Photo changed: {row['photo_id']}")
        photos.append((row, raw))
    if {row["group"] for row in rows} != KNOWN_GROUPS | NEGATIVE_GROUPS:
        raise ValueError("Expected old, new, out-of-scope flower and nonflower photos")
    if {row["key"] for row in rows if row["group"] == "new"} != set(BLOOM30_KEYS):
        raise ValueError("Expected all five new Bloom 30 categories")
    return sha256(data).hexdigest(), photos


def full_view(raw):
    """Fit the whole image in the existing 224-pixel crop with neutral padding."""
    image = ImageOps.pad(read_photo(raw), (224, 224), method=Image.Resampling.BILINEAR, color=(124, 116, 104))
    canvas = Image.new("RGB", (256, 256), (124, 116, 104))
    canvas.paste(image, (16, 16))
    encoded = BytesIO()
    canvas.save(encoded, format="PNG")
    return encoded.getvalue()


def summarize(rows, *, known):
    result = {"images": len(rows)}
    if known:
        result.update(top1=sum(row["candidates"][0]["key"] == row["expected"] for row in rows),
                      top3=sum(row["expected"] in {item["key"] for item in row["candidates"]} for row in rows))
        result["wrong_first_choices"] = dict(Counter(row["candidates"][0]["key"] for row in rows
                                                   if row["candidates"][0]["key"] != row["expected"]))
    else:
        result["at_or_above_threshold"] = sum(not row["low_score"] for row in rows)
    return result


def evaluate(checkpoint, expected_classes, photos, transform):
    model, classes = load_model(checkpoint)
    count = len(classes)
    if count != expected_classes:
        raise ValueError(f"Expected {expected_classes} classes in {checkpoint}, got {count}")
    rows = []
    for photo, raw in photos:
        if photo["group"] == "new" and count == 25:
            continue
        prediction = identify(transform(raw), model, classes)
        rows.append({"photo_id": photo["photo_id"], "group": photo["group"], "expected": photo["key"],
                     "candidates": prediction["candidates"], "low_score": prediction["low_score"]})
    groups = {group: summarize([row for row in rows if row["group"] == group], known=group in KNOWN_GROUPS)
              for group in sorted({row["group"] for row in rows})}
    per_class = {key: summarize([row for row in rows if row["expected"] == key], known=True)
                 for key in sorted({row["expected"] for row in rows if row["group"] in KNOWN_GROUPS})}
    return {"checkpoint_sha256": sha256(checkpoint.read_bytes()).hexdigest(), "groups": groups,
            "per_class": per_class, "predictions": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("bloom25", type=Path)
    parser.add_argument("bloom30", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--full-view", action="store_true", help="Also test the preselected Bloom 30 full-image view")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output file to preserve earlier results")
    signature, photos = read_manifest(args.manifest)
    trials = [("Bloom 25", args.bloom25, 25, None), ("Bloom 30", args.bloom30, 30, None)]
    if args.full_view:
        trials.append(("Bloom 30 full view", args.bloom30, 30, full_view))
    results = {"manifest_sha256": signature, "score_threshold": LOW_SCORE_THRESHOLD, "models": {}}
    for name, path, count, transform in trials:
        metrics = evaluate(path, count, photos, transform or (lambda photo: photo))
        results["models"][name] = metrics
        print(name, json.dumps(metrics["groups"]), flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(results, output, ensure_ascii=False, indent=2)
        output.write("\n")


if __name__ == "__main__":
    main()

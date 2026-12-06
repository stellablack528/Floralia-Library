"""Export a local FP32 Bloom 25 model and optional parity fixtures."""

import argparse
from collections import defaultdict
from hashlib import file_digest
import json
from pathlib import Path
from shutil import copyfile

import onnx
import torch

from floralia_model import LOW_SCORE_THRESHOLD, MAX_UPLOAD_BYTES, MAX_PIXELS, PREPROCESS, load_model, read_photo


def checksum(path):
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def make_fixtures(manifest, folder, model):
    grouped = defaultdict(list)
    for row in json.loads(manifest.read_text(encoding="utf-8")):
        if row["group"] == "old":
            grouped[row["key"]].append(row)
    # Round-robin sample across the known categories before scoring.
    chosen = [rows[index] for index in range(max(map(len, grouped.values())))
              for _, rows in sorted(grouped.items()) if index < len(rows)][:50]
    if len(chosen) != 50:
        raise ValueError("At least 50 known-class images are required")
    folder.mkdir(parents=True, exist_ok=True)
    references = []
    with torch.inference_mode(), (folder / "inputs.f32").open("wb") as inputs:
        for row in chosen:
            photo = manifest.parent / row["path"]
            if checksum(photo) != row["sha256"]:
                raise ValueError(f"Photo bytes differ from the manifest: {photo.name}")
            filename = f"{row['photo_id']}.jpg"
            copyfile(photo, folder / filename)
            tensor = PREPROCESS(read_photo(photo.read_bytes())).unsqueeze(0)
            inputs.write(tensor.numpy().astype("<f4", copy=False).tobytes())
            references.append({"file": filename, "expected": row["key"], "logits": model(tensor)[0].tolist()})
    write_json(folder / "reference.json", {"manifestSha256": checksum(manifest), "photos": references})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("--output", type=Path, default=Path("models/browser-trial"))
    parser.add_argument("--fixtures-from", type=Path)
    args = parser.parse_args()
    model, classes = load_model(args.checkpoint)
    if len(classes) != 25:
        parser.error("The browser trial uses the Bloom 25 checkpoint")
    if PREPROCESS.interpolation.value != "bilinear" or not PREPROCESS.antialias:
        raise ValueError("The browser trial requires antialiased bilinear preprocessing")
    size = PREPROCESS.crop_size[0]
    args.output.mkdir(parents=True, exist_ok=True)
    target = args.output / "bloom25.onnx"
    torch.onnx.export(model, (torch.zeros(1, 3, size, size),), str(target),
                      input_names=["pixels"], output_names=["logits"], opset_version=17, dynamo=False)
    onnx.checker.check_model(str(target))
    write_json(args.output / "bloom25.json", {
        "classes": [row["key"] for row in classes], "sha256": checksum(target),
        "checkpointSha256": checksum(args.checkpoint), "resize": PREPROCESS.resize_size[0],
        "crop": size, "mean": PREPROCESS.mean, "std": PREPROCESS.std,
        "maxBytes": MAX_UPLOAD_BYTES, "maxPixels": MAX_PIXELS, "lowScore": LOW_SCORE_THRESHOLD,
    })
    print(f"Exported and verified {target} ({target.stat().st_size} bytes, ONNX {onnx.__version__})")
    if args.fixtures_from:
        make_fixtures(args.fixtures_from, args.output / "fixtures", model)


if __name__ == "__main__":
    main()

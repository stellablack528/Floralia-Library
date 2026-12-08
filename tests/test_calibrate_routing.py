import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from build_bioclip_index import evaluation_records, require_disjoint
from calibrate_routing import measure, report, scan


class CalibrationTest(unittest.TestCase):
    def test_manifest_checks_photo_bytes_and_cross_slice_photographers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            photos = []
            for number in range(1, 3):
                photo = root / f"{number}.jpg"
                photo.write_bytes(bytes([number]))
                manifest = root / f"{number}.json"
                manifest.write_text(json.dumps([{
                    "path": photo.name, "source": f"https://www.inaturalist.org/observations/{number}",
                    "observer_id": 1234, "sha256": hashlib.sha256(photo.read_bytes()).hexdigest(),
                }]), encoding="utf-8")
                photos.append(evaluation_records(manifest)[1])
            with self.assertRaisesRegex(ValueError, "overlap on photographer_id"):
                require_disjoint(*photos, context="calibration vs holdout")
            photo.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "actual photo SHA-256"):
                evaluation_records(manifest)

    def test_routing_boundary_and_calibration_objective(self):
        def score(key, group, bloom, first, second, *, bloom_key="rose"):
            return {"key": key, "group": group,
                    "bloom": [{"score": bloom, "key": bloom_key}],
                    "gallery": [{"score": first, "page_slug": key}, {"score": second, "page_slug": "rose"}]}

        samples = [
            score("lily", "bloom25", .84, .64, .40),
            score("cosmos", "gallery_extension", .40, .53, .51),
            score("fern", "nonflower", .85, .43, .34),
            score("henbit", "out_of_scope_flower", .70, .45, .30),
        ]
        current = {"bloom_route_min": .85, "T_abs": .48, "T_margin": .045}
        result = measure(samples, current)["groups"]
        self.assertEqual(result["bloom25"]["recovered"], 1)
        self.assertEqual(result["gallery_extension"]["ambiguous"], 1)
        self.assertEqual(result["nonflower"]["high_bloom_oos"], 1)
        self.assertEqual(result["out_of_scope_flower"]["rejected"], 1)
        selected, _ = scan(samples, current)
        tuned = measure(samples, selected)
        self.assertEqual(tuned["false_accepts"], 0)
        self.assertEqual(tuned["macro_correct"], 1)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.md"
            references = [{"page_slug": "lily", "species_id": "lily", "zh_name": "百合",
                           "scientific_name": "Lilium lancifolium"}]
            groups = {"独立终验": {"当前": measure(samples, current), "推荐": tuned}}
            report(output, {}, references, {"lily"}, current, selected, ([], [], []), groups,
                   has_baseline=False, benchmark=None, prior_splits=[])
            self.assertIn("| *Lilium lancifolium* | 1 | Bloom 25 |", output.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

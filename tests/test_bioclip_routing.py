import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bioclip_gallery import EMBEDDING_DIM, ReferenceGallery, arbitrate_reference
from serve_floralia import load_routing, reference_decision


class BioCLIPRoutingTests(unittest.TestCase):
    def test_qualified_atlas_candidate_can_override_a_confirmed_gallery_match(self):
        routing = {"T_abs": 0.48, "T_margin": 0.045}
        gallery = [{"scientific_name": "Rosa chinensis", "score": 0.53}]
        atlas = {"source": "open_taxa", "taxa_status": "high_match", "taxa_score": 0.37,
                 "taxa_candidates": [{"latin_name": "Bougainvillea glabra"}]}
        result = arbitrate_reference(gallery, routing, atlas, 0.17, 0.16, 0.32)
        self.assertEqual(result["source"], "open_taxa")
        self.assertTrue(result["gallery_overridden"])
        result = arbitrate_reference(gallery, routing, atlas, 0.23, 0.16, 0.32)
        self.assertEqual(result["source"], "curated_gallery")
        self.assertEqual(result["atlas_alternative"]["latin_name"], "Bougainvillea glabra")
        near = {**atlas, "taxa_status": "near_match", "taxa_score": 0.316,
                "taxa_candidates": [{"latin_name": "Tagetes erecta"}]}
        result = arbitrate_reference(gallery, routing, near, 0.235, 0.16, 0.32)
        self.assertEqual(result["source"], "curated_gallery")
        self.assertEqual(result["atlas_alternative"]["latin_name"], "Tagetes erecta")
        agreeing = {**atlas, "taxa_candidates": [{"latin_name": "ROSA CHINENSIS"}]}
        result = arbitrate_reference(gallery, routing, agreeing, 0.17, 0.16, 0.32)
        self.assertEqual(result["source"], "curated_gallery")
        self.assertNotIn("atlas_alternative", result)

    def test_rejection_takes_precedence_over_a_close_pair(self):
        routing = {"T_abs": 0.5, "T_margin": 0.0625}
        for scores, expected in [((0.49, 0.48), (True, False)), ((0.5, 0.45), (False, True)),
                                 ((0.5, 0.4375), (False, False)), ((0.75,), (False, False))]:
            with self.subTest(scores=scores):
                state = reference_decision([{"score": score} for score in scores], routing)
                self.assertEqual((state["reference_rejected"], state["ambiguous_pair"]), expected)

    def test_routing_rejects_non_numeric_and_out_of_range_values(self):
        with TemporaryDirectory() as folder:
            config = Path(folder) / "routing.json"
            for margin in (True, -0.1, float("nan")):
                config.write_text(json.dumps({"bloom_route_min": 0.85, "T_abs": 0.48, "T_margin": margin}), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_routing(config)

    def test_multimodal_scores_choose_the_species_but_keep_the_best_photo(self):
        gallery = ReferenceGallery.__new__(ReferenceGallery)
        gallery.groups = {"a": [0, 1], "b": [2]}
        gallery.rows = [{"species_id": slug, "path": f"{slug}/{index}.jpg", "credit": "test", "license": "cc0",
                         "source_url": "https://example.test/"} for index, slug in enumerate(("a", "a", "b"))]
        gallery.vectors = np.zeros((3, EMBEDDING_DIM), dtype=np.float32)
        gallery.vectors[:, 0] = [0.8, 0.7, 0.85]
        gallery.text_vectors = np.zeros((2, EMBEDDING_DIM), dtype=np.float32)
        gallery.text_vectors[:, 0] = [0.6, 0.3]
        query = np.eye(1, EMBEDDING_DIM, dtype=np.float32)[0]
        top = gallery.search(query)[0]
        self.assertEqual(top["species_id"], "a")
        self.assertEqual(top["ref_image_path"], "a/0.jpg")
        self.assertAlmostEqual(top["score"], 0.75)


if __name__ == "__main__":
    unittest.main()

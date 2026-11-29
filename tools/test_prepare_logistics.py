"""Focused checks for the Utah logistics preparation path."""

import json
import hashlib
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from tools.prepare_logistics import RESOURCES, prepare


ROOT = Path(__file__).resolve().parents[1]


class PrepareLogisticsTests(unittest.TestCase):
    def test_real_utah_rows_align_after_shuffling(self):
        source = ROOT / "artifacts/utah-logistics/utah-proximity.parquet"
        source_manifest = ROOT / "artifacts/utah-logistics/manifest.json"
        original = pq.read_table(source)
        permutation = np.random.default_rng(7).permutation(original.num_rows)
        shuffled = original.take(pa.array(permutation))

        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            bundle = temp / "bundle"
            bundle.mkdir()
            (bundle / "manifest.json").write_text(json.dumps({"starman_revision": "228b3b804868b8a660366c1d04ea61d9c85aa07d"}))
            # Include all real Utah IDs and one prepared ID outside Utah coverage.
            ids = np.asarray(shuffled["region_id"].to_pylist() + ["E_0000_00000"], dtype=str)
            np.save(bundle / "earth_ids.npy", ids, allow_pickle=False)
            shuffled_path = temp / "utah-shuffled.parquet"
            pq.write_table(shuffled, shuffled_path)

            result = prepare(bundle, source_manifest, shuffled_path)
            self.assertEqual(result["scope"], "utah")
            self.assertEqual(result["matched_rows"], original.num_rows)
            prepared = bundle / "accessibility"
            distances = np.load(prepared / "distances.npy", allow_pickle=False)
            coverage = np.load(prepared / "coverage.npy", allow_pickle=False)
            edge_flags = np.load(prepared / "edge_flags.npy", allow_pickle=False)
            expected_ids = np.asarray(original["region_id"].to_pylist(), dtype=str)
            target = {value: i for i, value in enumerate(ids)}
            for column, resource in enumerate(RESOURCES):
                expected = np.asarray(original[resource].to_numpy(zero_copy_only=False), dtype=np.float32)
                self.assertTrue(np.allclose(distances[[target[value] for value in expected_ids], column], expected,
                                            equal_nan=True))
                flag = np.asarray(original[f"{resource[:-2]}_edge_flag"].to_numpy(zero_copy_only=False), dtype=bool)
                self.assertTrue(np.array_equal(edge_flags[[target[value] for value in expected_ids], column], flag))
            self.assertTrue(coverage[:-1].all())
            self.assertFalse(coverage[-1])
            self.assertTrue(np.isnan(distances[-1]).all())
            with self.assertRaises(FileExistsError):
                prepare(bundle, source_manifest, shuffled_path)

    def test_rejects_grid_revision_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            bundle = temp / "bundle"
            bundle.mkdir()
            (bundle / "manifest.json").write_text(json.dumps({"starman_revision": "wrong"}))
            np.save(bundle / "earth_ids.npy", np.array(["E_0000_00000"]), allow_pickle=False)
            with self.assertRaisesRegex(ValueError, "Grid revision mismatch"):
                prepare(bundle, ROOT / "artifacts/utah-logistics/manifest.json",
                        ROOT / "artifacts/utah-logistics/utah-proximity.parquet")

    def test_global_receipt_aligns_subset_and_preserves_nulls(self):
        revision = "228b3b804868b8a660366c1d04ea61d9c85aa07d"
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            bundle = temp / "bundle"
            bundle.mkdir()
            (bundle / "manifest.json").write_text(json.dumps({"starman_revision": revision}))
            np.save(bundle / "earth_ids.npy", np.array(["E_0000_00001"]), allow_pickle=False)
            shards = temp / "shards"
            shards.mkdir()
            shard = shards / "x000-y000.parquet"
            pq.write_table(pa.table({
                "region_id": ["E_0000_00000", "E_0000_00001"],
                "road_m": [100.0, None], "fuel_m": [None, 600.0],
                "grocery_m": [200.0, None], "power_m": [300.0, 700.0],
            }), shard)
            finite = {"road": 1, "fuel": 1, "grocery": 1, "power": 2}
            source_manifest = {
                "status": "verified", "grid_revision": revision, "cells": 2, "shards": 1,
                "finite": finite, "search_m": {"road": 500, "fuel": 1000, "grocery": 1000, "power": 1000},
                "measurement": "Straight line within limit.", "shard_receipts": [{
                    "shard": "x000-y000", "cells": 2, "bytes": shard.stat().st_size,
                    "sha256": hashlib.sha256(shard.read_bytes()).hexdigest(),
                    "finite": finite,
                }],
            }
            manifest_path = temp / "global-manifest.json"
            manifest_path.write_text(json.dumps(source_manifest))

            result = prepare(bundle, manifest_path, shards)
            self.assertEqual(result["scope"], "global")
            self.assertEqual(result["matched_rows"], 1)
            self.assertEqual(result["finite"], {"road_m": 0, "fuel_m": 1, "grocery_m": 0, "power_m": 1})
            values = np.load(bundle / "accessibility/distances.npy", allow_pickle=False)
            self.assertTrue(np.isnan(values[0, 0]))
            self.assertEqual(values[0, 1], 600)
            self.assertTrue(np.isnan(values[0, 2]))
            self.assertEqual(values[0, 3], 700)


if __name__ == "__main__":
    unittest.main()

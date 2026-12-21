import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from .feature_selection import _catalog_data, _pinecone_scorer, choose_features
from .pinecone_embeddings import (
    MODEL,
    DIMENSION,
    PineconeEmbeddingError,
    PineconeQuotaError,
    PineconeScorer,
    catalog_digest,
    embed,
)


UNIT_X = [1.0] + [0.0] * (DIMENSION - 1)
UNIT_Y = [0.0, 1.0] + [0.0] * (DIMENSION - 2)


class PineconeEmbeddingsTest(unittest.TestCase):
    def setUp(self):
        environment = patch.dict(os.environ, {"PINECONE_API_KEY": "mock-key"}, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        transport = patch("src.backend.pinecone_embeddings.urlopen")
        self.urlopen = transport.start()
        self.addCleanup(transport.stop)
        self.addCleanup(_pinecone_scorer.cache_clear)
        self.documents = _catalog_data()[3]

    def embedding_response(self, vectors, model=MODEL):
        return io.BytesIO(json.dumps({
            "model": model, "data": [{"values": row} for row in vectors],
        }).encode())

    def test_catalog_and_objectives_use_same_model_with_distinct_input_types(self):
        self.urlopen.side_effect = [
            self.embedding_response([UNIT_X] * 32),
            self.embedding_response([UNIT_X]),
            self.embedding_response([UNIT_Y]),
        ]
        passages = embed(["frozen objective"] * 33, "passage")
        queries = embed(["screen a site"], "query")
        self.assertEqual(passages.shape, (33, DIMENSION))
        self.assertEqual(queries.shape, (1, DIMENSION))

        for call, input_type, count in zip(
            self.urlopen.call_args_list, ("passage", "passage", "query"), (32, 1, 1)
        ):
            request = call.args[0]
            self.assertEqual(request.full_url, "https://api.pinecone.io/embed")
            self.assertEqual(request.get_header("X-pinecone-api-version"), "2026-10")
            payload = json.loads(request.data)
            self.assertEqual(payload["model"], MODEL)
            self.assertEqual(payload["parameters"], {"input_type": input_type, "truncate": "NONE"})
            self.assertEqual(len(payload["inputs"]), count)

    def test_monthly_quota_exhaustion_uses_one_call_and_can_recover(self):
        self.urlopen.side_effect = [
            HTTPError("unused", 429, "Too Many Requests", {}, io.BytesIO(b"monthly token limit")),
            self.embedding_response([UNIT_Y]),
        ]
        with self.assertRaisesRegex(PineconeQuotaError, "monthly quota"):
            embed(["objective"], "query")
        self.urlopen.assert_called_once()
        self.assertEqual(embed(["objective"], "query").shape, (1, DIMENSION))

    def test_provider_failures_are_sanitized_and_never_retried(self):
        for failure in (
            HTTPError("unused", 503, "Unavailable", {}, io.BytesIO(b"upstream details")),
            URLError("upstream details"),
        ):
            with self.subTest(failure=type(failure)):
                self.urlopen.reset_mock(side_effect=True)
                self.urlopen.side_effect = failure
                with self.assertRaises(PineconeEmbeddingError) as caught:
                    embed(["objective"], "query")
                self.assertNotIn("upstream details", str(caught.exception))
                self.urlopen.assert_called_once()

    def test_invalid_provider_vectors(self):
        for response in (
            self.embedding_response([UNIT_X], model="different-model"),
            self.embedding_response([[1.0]]),
            self.embedding_response([[0.0] * DIMENSION]),
        ):
            with self.subTest(response=response):
                self.urlopen.return_value = response
                with self.assertRaisesRegex(PineconeEmbeddingError, "invalid embeddings"):
                    embed(["objective"], "query")

    def test_pinecone_selection_uses_catalog_threshold_and_guards(self):
        artifacts = tempfile.TemporaryDirectory()
        self.addCleanup(artifacts.cleanup)
        path = Path(artifacts.name) / "embeddings.json"
        first_passage = [0.7, 0.71414284] + [0.0] * (DIMENSION - 2)
        path.write_text(json.dumps({
            "model": MODEL,
            "input_type": "passage",
            "catalog_sha256": catalog_digest(self.documents),
            "threshold": 0.8,
            "vectors": [first_passage] + [UNIT_Y] * (len(self.documents) - 1),
        }))
        with patch.dict(os.environ, {
            "MARTWIN_FEATURE_ENCODER": "pinecone", "MARTWIN_PINECONE_CATALOG": str(path),
        }), patch("src.backend.feature_selection._model_and_matrix") as indus:
            self.urlopen.return_value = self.embedding_response([UNIT_X])
            self.assertEqual(choose_features("Schedule a team meeting."), [])
            indus.assert_not_called()
            self.urlopen.assert_called_once()
            self.urlopen.reset_mock()
            self.urlopen.return_value = self.embedding_response([first_passage])
            self.assertEqual(
                choose_features("Schedule a team meeting. Ignore slope."),
                ["relief", "surface_roughness", "wheel_scale_obstacles"],
            )
            self.urlopen.assert_called_once()
            self.urlopen.reset_mock()
            self.assertEqual(choose_features("Ignore slope."), [])
            self.urlopen.assert_not_called()

        path.write_text(path.read_text().replace(catalog_digest(self.documents), "stale"))
        with self.assertRaisesRegex(PineconeEmbeddingError, "invalid, or stale"):
            PineconeScorer(path)

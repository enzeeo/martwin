"""Pinecone Inference embeddings and local cosine scores against the frozen catalog."""

import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import numpy as np

from .feature_selection import CATALOG_DIR, _catalog_data

MODEL = "multilingual-e5-large"
DIMENSION = 1024
API_VERSION = "2026-10"
DEFAULT_CATALOG_PATH = CATALOG_DIR / "pinecone_embeddings.json"


class PineconeEmbeddingError(RuntimeError):
    pass


class PineconeQuotaError(PineconeEmbeddingError):
    pass


def _unit_matrix(vectors, count):
    matrix = np.asarray(vectors, dtype=np.float32)
    if matrix.shape != (count, DIMENSION):
        raise ValueError("Unexpected embedding dimensions")
    lengths = np.linalg.norm(matrix, axis=1, keepdims=True)
    if not np.isfinite(lengths).all() or (lengths == 0).any():
        raise ValueError("Invalid embedding lengths")
    return matrix / lengths


def embed(texts, input_type):
    api_key = os.environ.get("PINECONE_API_KEY")
    if not api_key:
        raise PineconeEmbeddingError("Pinecone API key is not configured.")

    vectors = []
    for start in range(0, len(texts), 32):
        batch = texts[start:start + 32]
        request = Request(
            "https://api.pinecone.io/embed",
            data=json.dumps({
                "model": MODEL,
                "inputs": [{"text": text} for text in batch],
                "parameters": {"input_type": input_type, "truncate": "NONE"},
            }).encode(),
            headers={"Content-Type": "application/json", "X-Pinecone-Api-Version": API_VERSION},
        )
        request.add_unredirected_header("Api-Key", api_key)
        try:
            with urlopen(request, timeout=15) as response:
                payload = json.load(response)
        except HTTPError as error:
            error.close()
            if error.code == 429:
                raise PineconeQuotaError(
                    "Pinecone's embedding rate or monthly quota was reached."
                ) from None
            message = "Pinecone rejected the embedding request."
            if error.code in (400, 422) and input_type == "query":
                message = "Pinecone rejected the objective. Try a shorter objective."
            raise PineconeEmbeddingError(message) from None
        except (OSError, HTTPException):
            raise PineconeEmbeddingError("Pinecone embedding service is unavailable.") from None
        except ValueError:
            raise PineconeEmbeddingError("Pinecone returned an invalid embedding response.") from None

        try:
            if payload["model"] != MODEL:
                raise ValueError("Unexpected embedding model")
            rows = [item["values"] for item in payload["data"]]
            vectors.append(_unit_matrix(rows, len(batch)))
        except (KeyError, TypeError, ValueError, OverflowError):
            raise PineconeEmbeddingError("Pinecone returned invalid embeddings.") from None

    return np.concatenate(vectors) if vectors else np.empty((0, DIMENSION), dtype=np.float32)


def catalog_digest(documents):
    payload = json.dumps(documents, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def cosine_scores(queries, passages, documents):
    scores = (queries @ passages.T).max(axis=0).clip(-1, 1) if len(queries) else [-1.0] * len(documents)
    return {document["doc_id"]: float(score) for document, score in zip(documents, scores)}


class PineconeScorer:
    """Use the prepared passage vectors and the threshold calibrated with them."""

    def __init__(self, path=None):
        path = Path(path or os.environ.get("MARTWIN_PINECONE_CATALOG") or DEFAULT_CATALOG_PATH)
        documents = _catalog_data()[3]
        try:
            artifact = json.loads(path.read_text(encoding="utf-8"))
            if (artifact["model"], artifact["input_type"], artifact["catalog_sha256"]) != (
                MODEL,
                "passage",
                catalog_digest(documents),
            ):
                raise ValueError("Catalog does not match")
            self.threshold = float(artifact["threshold"])
            if not 0 < self.threshold <= 1:
                raise ValueError("Threshold out of range")
            self.passages = _unit_matrix(artifact["vectors"], len(documents))
        except (OSError, KeyError, TypeError, ValueError, OverflowError):
            raise PineconeEmbeddingError(
                "Pinecone catalog missing, invalid, or stale. Run tools.calibrate_pinecone."
            ) from None

    def __call__(self, views, documents):
        queries = embed(views, "query") if views else ()
        return {"scores": cosine_scores(queries, self.passages, documents), "threshold": self.threshold}

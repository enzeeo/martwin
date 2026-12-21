"""Serve the viewer and its selection API from one origin."""

import json
import logging
import os
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Annotated
from urllib.error import HTTPError, URLError

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints
from starlette.concurrency import run_in_threadpool

from . import choose_features, family_phrases, representation_families, select_features_and_representations
from .display_catalog import comparison_metadata, metadata
from .pinecone_embeddings import PineconeEmbeddingError, PineconeQuotaError
from .plan import ConfirmedPlan, ScoringBackend, catalog_menu, filter_metadata
from .remote_terrain import HubReadError
from .representation_selection import choose_representations

app = FastAPI(title="Guardians of a Galaxy")
selection_lock = Lock()
scoring_lock = Lock()
logger = logging.getLogger(__name__)


def openrouter_rate_limit_detail(error):
    fallback = "OpenRouter has reached its request limit. Try again later."
    with error:
        try:
            body = json.loads(error.read(16384))
        except (ValueError, OSError):
            return fallback
    upstream_error = body.get("error") if isinstance(body, dict) else None
    if not isinstance(upstream_error, dict):
        return fallback
    metadata = upstream_error.get("metadata")
    if not isinstance(metadata, dict):
        metadata = {}
    source = metadata.get("limit_source")
    message = upstream_error.get("message", "")
    message = message.lower() if isinstance(message, str) else ""
    if source == "openrouter_free_tier_daily" or "free-models-per-day" in message:
        return "OpenRouter has reached its free-model daily limit. Try again after it resets."
    if source == "openrouter_free_tier_per_minute" or "free-models-per-min" in message:
        return "OpenRouter has reached its free-model per-minute limit. Try again shortly."
    provider_message = metadata.get("raw", message)
    if source == "upstream_provider_shared_pool" or (
        isinstance(provider_message, str) and "temporarily rate-limited upstream" in provider_message.lower()
    ):
        return "The provider serving the selected free OpenRouter model is temporarily rate limited."
    return fallback


@lru_cache(maxsize=1)
def _terrain_backend(directory: str) -> ScoringBackend:
    from .terrain import TerrainBackend

    return TerrainBackend(Path(directory))


@lru_cache(maxsize=1)
def _hub_terrain_backend(repo: str, revision: str | None) -> ScoringBackend:
    from .remote_terrain import HubTerrain
    from .terrain import TerrainBackend

    store = HubTerrain(repo, revision, os.environ.get("HF_TOKEN") or False)
    backend = TerrainBackend(remote=store)
    backend.manifest
    return backend


def scoring_backend():
    if directory := os.environ.get("GUARDIANS_TERRAIN_DIR"):
        return _terrain_backend(directory)
    if repo := os.environ.get("MARTWIN_DATA_REPO"):
        return _hub_terrain_backend(repo, os.environ.get("MARTWIN_DATA_REVISION") or None)
    default = Path(__file__).resolve().parents[2] / "data" / "scoring"
    return _terrain_backend(str(default)) if (default / "manifest.json").is_file() else None


def prepared_filters(backend):
    try:
        return getattr(backend, "filter_headers", ()), getattr(backend, "filter_choices", {})
    except (RuntimeError, ValueError, OSError):
        return (), {}


def prepared_comparison_headers(request=None):
    try:
        backend = scoring_backend()
        if backend is None:
            return set()
        if request is not None:
            return backend.target_headers(request.latitude, request.longitude)
        return backend.score_headers
    except (RuntimeError, ValueError, OSError):
        return set()


def selection_availability(request):
    return {"comparisons": prepared_comparison_headers(request),
            "filters": prepared_filters(scoring_backend())[0]}


class SelectionRequest(BaseModel):
    longitude: Annotated[float, Field(strict=True, ge=-180, le=180, allow_inf_nan=False)]
    latitude: Annotated[float, Field(strict=True, ge=-90, le=90, allow_inf_nan=False)]
    objective: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)]


@app.get("/healthz")
def health():
    return {"status": "ok"}


@app.post("/api/select")
def select(request: SelectionRequest):
    if not selection_lock.acquire(blocking=False):
        raise HTTPException(429, "A selection is already running. Try again shortly.")

    try:
        return select_features_and_representations(
            request.longitude, request.latitude, request.objective,
            available=selection_availability(request),
        )
    except (HTTPError, TimeoutError, URLError, ValueError, RuntimeError) as error:
        raise selection_error(error) from None
    finally:
        selection_lock.release()


def selection_error(error):
    if isinstance(error, PineconeQuotaError):
        return HTTPException(429, "Pinecone has reached an embedding limit. Try again after the limit resets.")
    if isinstance(error, PineconeEmbeddingError):
        return HTTPException(503, "Pinecone feature matching is unavailable. Check the server configuration.")
    if isinstance(error, HTTPError):
        if error.code == 429:
            return HTTPException(429, openrouter_rate_limit_detail(error))
        if error.code in (404, 503):
            return HTTPException(503, "The configured OpenRouter model has no available endpoint.")
        logger.warning("OpenRouter request failed with status %s", error.code)
        return HTTPException(502, f"The OpenRouter request failed (HTTP {error.code}).")
    if isinstance(error, (TimeoutError, URLError)):
        return HTTPException(504, "The selection service timed out or could not connect.")
    if isinstance(error, ValueError):
        if str(error).startswith("Input exceeds fixed token support;"):
            return HTTPException(422, "Shorten the research question and try again.")
        return HTTPException(502, "The model could not return a valid selection.")
    return HTTPException(503, "The selection service is unavailable. Check the server configuration.")


@app.post("/api/select/stream")
def select_stream(request: SelectionRequest):
    def event(stage, **data):
        return json.dumps({"stage": stage, **data}, ensure_ascii=False) + "\n"

    async def stream():
        if not selection_lock.acquire(blocking=False):
            yield event("error", detail="A selection is already running. Try again shortly.", status=429)
            return
        try:
            yield event("features")
            concepts = await run_in_threadpool(choose_features, request.objective)
            available = await run_in_threadpool(selection_availability, request)
            families = representation_families(concepts, available=available)
            phrases = family_phrases(request.objective, concepts)
            yield event("features_selected", concepts=concepts, families={
                name: [{"feature_id": feature_id, "description": family["description"],
                        "phrase": phrases.get(feature_id)}
                       for feature_id, family in available.items()]
                for name, available in families.items()
            })
            yield event("representations")
            result = await run_in_threadpool(
                choose_representations, request.objective, request.latitude, request.longitude,
                families["comparisons"], families["filters"],
            )
            filter_headers, filter_choices = await run_in_threadpool(prepared_filters, scoring_backend())
            for key in ("comparisons", "filters"):
                result[key] = [item for item in result[key] if item["header"] in available[key]]
            for item in result["comparisons"]:
                item.update(comparison_metadata(item))
                item["score_available"] = item["header"] in available["comparisons"]
            for item in result["filters"]:
                item.update(metadata(item["header"]))
                item.update(filter_metadata(item, filter_headers, filter_choices))
            supported = [item for item in result["comparisons"] if item["score_available"]]
            for index, item in enumerate(supported):
                item["weight"] = (100 // len(supported) + (index < 100 % len(supported))) / 100
            yield event("done", result=result)
        except (HTTPError, TimeoutError, URLError, ValueError, RuntimeError) as error:
            public = selection_error(error)
            yield event("error", detail=public.detail, status=public.status_code)
        finally:
            selection_lock.release()

    return StreamingResponse(stream(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store"})


@app.get("/api/catalog")
def catalog(
    latitude: Annotated[float | None, Query(ge=-90, le=90)] = None,
    longitude: Annotated[float | None, Query(ge=-180, le=180)] = None,
):
    """Families and representations a reviewer may add to the plan."""
    backend = scoring_backend()
    try:
        continent_available = getattr(backend, "continent_filter_available", False)
    except (RuntimeError, OSError):
        continent_available = False
    try:
        accessibility_scope = getattr(backend, "accessibility_scope", None)
    except (RuntimeError, OSError):
        accessibility_scope = None
    if accessibility_scope not in ("utah", "global"):
        accessibility_scope = None
    filter_headers, filter_choices = prepared_filters(backend)
    target = (SelectionRequest(latitude=latitude, longitude=longitude, objective="Catalog")
              if latitude is not None and longitude is not None else None)
    return catalog_menu(filter_headers, score_headers=prepared_comparison_headers(target),
                        filter_choices=filter_choices, continent_filter_available=continent_available,
                        accessibility_scope=accessibility_scope)


@app.post("/api/score")
def score(plan: ConfirmedPlan):
    """Score the individual features and weights the user reviewed."""
    backend = scoring_backend()
    if backend is None:
        raise HTTPException(503, "Scoring data is not configured on this server.")
    if not scoring_lock.acquire(blocking=False):
        raise HTTPException(429, "A scoring run is already in progress. Try again shortly.")
    try:
        return backend.score(plan, plan.weights())
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    except HubReadError as error:
        logger.warning("%s", error)
        raise HTTPException(
            503, "The scoring service could not read the Hugging Face dataset.",
            headers={"X-Martwin-Data-Status": error.reason},
        ) from None
    except (RuntimeError, OSError):
        raise HTTPException(503, "The scoring service is unavailable. Check the server configuration.") from None
    finally:
        scoring_lock.release()


app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[1] / "frontend", html=True))

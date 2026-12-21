# Errors

## 2026-12-21 — INTELLECT-4 free provider rate-limits the live Jezero test
- Repeated live requests matched features in Pinecone, then OpenRouter reported a shared-provider 429 for the representation stage.
- With no explicit model override, Martwin asks OpenRouter to try INTELLECT-4 first and fall back to NVIDIA Nemotron 3.5 Super VL. Both are free and support the same strict JSON request. An explicit model override pins one model.

## 2026-12-21 — INTELLECT-4 spends the Jezero needs request budget on reasoning
- OpenRouter recorded a successful upstream HTTP response with `finish_reason: length` and 2,048 output tokens, all reasoning. This matched the needs request's 2,048-token cap. No tokens remained for the required JSON.
- Martwin now requests low reasoning effort and an 8,192-token output budget on both INTELLECT-4 free calls. A response with `finish_reason: length` logs the failed stage and configured budget before JSON validation.
- The separate live replay returned a shared-provider 429 before yielding a selection. Verify the patched requests on the live endpoint after deployment.

## 2026-12-21 — OpenRouter's upstream provider rejects representation selection
- The live Northflank stream finished Pinecone feature matching and then returned HTTP 429. The upstream response identified provider rate limiting for the free GLM 5.3 model. OpenRouter Activity showed zero requests, which did not identify the limit.
- The selection endpoints recognize the documented rate-limit categories and return static messages. Check the reported category before retrying or changing free models.

## 2026-12-21 — Northflank startup fails before serving HTTP
- Northflank built the image, then restarted repeatedly because Hugging Face returned 404 for `enzeeoai/martwin-scoring`. Authenticated HF CLI lookup also returned not found, and the dataset was absent from the current account inventory.
- Both Starman source repositories lack a root `manifest.json`. Verify the intended repository contains a prepared scoring bundle before setting `MARTWIN_DATA_REPO`.

## 2026-11-15 — Concurrent frontend changes invalidate broad fixture expectations
- Context: point-detail implementation while another session changed map visibility during selection.
- Failed: full tools/test_frontend.cjs repeatedly expected the map to be hidden during selection; current selection code preserves it.
- Worked: focused tools/test_map_details.cjs drives the scoring flow and checks requested map behavior without imposing the old loading-flow expectation.
- Check next time: reconcile full-suite visibility assertions with the owning session before treating that failure as a map regression.

## 2026-11-27 — Local GDAL cannot load libsimdjson.36.dylib
- Worked: launched `ogr2ogr` and `ogrinfo` with `DYLD_LIBRARY_PATH=/opt/homebrew/Cellar/simdjson/5.1.1/lib` to use the already installed compatible library. No global Homebrew changes were needed.

## 2026-11-27 — Remote roads scan and substation geometry
- A direct DuckDB query on the remote roads layer did not finish its first tile before cancellation at about four minutes. Inspect bounding-box statistics and read only intersecting row groups with PyArrow.
- Native GeoParquet substation geometry was unsupported when returned through DuckDB. Normalize the Arrow geometry column to plain WKB bytes before passing results to Shapely.

## 2026-11-27 — Global logistics retries and audit
- Three dense 60° by 10° partitions hit the 15-minute HF limit. Split them into smaller partitions and verified that the retries reused completed shard receipts.
- Computing expected tile IDs with `floor((lon + 180) / 5)` or the latitude equivalent shifted grid points just below a tile edge due to floating-point rounding. Independent counts using comparisons to the literal boundaries matched all 2,592 production tiles.

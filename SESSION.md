
## Pinecone and Northflank handoff — 2026-12-21
- Created local branch `pinecone-northflank` from `testing` at `1632d09`. Preserved the existing edit to `deploy/oracle-micro-retry.sh`.
- Implementation and live checks are pending. See `HANDOFF.md` for the next agent's scope.

## Pinecone and Northflank implementation — 2026-12-21
- Hosted feature matching uses the same Pinecone model for frozen catalog passages and incoming objectives. The live comparison against INDUS ran on 17 objectives. The user approved using the generated catalog and 1.00 threshold for a hosting pilot, with paraphrase coverage deferred.
- The 62 backend tests passed. Local ARM64 and AMD64 Northflank images served the selection stream with mocked providers and ran Earth scoring over all 8,806 cells in the Utah fixture. Global bundle memory and live Northflank deployment remain unverified. See [the Northflank runbook](docs/northflank.md).

## Remote scoring reads — 2026-12-21
- Local on `pinecone-northflank`. The container reads the Hub manifest at startup, then retrieves prepared NPY ranges on demand. A mounted bundle still uses memory mapping. The revision resolves at startup when the deployment leaves it unset.
- The 62 backend tests include remote and local ranking parity on the same fixture. A live public Hub dataset returned the four bytes requested by the new reader. The full prepared bundle still needs to be published before testing global scoring on Northflank.

## Global Starman recovery — 2026-12-21

- Hugging Face job `6b28e4d3b24e6835cb5d2f23` verified all 5,854,623 Earth candidates and 5,797,982 Mars cells, including global Accessibility and continent data. Both the recovered baseline and final preparation ranked Earth cell `E_2824_03773` first for the frozen Jezero query.
- The private `enzeeoai/martwin-scoring` manifest points to 707 verified bucket files under `enzeeoai/jobs-artifacts/martwin-global-recovery-228b3b8-v1`. Northflank returned HTTP 200 for the homepage and health probe after deploying the reader. The initial live scoring probe returned HTTP 503, so the follow-up build exposes a sanitized upstream read status for diagnosis.
- The live Northflank `/api/score` returned the exact Jezero match over all 5,854,623 Earth candidates in 153.3 seconds. The live catalog exposes 25 comparisons, continent filtering, and global Accessibility. The authenticated HTTPS reader reproduced the exact score after the cold-read optimization, and all 62 backend tests passed.
- Recovered the exact 18,333-cell reference plan and input receipt from the private `starman-scoring-benchmark` archive. HF CPU Upgrade job `6b28e4d3b24e6835cb5d2f23` reproduced the 5,854,623-cell Earth Jezero baseline and audited all 1,335 required source tables at the pinned Starman revision. The job stages the rebuilt global arrays in the private `jobs-artifacts` bucket. The private `enzeeoai/martwin-scoring` dataset holds the deployment manifest, and Martwin can read byte ranges directly from the bucket.

## Martwin ASCII background and demo removal — 2026-11-15
- Three parallel agents handled background, coordinate/demo cleanup and regression checks in non-overlapping files; root integrated and fixed stale map headings after result invalidation. No worktrees or worker branches created.
- Added cosmic-background.js and connected it after disabling legacy decorative rendering. Latitude now appears first. Removed replay and reference fixtures/fallback while retaining live requests and explicit imports. Updated frontend README.
- Verified tools/test_frontend.cjs in installed Chrome with fixture APIs: passed, including coordinate payload mapping, no demo/reference fallback, cancellation/error cases, reduced motion, mobile overflow and zero page errors. Desktop/mobile screenshots visually inspected at /tmp/martwin-desktop.png and /tmp/martwin-mobile.png.
- Use bundled Node: system Homebrew Node fails on missing libsimdjson.33.dylib. Browser launch required sandbox escalation.
- LOCAL ONLY; no commit/push/deploy. Live providers not exercised.

## Earth point details — 2026-11-15
- LOCAL ONLY in martwin: point hover preview/click pin, dismiss via Escape/close/blank click, nearest-place labels, 10 results / 25 km spacing defaults. No dependencies added.
- Verified 20 backend web/terrain tests, including default thinning; tools/test_map_details.cjs covers actual scoring request defaults, ten rendered pins, place labels, hover/pin/restoration, dismissal, filtering, panning, mobile and cleanup. Running localhost:8080 serves new HTML and places.js.
- Existing full frontend suite fails its old map-hidden-during-selection expectation after concurrent map/selection edits; those edits were preserved. Focused map checks pass.
- Server was not restarted; browser requests explicitly send 10/25 on refresh. API omitted-field defaults in an already-running worker require its normal reload/restart. Live model/scoring providers were not invoked.

## Converging terminal selection flow — 2026-11-15
- LOCAL ONLY: compact monospace feature rows, fine SVG curves from research question through every family into Choose representations, moving square markers, pause/resume and reduced motion. Inspired by the user-supplied Sequoia pokerbot animation reference. Full descriptions expand in-place; recorded traces remain static. No dependencies added.
- Changed only diagram rendering in selection.js, scoped terminal trace styles in observatory.css, and liveStages group semantics in index.html; preserved concurrent page-flow/point-details work.
- Verified /tmp/martwin-flow-check.cjs in Chrome with seven-family fixture stream: connector endpoints, marker movement/pause, expanded descriptions, resize/mobile overflow, reduced motion, completed trace and error stop; zero page errors. Screenshots: /tmp/martwin-ascii-flow.png and /tmp/martwin-ascii-mobile.png. Existing general frontend suite has stale map-hidden expectations from concurrent page-flow changes. No live provider calls, commit or push.

## Utah logistics proximity — 2026-11-27
- Local on `testing`: `tools/prepare_utah_logistics.py` generated `artifacts/utah-logistics/` from the 2026-11-24 Geofabrik Utah extract, Census and extract boundaries, and the pinned Starman Earth grid. `manifest.json` records hashes and source references.
- Verified 8,806 unique grid cells, complete distances within the extract, and 16 indexed distances against a brute-force search at four mapped sites. Extract-edge flags by column: road 131, fuel 2,111, grocery 3,101, substation 3,130. Adjacent-state coverage is the next input for refining flagged values.

## Remote logistics benchmark — 2026-11-27
- `tools/benchmark_remote_logistics.py` ran on HF CPU Upgrade job `6b098cd06c5d61fff1892f4c`. Explicit Parquet row-group reads completed five windows in 334.88 seconds and 2,921 MiB peak RSS. Verified 3,970 rows, 15,880 finite distances, 16 brute-force checks, and 22 heartbeats. Parquet scratch outputs totaled 146,381 bytes.
- The Netherlands road read took 142.79 seconds for 63 row groups. A full run should reuse overlapping source groups, bound searches or flag uncertified distances, and checkpoint completed shards. Keep 15-second heartbeats plus actual group, tile, and upload progress. No global run or dataset publication.

## Global Earth logistics — 2026-11-27
- `tools/run_global_logistics.py` and `tools/launch_global_logistics.py` built 2,592 five-degree shards for all 20,403,725 canonical Starman Earth `region_id` values. The saved Parquet files total 254,981,949 bytes. Outputs and `manifest.json` are staged under `hf://buckets/enzeeoai/jobs-artifacts/global-logistics-v0.1/`. The local manifest and resumable job ledger are in `artifacts/utah-logistics/`.
- Finite distances: roads 5,567,120, fuel 6,183,414, groceries 5,765,109, and distribution substations 3,631,724. Verified all remote shard sizes and receipts, independent canonical counts for every tile, exact region IDs, SHA-256, and distance ranges for 12 sample tiles, plus remote manifest readback.
- Three 15-minute partitions were split and resumed from saved shards. The final ledger records 111 completed and three timed-out jobs across 15,450 seconds of HF worker runtime. The app scorer has yet to consume these shards.

## Finding Accessibility — 2026-11-27
- Local on `testing`. Added optional Earth Accessibility controls and scoring, ranked score details, and a Pareto comparison. Verified unchanged 0% responses against the prior scorer and ran 52 backend tests and three logistics preparation tests.
- Focused Chrome checks passed for the review, result detail, tradeoff, map hover and click, keyboard controls, and mobile layout. The test uses fixture API responses and blocks external map tiles.
- The Utah API pilot scored 8,806 rows against three Mars targets with a sampled reference and two real terrain features. A 10% weight changed every top result. Baseline top-10 overlap ranged from 0 to 5. Results are in `data/scoring/accessibility-validation/utah-sensitivity.json`.
- `tools/prepare_logistics.py` aligned all 2,592 verified shards to 20,403,725 canonical IDs in 21.25 seconds with 1.38 GiB peak RSS. The median worldwide scorer times were 2.63 seconds at 0% and 6.68 seconds at 20% with synthetic terrain and measured logistics. Sidecars, source inputs, and timings are in the ignored `data/scoring/accessibility-validation/` directory.
- The configured production terrain and reference bundle was unavailable. Re-run sidecar preparation for that bundle’s Earth ordering before deployment. See `HANDOFF.md` and `docs/resource-accessibility-scoring.md`.

## Approved terrain calculations — 2026-11-29
- Implemented five scoring options on `testing`. Verified all through the API using pinned Starman shards, with up to 14,026 Earth candidates and a disjoint sample of 2,048 Earth reference cells. The four summaries matched the published values exactly where eligible.
- The frozen global candidate and reference bundle was unavailable for preparation and verification. The earlier verified release remains the production baseline in the integration documentation.

# Martwin handoff

## Pinecone and Northflank deployment

The user chose Pinecone Starter embeddings for objective-to-feature matching and Northflank Sandbox for hosting. `pinecone-northflank` was created from `testing` at `1632d09`. Preserve the existing local modification to `deploy/oracle-micro-retry.sh`.

- Compare Pinecone with INDUS on the same objectives before choosing a matching threshold. Use the same Pinecone embedding model for queries and saved catalog vectors.
- Adapt `Dockerfile` and `deploy/start.py` so the Northflank image can run without building or loading INDUS. Verify free-tier resources against a cold start and real terrain scoring using the configured global bundle. OpenRouter representation selection is a separate dependency with a daily quota.
- Branch creation and ancestry were checked with `git status` and `git rev-parse HEAD testing`. Only handoff notes were edited. Implementation, tests and live checks are pending.

### Implementation update

- Pinecone matching and the Northflank build target are implemented locally. Follow [the Northflank runbook](docs/northflank.md) for calibration and dashboard setup. The local INDUS baseline and offline container checks passed. Live Pinecone comparison, the production threshold, and Northflank cold start and memory with the private global bundle are pending.

## Accessibility in Finding

## Current state

Finding supports an optional Earth Accessibility weight and a Pareto comparison alongside ranked results. The Utah API pilot and worldwide array join are verified. The configured production terrain bundle was unavailable in this checkout. Work stays on `testing` or a branch cut from it, per [AGENTS.md](AGENTS.md).

The [current scoring contract](docs/contracts.md) uses editable Earth–Mars comparison weights and separate Earth filters. [The scorer](src/backend/scoring.py) orders eligible cells by ascending Method D distance at the default 0% Accessibility weight. Accessibility is an Earth-side ranking preference, and eligibility stays independent of the selected resources and weight.

## Verified inputs

- The private [Hugging Face bucket](https://huggingface.co/buckets/enzeeoai/jobs-artifacts) stores the output under `global-logistics-v0.1/`. The [local manifest](artifacts/utah-logistics/global-manifest.json) records the 2,592 Parquet shards, the pinned Starman Earth grid revision, and the source versions.
- Join on `region_id`. Each of the 20,403,725 rows holds straight-line distances in meters from the cell center to the nearest mapped vehicle road (`road_m`), fuel station (`fuel_m`), grocery store or supermarket (`grocery_m`), and distribution substation (`power_m`).
- The search radius is 50 km for roads and 150 km for the other resources. A null means no mapped match was found within the relevant radius. Proximity estimates convey neither drive time nor available electrical capacity.
- [Session notes](SESSION.md) record the production and verification results. Every shard's row count matched the canonical grid. Twelve sampled Parquet files passed checksum, region ID, and distance-bound checks. The remote manifest matched the local copy. Task-owned temporary caches were removed.

## Approved scoring

1. Users select the resources to score and set one **Accessibility** slider. Start at 0% and give the selected resources equal shares of the Accessibility weight.
2. Give each resource a plateau-linear curve on a 0–100 scale. Distances within its full-credit range get 100. The score declines linearly to zero at that resource’s zero-credit distance. A null contributes zero points and displays **No mapped match**. Keep that resource in the average so missing data do not increase the other resources’ weights.
3. Average the selected resource scores. For positive Accessibility weight, use `final = (1 − w) × similarity + w × accessibility`, with both components on a higher-is-better 0–100 scale and `w` as a fraction. For example, resource scores of 80, 70, 50, and 70 average to 67.5. With similarity 90 and `w = 0.20`, the final score is 85.5. At that setting, each of four equally weighted resources contributes up to 5 final points.
4. Apply the existing candidate eligibility rules, score all eligible cells, order them by final score, then apply the existing spatial separation. A resource distance or missing match affects only the score. At 0%, use the current raw Method D ordering, tie behavior, and result path.

## UI placement

- Add **Accessibility** to the existing review panel. Match the Geist Mono labels, thin dividers, segmented weight bar, and Earth accent in [review-view.css](src/frontend/review-view.css). Show the slider and resource toggles. **Where** keeps the existing filter controls.
- Keep result rows compact. In the existing Mars–Earth comparison view, show the similarity and accessibility scores plus the selected resource distances in km. Label them as straight-line distances and show the missing status in text. [Results view](src/frontend/results-view.js)
- Add a collapsed **Compare tradeoffs** row below the ranked results when Accessibility is active and a distinct alternative exists. Show a few Pareto alternatives in the existing result style with score differences against the top result, for example “+30 accessibility · −8 similarity.” Selecting one opens the existing Mars–Earth comparison view.

## Pareto comparison

Compute the frontier from all eligible cells before result count and spatial separation trim the ranked list. Cell A dominates B when A has an equal or lower raw Method D distance and equal or higher accessibility, with at least one strict improvement. Keep cells with no such competitor. Use unrounded values and group exact score ties for display.

Use the current resource selection and curves to compute the frontier. The slider blends the two scores for ranked results and chooses the top result used as the comparison baseline. At fixed resources and candidate eligibility, changing the slider leaves the frontier itself intact. Keep **Compare tradeoffs** separate from the ranked result count and keep the existing ranking path at 0% Accessibility.

## Implementation and verification

- Provisional full-credit and zero-credit anchors are 2 and 22 km for roads and 5 and 45 km for fuel, groceries, and substations. The stable similarity conversion is `100 × 2^(−D)`. [Calibration and preparation commands](docs/resource-accessibility-scoring.md)
- Verified byte-identical 0% responses against the previous scorer for ranks, ties, missing terrain, and three spatial separation settings. Tests cover curve boundaries, equal shares, nulls, eligibility, score stability, and Pareto ties and dominance. [Backend tests](src/backend/test_scoring.py)
- Verified the focused Chrome flow with fixture API responses, including selector and keyboard controls, result details, tradeoff selection, map pins, and mobile layout. External terrain imagery was outside that fixture. [Browser test](tools/test_accessibility_frontend.cjs)
- Scored 8,806 Utah cells for three Mars targets at 0%, 10%, 20%, and 40%. At 10% the top site changed for all three, and 0 to 5 sites remained in each baseline top 10. [Pilot results](docs/resource-accessibility-scoring.md#utah-api-pilot-results)
- Prepared the worldwide sidecars against all 20,403,725 canonical Earth IDs. The full join took 21.25 seconds and peaked at 1.38 GiB RSS. Using the same distances and two synthetic terrain features, the scorer median was 2.63 seconds at 0% and 6.68 seconds at 20%, including Pareto extraction.

## Workspace and verification

The ignored `data/scoring/accessibility-validation/` directory contains the Utah pilot bundle, canonical worldwide arrays, source shards, and measurement JSON. The Utah bundle uses a sampled reference and two real terrain features. Prepare sidecars for the deployment bundle with `tools/prepare_logistics.py` once its frozen terrain and reference arrays are available. The tool aligns data to that bundle’s Earth ID order. [Session notes](SESSION.md)

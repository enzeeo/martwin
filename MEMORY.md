
### 2026-11-15 — Martwin background and live-only flow
- User chose subtle animated ASCII stars, glowing planets and occasional rockets, guided by the supplied glow-ascii-art skill. Browser-native canvas adds no dependencies, respects reduced motion and pauses in hidden tabs.
- Latitude appears before longitude; request field meanings stay unchanged. Remove demo replay and reference-site fallback; clearing/cancelling returns an empty result state. Explicit imported results remain labelled unverified.

### 2026-11-15 — Earth result point details
- User chose hover preview with click-to-pin details, 10 default results and 25 km minimum separation (not a search radius). Browser and ConfirmedPlan defaults match.
- Geographic labels use the bundled Natural Earth populated-place gazetteer: distance to a named place plus its region/country. These describe the nearest listed place, not the cell's administrative membership. Keep exact coordinates and Maps links.

### 2026-11-25 — Testing branch only
- Keep all Martwin work on `testing` or branches cut from it. `main` is read-only. The operational rules are in `AGENTS.md`.

### 2026-11-27 — Utah logistics pilot
- Join Earth logistics by Starman `region_id`. The pilot measures straight-line distances to mapped vehicle roads, fuel, groceries, and distribution substations. Use extract-edge flags before interpreting distances, and verify power availability separately.
- The pilot is offline. Martwin ranking and Hugging Face publication are separate steps.

### 2026-11-27 — Global Earth logistics
- The verified logistics dataset is staged in the private HF bucket at `global-logistics-v0.1/`. Join by Starman `region_id` and use `manifest.json` to identify the grid revision, source versions, and complete shard list.
- Each distance is straight-line from the cell center to the nearest mapped feature within 50 km for vehicle roads or 150 km for fuel, groceries, and distribution substations. Nulls indicate no mapped match within the search radius. Treat logistics as Earth-side context, filtering, or optional ranking.

### 2026-11-27 — Finding Accessibility
- Default to 0% and preserve raw Method D ordering. For positive weight, blend `100 × 2^(−D)` with the equal mean of selected resource scores. Provisional full-to-zero credit spans are 2–22 km for roads and 5–45 km for fuel, groceries, and substations. Missing matches score zero. Resource choices never affect candidate eligibility.
- Build Pareto alternatives from all eligible cells using unrounded raw Method D and Accessibility. Compare up to three alternatives with the current top result. The frozen terrain bundle advertises Accessibility only when prepared sidecars align to its own Earth ID order and grid revision.

### 2026-11-29 — Approved terrain calculations
- Score all ten geomorphon fractions in one Method D block with one weight. Landform mix, landform diversity, and low-position landform fraction are mutually exclusive. Each slope summary is an alternative to its own two source measures.
- Compute summaries from raw Starman parents. Mask all landform comparisons on incomplete vectors or Starman no-data, low-coverage, polar-distortion, and zone-boundary-halo flags. See `docs/starman-integration.md`.

### 2026-12-21 — Free deployment path
- Target Pinecone Starter embeddings for objective matching and Northflank Sandbox for hosting. Keep subscription and usage costs at $0. Verify the monthly inference allowance, Sandbox resource limits and real global terrain scoring before deployment.

### 2026-12-21 — Hosted feature matching
- The Northflank Docker target uses Pinecone Starter `multilingual-e5-large` for both catalog and objective embeddings. Keep the calibrated catalog vectors with their model, catalog digest and threshold. Regenerate them if the source catalog changes.
- Pinecone enforces its monthly allowance. OpenRouter remains the separate representation dependency with its daily free allowance. Setup and deployment gates are in [the Northflank runbook](docs/northflank.md).
- Proceed with a Northflank pilot at the calibrated Pinecone threshold of 1.00. Revisit paraphrase coverage after the hosting pilot. Pinecone matched INDUS on seven of eight held-out objectives and returned zero features for the frozen-ground paraphrase, where INDUS selected ground ice and surface temperature.

### 2026-12-21 — Hosted scoring data
- Read the prepared dataset manifest at startup and terrain array ranges on demand. Leave the revision unset to follow the default branch at each startup. Keep the full global scope for deployment. The raw Starman repository supplies source layers, while the scoring reader needs the prepared manifest and aligned arrays.

### 2026-12-21 — Feature review
- Keep one editor for automatic and manual selection. Show selected features first and collapse filters, accessibility and search settings. Manual selection uses the coordinate catalog without submitting a research question.
- For a limited local preview, set GUARDIANS_TERRAIN_DIR to data/scoring/accessibility-validation/utah-pilot. It supports relief and slope at the default coordinates. The local global-bundle contains accessibility data only.

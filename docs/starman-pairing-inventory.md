# Starman Earth–Mars pairing inventory

Martwin's verified expanded bundle scores **20 representations across five feature families**. Its comparison catalog describes **62 representations across 15 families**, leaving **42 catalog entries outside scoring**. Starman also publishes measurements the comparison catalog has yet to describe, including multiscale roughness, derived terrain measures, dune type, and several source-specific families.

The production gap is in the comparison contract and prepared bundle. The preparation script and scorer both keep an explicit allowlist. Each accepted operator needs compatible Earth and Mars inputs, aligned arrays, and finite values with usable variance in the frozen Earth reference. The selection and review menus are built from those prepared capabilities. A missing Mars value removes the option at that coordinate. A missing required Earth value removes that candidate. [Preparation](../tools/prepare_starman.py#L190) · [Allowlist](../src/backend/terrain_features.py) · [Runtime gate](../src/backend/terrain.py#L36) · [Catalog endpoint](../src/backend/web.py#L159)

## Scope and verification

- Hugging Face reported public dataset head `228b3b804868b8a660366c1d04ea61d9c85aa07d`. Its **1,384 primary Parquet paths** exactly matched Martwin's audit of 53 versioned tables and 1,083 table–column entries, including historical tables and support columns. The rest of the repository includes grid, native catalogs, code, release evidence and bounded research artifacts. [Pinned Starman tree](https://huggingface.co/datasets/enzeeoai/starman/tree/228b3b804868b8a660366c1d04ea61d9c85aa07d) · [Source-column audit](starman-integration-audit.json)
- The 20-operator expanded bundle was exercised through the scoring API and had 203 Earth native measurement filters, 203 Earth context fields and 179 Mars context fields. These are recorded release checks. The default local scoring directory currently has no manifest, its Utah validation bundle names two terrain operators, and the documented example public Space catalog URL returned HTTP 404. The inventory describes supported and verified release capabilities. Live deployment availability remains unverified. [Integration checks](starman-integration-verification.json) · [Deployment instructions](huggingface-space.md)
- The tested bundle uses 5,854,623 Earth candidates, 5,797,982 Mars cells and an 18,333-cell frozen Earth reference. Coverage counts below refer to that bundle. The published Earth grid contains 20,403,725 cells. The climate comparison is regional. ERA5 values come from a 0.25° grid, and MCD from 5.625° × 3.75°. Both are interpolated to the nominal 5 km cell grid. [Integration scope](starman-integration.md) · [Starman dataset card](https://huggingface.co/datasets/enzeeoai/starman)

## Paired and verified in Martwin

| Feature | Earth representation | Mars representation | What the score measures |
|---|---|---|---|
| Slope distribution (10) | Copernicus GLO-30 → terrain v0.2. `slope_mean`, `slope_median`, `slope_std`, `slope_p90`, `slope_p99`, `slope_frac_gt_2`, `slope_frac_gt_5`, `slope_frac_gt_10`, `slope_frac_gt_20`, `slope_frac_gt_30`. | MOLA–HRSC blended DEM → same 10 operators. | Horn slope in degrees and fractions above thresholds on the analysis grid. |
| Surface roughness (3) | Copernicus → `roughness_detrended_std`, Riley `tri_p50`, `tri_p90`. | MOLA–HRSC → same three operators. | Residual height variation after removing local tilt and 8-neighbor ruggedness. |
| Relief (3) | Copernicus → `elev_range`, `elev_range_robust`, `local_relief_1km`. | MOLA–HRSC → same three operators. | Full and p95–p05 elevation spread, and mean local relief near 1 km. |
| Topographic position (3) | Copernicus → `tpi_mean`, `tpi_p10`, `tpi_p90`. | MOLA–HRSC → same three operators. | Relative height against the surrounding terrain. |
| Annual mean surface temperature (1) | ERA5 `tsurf_mean_K`, 2003–2022 climatological skin temperature. | MCD 6.2 `tsurf_mean_K`, simulated climatological surface temperature. | Annual climatological surface temperature in kelvin. Earth source QA passed and Martwin accepted this narrow comparison. |

Earth elevation describes a surface that includes canopy and structures. Mars DEM effective resolution is coarser where HRSC is absent. The MCD release still records incomplete scientific acceptance for its wider field set. [Earth terrain](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/terrain_earth_v0.2.json) · [Mars terrain](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/terrain_mars_v0.2.json) · [ERA5 scientific QA](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/releases/starman-backfill-20261114-01a1dc40/era5/qa/era5-final-scientific-review.json) · [MCD manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/mcd_mars_v0.2.1.json)

## The 42 catalog representations outside scoring

The first four rows cover 24 shared-quantity candidates. The remaining 18 require a relative objective, a proxy with explicit limits, or a different source. Candidate statuses below reflect this audit’s assessment.

| Feature | Earth representation | Mars representation | Pairing verdict and blocker |
|---|---|---|---|
| Geomorphon mix (10) | `geom_frac_flat`, `geom_frac_peak`, `geom_frac_ridge`, `geom_frac_shoulder`, `geom_frac_spur`, `geom_frac_slope`, `geom_frac_hollow`, `geom_frac_footslope`, `geom_frac_valley`, `geom_frac_pit` from Copernicus. | Same ten fractions from MOLA–HRSC. | **Strongest shared-operator candidate.** Both manifests confirm the same 10-class method, 3 km search and 1° threshold. All ten have finite values throughout both audited populations. Review effective resolution, flag policy and frozen-reference variance. The fractions sum to one, so a whole-landform objective needs to avoid counting the same mix multiple times. [Earth manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/geomorphometry_earth_v0.1.json) · [Mars manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/geomorphometry_mars_v0.1.json) |
| Surface temperature variability (4) | ERA5 `tsurf_min_K`, `tsurf_max_K`, `tsurf_diurnal_K`, `tsurf_seasonal_K`. | MCD same four fields. | **Pair after time-support review.** Compare climatological minima, maxima and ranges using explicit month versus solar-longitude season weighting and common local times. These are summaries of sampled climatology. [ERA5 QA](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/releases/starman-backfill-20261114-01a1dc40/era5/qa/era5-final-scientific-review.json) · [MCD manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/mcd_mars_v0.2.1.json) |
| 10 m wind (5) | ERA5 `wind_mean_ms`, `wind_min_ms`, `wind_max_ms`, `wind_diurnal_ms`, `wind_seasonal_ms`. | MCD same five fields. | **Pair after support review.** Both reduce the speed of climatological mean wind vectors. Local-time sampling, native footprint and model regimes differ. A wind-speed objective should be separate from wind stress or dust transport. [ERA5 QA](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/releases/starman-backfill-20261114-01a1dc40/era5/qa/era5-final-scientific-review.json) · [MCD manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/mcd_mars_v0.2.1.json) |
| Incoming shortwave (5) | ERA5 `sw_down_W_m2`, `sw_down_min_W_m2`, `sw_down_max_W_m2`, `sw_down_diurnal_W_m2`, `sw_down_seasonal_W_m2`. | MCD same five fields. | **Pair after support review.** Compare incident surface flux in W/m². ERA5 converts accumulated energy and shifts to the hour midpoint. MCD's local-time sampling is coarse and site plausibility is still open. A mean-flux pairing has a clearer interpretation than climatological extrema. [Backfill QA](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/releases/starman-backfill-20261114-01a1dc40/consolidated-final/qa-and-gaps.md) · [MCD manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/mcd_mars_v0.2.1.json) |
| Surface pressure (5) | ERA5 `psurf_Pa`, `psurf_min_Pa`, `psurf_max_Pa`, `psurf_diurnal_Pa`, `psurf_seasonal_Pa`. | MCD same fields. | **Relative objective.** Absolute Pa quantifies the physical gap. Matching a locally low-pressure environment requires a defined anomaly or within-planet rank and validated elevation corrections. MCD uses a fixed scale height. Full-grid Earth pressure requires valid terrain elevation. [Backfill QA](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/releases/starman-backfill-20261114-01a1dc40/consolidated-final/qa-and-gaps.md) · [MCD manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/mcd_mars_v0.2.1.json) |
| Atmospheric water vapor (5) | ERA5 `h2o_col_kg_m2`, `h2o_col_min_kg_m2`, `h2o_col_max_kg_m2`, `h2o_col_diurnal_kg_m2`, `h2o_col_seasonal_kg_m2`. | MCD same fields. | **Relative objective.** Absolute column mass and relative atmospheric dryness answer different questions. A dry-end rank needs frozen, explicitly masked native populations. The Mars source QA treats broad water plausibility as contextual. [Starman climate assumptions](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/property-comparability/snapshot-20261114/docs/ops/assumptions/climate-ice-cover.md) |
| Dune cover (1) | GSDP30 v0.4 `dune_frac`, classified pixels in four retained dune classes. | MGD3 v0.2 `dune_frac`, modeled dune footprint union from catalog records. | **Bounded rank supported in research.** A within-source rank can compare how dune-rich the places are inside explicit mapped populations. Physical area fractions lack a shared observation model. Earth coverage is 1,732,800 candidates, about 30% of the tested pool. [Earth fraction manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/earth_dunes_fraction_earth_v0.4.json) · [Comparability results](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/property-comparability/snapshot-20261114/docs/ops/property-comparability-results.md) |
| Dune proximity (1) | GSDP30 v0.4 `dist_dune_km`, midpoint of certified mapped-distance bounds. | MGD3 `dist_dune_km`, cell-center distance to modeled dune footprints. | **Mapped-proximity proxy.** Use the Earth bounds and completeness flag. Review the two footprint definitions and source coverage before using it as an analog score. [Earth distance manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/earth_dunes_distance_earth_v0.4.json) · [Starman geology assumptions](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/property-comparability/snapshot-20261114/docs/ops/assumptions/geology.md) |
| Channel geometry (2) | HydroRIVERS `drain_dens_km_km2`, `dist_channel_km`. | Mapped ancient Mars valleys, same fields. | **Supported as a morphology objective after harmonization.** Compare centerline length density or proximity at common map and pruning support. Active river networks and preserved ancient valleys have different observability and process meaning. Global topology sensitivity remains open. [Starman geology assumptions](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/property-comparability/snapshot-20261114/docs/ops/assumptions/geology.md) |
| Ground-ice abundance (1) | GGD318 `ice_wt_pct`, terrestrial ground-ice estimate. | Odyssey GRS `ice_wt_pct`, neutron-derived water-equivalent hydrogen estimate. | **No calibrated direct pair as published.** Depth, footprint, material and observation model differ. A depth-aware inference or carefully labeled evidence category would be a new representation. [Starman climate and ice assumptions](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/property-comparability/snapshot-20261114/docs/ops/assumptions/climate-ice-cover.md) |
| Ice presence (1) | Permafrost CCI `ice_frac`, mapped permafrost area fraction. | SWIM2 `ice_frac`, fraction of valid pixels with modeled subsurface ice-consistency evidence. | **No direct pair as published.** Permafrost extent measures thermal ground state. SWIM quantifies evidence for ice. A separate, calibrated evidence-of-ice rule would need depth and validation. [Native field metadata](../src/backend/catalog/source_fields.json) · [Starman climate and ice assumptions](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/property-comparability/snapshot-20261114/docs/ops/assumptions/climate-ice-cover.md) |
| Albedo (1) | MODIS MCD43 white-sky broadband shortwave `albedo`, selected low-snow months. | TES bolometric `albedo`, different retrieval and spectral/illumination support. | **Pair after radiometric harmonization or validate a relative brightness proxy.** Raw numeric equality currently conflates instruments and surface conditions. [Starman thermal assumptions](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/property-comparability/snapshot-20261114/docs/ops/assumptions/thermal.md) |
| Thermal inertia percentile (1) | MODIS `ti_pct`, percentile of apparent thermal response over eligible bare Earth cells. | TES `ti_pct`, percentile of physical nighttime TI against its Mars reference. | **Hold rank pairing.** Earth `ati_inv_K` depends on albedo, temperature swing, moisture and other factors. TES calculates TI in physical units. A rank relation needs independent material calibration and defensible masks. The generated Earth description saying “Mars distribution” disagrees with the producer manifest. [MODIS manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/modis_earth_v0.2.json) · [TES TI manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/tes_ti_mars_v0.2.json) |

## Published measurements outside the 62-entry comparison catalog

| Feature | Earth representation | Mars representation | Pairing verdict and blocker |
|---|---|---|---|
| Dominant landform | Copernicus `geomorphon_major`. | MOLA–HRSC `geomorphon_major`, same class vocabulary. | **Can pair categorically.** Use category equality or distance between the ten-class mixes. Arbitrary numeric category codes have no meaningful order. [Geomorphometry manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/geomorphometry_earth_v0.1.json) |
| Multiscale Kreslavsky–Head roughness | Copernicus-derived curvature IQR `rough_0p6`, `rough_2p4`, `rough_9p6` at 0.6, 2.4, 9.6 km. | MOLA profile maps decoded to inverse meters. The third field is actually 9.2 km. | **Can pair after a common-operator run or calibration.** Mars map registration, shot selection, baseline and sampling remain open. [K–H v0.2.1 manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/kh_roughness_v0.2.1.json) |
| Derived slope, texture and landform | `moderate_slope_frac`, `extreme_slope_contrast_deg`, `relative_terrain_texture`, `landform_diversity`, `low_position_landform_frac`. | Same five published derived fields, using Mars parents. | **Can pair after formula, masking and redundancy checks.** These describe useful objectives from shared terrain inputs. A composite can reuse signal from its component slopes, relief or geomorphons. [Derived-layer manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/latent_properties_v0.1.json) |
| Derived channel relief | `relief_channel_index` using Earth terrain and channel data. | Same field using Mars terrain and valleys. | **Conditional morphology proxy.** Carries the source channel limitations. [Derived-layer manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/latent_properties_v0.1.json) |
| Derived surface temperature and absorbed shortwave | `surface_temp_seasonal_diurnal_ratio`, `absorbed_shortwave_est_W_m2`. | Same two fields. | **Conditional physical proxies.** Validate parent climate ranges, small denominators and irradiance/albedo conventions. [Derived-layer manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/latent_properties_v0.1.json) |
| Derived atmosphere | `atmospheric_column_mass_kg_m2`, `column_water_vapour_mass_frac`. | Same two fields using Mars gravity and climate. | **Can compare as explicit atmosphere descriptors.** Column mass and vapor mass fraction are physically interpretable once pressure and vapor inputs are reviewed. Define an absolute gap or planet-relative objective explicitly. [Derived-layer manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/latent_properties_v0.1.json) |
| Dune type and presence | GSDP30 `dune_type`, four shared classes. Legacy `dune_present_0p1deg` has coarser support. | MGD3 `dune_type` and mapped footprint from `dune_frac`. | **Can pair conditionally.** Use the published dune-type vocabulary, verify Mars class mapping and compare only where source support is known. Derive a new common mapped-presence definition for presence. [Earth fraction manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/earth_dunes_fraction_earth_v0.4.json) · [MGD3 manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/mgd3_dunes_mars_v0.2.json) |
| Stream order | HydroRIVERS `max_order`. | Mars valleys `max_order`. | **Can pair only after common topology construction.** Stream orders respond to extraction threshold, pruning, connectivity and outlet handling. [Starman geology assumptions](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/property-comparability/snapshot-20261114/docs/ops/assumptions/geology.md) |
| Satellite/model day and night temperature | MODIS `lst_day_K`, `lst_night_K`, `lst_day_max_K`, `lst_night_min_K`, `lst_diurnal_K`, `lst_seasonal_amp_K`, `lst_seasonal_range_K`. | MCD `lst_day_K`, `lst_night_K`, with related climatological surface temperature statistics. | **Can pair after matching local time, temporal reduction and clear-sky/model support.** Aqua nominally samples 13:30/01:30, MCD uses 14:00/02:00. The MODIS swing and MCD climatological range are different operators. [Starman thermal assumptions](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/property-comparability/snapshot-20261114/docs/ops/assumptions/thermal.md) · [MCD manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/mcd_mars_v0.2.1.json) |
| Absolute elevation | Copernicus `elev_min`, `elev_max`, `elev_mean`, `elev_p05`, `elev_p95` relative to EGM2008. | Same column names relative to the Mars elevation datum. | **No meaningful raw datum-height match.** A terrain objective can use existing relief, or a new regional elevation anomaly or within-planet rank with explicit support. [Starman terrain assumptions](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/property-comparability/snapshot-20261114/docs/ops/assumptions/terrain.md) |
| Impact craters | Earth confirmed crater data and measured rim geometry are absent from this release. | Robbins `crater_n_50km`, `crater_dens_50km`, `crater_dmax_50km_km`, `dist_crater_km`. | **Missing Earth side.** A distance or morphology comparison is possible with a suitable Earth inventory. Density requires matched detection threshold, size cutoff and explicit preservation/discovery bias. [Backfill QA and gaps](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/releases/starman-backfill-20261114-01a1dc40/consolidated-final/qa-and-gaps.md) |
| Lithology, mapped geology and ages | Regional USGS `LithMajor`, `LithMinor`, `LithCntact`, geological eon/era/period fields and contacts. GLiM native 0.5° class. | SIM 3292 `dominant_mapped_unit`, `broad_age_class`, 44 `mapped_unit_fraction_*` fields. | **Shared broad lithology or process classes need a crosswalk and a common footprint.** Earth centroid matches cover 5.31% of the full grid and give no 5 km unit-area fractions. Earth geological eon labels and Mars stratigraphic epochs have no direct category equivalence. [Backfill QA and gaps](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/releases/starman-backfill-20261114-01a1dc40/consolidated-final/qa-and-gaps.md) |
| Mineralogy | EMIT iron-oxide, Al-clay, Fe/Mg-clay, sulfate and carbonate `min_abund_*` with low/high estimates. The `min_frac_*` fields are empty in the tested pool. Earth also has derived `mapped_mineral_clay_share`. | OMEGA `ferric_absorption_index`, hydrated detection-site and catalog-record counts. Comparable abundance/area fractions are absent. | **Missing equivalent measurements.** A ferric band-depth index or count of hydrous detections cannot stand in for an EMIT abundance or area fraction. A shared-mineral detection or compositional comparison needs matched calibration, detection thresholds and valid observation support. [Backfill QA and gaps](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/releases/starman-backfill-20261114-01a1dc40/consolidated-final/qa-and-gaps.md) · [Starman composition assumptions](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/property-comparability/snapshot-20261114/docs/ops/assumptions/composition.md) |
| Mechanical rockiness and grain size | SoilGrids `rock_frac_pct` and its spread/quantiles, `grain_eff_um` and bounds, sand/silt/clay fractions, derived `fine_particle_mass_frac`. | No equivalent published Mars source. Physical TES TI and the derived thermal spread/contrast describe thermal response. | **Missing equivalent measurements.** SoilGrids samples texture and coarse-fragment volume below the surface. Exposed rocks, thermal grains and subsurface fragments are different definitions. Even a future exposed-rock layer needs an Earth exposed-rock counterpart. [Backfill QA and gaps](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/releases/starman-backfill-20261114-01a1dc40/consolidated-final/qa-and-gaps.md) |
| Ice depth, hydrogen and uncertainty | GGD318 `ice_wt_pct_sigma`, Permafrost CCI area estimate. | GRS `ice_wt_pct_sigma`, FREND `ice_wt_pct_frend` plus minimum and maximum, SWIM depth-banded `ice_consistency*`, derived `shallow_deep_ice_evidence_contrast`. | **Source-specific context.** No common depth-resolved observation or uncertainty model exists in the release. A weighted ice-evidence index would need separate calibration on both planets. [Starman climate and ice assumptions](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/property-comparability/snapshot-20261114/docs/ops/assumptions/climate-ice-cover.md) |
| Physical thermal inertia and day/night contrast | MODIS `ati_inv_K`; observed LST day/night summaries. | TES `ti_tiu_mean`, `ti_tiu_std`, `ti_tiu_p10`, `ti_tiu_p50`, `ti_tiu_p90`, `ti_day_tiu_mean`, derived `thermal_inertia_rel_spread` and `thermal_inertia_day_night_contrast`. | **Missing equivalent Earth physical TI.** Temperature swing and physical TI are separate properties. [TES manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/tes_ti_mars_v0.2.json) · [Starman thermal assumptions](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/property-comparability/snapshot-20261114/docs/ops/assumptions/thermal.md) |
| Exposed ground, snow and standing water | WorldCover `bare_frac`, `snow_frac`, `water_frac`, `surface_not_ground`, `lc_major`; Copernicus `water_mask_frac`; MODIS `albedo_snow_frac`. | No aligned land-cover, exposed-ground or frost-area twin in this release. SWIM subsurface evidence describes a different property. | **Earth filters now.** Exposed substrate or seasonal frost could be measured on both planets with new data and shared definitions. Earth surface-water coverage has no like-for-like published present-day Mars layer. [WorldCover manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/worldcover_earth_v0.1.json) · [Starman climate and ice assumptions](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/property-comparability/snapshot-20261114/docs/ops/assumptions/climate-ice-cover.md) |
| Vegetation, land use and jurisdiction | WorldCover tree, shrub, grass, crop, built, wetland, mangrove and moss fractions; MODIS `ndvi_mean`, `ndvi_max`; Earth geology `CntryMajor`, `CntryMinor`. | No like-for-like Mars property. | **Earth-only by definition for this search.** Low vegetation or development can help select an Earth site, and country can constrain logistics. [WorldCover manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/worldcover_earth_v0.1.json) · [MODIS manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/modis_earth_v0.2.json) |
| Cave or skylight candidates | No Earth site inventory in this release. | MGC3 cave/feature records at native site level. | **Missing Earth side and per-cell site operator.** A common cave-opening type, proximity or density could be paired given aligned catalogs and detection support. [MGC3 manifest](https://huggingface.co/datasets/enzeeoai/starman/blob/228b3b804868b8a660366c1d04ea61d9c85aa07d/manifests/mgc3_caves_mars_v0.1.json) |
| Roads, fuel, groceries and substations | Earth OSM-based nearest-feature distances in the separate logistics work. | No counterpart for the analog search. | **Earth-only field logistics.** The scoring work supports an optional Earth accessibility component independently of terrain comparisons. [Martwin resource accessibility design](resource-accessibility-scoring.md) |
| Coverage, QA and provenance | Native resolution, valid-pixel and month counts, interpolation, coverage, window IDs, extent and source metadata. | Source-specific equivalents where present. | **Support data.** Use these to qualify, mask or reproduce measurements. Alternate terrain windows describe footprint shifts. They require an explicit reduction for uncertainty or scale sensitivity before use. [Integration policy](starman-integration.md) |

The clearest addition is the **ten geomorphon fractions**. Their algorithms agree, both arrays have full finite coverage in the audited population, and they answer a terrain-shape question beyond slope. The next distinct signal is **climate variability and forcing** after reviewing the native time/space support, followed by **dune type or bounded dune-cover rank** under an explicit mapped-population objective. Exposing raw fields without these definitions would let instruments, coverage or reference distributions drive the match.

## Exact audited source inventory

Each table below lists source fields and their recorded status in the prepared release. Numbers are finite values in the frozen candidate or Mars population. Category counts report usable values. Source resolution and valid fractions are listed where preparation retained them as context. The linked JSON also carries every identity, QA and provenance column, and exact file paths. [Full audit JSON](starman-integration-audit.json)

The audit has 40 current aligned tables, eight superseded schemas and five nonaligned tables. The current aligned tables account for 40 scored source columns, 342 native-only columns, seven empty fields and 422 bookkeeping column entries.

### Earth

#### earth_dunes

`layers/planet=earth/layer=earth_dunes/version=earth_dunes-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `dune_frac` | 478,835 | Earth filter and context |
| `dune_type` | 91,802 | Earth filter and context |
| `dist_dune_km` | 70,354 | Earth filter and context |
| `valid_frac` | 1,104,272 | Earth filter and context |
| `dune_present_0p1deg` | 1,104,272 | Earth filter and context |

#### earth_dunes_distance

`layers/planet=earth/layer=earth_dunes_distance/version=earth_dunes-v0.4`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `dist_dune_km` | 5,854,623 | Earth filter and context |
| `dist_dune_lower_m` | 5,854,623 | Earth filter and context |
| `dist_dune_upper_m` | 5,854,623 | Earth filter and context |
| `source_complete_at_center` | 5,854,623 | Earth filter and context |

#### earth_dunes_fraction

`layers/planet=earth/layer=earth_dunes_fraction/version=earth_dunes_fraction-v0.4`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `dune_frac` | 1,732,800 | Earth filter and context |
| `dune_type` | 203,640 | Earth filter and context |
| `valid_frac` | 5,854,623 | Earth filter and context |

#### emit_minerals

`layers/planet=earth/layer=emit_minerals/version=emit_minerals-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `min_frac_feoxide` | 0 | Empty in tested pool |
| `min_abund_feoxide` | 1,412,991 | Earth filter and context |
| `min_abund_feoxide_lo` | 1,412,991 | Earth filter and context |
| `min_abund_feoxide_hi` | 1,412,991 | Earth filter and context |
| `min_frac_al_clay` | 0 | Empty in tested pool |
| `min_abund_al_clay` | 1,412,991 | Earth filter and context |
| `min_abund_al_clay_lo` | 1,412,991 | Earth filter and context |
| `min_abund_al_clay_hi` | 1,412,991 | Earth filter and context |
| `min_frac_femg_clay` | 0 | Empty in tested pool |
| `min_abund_femg_clay` | 1,412,991 | Earth filter and context |
| `min_abund_femg_clay_lo` | 1,412,991 | Earth filter and context |
| `min_abund_femg_clay_hi` | 1,412,991 | Earth filter and context |
| `min_frac_sulfate` | 0 | Empty in tested pool |
| `min_abund_sulfate` | 1,412,991 | Earth filter and context |
| `min_abund_sulfate_lo` | 1,412,991 | Earth filter and context |
| `min_abund_sulfate_hi` | 1,412,991 | Earth filter and context |
| `min_frac_carbonate` | 0 | Empty in tested pool |
| `min_abund_carbonate` | 1,412,991 | Earth filter and context |
| `min_abund_carbonate_lo` | 1,412,991 | Earth filter and context |
| `min_abund_carbonate_hi` | 1,412,991 | Earth filter and context |
| `has_emit` | 5,854,623 | Earth filter and context |
| `cov_frac_emit` | 5,854,623 | Earth filter and context |
| `emit_l3_valid` | 5,854,623 | Earth filter and context |
| `src_res_km` | 1,447,832 | Earth filter and context |

#### era5_h2o

`layers/planet=earth/layer=era5_h2o/version=era5_h2o-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `h2o_col_kg_m2` | 5,854,623 | Earth filter and context |
| `h2o_col_min_kg_m2` | 5,854,623 | Earth filter and context |
| `h2o_col_max_kg_m2` | 5,854,623 | Earth filter and context |
| `h2o_col_diurnal_kg_m2` | 5,854,623 | Earth filter and context |
| `h2o_col_seasonal_kg_m2` | 5,854,623 | Earth filter and context |
| `src_res_km` | 5,854,623 | Earth filter and context |

#### era5_psurf

`layers/planet=earth/layer=era5_psurf/version=era5_psurf-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `psurf_Pa` | 5,854,623 | Earth filter and context |
| `psurf_min_Pa` | 5,854,623 | Earth filter and context |
| `psurf_max_Pa` | 5,854,623 | Earth filter and context |
| `psurf_diurnal_Pa` | 5,854,623 | Earth filter and context |
| `psurf_seasonal_Pa` | 5,854,623 | Earth filter and context |
| `dz_hyps_m` | 5,854,623 | Earth filter and context |
| `src_res_km` | 5,854,623 | Earth filter and context |

#### era5_sw

`layers/planet=earth/layer=era5_sw/version=era5_sw-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `sw_down_W_m2` | 5,854,623 | Earth filter and context |
| `sw_down_min_W_m2` | 5,854,623 | Earth filter and context |
| `sw_down_max_W_m2` | 5,854,623 | Earth filter and context |
| `sw_down_diurnal_W_m2` | 5,854,623 | Earth filter and context |
| `sw_down_seasonal_W_m2` | 5,854,623 | Earth filter and context |
| `src_res_km` | 5,854,623 | Earth filter and context |

#### era5_tsurf

`layers/planet=earth/layer=era5_tsurf/version=era5_tsurf-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `tsurf_mean_K` | 5,854,623 | Scored and native |
| `tsurf_min_K` | 5,854,623 | Earth filter and context |
| `tsurf_max_K` | 5,854,623 | Earth filter and context |
| `tsurf_diurnal_K` | 5,854,623 | Earth filter and context |
| `tsurf_seasonal_K` | 5,854,623 | Earth filter and context |
| `src_res_km` | 5,854,623 | Earth filter and context |

#### era5_wind

`layers/planet=earth/layer=era5_wind/version=era5_wind-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `wind_mean_ms` | 5,854,623 | Earth filter and context |
| `wind_min_ms` | 5,854,623 | Earth filter and context |
| `wind_max_ms` | 5,854,623 | Earth filter and context |
| `wind_diurnal_ms` | 5,854,623 | Earth filter and context |
| `wind_seasonal_ms` | 5,854,623 | Earth filter and context |
| `src_res_km` | 5,854,623 | Earth filter and context |

#### geomorphometry

`layers/planet=earth/layer=geomorphometry/version=geomorphometry-v0.1`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `tri_p50` | 5,854,623 | Scored and native |
| `tri_p90` | 5,854,623 | Scored and native |
| `tpi_mean` | 5,854,623 | Scored and native |
| `tpi_p10` | 5,854,623 | Scored and native |
| `tpi_p90` | 5,854,623 | Scored and native |
| `geomorphon_major` | 5,854,623 | Earth filter and context |
| `geom_frac_flat` | 5,854,623 | Earth filter and context |
| `geom_frac_peak` | 5,854,623 | Earth filter and context |
| `geom_frac_ridge` | 5,854,623 | Earth filter and context |
| `geom_frac_shoulder` | 5,854,623 | Earth filter and context |
| `geom_frac_spur` | 5,854,623 | Earth filter and context |
| `geom_frac_slope` | 5,854,623 | Earth filter and context |
| `geom_frac_hollow` | 5,854,623 | Earth filter and context |
| `geom_frac_footslope` | 5,854,623 | Earth filter and context |
| `geom_frac_valley` | 5,854,623 | Earth filter and context |
| `geom_frac_pit` | 5,854,623 | Earth filter and context |
| `n_px` | 5,854,623 | Earth filter and context |
| `valid_frac` | 5,854,623 | Earth filter and context |

#### ggd318

`layers/planet=earth/layer=ggd318/version=ggd318-v0.1`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `ice_wt_pct` | 2,714,032 | Earth filter and context |
| `ice_wt_pct_sigma` | 2,714,032 | Earth filter and context |
| `valid_frac` | 5,854,623 | Earth filter and context |

#### hydrorivers

`layers/planet=earth/layer=hydrorivers/version=hydrorivers-v0.3`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `drain_dens_km_km2` | 5,297,511 | Earth filter and context |
| `max_order` | 5,297,511 | Earth filter and context |
| `dist_channel_km` | 5,297,511 | Earth filter and context |

#### kh_roughness

`layers/planet=earth/layer=kh_roughness/version=kh_roughness-v0.2.1`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `rough_0p6` | 5,854,623 | Earth filter and context |
| `rough_2p4` | 5,854,623 | Earth filter and context |
| `rough_9p6` | 5,844,179 | Earth filter and context |
| `src_res_km` | 0 | Empty in tested pool |
| `n_px` | 5,854,623 | Earth filter and context |
| `valid_frac` | 5,854,623 | Earth filter and context |

#### latent_properties

`layers/planet=earth/layer=latent_properties/version=latent_properties-v0.1`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `moderate_slope_frac` | 5,854,623 | Earth filter and context |
| `extreme_slope_contrast_deg` | 5,854,623 | Earth filter and context |
| `relative_terrain_texture` | 5,854,623 | Earth filter and context |
| `landform_diversity` | 5,854,623 | Earth filter and context |
| `low_position_landform_frac` | 5,854,623 | Earth filter and context |
| `relief_channel_index` | 5,297,511 | Earth filter and context |
| `mapped_mineral_clay_share` | 1,412,991 | Earth filter and context |
| `fine_particle_mass_frac` | 5,218,781 | Earth filter and context |
| `surface_temp_seasonal_diurnal_ratio` | 5,854,623 | Earth filter and context |
| `absorbed_shortwave_est_W_m2` | 5,186,454 | Earth filter and context |
| `atmospheric_column_mass_kg_m2` | 5,854,623 | Earth filter and context |
| `column_water_vapour_mass_frac` | 5,854,623 | Earth filter and context |

#### modis_albedo_ndvi

`layers/planet=earth/layer=modis_albedo_ndvi/version=modis_albedo_ndvi-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `albedo` | 5,186,454 | Earth filter and context |
| `albedo_snow_frac` | 5,849,963 | Earth filter and context |
| `ndvi_max` | 5,268,601 | Earth filter and context |
| `ndvi_mean` | 5,268,601 | Earth filter and context |
| `valid_frac` | 5,854,623 | Earth filter and context |
| `src_res_km` | 5,854,623 | Earth filter and context |

#### modis_ati

`layers/planet=earth/layer=modis_ati/version=modis_ati-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `ati_inv_K` | 5,169,196 | Earth filter and context |
| `ati_n_months` | 5,854,623 | Earth filter and context |
| `valid_frac` | 5,854,623 | Earth filter and context |
| `src_res_km` | 5,854,623 | Earth filter and context |

#### modis_ati / rank sidecar

`layers/planet=earth/layer=modis_ati/version=modis_ati-v0.2/extra=ti_pct`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `ti_pct` | 859,744 | Earth filter and context |

#### modis_lst

`layers/planet=earth/layer=modis_lst/version=modis_lst-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `lst_day_K` | 5,800,503 | Earth filter and context |
| `lst_night_K` | 5,800,500 | Earth filter and context |
| `lst_day_max_K` | 5,800,503 | Earth filter and context |
| `lst_night_min_K` | 5,800,500 | Earth filter and context |
| `lst_diurnal_K` | 5,800,499 | Earth filter and context |
| `lst_seasonal_amp_K` | 5,800,498 | Earth filter and context |
| `lst_seasonal_range_K` | 5,800,498 | Earth filter and context |
| `lst_day_view_h` | 5,800,503 | Earth filter and context |
| `lst_night_view_h` | 5,800,500 | Earth filter and context |
| `n_months_valid` | 5,854,623 | Earth filter and context |
| `valid_frac` | 5,854,623 | Earth filter and context |
| `src_res_km` | 5,854,623 | Earth filter and context |

#### permafrost_cci

`layers/planet=earth/layer=permafrost_cci/version=permafrost_cci-v0.1`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `ice_frac` | 1,095,246 | Earth filter and context |
| `n_px` | 5,854,623 | Earth filter and context |
| `valid_frac` | 5,854,623 | Earth filter and context |

#### soilgrids

`layers/planet=earth/layer=soilgrids/version=soilgrids-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `rock_frac_pct` | 5,218,794 | Earth filter and context |
| `rock_frac_pct_std` | 5,218,794 | Earth filter and context |
| `rock_frac_pct_p10` | 5,218,794 | Earth filter and context |
| `rock_frac_pct_p50` | 5,218,794 | Earth filter and context |
| `rock_frac_pct_p90` | 5,218,794 | Earth filter and context |
| `grain_eff_um` | 5,218,781 | Earth filter and context |
| `grain_eff_um_p10` | 5,218,781 | Earth filter and context |
| `grain_eff_um_p90` | 5,218,781 | Earth filter and context |
| `sand_pct` | 5,218,781 | Earth filter and context |
| `silt_pct` | 5,218,781 | Earth filter and context |
| `clay_pct` | 5,218,781 | Earth filter and context |
| `n_px` | 5,854,623 | Earth filter and context |
| `valid_frac` | 5,854,623 | Earth filter and context |

#### usgs_regional_geology

`layers/planet=earth/layer=usgs_regional_geology/version=usgs_regional_geology-v0.1`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `LithMajor` | 1,050,914 | Earth filter and context |
| `LithMinor` | 1,050,914 | Earth filter and context |
| `LithCntact` | 1,050,914 | Earth filter and context |
| `EonMaxMjr` | 1,050,914 | Earth filter and context |
| `EonMinMjr` | 1,050,914 | Earth filter and context |
| `EonMaxMnr` | 1,050,914 | Earth filter and context |
| `EonMinMnr` | 1,050,914 | Earth filter and context |
| `EraMaxMjr` | 1,050,914 | Earth filter and context |
| `EraMinMjr` | 1,050,914 | Earth filter and context |
| `EraMaxMnr` | 1,050,914 | Earth filter and context |
| `EraMinMnr` | 1,050,914 | Earth filter and context |
| `PrdMaxMjr` | 1,050,914 | Earth filter and context |
| `PrdMinMjr` | 1,050,914 | Earth filter and context |
| `PrdMaxMnr` | 1,050,914 | Earth filter and context |
| `PrdMinMnr` | 1,050,914 | Earth filter and context |
| `PrdContact` | 1,050,914 | Earth filter and context |
| `CntryMajor` | 1,050,914 | Earth filter and context |
| `CntryMinor` | 1,050,914 | Earth filter and context |

#### worldcover

`layers/planet=earth/layer=worldcover/version=worldcover-v0.1`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `tree_frac` | 5,296,566 | Earth filter and context |
| `shrub_frac` | 5,296,566 | Earth filter and context |
| `grass_frac` | 5,296,566 | Earth filter and context |
| `crop_frac` | 5,296,566 | Earth filter and context |
| `built_frac` | 5,296,566 | Earth filter and context |
| `bare_frac` | 5,296,566 | Earth filter and context |
| `snow_frac` | 5,296,566 | Earth filter and context |
| `water_frac` | 5,296,566 | Earth filter and context |
| `wetland_frac` | 5,296,566 | Earth filter and context |
| `mangrove_frac` | 5,296,566 | Earth filter and context |
| `moss_frac` | 5,296,566 | Earth filter and context |
| `lc_major` | 5,296,566 | Earth filter and context |
| `surface_not_ground` | 5,854,623 | Earth filter and context |
| `n_px` | 5,854,623 | Earth filter and context |
| `valid_frac` | 5,854,623 | Earth filter and context |

#### terrain

`terrain/planet=earth/feature_version=terrain-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `n_samples_200m` | 5,854,623 | Earth filter and context |
| `n_valid_samples_200m` | 5,854,623 | Earth filter and context |
| `valid_frac_200m` | 5,854,623 | Earth filter and context |
| `elev_min` | 5,854,623 | Earth filter and context |
| `elev_max` | 5,854,623 | Earth filter and context |
| `elev_mean` | 5,854,623 | Earth filter and context |
| `elev_p05` | 5,854,623 | Earth filter and context |
| `elev_p95` | 5,854,623 | Earth filter and context |
| `elev_range` | 5,854,623 | Scored and native |
| `elev_range_robust` | 5,854,623 | Scored and native |
| `slope_mean` | 5,854,623 | Scored and native |
| `slope_median` | 5,854,623 | Scored and native |
| `slope_std` | 5,854,623 | Scored and native |
| `slope_p90` | 5,854,623 | Scored and native |
| `slope_p99` | 5,854,623 | Scored and native |
| `slope_frac_gt_2` | 5,854,623 | Scored and native |
| `slope_frac_gt_5` | 5,854,623 | Scored and native |
| `slope_frac_gt_10` | 5,854,623 | Scored and native |
| `slope_frac_gt_20` | 5,854,623 | Scored and native |
| `slope_frac_gt_30` | 5,854,623 | Scored and native |
| `roughness_detrended_std` | 5,854,623 | Scored and native |
| `local_relief_1km` | 5,854,623 | Scored and native |
| `ew_samples_averaged` | 5,854,623 | Earth filter and context |
| `n_native_samples` | 5,854,623 | Earth filter and context |
| `n_valid_native_samples` | 5,854,623 | Earth filter and context |
| `sample_spacing_m` | 5,854,623 | Earth filter and context |
| `ns_samples_averaged` | 5,854,623 | Earth filter and context |
| `water_mask_frac` | 5,854,623 | Earth filter and context |


### Mars

#### frend_weh

`layers/planet=mars/layer=frend_weh/version=frend_weh-v0.1`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `ice_wt_pct_frend` | 4,442,732 | Mars context |
| `ice_wt_pct_frend_min` | 4,442,732 | Mars context |
| `ice_wt_pct_frend_max` | 4,442,732 | Mars context |
| `src_res_km` | 5,797,982 | Mars context |

#### geomorphometry

`layers/planet=mars/layer=geomorphometry/version=geomorphometry-v0.1`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `tri_p50` | 5,797,982 | Scored and native |
| `tri_p90` | 5,797,982 | Scored and native |
| `tpi_mean` | 5,797,976 | Scored and native |
| `tpi_p10` | 5,797,976 | Scored and native |
| `tpi_p90` | 5,797,976 | Scored and native |
| `geomorphon_major` | 5,797,982 | Mars context |
| `geom_frac_flat` | 5,797,982 | Mars context |
| `geom_frac_peak` | 5,797,982 | Mars context |
| `geom_frac_ridge` | 5,797,982 | Mars context |
| `geom_frac_shoulder` | 5,797,982 | Mars context |
| `geom_frac_spur` | 5,797,982 | Mars context |
| `geom_frac_slope` | 5,797,982 | Mars context |
| `geom_frac_hollow` | 5,797,982 | Mars context |
| `geom_frac_footslope` | 5,797,982 | Mars context |
| `geom_frac_valley` | 5,797,982 | Mars context |
| `geom_frac_pit` | 5,797,982 | Mars context |
| `n_px` | 5,797,982 | Mars context |
| `valid_frac` | 5,797,982 | Mars context |

#### grs_h2o

`layers/planet=mars/layer=grs_h2o/version=grs_h2o-v0.1`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `ice_wt_pct` | 4,870,219 | Mars context |
| `ice_wt_pct_sigma` | 4,870,219 | Mars context |
| `src_res_km` | 5,797,982 | Mars context |

#### kh_roughness

`layers/planet=mars/layer=kh_roughness/version=kh_roughness-v0.2.1`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `rough_0p6` | 5,793,157 | Mars context |
| `rough_2p4` | 5,793,156 | Mars context |
| `rough_9p6` | 5,793,151 | Mars context |
| `src_res_km` | 5,797,982 | Mars context |
| `n_px` | 0 | Empty in tested pool |
| `valid_frac` | 5,797,982 | Mars context |

#### latent_properties

`layers/planet=mars/layer=latent_properties/version=latent_properties-v0.1`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `moderate_slope_frac` | 5,797,982 | Mars context |
| `extreme_slope_contrast_deg` | 5,797,982 | Mars context |
| `relative_terrain_texture` | 5,797,741 | Mars context |
| `landform_diversity` | 5,797,982 | Mars context |
| `low_position_landform_frac` | 5,797,982 | Mars context |
| `relief_channel_index` | 5,797,982 | Mars context |
| `thermal_inertia_rel_spread` | 5,790,673 | Mars context |
| `thermal_inertia_day_night_contrast` | 5,790,653 | Mars context |
| `shallow_deep_ice_evidence_contrast` | 5,019,784 | Mars context |
| `surface_temp_seasonal_diurnal_ratio` | 5,797,982 | Mars context |
| `absorbed_shortwave_est_W_m2` | 5,797,982 | Mars context |
| `atmospheric_column_mass_kg_m2` | 5,797,982 | Mars context |
| `column_water_vapour_mass_frac` | 5,797,982 | Mars context |

#### mars_valleys

`layers/planet=mars/layer=mars_valleys/version=mars_valleys-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `drain_dens_km_km2` | 5,797,982 | Mars context |
| `max_order` | 5,797,982 | Mars context |
| `dist_channel_km` | 5,797,982 | Mars context |

#### mcd

`layers/planet=mars/layer=mcd/version=mcd-v0.2.1`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `tsurf_mean_K` | 5,797,982 | Scored and native |
| `tsurf_min_K` | 5,797,982 | Mars context |
| `tsurf_max_K` | 5,797,982 | Mars context |
| `tsurf_diurnal_K` | 5,797,982 | Mars context |
| `tsurf_seasonal_K` | 5,797,982 | Mars context |
| `psurf_Pa` | 5,797,982 | Mars context |
| `psurf_min_Pa` | 5,797,982 | Mars context |
| `psurf_max_Pa` | 5,797,982 | Mars context |
| `psurf_diurnal_Pa` | 5,797,982 | Mars context |
| `psurf_seasonal_Pa` | 5,797,982 | Mars context |
| `h2o_col_kg_m2` | 5,797,982 | Mars context |
| `h2o_col_min_kg_m2` | 5,797,982 | Mars context |
| `h2o_col_max_kg_m2` | 5,797,982 | Mars context |
| `h2o_col_diurnal_kg_m2` | 5,797,982 | Mars context |
| `h2o_col_seasonal_kg_m2` | 5,797,982 | Mars context |
| `wind_mean_ms` | 5,797,982 | Mars context |
| `wind_min_ms` | 5,797,982 | Mars context |
| `wind_max_ms` | 5,797,982 | Mars context |
| `wind_diurnal_ms` | 5,797,982 | Mars context |
| `wind_seasonal_ms` | 5,797,982 | Mars context |
| `sw_down_W_m2` | 5,797,982 | Mars context |
| `sw_down_min_W_m2` | 5,797,982 | Mars context |
| `sw_down_max_W_m2` | 5,797,982 | Mars context |
| `sw_down_diurnal_W_m2` | 5,797,982 | Mars context |
| `sw_down_seasonal_W_m2` | 5,797,982 | Mars context |
| `dz_hyps_m` | 5,797,982 | Mars context |
| `src_res_km` | 5,797,982 | Mars context |
| `lst_day_K` | 5,797,982 | Mars context |
| `lst_night_K` | 5,797,982 | Mars context |

#### mgd3_dunes

`layers/planet=mars/layer=mgd3_dunes/version=mgd3_dunes-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `dune_frac` | 5,757,806 | Mars context |
| `dune_type` | 40,408 | Mars context |
| `dist_dune_km` | 5,757,806 | Mars context |
| `valid_frac` | 5,797,982 | Mars context |

#### omega_ferric_bd530

`layers/planet=mars/layer=omega_ferric_bd530/version=omega_ferric_bd530-v0.1`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `ferric_absorption_index` | 5,238,853 | Mars context |
| `ferric_valid_coverage` | 5,797,982 | Mars context |

#### omega_hydrated_sites

`layers/planet=mars/layer=omega_hydrated_sites/version=omega_hydrated_sites-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `hydrated_detection_site_count` | 5,797,982 | Mars context |
| `hydrated_catalog_record_count` | 5,797,982 | Mars context |

#### robbins_craters

`layers/planet=mars/layer=robbins_craters/version=robbins_craters-v0.1`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `crater_n_50km` | 5,797,982 | Mars context |
| `crater_dens_50km` | 5,797,982 | Mars context |
| `crater_dmax_50km_km` | 5,797,982 | Mars context |
| `dist_crater_km` | 5,797,982 | Mars context |

#### sim3292_mapped_units

`layers/planet=mars/layer=sim3292_mapped_units/version=sim3292_mapped_units-v0.1`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `dominant_mapped_unit` | 5,797,982 | Mars context |
| `broad_age_class` | 5,797,982 | Mars context |
| `mapped_coverage` | 5,797,982 | Mars context |
| `mapped_unit_fraction_AHi` | 5,797,982 | Mars context |
| `mapped_unit_fraction_AHtu` | 5,797,982 | Mars context |
| `mapped_unit_fraction_AHv` | 5,797,982 | Mars context |
| `mapped_unit_fraction_ANa` | 5,797,982 | Mars context |
| `mapped_unit_fraction_Aa` | 5,797,982 | Mars context |
| `mapped_unit_fraction_Ap` | 5,797,982 | Mars context |
| `mapped_unit_fraction_Apu` | 5,797,982 | Mars context |
| `mapped_unit_fraction_Av` | 5,797,982 | Mars context |
| `mapped_unit_fraction_Ave` | 5,797,982 | Mars context |
| `mapped_unit_fraction_HNb` | 5,797,982 | Mars context |
| `mapped_unit_fraction_HNhu` | 5,797,982 | Mars context |
| `mapped_unit_fraction_HNt` | 5,797,982 | Mars context |
| `mapped_unit_fraction_Hp` | 5,797,982 | Mars context |
| `mapped_unit_fraction_Hpe` | 5,797,982 | Mars context |
| `mapped_unit_fraction_Hpu` | 5,797,982 | Mars context |
| `mapped_unit_fraction_Ht` | 5,797,982 | Mars context |
| `mapped_unit_fraction_Hto` | 5,797,982 | Mars context |
| `mapped_unit_fraction_Htu` | 5,797,982 | Mars context |
| `mapped_unit_fraction_Hve` | 5,797,982 | Mars context |
| `mapped_unit_fraction_Nhe` | 5,797,982 | Mars context |
| `mapped_unit_fraction_Nhu` | 5,797,982 | Mars context |
| `mapped_unit_fraction_Nve` | 5,797,982 | Mars context |
| `mapped_unit_fraction_eAb` | 5,797,982 | Mars context |
| `mapped_unit_fraction_eHb` | 5,797,982 | Mars context |
| `mapped_unit_fraction_eHh` | 5,797,982 | Mars context |
| `mapped_unit_fraction_eHt` | 5,797,982 | Mars context |
| `mapped_unit_fraction_eHv` | 5,797,982 | Mars context |
| `mapped_unit_fraction_eNh` | 5,797,982 | Mars context |
| `mapped_unit_fraction_eNhm` | 5,797,982 | Mars context |
| `mapped_unit_fraction_lAa` | 5,797,982 | Mars context |
| `mapped_unit_fraction_lApc` | 5,797,982 | Mars context |
| `mapped_unit_fraction_lApd` | 5,797,982 | Mars context |
| `mapped_unit_fraction_lAv` | 5,797,982 | Mars context |
| `mapped_unit_fraction_lAvf` | 5,797,982 | Mars context |
| `mapped_unit_fraction_lHb` | 5,797,982 | Mars context |
| `mapped_unit_fraction_lHl` | 5,797,982 | Mars context |
| `mapped_unit_fraction_lHt` | 5,797,982 | Mars context |
| `mapped_unit_fraction_lHv` | 5,797,982 | Mars context |
| `mapped_unit_fraction_lHvf` | 5,797,982 | Mars context |
| `mapped_unit_fraction_lNh` | 5,797,982 | Mars context |
| `mapped_unit_fraction_lNv` | 5,797,982 | Mars context |
| `mapped_unit_fraction_mAl` | 5,797,982 | Mars context |
| `mapped_unit_fraction_mNh` | 5,797,982 | Mars context |
| `mapped_unit_fraction_mNhm` | 5,797,982 | Mars context |

#### swim2

`layers/planet=mars/layer=swim2/version=swim2-v0.1`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `ice_consistency_0_1m` | 5,019,784 | Mars context |
| `ice_consistency_1_5m` | 5,019,784 | Mars context |
| `ice_consistency_gt5m` | 5,019,784 | Mars context |
| `ice_consistency` | 5,019,784 | Mars context |
| `ice_frac` | 5,019,784 | Mars context |
| `n_px` | 5,797,982 | Mars context |
| `valid_frac` | 5,797,982 | Mars context |

#### tes_albedo

`layers/planet=mars/layer=tes_albedo/version=tes_albedo-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `albedo` | 5,797,982 | Mars context |
| `src_res_km` | 5,797,982 | Mars context |

#### tes_ti

`layers/planet=mars/layer=tes_ti/version=tes_ti-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `ti_tiu_mean` | 5,790,673 | Mars context |
| `ti_tiu_std` | 5,790,673 | Mars context |
| `ti_tiu_p10` | 5,790,673 | Mars context |
| `ti_tiu_p50` | 5,790,673 | Mars context |
| `ti_tiu_p90` | 5,790,673 | Mars context |
| `ti_day_tiu_mean` | 5,790,913 | Mars context |
| `ti_interp_frac` | 5,790,673 | Mars context |
| `n_px` | 5,797,982 | Mars context |
| `valid_frac` | 5,797,982 | Mars context |

#### tes_ti / rank sidecar

`layers/planet=mars/layer=tes_ti/version=tes_ti-v0.2/extra=ti_pct`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `ti_pct` | 5,790,673 | Mars context |

#### terrain

`terrain/planet=mars/feature_version=terrain-v0.2`

| Source field | Finite values | Martwin status |
|---|---:|---|
| `n_samples_200m` | 5,797,982 | Mars context |
| `n_valid_samples_200m` | 5,797,982 | Mars context |
| `valid_frac_200m` | 5,797,982 | Mars context |
| `elev_min` | 5,797,982 | Mars context |
| `elev_max` | 5,797,982 | Mars context |
| `elev_mean` | 5,797,982 | Mars context |
| `elev_p05` | 5,797,982 | Mars context |
| `elev_p95` | 5,797,982 | Mars context |
| `elev_range` | 5,797,982 | Scored and native |
| `elev_range_robust` | 5,797,982 | Scored and native |
| `slope_mean` | 5,797,982 | Scored and native |
| `slope_median` | 5,797,982 | Scored and native |
| `slope_std` | 5,797,982 | Scored and native |
| `slope_p90` | 5,797,982 | Scored and native |
| `slope_p99` | 5,797,982 | Scored and native |
| `slope_frac_gt_2` | 5,797,982 | Scored and native |
| `slope_frac_gt_5` | 5,797,982 | Scored and native |
| `slope_frac_gt_10` | 5,797,982 | Scored and native |
| `slope_frac_gt_20` | 5,797,982 | Scored and native |
| `slope_frac_gt_30` | 5,797,982 | Scored and native |
| `roughness_detrended_std` | 5,797,982 | Scored and native |
| `local_relief_1km` | 5,797,982 | Scored and native |
| `ew_samples_averaged` | 5,797,982 | Mars context |
| `n_native_samples` | 5,797,982 | Mars context |
| `n_valid_native_samples` | 5,797,982 | Mars context |
| `sample_spacing_m` | 5,797,982 | Mars context |

### Native tables outside the prepared join

| Table | Source fields |
|---|---|
| `context/planet=earth/layer=glim_coarse/version=glim_coarse-v0.1` | `row`, `col`, `lat_center_deg`, `lon_center_deg`, `glim_class_id`, `glim_class_code` |
| `regional/planet=earth/layer=era5/version=era5-atacama-temperature-v0.2` | `region_id`, `center_lat`, `center_lon`, `grid_version`, `interp_flag`, `tsurf_mean_K`, `tsurf_min_K`, `tsurf_max_K`, `tsurf_diurnal_K`, `tsurf_seasonal_K` |
| `sites/planet=mars` | `cave_id`, `lat`, `lon`, `region_id`, `feature_type`, `feature_class`, `priority`, `comment`, `source_bundle`, `source_version`, `code_version` |
| `windows/planet=earth/feature_version=terrain-v0.3` | `grid_version`, `window_id`, `region_id`, `planet`, `band`, `column`, `offset_id`, `offset_row`, `offset_col`, `n_samples_200m`, `n_valid_samples_200m`, `valid_frac_200m`, `elev_min`, `elev_max`, `elev_mean`, `elev_p05`, `elev_p95`, `elev_range`, `elev_range_robust`, `slope_mean`, `slope_median`, `slope_std`, `slope_p90`, `slope_p99`, `slope_frac_gt_2`, `slope_frac_gt_5`, `slope_frac_gt_10`, `slope_frac_gt_20`, `slope_frac_gt_30`, `roughness_detrended_std`, `local_relief_1km`, `ew_samples_averaged`, `ns_samples_averaged`, `water_mask_frac`, `n_native_samples`, `n_valid_native_samples`, `feature_version`, `quarter_version`, `code_version`, `quarter_code_version`, `computed_at` |
| `windows/planet=mars/feature_version=terrain-v0.3` | `grid_version`, `window_id`, `region_id`, `planet`, `band`, `column`, `offset_id`, `offset_row`, `offset_col`, `n_samples_200m`, `n_valid_samples_200m`, `valid_frac_200m`, `elev_min`, `elev_max`, `elev_mean`, `elev_p05`, `elev_p95`, `elev_range`, `elev_range_robust`, `slope_mean`, `slope_median`, `slope_std`, `slope_p90`, `slope_p99`, `slope_frac_gt_2`, `slope_frac_gt_5`, `slope_frac_gt_10`, `slope_frac_gt_20`, `slope_frac_gt_30`, `roughness_detrended_std`, `local_relief_1km`, `ew_samples_averaged`, `n_native_samples`, `n_valid_native_samples`, `feature_version`, `quarter_version`, `code_version`, `quarter_code_version`, `computed_at` |

### Superseded primary schemas

| Historical table | Audited fields |
|---|---:|
| `layers/planet=earth/layer=hydrorivers/version=hydrorivers-v0.2` | 16 |
| `layers/planet=earth/layer=kh_roughness/version=kh_roughness-v0.1` | 20 |
| `layers/planet=earth/layer=soilgrids/version=soilgrids-v0.1` | 26 |
| `layers/planet=mars/layer=kh_roughness/version=kh_roughness-v0.2` | 20 |
| `layers/planet=mars/layer=mcd/version=mcd-v0.2` | 43 |
| `layers/planet=mars/layer=omega_hydrated_sites/version=omega_hydrated_sites-v0.1` | 2 |
| `layers/planet=mars/layer=tes_albedo/version=tes_albedo-v0.1` | 16 |
| `layers/planet=mars/layer=tes_ti/version=tes_ti-v0.1` | 22 |

The canonical grids and elevation-window pointers identify or locate source samples. The asset catalogs, native geology and hydrated-mineral records, release copies, and comparability reference windows sit alongside the primary tables. Their cell-aligned measurements and the limitations of any unpublished counterpart are identified in the pairing matrix above. [Full pinned Hub tree](https://huggingface.co/datasets/enzeeoai/starman/tree/228b3b804868b8a660366c1d04ea61d9c85aa07d)

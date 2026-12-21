"""Terrain representations backed by the frozen Method D inputs."""

TERRAIN_FEATURES = frozenset({
    "slope_mean", "slope_frac_gt_2", "slope_frac_gt_5", "slope_frac_gt_10",
    "slope_frac_gt_20", "slope_frac_gt_30", "local_relief_1km", "elev_range_robust",
    "roughness_detrended_std",
})

GEOMORPHON_CLASSES = ("flat", "peak", "ridge", "shoulder", "spur",
                      "slope", "hollow", "footslope", "valley", "pit")
GEOMORPHON_COLUMNS = tuple(f"geom_frac_{name}" for name in GEOMORPHON_CLASSES)
COMPARISON_COLUMNS = {"geomorphon_mix": GEOMORPHON_COLUMNS}
SLOPE_SUMMARY_INPUTS = {
    "moderate_slope_frac": ("slope_frac_gt_5", "slope_frac_gt_20"),
    "extreme_slope_contrast_deg": ("slope_p99", "slope_median"),
}
LANDFORM_ALTERNATIVES = ("geomorphon_mix", "landform_diversity", "low_position_landform_frac")

# Reviewed shared operators; source-specific proxies are deliberately excluded.
# See docs/starman-integration.md for evidence and held comparisons.
REVIEWED_COMPARISONS = TERRAIN_FEATURES | frozenset({
    "elev_range", "slope_median", "slope_std", "slope_p90", "slope_p99",
    "tri_p50", "tri_p90", "tpi_mean", "tpi_p10", "tpi_p90", "tsurf_mean_K",
    *SLOPE_SUMMARY_INPUTS, *LANDFORM_ALTERNATIVES,
})


def comparison_alternatives(header):
    """Headers that would count the same input if selected with this one."""
    if header in LANDFORM_ALTERNATIVES:
        return set(LANDFORM_ALTERNATIVES) - {header}
    if header in SLOPE_SUMMARY_INPUTS:
        return set(SLOPE_SUMMARY_INPUTS[header])
    return {summary for summary, inputs in SLOPE_SUMMARY_INPUTS.items() if header in inputs}

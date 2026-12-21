"""Load frozen terrain data and rank a reviewed list of comparison blocks."""

import json
import operator
from concurrent.futures import ThreadPoolExecutor
from functools import cached_property

import numpy as np

from .continents import CONTINENTS
from .display_catalog import metadata
from .plan import NUMERIC_TYPES
from .scoring import ACCESSIBILITY_CURVES_M, MethodDReference, fit_reference, score_candidates
from .terrain_features import COMPARISON_COLUMNS, REVIEWED_COMPARISONS


EARTH_RADIUS_KM = 6371.0088
GRID_FIELDS = {"center_lat", "center_lon"}
FILTER_OPERATIONS = {
    ">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le,
    "==": operator.eq, "!=": operator.ne,
}


class TerrainBackend:
    def __init__(self, directory=None, *, remote=None):
        self.directory = directory
        self.remote = remote

    def _load(self, name):
        if self.remote is not None:
            return self.remote.load(name)
        return np.load(self.directory / f"{name}.npy", mmap_mode="r", allow_pickle=False)

    def _exists(self, name):
        if self.remote is not None:
            return self.remote.exists(name)
        return (self.directory / name).is_file()

    def _read_json(self, name):
        if self.remote is not None:
            return self.remote.read_json(name)
        return json.loads((self.directory / name).read_text(encoding="utf-8"))

    def _has_complete_inputs(self, population, columns, shape):
        inputs = [self._load(f"{population}_{column}") for column in columns]
        if any(values.shape != shape for values in inputs):
            return False
        for start in range(0, shape[0], 100_000):
            batch = slice(start, min(start + 100_000, shape[0]))
            complete = np.ones(batch.stop - batch.start, dtype=bool)
            for values in inputs:
                complete &= np.isfinite(values[batch])
            if complete.any():
                return True
        return False

    @cached_property
    def manifest(self):
        return self._read_json("manifest.json")

    @cached_property
    def reference(self):
        tolerances = [(header, tolerance) for header, tolerance in self.manifest["tolerances"].items()
                      if header in REVIEWED_COMPARISONS]

        def fit_group(item):
            header, tolerance = item
            try:
                columns = COMPARISON_COLUMNS.get(header, (header,))
                shapes = {"earth": self.earth_ids.shape, "mars": (int(self.mars_grid[2][-1]),)}
                if not all(self._has_complete_inputs(planet, columns, shape) for planet, shape in shapes.items()):
                    return ()
                reference = {column: self._load(f"reference_{column}") for column in columns}
                if any(values.ndim != 1 or ("reference_count" in self.manifest
                           and len(values) != self.manifest["reference_count"])
                       for values in reference.values()):
                    return ()
                fit = fit_reference({column: values[:] for column, values in reference.items()},
                                    {header: dict.fromkeys(columns, tolerance)},
                                    reference_id=self.manifest["reference_id"])
                return fit.groups
            except (OSError, ValueError, TypeError):
                return ()

        if self.remote is not None and tolerances:
            self.mars_grid
            self.earth_ids
            with ThreadPoolExecutor(max_workers=8) as pool:
                groups = [group for fitted in pool.map(fit_group, tolerances) for group in fitted]
        else:
            groups = [group for fitted in map(fit_group, tolerances) for group in fitted]
        return MethodDReference(self.manifest["reference_id"], tuple(groups))

    @property
    def score_headers(self):
        return {group.name for group in self.reference.groups}

    def target_headers(self, latitude, longitude):
        row = self._target_row(latitude, longitude)[0]
        groups = self.reference.groups

        def usable(group):
            return all(np.isfinite(self._load(f"mars_{column}")[row]) for column in group.columns)

        if self.remote is not None and groups:
            with ThreadPoolExecutor(max_workers=8) as pool:
                return {group.name for group, available in zip(groups, pool.map(usable, groups)) if available}
        return {group.name for group in groups if usable(group)}

    def _target_row(self, latitude, longitude):
        edges, counts, offsets = self.mars_grid
        band = min(len(counts) - 1, int(np.searchsorted(edges, latitude, side="right")) - 1)
        longitude = (longitude + 180) % 360 - 180
        col = 0 if abs(latitude) == 90 else min(counts[band] - 1, int((longitude + 180) / 360 * counts[band]))
        return offsets[band] + col, band, col

    @cached_property
    def earth_ids(self):
        return self._load("earth_ids")

    @cached_property
    def earth_grid(self):
        return self._load("earth_edges")[:], self._load("earth_counts")[:]

    @cached_property
    def mars_grid(self):
        edges, counts = self._load("mars_edges")[:], self._load("mars_counts")[:]
        return edges, counts, np.r_[0, np.cumsum(counts)]

    @cached_property
    def filter_headers(self):
        prepared = self.manifest.get("filter_headers", [])

        def usable(header):
            try:
                values = self._load(f"filter_{header}")
            except (ValueError, OSError):
                return False
            data_type = metadata(header)["data_type"]
            kind = values.dtype.kind
            allowed_kinds = {
                "categorical": "U",
                "boolean": "biuf",
            }.get(data_type, "iuf" if data_type in NUMERIC_TYPES else "biufU")
            count = self.manifest.get("filter_counts", {}).get(header)
            if kind not in allowed_kinds or values.shape != self.earth_ids.shape:
                return False
            present = (lambda batch: batch != "") if kind == "U" else np.isfinite
            return count > 0 if count is not None else any(
                present(values[start:start + 100_000]).any() for start in range(0, len(values), 100_000)
            )

        if self.remote is not None and prepared:
            with ThreadPoolExecutor(max_workers=8) as pool:
                available = {header for header, populated in zip(prepared, pool.map(usable, prepared)) if populated}
        else:
            available = {header for header in prepared if usable(header)}
        if "slope_mean" not in prepared:
            try:
                if self._has_complete_inputs("earth", ("slope_mean",), self.earth_ids.shape):
                    available.add("slope_mean")
            except (OSError, ValueError):
                pass
        if all(self._exists(f"earth_{name}.npy") for name in ("edges", "counts")):
            available.update(GRID_FIELDS)
        return available

    @cached_property
    def filter_choices(self):
        choices = {}
        for header in sorted(self.filter_headers):
            if metadata(header)["data_type"] != "categorical":
                continue
            prepared = self.manifest.get("filter_choices", {}).get(header)
            if prepared is not None:
                choices[header] = [{"value": value, "label": value} for value in prepared]
                continue
            values = self._filter_values(header)
            unique = set()
            for start in range(0, len(values), 100_000):
                unique.update(np.unique(values[start:start + 100_000]).tolist())
            choices[header] = [{"value": value, "label": value} for value in sorted(unique - {""})]
        return choices

    @cached_property
    def continent_filter_available(self):
        provenance = self.manifest.get("continent_filter", {})
        return bool(provenance.get("source") and provenance.get("policy")
                    and self._exists("earth_continent.npy"))

    @cached_property
    def _accessibility_data(self):
        try:
            manifest = self._read_json("accessibility/manifest.json")
            if (not isinstance(manifest, dict) or manifest.get("version") != 1
                    or manifest.get("grid_revision") != self.manifest["starman_revision"]
                    or manifest.get("resources") != list(ACCESSIBILITY_CURVES_M)):
                return None
            scope = manifest.get("scope")
            if scope not in ("utah", "global"):
                return None
            shape = (len(self.earth_ids), len(ACCESSIBILITY_CURVES_M))
            distances = self._load("accessibility/distances")
            if distances.shape != shape or distances.dtype != np.float32:
                return None
            coverage, edge_flags = None, None
            if scope == "utah":
                coverage = self._load("accessibility/coverage")
                edge_flags = self._load("accessibility/edge_flags")
                if (coverage.shape != shape[:1] or coverage.dtype != np.bool_
                        or edge_flags.shape != shape or edge_flags.dtype != np.bool_):
                    return None
        except (OSError, ValueError, KeyError):
            return None
        return scope, distances, coverage, edge_flags

    @property
    def accessibility_scope(self):
        data = self._accessibility_data
        return data[0] if data is not None else None

    def _earth_coordinates(self, ids):
        edges, counts = self.earth_grid
        band, col = np.fromiter(
            (tuple(map(int, region_id.split("_")[1:])) for region_id in ids),
            dtype=np.dtype((np.int32, 2)), count=len(ids),
        ).T
        return (edges[band] + edges[band + 1]) / 2, -180 + 360 * (col + 0.5) / counts[band]

    def _filter_values(self, header):
        if header == "slope_mean" and header not in self.manifest.get("filter_headers", []):
            return self._load("earth_slope_mean")
        return self._load(f"filter_{header}")

    def _filter_mask(self, rules, continents):
        eligible = np.ones(len(self.earth_ids), dtype=bool)
        if continents is not None:
            if not self.continent_filter_available:
                raise ValueError("Continent filtering is unavailable in the prepared Earth data.")
            codes = [CONTINENTS.index(name) + 1 for name in continents]
            values = self._load("earth_continent")
            for start in range(0, len(eligible), 100_000):
                batch = slice(start, start + 100_000)
                eligible[batch] = np.isin(values[batch], codes)

        prepared = []
        for rule in rules:
            if rule.header not in self.filter_headers:
                raise ValueError(f"Filter {rule.header!r} is unavailable in the prepared Earth data.")
            data_type = metadata(rule.header)["data_type"]
            if data_type == "categorical" and rule.operator not in ("has_data", "missing"):
                choices = {entry["value"] for entry in self.filter_choices[rule.header]}
                requested = rule.value if rule.operator == "in" else [rule.value]
                if not choices.issuperset(requested):
                    raise ValueError(f"Filter {rule.header!r} has an unknown category in the prepared Earth data.")
            prepared.append((rule, data_type, None if rule.header in GRID_FIELDS else self._filter_values(rule.header)))

        for start in range(0, len(eligible), 100_000):
            batch = slice(start, start + 100_000)
            coordinates = None
            for rule, data_type, column in prepared:
                if not eligible[batch].any():
                    break
                if column is None:
                    if coordinates is None:
                        coordinates = dict(zip(("center_lat", "center_lon"), self._earth_coordinates(self.earth_ids[batch])))
                    values = coordinates[rule.header]
                else:
                    values = column[batch]
                eligible[batch] &= self._match_filter(rule, data_type, values)
        return eligible

    def _match_filter(self, rule, data_type, values):
        if values.dtype.kind == "U":
            present = values != ""
        elif data_type == "boolean":
            present = (values == 0) | (values == 1)
        else:
            present = np.isfinite(values)
        if rule.operator == "has_data":
            return present
        if rule.operator == "missing":
            return ~present
        if rule.operator == "between":
            matching = (values >= rule.value) & (values <= rule.value_max)
        elif rule.operator == "in":
            matching = np.isin(values, rule.value)
        else:
            matching = FILTER_OPERATIONS[rule.operator](values, rule.value)
        return present & matching

    def _separated_ranks(self, ids, positions, count, minimum_km):
        if count == 1 or minimum_km == 0:
            return range(min(count, len(positions)))
        if minimum_km > np.pi * EARTH_RADIUS_KM:
            return range(min(1, len(positions)))
        minimum = np.sin(minimum_km / (2 * EARTH_RADIUS_KM)) ** 2
        ranks = []
        accepted = []
        batch_size = 64 if self.remote is not None else 4096
        for start in range(0, len(positions), batch_size):
            lat_deg, lon_deg = self._earth_coordinates(ids[positions[start:start + batch_size]])
            lat, lon = np.radians(lat_deg), np.radians(lon_deg)
            cos_lat = np.cos(lat)
            available = np.ones(len(lat), dtype=bool)

            def exclude_nearby(site):
                site_lat, site_lon, site_cos_lat = site
                haversine = (np.sin((lat - site_lat) / 2) ** 2
                             + cos_lat * site_cos_lat * np.sin((lon - site_lon) / 2) ** 2)
                available[:] &= haversine >= minimum

            for site in accepted:
                exclude_nearby(site)
            for index in np.flatnonzero(available):
                if available[index]:
                    ranks.append(start + index)
                    if len(ranks) == count:
                        return ranks
                    site = (lat[index], lon[index], cos_lat[index])
                    accepted.append(site)
                    exclude_nearby(site)
        return ranks

    def native_context(self, planet, rows):
        """Return finite native values without adding them to the score."""
        result = [{} for _ in rows]
        fields = self.manifest.get("context_fields", {}).get(planet, {})

        def read(header):
            try:
                return self._load(f"context_{planet}_{header}")[rows]
            except (OSError, ValueError):
                return ()

        if self.remote is not None and fields:
            with ThreadPoolExecutor(max_workers=8) as pool:
                values_by_field = list(pool.map(read, fields))
        else:
            values_by_field = map(read, fields)
        for (header, field), values in zip(fields.items(), values_by_field):
            for item, value in zip(result, values):
                if np.isfinite(value):
                    item[header] = (field["categories"][int(value)] if "categories" in field else float(value))
        return result

    def score(self, plan, weights):
        edges, counts, offsets = self.mars_grid
        unavailable = set(weights) - self.score_headers
        if unavailable:
            raise ValueError(f"Unconfigured scoring measurements: {', '.join(sorted(unavailable))}.")
        target_row, band, col = self._target_row(plan.latitude, plan.longitude)
        mars_region_id = f"M_{band:04d}_{col:05d}"
        reference = MethodDReference(self.reference.reference_id, tuple(
            group for group in self.reference.groups if group.name in weights
        ))
        columns = [column for group in reference.groups for column in group.columns]
        target = {column: self._load(f"mars_{column}")[target_row] for column in columns}
        ids = self.earth_ids
        earth = {column: self._load(f"earth_{column}") for column in columns}
        rules = [rule for rule in plan.filters if rule.operator is not None]
        continents = plan.selected_continents
        candidate_mask = self._filter_mask(rules, continents) if rules or continents is not None else None

        accessibility = None
        if plan.accessibility is not None and plan.accessibility.weight > 0:
            data = self._accessibility_data
            if data is None:
                raise RuntimeError("Accessibility data is unavailable for the prepared Earth grid.")
            _, distances, coverage, edge_flags = data
            resource_columns = {name: index for index, name in enumerate(ACCESSIBILITY_CURVES_M)
                                if name in plan.accessibility.resources}
            accessibility = (plan.accessibility.weight,
                             {name: distances[:, index] for name, index in resource_columns.items()}, coverage)

        def select_ranks(candidate_ids, ranked_rows):
            return self._separated_ranks(
                candidate_ids, ranked_rows, plan.result_count, plan.min_separation_km
            )

        def annotate_rows(entries, rows):
            latitudes, longitudes = self._earth_coordinates(ids[rows])
            for entry, latitude, longitude in zip(entries, latitudes, longitudes):
                entry["latitude"] = float(latitude)
                entry["longitude"] = float(longitude)
            if "elev_mean" in self.filter_headers:
                for entry, elevation in zip(entries, self._filter_values("elev_mean")[rows]):
                    if np.isfinite(elevation):
                        entry["elevation_m"] = float(elevation)
            for entry, context in zip(entries, self.native_context("earth", rows)):
                entry["context"] = context
            if accessibility is not None and edge_flags is not None:
                for entry, row in zip(entries, rows):
                    entry["resource_edge_flags"] = {name: bool(edge_flags[row, index])
                                                    for name, index in resource_columns.items()}

        result = score_candidates(
            ids,
            earth,
            target,
            reference=reference,
            weights=weights,
            select_ranks=select_ranks,
            candidate_mask=candidate_mask,
            accessibility=accessibility,
            annotate_rows=annotate_rows,
        )
        result["mars_context"] = self.native_context("mars", [target_row])[0]
        result["context_metadata"] = self.manifest.get("field_metadata", {})
        result["mars_region_id"] = mars_region_id
        result["mars_location"] = {
            "latitude": float((edges[band] + edges[band + 1]) / 2),
            "longitude": float(-180 + 360 * (col + 0.5) / counts[band]),
        }
        if self._exists("mars_elev_mean.npy"):
            elevation = self._load("mars_elev_mean")[target_row]
            if np.isfinite(elevation):
                result["mars_location"]["elevation_m"] = float(elevation)
        result["data_revision"] = self.manifest["starman_revision"]
        result["filters_applied"] = [rule.model_dump(exclude_none=True) for rule in rules]
        if continents is not None:
            result["selected_continents"] = continents
        result["n_filtered_out"] = 0 if candidate_mask is None else len(ids) - int(np.count_nonzero(candidate_mask))
        result["result_count"] = plan.result_count
        result["min_separation_km"] = plan.min_separation_km
        return result

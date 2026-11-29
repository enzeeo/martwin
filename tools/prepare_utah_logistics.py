"""Build an offline Utah proximity table and map checks from OSM and Starman."""

import argparse
import csv
import hashlib
import json
import sqlite3
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib
import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import shape

matplotlib.use("Agg")
from matplotlib import pyplot as plt


GRID_REVISION = "228b3b804868b8a660366c1d04ea61d9c85aa07d"
GEOFABRIK = "https://download.geofabrik.de/north-america/us/utah/index.html"
CENSUS = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/State_County/MapServer/0"
ATTRIBUTION = "© OpenStreetMap contributors (ODbL 1.0) · Geofabrik Utah extract · U.S. Census Bureau boundary"
PROJECT = Transformer.from_crs(4326, 32612, always_xy=True).transform
ROAD_CLASSES = set(
    "motorway trunk primary secondary tertiary unclassified residential living_street service "
    "motorway_link trunk_link primary_link secondary_link tertiary_link".split()
)
ACCESS_KEYS = ("motorcar", "motor_vehicle", "vehicle", "access")
ATTRIBUTES = (
    "name", "highway", "amenity", "shop", "power", "substation", "surface", "service",
    *ACCESS_KEYS, *(f"{key}_conditional" for key in ACCESS_KEYS),
)
LABELS = {"road": "Vehicle road", "fuel": "Fuel", "grocery": "Grocery", "power": "Mapped distribution substation"}
SITES = {
    "Salt Lake City": (40.7608, -111.8910),
    "Moab": (38.5733, -109.5498),
    "West Desert": (39.55, -113.45),
    "Wendover border": (40.737, -114.031),
}
COLORS = {"fuel": "#ad4c17", "grocery": "#118072", "power": "#7b49a7"}


def ogr(*args):
    subprocess.run(["ogr2ogr", *args], check=True)


def projected_boundary(path):
    data = json.loads(path.read_text())
    geometry = (shapely.union_all([shape(feature["geometry"]) for feature in data["features"]])
                if data["type"] == "FeatureCollection" else shape(data))
    return geometry, shapely.transform(geometry, PROJECT, interleaved=False)


def parse_osm(pbf, scratch):
    config = scratch / "osm.ini"
    sections = ["[general]\nclosed_ways_are_polygons=amenity,shop,power=substation,building\n"]
    tags = ",".join(key.replace("_conditional", ":conditional") for key in ATTRIBUTES)
    for layer in ("points", "lines", "multipolygons"):
        sections.append(f"[{layer}]\nosm_id=yes\nattributes={tags}\nother_tags=no\n")
    config.write_text("\n".join(sections))
    store = scratch / "features.gpkg"
    ogr("-f", "GPKG", "-oo", f"CONFIG_FILE={config}", "-t_srs", "EPSG:32612", "-lco", "SPATIAL_INDEX=NO",
        "-where", "highway IS NOT NULL OR amenity = 'fuel' OR shop IN ('supermarket', 'grocery') "
        "OR (power = 'substation' AND substation = 'distribution')",
        store, pbf, "points", "lines", "multipolygons")

    features = {kind: [] for kind in LABELS}
    with sqlite3.connect(store) as db:
        db.row_factory = sqlite3.Row
        for layer in ("points", "lines", "multipolygons"):
            for row in db.execute(f"SELECT * FROM {layer}"):
                kind = feature_kind(layer, row)
                if kind and row["geom"]:
                    blob = row["geom"]
                    # GeoPackage prefixes WKB with an eight-byte header and an optional envelope.
                    envelope = (0, 32, 48, 48, 64)[(blob[3] >> 1) & 7]
                    geometry = shapely.from_wkb(blob[8 + envelope:])
                    if not geometry.is_empty:
                        osm_type = {"points": "node", "lines": "way", "multipolygons": "relation"}[layer]
                        osm_id = row["osm_id"]
                        if layer == "multipolygons" and row["osm_way_id"]:
                            osm_type, osm_id = "way", row["osm_way_id"]
                        features[kind].append((geometry, f"{osm_type}/{osm_id}", row["name"], row["surface"]))
    return features


def feature_kind(layer, tags):
    if layer == "lines":
        access = next((tags[key] for key in ACCESS_KEYS if tags[key]), None)
        if (tags["highway"] in ROAD_CLASSES and tags["service"] not in {"driveway", "parking_aisle", "drive-through"}
                and access in {None, "yes", "permissive", "designated"}
                and not any(tags[f"{key}_conditional"] for key in ACCESS_KEYS)):
            return "road"
    elif tags["amenity"] == "fuel":
        return "fuel"
    elif tags["shop"] in {"supermarket", "grocery"}:
        return "grocery"
    elif tags["power"] == "substation" and tags["substation"] == "distribution":
        return "power"


def read_centers(grid, state, scratch):
    west, south, east, north = state.bounds
    window = f"center_lon BETWEEN {west} AND {east} AND center_lat BETWEEN {south} AND {north}"
    subset = scratch / "centers.csv"
    ogr("-f", "CSV", "-where", window, "-select", "region_id,center_lat,center_lon", subset, grid)
    with subset.open(newline="") as stream:
        rows = [(row["region_id"], float(row["center_lat"]), float(row["center_lon"]))
                for row in csv.DictReader(stream)]
    rows.sort()
    lat, lon = np.asarray([row[1:] for row in rows]).T
    inside = shapely.covers(state, shapely.points(lon, lat))
    rows = [row for row, keep in zip(rows, inside) if keep]
    return rows, shapely.points(*PROJECT(lon[inside], lat[inside]))


def measure(points, coverage, features):
    covered = shapely.covers(coverage, points)
    edge_m = np.where(covered, shapely.distance(points, coverage.boundary), np.nan)
    measurements = {}
    for kind, items in features.items():
        geometries = [item[0] for item in items]
        indices, distance = shapely.STRtree(geometries).query_nearest(points, all_matches=False, return_distance=True)
        assert np.array_equal(indices[0], np.arange(len(points))), f"Missing nearest {kind} matches"
        measurements[kind] = (indices[1], np.where(covered, distance, np.nan))
    return covered, edge_m, measurements


def write_table(output, scratch, centers, covered, edge_m, measurements, features):
    table = scratch / "utah-proximity.csv"
    headers = ["region_id", "center_lat", "center_lon", "extract_coverage", "extract_edge_m"]
    types = ["String", "Real", "Real", "String", "Real"]
    for kind in LABELS:
        headers += [f"{kind}_m", f"{kind}_osm_ref", f"{kind}_edge_flag"]
        types += ["Real", "String", "Integer"]
    headers.append("road_surface")
    types.append("String")
    with table.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(headers)
        for i, center in enumerate(centers):
            if not covered[i]:
                writer.writerow([*center, "outside", *([None] * (len(headers) - 4))])
                continue
            row = [*center, "inside", round(edge_m[i], 2)]
            for kind, (nearest, distances) in measurements.items():
                row.extend((round(distances[i], 2), features[kind][nearest[i]][1], int(distances[i] >= edge_m[i])))
            writer.writerow([*row, features["road"][measurements["road"][0][i]][3]])
    table.with_suffix(".csvt").write_text(",".join(f'"{field_type}"' for field_type in types) + "\n")
    ogr("-f", "Parquet", "-oo", "EMPTY_STRING_AS_NULL=YES", output / "utah-proximity.parquet", table)


def maps_and_checks(output, centers, points, state, coverage, features, covered, edge_m, measurements):
    xy = shapely.get_coordinates(points) / 1000
    state_outline = shapely.get_coordinates(state.boundary) / 1000
    coverage_outline = shapely.get_coordinates(coverage.boundary) / 1000
    fig, axes = plt.subplots(2, 2, figsize=(10, 11), layout="constrained")
    for ax, (kind, (_, distance)) in zip(axes.flat, measurements.items()):
        ax.plot(*state_outline.T, color="#455660", linewidth=0.8)
        im = ax.scatter(*xy[covered].T, c=distance[covered] / 1000, s=3.5, cmap="viridis_r",
                        vmin=0, vmax=np.percentile(distance[covered], 95) / 1000, linewidths=0)
        fig.colorbar(im, ax=ax, label="Distance (km)", extend="max", shrink=0.75)
        flagged = covered & (distance >= edge_m)
        ax.scatter(*xy[flagged].T, facecolors="none", edgecolors="#8d3329", s=11, linewidths=0.55)
        ax.scatter(*xy[~covered].T, marker="x", color="#8d3329", s=13, linewidths=0.8)
        ax.set(title=LABELS[kind], aspect="equal", xticks=[], yticks=[])
    fig.suptitle("Utah field logistics · nearest mapped features", fontsize=17)
    fig.supxlabel("Rings flag possible extract-edge effects; × marks cells outside coverage.\n" + ATTRIBUTION,
                   fontsize=9)
    fig.savefig(output / "utah-overview.png", dpi=160)
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(10, 9), layout="constrained")
    road_geometry = [item[0] for item in features["road"]]
    road_tree = shapely.STRtree(road_geometry)
    checks = []
    for ax, (name, (lat, lon)) in zip(axes.flat, SITES.items()):
        i = int(np.argmin(shapely.distance(points, shapely.Point(*PROJECT(lon, lat)))))
        assert covered[i], f"Map check site outside extract: {name}"
        center = points[i]
        check = {"site": name, "region_id": centers[i][0], "latitude": centers[i][1], "longitude": centers[i][2],
                 "extract_edge_m": round(edge_m[i], 2), "nearest": {}}
        radius = max(6500, *(distances[i] for _, distances in measurements.values())) * 1.27
        x, y = center.x, center.y
        area = shapely.box(x - radius, y - radius, x + radius, y + radius)
        for j in road_tree.query(area, predicate="intersects"):
            line = shapely.get_coordinates(road_geometry[j]) / 1000
            ax.plot(*line.T, color="#adb9be", alpha=0.7, linewidth=0.5, zorder=1)
        ax.plot(*coverage_outline.T, color="#697d87", linewidth=0.9, linestyle="--", zorder=2)
        ax.scatter(*xy[i], color="#183b48", marker="+", s=110, linewidths=2, zorder=7)
        for kind, (nearest, distances) in measurements.items():
            geometry, osm_ref, feature_name, _ = features[kind][nearest[i]]
            expected = shapely.distance(center, [item[0] for item in features[kind]]).min()
            assert np.isclose(distances[i], expected), f"Index and brute-force distances differ for {name}/{kind}"
            dest_xy = shapely.get_coordinates(shapely.shortest_line(center, geometry))[-1] / 1000
            color = COLORS.get(kind, "#365761")
            ax.plot(*np.vstack((xy[i], dest_xy)).T, color=color, alpha=0.75, linewidth=1.05, zorder=3)
            ax.scatter(*dest_xy, color=color, edgecolor="white", s=36, linewidth=0.7, zorder=4)
            check["nearest"][kind] = {"meters": round(distances[i], 2), "osm_ref": osm_ref, "name": feature_name,
                                       "edge_flag": bool(distances[i] >= edge_m[i])}
        ax.set(title=f"{name} · {centers[i][0]}", aspect="equal",
               xlim=((x - radius) / 1000, (x + radius) / 1000), ylim=((y - radius) / 1000, (y + radius) / 1000),
               xlabel="UTM easting (km)", ylabel="UTM northing (km)")
        checks.append(check)
    fig.suptitle("Utah proximity · four cell checks", fontsize=17)
    fig.supxlabel("Cross = cell center · Gray = roads · Orange = fuel · Teal = grocery · Purple = substation\n"
                   "Dashed = extract boundary · Panels use different scales\n" + ATTRIBUTION, fontsize=9)
    fig.savefig(output / "utah-map-checks.png", dpi=160)
    plt.close(fig)
    return checks


def prepare(pbf, grid, state_path, coverage_path, output):
    state, projected_state = projected_boundary(state_path)
    _, coverage = projected_boundary(coverage_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(output)
    with TemporaryDirectory(prefix="utah-logistics-", dir=output.parent) as temp:
        scratch = Path(temp)
        staged = scratch / "result"
        staged.mkdir()
        centers, points = read_centers(grid, state, scratch)
        assert len({row[0] for row in centers}) == len(centers) > 0
        features = parse_osm(pbf, scratch)
        covered, edge_m, measurements = measure(points, coverage, features)
        assert covered.any()
        write_table(staged, scratch, centers, covered, edge_m, measurements, features)
        checks = maps_and_checks(staged, centers, points, projected_state, coverage, features, covered, edge_m, measurements)
        sources = {}
        for key, path in (("osm", pbf), ("grid", grid), ("state_boundary", state_path), ("extract_boundary", coverage_path)):
            with path.open("rb") as stream:
                sources[key] = {"file": path.name, "sha256": hashlib.file_digest(stream, "sha256").hexdigest()}
        sources["osm"].update(url=GEOFABRIK, license="ODbL-1.0", attribution=ATTRIBUTION)
        sources["grid"].update(repo="enzeeoai/starman", revision=GRID_REVISION, path="grid/planet=earth/latband5km-v1.parquet")
        sources["state_boundary"].update(url=CENSUS, selector="STATE='49'")
        sources["extract_boundary"].update(url="https://download.geofabrik.de/north-america/us/utah/utah.geojson")
        receipt = {
            "sources": sources,
            "measurement": "Projected straight-line distance from each Utah cell center to the nearest mapped feature, EPSG:32612, meters.",
            "scope": "Starman Earth grid cells whose centers are in Utah. Martwin scoring eligibility is unverified.",
            "edge_flag": "1 when the measured distance reaches or exceeds the nearest extract boundary. An unmapped feature beyond the extract could be closer.",
            "outside_coverage": "Rows outside the extract carry null distances, references, and flags.",
            "road_classes": sorted(ROAD_CLASSES),
            "road_policy": "Explicit restrictive or conditional motor access and driveways, parking aisles, and drive-throughs are excluded. Missing access and surface tags are unknown.",
            "grocery_policy": "shop=supermarket or shop=grocery; convenience-only stores are excluded.",
            "power_policy": "power=substation with substation=distribution. Service availability at a site requires confirmation.",
            "cell_count": len(centers), "covered_count": int(np.count_nonzero(covered)),
            "features": {kind: {"mapped_count": len(features[kind]), "median_m": round(float(np.nanmedian(distance)), 2),
                                "edge_flag_count": int(np.count_nonzero(covered & (distance >= edge_m)))}
                         for kind, (_, distance) in measurements.items()},
            "map_checks": checks,
        }
        (staged / "manifest.json").write_text(json.dumps(receipt, indent=2) + "\n")
        staged.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("pbf", "grid", "state_boundary", "extract_boundary", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    prepare(args.pbf, args.grid, args.state_boundary, args.extract_boundary, args.output)

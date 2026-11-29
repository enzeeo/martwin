# /// script
# requires-python = ">=3.11"
# dependencies = ["duckdb==1.5.0", "numpy==2.2.6", "shapely==2.1.2", "pyproj==3.7.2", "pyarrow==23.0.1", "fsspec[http]==2026.2.0"]
# ///
"""Time filtered remote GeoParquet reads and proximity calculations on HF Jobs."""

import argparse
import json
import os
import resource
import threading
import time
from pathlib import Path
from contextlib import ExitStack
from tempfile import TemporaryDirectory

import aiohttp
import duckdb
import fsspec
import numpy as np
import pyarrow as pa
import pyarrow.parquet as parquet
import shapely
from pyproj import Transformer


GRID = ("https://huggingface.co/datasets/enzeeoai/starman/resolve/"
        "228b3b804868b8a660366c1d04ea61d9c85aa07d/grid/planet%3Dearth/latband5km-v1.parquet")
LAYERCAKE = "https://data.openstreetmap.us/layercake"
POWER = "https://parquetry.geomermaids.com/gmwid/latest/power_substation.parquet"
ROAD_CLASSES = (
    "motorway", "trunk", "primary", "secondary", "tertiary", "unclassified",
    "residential", "living_street", "service", "motorway_link", "trunk_link",
    "primary_link", "secondary_link", "tertiary_link",
)
LAYERS = {
    "road": (LAYERCAKE + "/highways.parquet",
             f"highway IN {ROAD_CLASSES} AND coalesce(service, '') NOT IN "
             "('driveway', 'parking_aisle', 'drive-through') AND "
             "coalesce(nullif(motor_vehicle, ''), nullif(access, ''), 'yes') "
             "IN ('yes', 'permissive', 'designated')"),
    "fuel": (LAYERCAKE + "/pois.parquet", "amenity = 'fuel'"),
    "grocery": (LAYERCAKE + "/pois.parquet", "shop IN ('supermarket', 'grocery')"),
    "power": (POWER, "origin = 'osm' AND tags['substation'] = 'distribution'"),
}
# Each sample covers a bounded window. The Utah rectangle is an inland subset
# of the pilot, plus the named boundary sample in a separate tile.
TILES = {
    "utah-interior": (-112.2, 38.2, -109.35, 41.0),
    "wendover": (-114.20, 40.55, -113.85, 40.90),
    "west-desert": (-113.65, 39.35, -113.20, 39.75),
    "netherlands": (4.20, 51.75, 5.45, 52.55),
    "namibia": (14.70, -24.40, 16.10, -23.60),
}
SEARCH_PADDING_DEGREES = 1.5
FILTER_COLUMNS = {
    "road": ("highway", "service", "motor_vehicle", "access"),
    "fuel": ("amenity",),
    "grocery": ("shop",),
    "power": ("origin", "tags"),
}


def report(event, **fields):
    print(json.dumps({"event": event, **fields}), flush=True)


def intersecting_groups(source, bounds):
    west, south, east, north = bounds
    paths = {source.schema.column(i).path: i for i in range(source.metadata.num_columns)}
    selected = []
    for i in range(source.num_row_groups):
        group = source.metadata.row_group(i)
        stats = {key: group.column(paths[f"bbox.{key}"]).statistics
                 for key in ("xmin", "xmax", "ymin", "ymax")}
        if any(value is None or not value.has_min_max for value in stats.values()) or (
            stats["xmin"].min <= east and stats["xmax"].max >= west
            and stats["ymin"].min <= north and stats["ymax"].max >= south
        ):
            selected.append(i)
    return selected


def run(checkpoints, selected_tiles, heartbeat_seconds):
    started = time.monotonic()
    state = {"stage": "initializing", "stage_start": started, "tiles_done": 0}
    done = threading.Event()

    def heartbeat():
        while not done.wait(heartbeat_seconds):
            current = state.copy()
            now = time.monotonic()
            report("heartbeat", stage=current["stage"], stage_seconds=round(now - current["stage_start"], 1),
                   elapsed_seconds=round(now - started, 1), tiles_done=current["tiles_done"],
                   tiles_total=len(selected_tiles))

    def stage(name):
        state.update(stage=name, stage_start=time.monotonic())
        report("stage", stage=name, tiles_done=state["tiles_done"], tiles_total=len(selected_tiles))
        return state["stage_start"]

    threading.Thread(target=heartbeat, daemon=True).start()
    measured_ids = set()
    try:
        with duckdb.connect() as db, TemporaryDirectory() as scratch, ExitStack() as inputs:
            stage("load DuckDB extensions")
            db.execute("INSTALL httpfs; LOAD httpfs")
            db.execute("SET threads = 6; SET memory_limit = '8GB'; SET http_timeout = 45")
            sources = {}
            for tile in selected_tiles:
                west, south, east, north = TILES[tile]
                tile_started = stage(f"{tile}/grid")
                grid = db.execute(
                    "SELECT region_id, center_lon, center_lat FROM read_parquet(?) "
                    "WHERE center_lon BETWEEN ? AND ? AND center_lat BETWEEN ? AND ? ORDER BY region_id",
                    [GRID, west, east, south, north],
                ).fetchall()
                if not grid:
                    raise RuntimeError(f"No Starman cells in {tile}")
                report("grid", tile=tile, cells=len(grid), seconds=round(time.monotonic() - tile_started, 2))
                ids, lon, lat = zip(*grid)
                # A local azimuthal equidistant projection keeps this benchmark in meters.
                center_lon, center_lat = (west + east) / 2, (south + north) / 2
                project = Transformer.from_crs(
                    4326, f"+proj=aeqd +lat_0={center_lat} +lon_0={center_lon} +datum=WGS84",
                    always_xy=True,
                ).transform
                points = shapely.points(*project(lon, lat))
                columns = {}
                checks = {entry["region_id"]: entry for entry in checkpoints if entry["region_id"] in ids}
                for kind, (url, rule) in LAYERS.items():
                    stage_started = stage(f"{tile}/{kind}/plan range reads")
                    if url not in sources:
                        handle = inputs.enter_context(fsspec.open(
                            url, "rb", cache_type="none", client_kwargs={"timeout": aiohttp.ClientTimeout(total=60)},
                        ))
                        sources[url] = parquet.ParquetFile(handle, pre_buffer=True)
                    source = sources[url]
                    pad = SEARCH_PADDING_DEGREES
                    window = (west - pad, south - pad, east + pad, north + pad)
                    groups = intersecting_groups(source, window)
                    report("row_groups", tile=tile, layer=kind, selected=len(groups), total=source.num_row_groups)
                    stage(f"{tile}/{kind}/read {len(groups)} row groups")
                    rows = []
                    for group_batch in range(0, len(groups), 4):
                        batch = groups[group_batch:group_batch + 4]
                        table = source.read_row_groups(batch, columns=["bbox", "geometry", *FILTER_COLUMNS[kind]])
                        # The native GeoParquet geometry column stores WKB. Pass
                        # it as bytes so DuckDB returns it directly to Shapely.
                        geometry_index = table.schema.get_field_index("geometry")
                        geometry = table.column(geometry_index)
                        if isinstance(geometry.type, pa.BaseExtensionType):
                            geometry = pa.chunked_array([chunk.storage for chunk in geometry.chunks])
                        table = table.set_column(geometry_index, pa.field("geometry", pa.binary()),
                                                 geometry.cast(pa.binary())).replace_schema_metadata()
                        db.register("source_rows", table)
                        rows.extend(db.execute(
                            f"SELECT geometry FROM source_rows WHERE bbox.xmin <= ? AND bbox.xmax >= ? "
                            f"AND bbox.ymin <= ? AND bbox.ymax >= ? AND ({rule}) AND geometry IS NOT NULL",
                            [window[2], window[0], window[3], window[1]],
                        ).fetchall())
                        db.unregister("source_rows")
                        report("row_groups_read", tile=tile, layer=kind,
                               completed=group_batch + len(batch), total=len(groups), features=len(rows))
                    report("remote_read", tile=tile, layer=kind, features=len(rows),
                           seconds=round(time.monotonic() - stage_started, 2))
                    stage_started = stage(f"{tile}/{kind}/nearest distances")
                    distance = np.full(len(grid), np.nan)
                    if rows:
                        geometries = shapely.transform(
                            shapely.from_wkb([row[0] for row in rows]), project, interleaved=False,
                        )
                        index, nearest = shapely.STRtree(geometries).query_nearest(
                            points, all_matches=False, return_distance=True,
                        )
                        distance[index[0]] = nearest
                        for rid, check in checks.items():
                            row_index = ids.index(rid)
                            brute = shapely.distance(points[row_index], geometries).min()
                            if not np.isclose(brute, distance[row_index]):
                                raise RuntimeError(f"Remote index and direct search disagree for {rid}/{kind}")
                            remote_m = round(float(brute), 2)
                            pilot = check["nearest"][kind]
                            report("utah_check", site=check["site"], region_id=rid, layer=kind,
                                   pilot_m=pilot["meters"], remote_m=remote_m,
                                   delta_m=round(remote_m - pilot["meters"], 2),
                                   pilot_edge_flag=pilot["edge_flag"])
                    columns[kind] = [float(value) if np.isfinite(value) else None for value in distance]
                    report("nearest", tile=tile, layer=kind, finite=int(np.isfinite(distance).sum()),
                           seconds=round(time.monotonic() - stage_started, 2))
                stage(f"{tile}/write and verify Parquet")
                path = Path(scratch) / f"{tile}.parquet"
                db.execute("CREATE OR REPLACE TEMP TABLE result (region_id VARCHAR, road_m DOUBLE, "
                           "fuel_m DOUBLE, grocery_m DOUBLE, power_m DOUBLE)")
                db.execute("INSERT INTO result SELECT unnest(?), unnest(?), unnest(?), unnest(?), unnest(?)",
                           [list(ids), *columns.values()])
                db.execute("COPY result TO ? (FORMAT PARQUET)", [str(path)])
                count, unique = db.execute("SELECT count(*), count(DISTINCT region_id) FROM read_parquet(?)",
                                           [str(path)]).fetchone()
                if count != unique or count != len(grid):
                    raise RuntimeError(f"Output row count mismatch for {tile}")
                measured_ids.update(checks)
                state["tiles_done"] += 1
                report("tile_complete", tile=tile, cells=count, parquet_bytes=path.stat().st_size,
                       seconds=round(time.monotonic() - tile_started, 2), tiles_done=state["tiles_done"],
                       tiles_total=len(selected_tiles))
        expected = {row["region_id"] for row in checkpoints}
        if expected != measured_ids:
            raise RuntimeError(f"Missing Utah checks: {sorted(expected - measured_ids)}")
        report("benchmark_complete", tiles=state["tiles_done"], utah_cells=len(measured_ids),
               elapsed_seconds=round(time.monotonic() - started, 2),
               peak_rss_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1))
    finally:
        done.set()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checks", default=os.environ.get("MARTWIN_BENCH_CHECKS", "[]"), type=json.loads)
    parser.add_argument("--tiles", nargs="+", choices=TILES, default=list(TILES))
    parser.add_argument("--heartbeat-seconds", type=int, default=15)
    args = parser.parse_args()
    run(args.checks, args.tiles, args.heartbeat_seconds)

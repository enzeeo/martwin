# /// script
# requires-python = ">=3.11"
# dependencies = ["duckdb==1.5.0", "numpy==2.2.6", "shapely==2.1.2", "pyproj==3.7.2", "pyarrow==23.0.1", "fsspec[http]==2026.2.0"]
# ///
"""Build resumable Earth logistics shards from range-readable OSM extracts."""

import argparse
import hashlib
import json
import math
import os
import shutil
import threading
import time
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

import aiohttp
import duckdb
import fsspec
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import shapely
from pyproj import Transformer

from benchmark_remote_logistics import FILTER_COLUMNS, GRID, LAYERS, report


SOURCE_ETAGS = {
    "road": "adeb3f6b276284a74b0a2d75f2160714-5555",
    "fuel": "27e10ff1db31c31c1c7f33ab425520a0-907",
    "power": "90c2d391513a2d8c94c3756a9a350b37",
}
SEARCH_M = {"road": 50_000, "fuel": 150_000, "grocery": 150_000, "power": 150_000}
TILE_DEG = 5
SOURCES = {"road": ("road",), "fuel": ("fuel", "grocery"), "power": ("power",)}


def make_windows(west, south, east, north, reach):
    lat_pad = reach / 110_000
    low, high = max(-90, south - lat_pad), min(90, north + lat_pad)
    if low == -90 or high == 90:
        return [(-180, low, 180, high)]
    lon_pad = lat_pad / math.cos(math.radians(max(abs(low), abs(high))))
    west, east = west - lon_pad, east + lon_pad
    if east - west >= 360:
        return [(-180, low, 180, high)]
    if west < -180:
        return [(-180, low, east, high), (west + 360, low, 180, high)]
    if east > 180:
        return [(west, low, 180, high), (-180, low, east - 360, high)]
    return [(west, low, east, high)]


def overlapping(groups, windows):
    keep = np.zeros(len(groups), dtype=bool)
    for west, south, east, north in windows:
        keep |= ((groups[:, 0] <= east) & (groups[:, 1] <= north)
                 & (groups[:, 2] >= west) & (groups[:, 3] >= south))
    return np.flatnonzero(keep)


def bbox_groups(source):
    keys = ("xmin", "ymin", "xmax", "ymax")
    paths = {source.schema.column(i).path: i for i in range(source.metadata.num_columns)}
    boxes = np.tile([-180.0, -90.0, 180.0, 90.0], (source.num_row_groups, 1))
    for i in range(source.num_row_groups):
        group = source.metadata.row_group(i)
        for j, key in enumerate(keys):
            stat = group.column(paths[f"bbox.{key}"]).statistics
            if stat is not None and stat.has_min_max:
                boxes[i, j] = stat.min if j < 2 else stat.max
    return boxes


def source_table(db, source, key, group):
    kinds = SOURCES[key]
    columns = sorted({column for kind in kinds for column in FILTER_COLUMNS[kind]})
    table = source.read_row_group(group, columns=["bbox", "geometry", *columns])
    i = table.schema.get_field_index("geometry")
    geometry = table.column(i)
    if isinstance(geometry.type, pa.BaseExtensionType):
        geometry = pa.chunked_array([chunk.storage for chunk in geometry.chunks])
    table = table.set_column(i, pa.field("geometry", pa.binary()),
                             geometry.cast(pa.binary())).replace_schema_metadata()
    db.register("source_rows", table)
    queries = [f"SELECT '{kind}' AS kind, bbox, geometry FROM source_rows WHERE ({LAYERS[kind][1]})"
               " AND geometry IS NOT NULL" for kind in kinds]
    result = db.execute(" UNION ALL ".join(queries)).to_arrow_table()
    db.unregister("source_rows")
    return result


def geometry_rows(db, files, windows):
    clauses = ["(bbox.xmin <= ? AND bbox.xmax >= ? AND bbox.ymin <= ? AND bbox.ymax >= ?)"
               for _ in windows]
    args = [value for west, south, east, north in windows for value in (east, west, north, south)]
    return db.execute(
        f"SELECT kind, geometry FROM read_parquet(?) WHERE {' OR '.join(clauses)}",
        [[str(path) for path in files], *args],
    ).fetchall()


def distances(points, shapes, projection, cap):
    values = np.full(len(points), np.nan)
    if shapes:
        geometries = shapely.transform(shapely.from_wkb(shapes), projection, interleaved=False)
        indexes, nearest = shapely.STRtree(geometries).query_nearest(
            points, max_distance=cap, all_matches=False, return_distance=True,
        )
        if np.any(nearest > cap):
            raise RuntimeError("Nearest result exceeded search cap")
        values[indexes[0]] = nearest
    return pa.array(values, mask=~np.isfinite(values))


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def persist(table, local_file, out, name, tag):
    pq.write_table(table, local_file, compression="zstd")
    if pq.ParquetFile(local_file).metadata.num_rows != len(table):
        raise RuntimeError(f"Row count mismatch for {name}")
    final = out / f"{name}.parquet"
    digest = checksum(local_file)
    shutil.copyfile(local_file, final)
    if checksum(final) != digest:
        raise RuntimeError(f"Upload readback mismatch for {name}")
    receipt = {
        "shard": name, "cells": len(table), "bytes": local_file.stat().st_size,
        "sha256": digest, "source_etags": SOURCE_ETAGS, "partition": tag,
        "finite": {kind: len(table) - table[f"{kind}_m"].null_count for kind in SEARCH_M},
    }
    (out / f"{name}.json").write_text(json.dumps(receipt) + "\n")
    report("shard_uploaded", **receipt)


def process(out, west0, south0, east0, north0, partition):
    tiles = [(x, y, x + TILE_DEG, y + TILE_DEG)
             for y in range(south0, north0, TILE_DEG) for x in range(west0, east0, TILE_DEG)]
    out.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    state = {"stage": "initializing", "done": 0, "total": len(tiles), "changed": started}
    stop = threading.Event()

    def progress(stage):
        state.update(stage=stage, changed=time.monotonic())
        report("stage", partition=partition, stage=stage, complete=state["done"], total=state["total"])

    def heartbeat():
        while not stop.wait(15):
            current = state.copy()
            now = time.monotonic()
            report("heartbeat", partition=partition, stage=current["stage"], complete=current["done"],
                   total=current["total"], stage_seconds=round(now - current["changed"], 1),
                   elapsed_seconds=round(now - started, 1))

    threading.Thread(target=heartbeat, daemon=True).start()
    try:
        with duckdb.connect() as db, TemporaryDirectory() as temp, ExitStack() as inputs:
            scratch = Path(temp)
            progress("open pinned source metadata")
            sources, group_boxes = {}, {}
            for key, expected in SOURCE_ETAGS.items():
                url = LAYERS[key][0]
                fs = fsspec.filesystem("https", client_kwargs={"timeout": aiohttp.ClientTimeout(total=60)})
                handle = inputs.enter_context(fs.open(url, "rb", cache_type="none", headers={"If-Match": f'"{expected}"'}))
                sources[key] = pq.ParquetFile(handle, pre_buffer=True)
                group_boxes[key] = bbox_groups(sources[key])
            progress("read canonical grid")
            db.execute("INSTALL httpfs; LOAD httpfs; SET threads = 6; SET memory_limit = '8GB'; SET http_timeout = 45")
            db.execute(
                "CREATE TEMP TABLE centers AS SELECT region_id, center_lon, center_lat FROM read_parquet(?) "
                "WHERE center_lon >= ? AND (center_lon < ? OR (?=180 AND center_lon=180)) "
                "AND center_lat >= ? AND (center_lat < ? OR (?=90 AND center_lat=90))",
                [GRID, west0, east0, east0, south0, north0, north0],
            )
            for west, south, east, north in tiles:
                tile = f"x{west + 180:03d}-y{south + 90:03d}"
                marker = out / f"{tile}.json"
                if marker.is_file():
                    saved = json.loads(marker.read_text())
                    if saved["source_etags"] == SOURCE_ETAGS and checksum(out / f"{tile}.parquet") == saved["sha256"]:
                        state["done"] += 1
                        report("shard_resumed", shard=tile, cells=saved["cells"])
                        continue
                    raise RuntimeError(f"Existing checkpoint differs from this run: {tile}")
                progress(f"{tile}/grid")
                grid = db.execute(
                    "SELECT region_id, center_lon, center_lat FROM centers "
                    "WHERE center_lon >= ? AND (center_lon < ? OR (?=180 AND center_lon=180)) "
                    "AND center_lat >= ? AND (center_lat < ? OR (?=90 AND center_lat=90)) ORDER BY region_id",
                    [west, east, east, south, north, north],
                ).to_arrow_table()
                cols = {"region_id": grid["region_id"]}
                if len(grid):
                    lon, lat = grid["center_lon"].to_numpy(), grid["center_lat"].to_numpy()
                    project = Transformer.from_crs(
                        4326, f"+proj=aeqd +lat_0={(south + north) / 2} +lon_0={(west + east) / 2} +datum=WGS84",
                        always_xy=True,
                    ).transform
                    points = shapely.points(*project(lon, lat))
                    for source_key, kinds in SOURCES.items():
                        cap = SEARCH_M[kinds[0]]
                        windows = make_windows(west, south, east, north, cap)
                        groups = overlapping(group_boxes[source_key], windows)
                        report("read_plan", shard=tile, layer=source_key, groups=len(groups), total=len(group_boxes[source_key]))
                        paths = []
                        for index, group in enumerate(groups, start=1):
                            path = scratch / f"{source_key}-{group:04d}.parquet"
                            if not path.is_file():
                                progress(f"{tile}/{source_key}/read group {index}/{len(groups)}")
                                pq.write_table(source_table(db, sources[source_key], source_key, int(group)),
                                               path, compression="zstd")
                                report("group_cached", shard=tile, layer=source_key, group=int(group),
                                       position=index, total=len(groups))
                            paths.append(path)
                        progress(f"{tile}/{source_key}/nearest")
                        rows = geometry_rows(db, paths, windows) if paths else []
                        for kind in kinds:
                            cols[f"{kind}_m"] = distances(points, [wkb for label, wkb in rows if label == kind],
                                                          project, SEARCH_M[kind])
                        report("layer_complete", shard=tile, layer=source_key, matched_features=len(rows), cells=len(grid))
                else:
                    cols.update({f"{kind}_m": pa.array([], type=pa.float64()) for kind in SEARCH_M})
                progress(f"{tile}/upload and readback")
                persist(pa.table(cols), scratch / "result.parquet", out, tile, partition)
                state["done"] += 1
        report("partition_complete", partition=partition, shards=state["done"],
               elapsed_seconds=round(time.monotonic() - started, 2))
    finally:
        stop.set()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dependency", help="HF CLI bundles the benchmark module with this argument.")
    parser.add_argument("--bounds", required=True, help="West,south,east,north, in multiples of five degrees.")
    parser.add_argument("--output", default=os.environ.get("MARTWIN_LOGISTICS_OUTPUT", "/results/global-logistics-v0.1"))
    args = parser.parse_args()
    west, south, east, north = map(int, args.bounds.split(","))
    if (not -180 <= west < east <= 180 or not -90 <= south < north <= 90
            or any(value % TILE_DEG for value in (west, south, east, north))):
        parser.error("Invalid tile bounds.")
    process(Path(args.output), west, south, east, north, args.bounds)

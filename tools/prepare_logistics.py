"""Align verified Earth logistics distances to a prepared terrain bundle."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pyarrow.parquet as pq


RESOURCES = ("road_m", "fuel_m", "grocery_m", "power_m")


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def table_rows(path):
    schema = pq.read_schema(path)
    columns = ["region_id", *RESOURCES]
    columns.extend(name for name in ("extract_coverage", *(f"{name[:-2]}_edge_flag" for name in RESOURCES))
                   if name in schema.names)
    table = pq.read_table(path, columns=columns)
    ids = np.asarray(table["region_id"].to_pylist(), dtype=str)
    if len(np.unique(ids)) != len(ids):
        raise ValueError(f"Duplicate region_id values in {path}.")
    distances = np.column_stack([
        np.asarray(table[name].to_numpy(zero_copy_only=False), dtype=np.float64)
        for name in RESOURCES
    ])
    if np.isinf(distances).any() or (distances[np.isfinite(distances)] < 0).any():
        raise ValueError(f"Invalid distances in {path}.")
    return ids, distances, table


def prepare(bundle, source_manifest_path, source_path, output=None):
    output = output or bundle
    bundle_manifest = json.loads((bundle / "manifest.json").read_text())
    source_manifest = json.loads(source_manifest_path.read_text())
    ids = np.load(bundle / "earth_ids.npy", mmap_mode="r", allow_pickle=False)
    sorted_input = np.all(ids[1:] >= ids[:-1])
    if sorted_input:
        if np.any(ids[1:] == ids[:-1]):
            raise ValueError("Prepared earth_ids.npy contains duplicates.")
        sorted_ids, order = ids, None
    else:
        order = np.argsort(ids)
        sorted_ids = ids[order]
        if np.any(sorted_ids[1:] == sorted_ids[:-1]):
            raise ValueError("Prepared earth_ids.npy contains duplicates.")
    revision = bundle_manifest.get("starman_revision")
    if not revision:
        raise ValueError("Prepared terrain manifest has no Starman revision.")
    destination = output / "accessibility"
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(destination)
    output.mkdir(parents=True, exist_ok=True)

    scope = "utah" if "sources" in source_manifest else "global"
    source_revision = (source_manifest.get("sources", {}).get("grid", {}).get("revision")
                       if scope == "utah" else source_manifest.get("grid_revision"))
    if source_revision != revision:
        raise ValueError(f"Grid revision mismatch: {source_revision!r} != {revision!r}.")
    if scope == "global" and source_manifest.get("status") != "verified":
        raise ValueError("Global source manifest is not verified.")

    receipts = {row["shard"]: row for row in source_manifest.get("shard_receipts", [])}
    if scope == "global" and (len(receipts) != source_manifest.get("shards")
                               or sum(row["cells"] for row in receipts.values()) != source_manifest.get("cells")
                               or set(source_manifest.get("finite", {})) != {name[:-2] for name in RESOURCES}):
        raise ValueError("Global source manifest has incomplete canonical shard receipts.")

    with TemporaryDirectory(prefix="accessibility-", dir=output) as temp_name:
        temp = Path(temp_name)
        distances = np.lib.format.open_memmap(temp / "distances.npy", mode="w+", dtype=np.float32,
                                              shape=(len(ids), len(RESOURCES)))
        distances[:] = np.nan
        coverage = edge_flags = None
        if scope == "utah":
            coverage = np.lib.format.open_memmap(temp / "coverage.npy", mode="w+", dtype=np.bool_, shape=(len(ids),))
            coverage[:] = False
            edge_flags = np.lib.format.open_memmap(temp / "edge_flags.npy", mode="w+", dtype=np.bool_,
                                                   shape=(len(ids), len(RESOURCES)))
            edge_flags[:] = False

        seen = np.zeros(len(ids), dtype=bool)
        source_counts = np.zeros(len(RESOURCES), dtype=np.int64)
        caps = np.array([source_manifest["search_m"][name[:-2]] for name in RESOURCES]) if scope == "global" else None
        files = [source_path] if scope == "utah" else [source_path / f"{name}.parquet" for name in sorted(receipts)]
        counts = np.zeros(len(RESOURCES), dtype=np.int64)
        for path in files:
            if scope == "global":
                name = path.stem
                receipt = receipts.get(name)
                if receipt is None or not path.is_file():
                    raise ValueError(f"Missing global shard {name}.")
                if path.stat().st_size != receipt["bytes"] or sha256(path) != receipt["sha256"]:
                    raise ValueError(f"Global shard receipt mismatch: {name}.")
            row_ids, values, table = table_rows(path)
            if scope == "global" and len(row_ids) != receipt["cells"]:
                raise ValueError(f"Global shard row count mismatch: {name}.")
            if scope == "global":
                shard_finite = {key: int(np.isfinite(values[:, i]).sum())
                                for i, key in enumerate(RESOURCES)}
                if shard_finite != {key + "_m": value for key, value in receipt["finite"].items()}:
                    raise ValueError(f"Global shard finite counts mismatch: {name}.")
                source_counts += list(shard_finite.values())
            positions = np.searchsorted(sorted_ids, row_ids)
            matched = positions < len(ids)
            matched[matched] &= sorted_ids[positions[matched]] == row_ids[matched]
            target = positions[matched] if order is None else order[positions[matched]]
            if seen[target].any():
                raise ValueError(f"Duplicate matched region_id values in {path}.")
            seen[target] = True
            aligned = values[matched].astype(np.float32)
            if scope == "utah":
                statuses = np.asarray(table["extract_coverage"].to_pylist())
                if not np.isin(statuses, ("inside", "outside")).all():
                    raise ValueError(f"Invalid extract coverage status in {path}.")
                inside = statuses == "inside"
                coverage[target] = inside[matched]
                for i, resource in enumerate(RESOURCES):
                    flag = np.asarray(table[f"{resource[:-2]}_edge_flag"].fill_null(0).to_numpy(), dtype=bool)
                    edge_flags[target, i] = flag[matched]
                aligned[~inside[matched]] = np.nan
            elif np.isinf(values).any() or (values > caps).any():
                raise ValueError(f"Distance exceeds a search limit in {name}.")
            distances[target] = aligned
            counts += np.isfinite(aligned).sum(axis=0)

        if scope == "global" and not seen.all():
            raise ValueError(f"Global source does not cover {int((~seen).sum())} prepared Earth IDs.")
        if scope == "global" and dict(zip((name[:-2] for name in RESOURCES), source_counts.tolist())) != source_manifest["finite"]:
            raise ValueError("Global aggregate finite counts mismatch the source manifest.")
        for array in (distances, coverage, edge_flags):
            if array is not None:
                array.flush()
        del distances, coverage, edge_flags
        metadata = {
            "version": 1, "grid_revision": revision, "scope": scope, "resources": list(RESOURCES),
            "rows": len(ids), "matched_rows": int(seen.sum()),
            "finite": dict(zip(RESOURCES, counts.tolist())),
            "source_manifest": source_manifest_path.name,
            "source_manifest_sha256": sha256(source_manifest_path),
        }
        if scope == "global":
            metadata.update(search_m=source_manifest["search_m"], measurement=source_manifest["measurement"],
                           license=source_manifest.get("license"), attribution=source_manifest.get("attribution"))
        else:
            metadata.update(edge_flag=source_manifest["edge_flag"], outside_coverage=source_manifest["outside_coverage"])
        (temp / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n")
        temp.rename(destination)
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help="Prepared terrain bundle with earth_ids.npy and manifest.json")
    parser.add_argument("source_manifest", type=Path)
    parser.add_argument("source_data", type=Path, help="Utah parquet or directory containing global receipt shards")
    parser.add_argument("output", nargs="?", type=Path, help="Output bundle; defaults to bundle")
    args = parser.parse_args()
    print(json.dumps(prepare(args.bundle, args.source_manifest, args.source_data, args.output), indent=2))

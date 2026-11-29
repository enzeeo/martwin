"""Run and verify the private HF staging build for Earth logistics."""

import argparse
import json
import os
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from huggingface_hub import HfApi
from huggingface_hub.hf_api import Volume


NAMESPACE = "enzeeoai"
BUCKET = f"{NAMESPACE}/jobs-artifacts"
PREFIX = "global-logistics-v0.1"
JOB_CAP = 200
RUN_LABEL = "martwin-logistics-v0-1"
ROOT = Path(__file__).resolve().parent
ACTIVE = {"SCHEDULING", "RUNNING", "PENDING", "QUEUED"}
FAILED = {"ERROR", "CANCELED", "DELETED", "FAILED"}
GRID_ROWS = 20_403_725


def emit(event, **fields):
    print(json.dumps({"event": event, **fields}), flush=True)


def partition_name(bounds):
    return ",".join(map(str, bounds))


def smaller_partitions(bounds):
    west, south, east, north = bounds
    if east - west > 5:
        middle = west + ((east - west) // 10) * 5
        return [(west, south, middle, north), (middle, south, east, north)]
    if north - south > 5:
        return [(west, south, east, south + 5), (west, south + 5, east, north)]
    return []


def start_job(api, bounds):
    label = partition_name(bounds)
    return api.run_uv_job(
        str(ROOT / "run_global_logistics.py"),
        script_args=[str(ROOT / "benchmark_remote_logistics.py"), f"--bounds={label}"],
        name="martwin-global-logistics",
        labels={"run": RUN_LABEL, "partition": label.replace(",", "_")},
        namespace=NAMESPACE, flavor="cpu-upgrade", timeout="15m", attempts=1,
        volumes=[Volume(type="bucket", source=BUCKET, mount_path="/results", read_only=False)],
    )


def run_jobs(api, ledger, concurrency):
    if ledger.is_file():
        state = json.loads(ledger.read_text())
    else:
        state = {
            "queue": [[west, south, west + 60, south + 10]
                      for south in [*range(30, 90, 10), *range(20, -90, -10), -90]
                      for west in range(-180, 180, 60)],
            "active": {}, "finished": [], "unresolved": [],
        }

    def save():
        staging = ledger.with_suffix(".tmp")
        staging.write_text(json.dumps(state, indent=2) + "\n")
        staging.replace(ledger)

    while state["active"] or state["queue"]:
        jobs = {job.id: job for job in api.list_jobs(namespace=NAMESPACE, labels={"run": RUN_LABEL})}
        for job_id, bounds in list(state["active"].items()):
            job = jobs.get(job_id)
            if job is None:
                job = api.inspect_job(namespace=NAMESPACE, job_id=job_id)
            stage = job.status.stage
            if stage in ACTIVE:
                continue
            if stage != "COMPLETED" and stage not in FAILED:
                raise RuntimeError(f"Unexpected stage for {job_id}: {stage}")
            del state["active"][job_id]
            state["finished"].append({"id": job_id, "bounds": bounds, "stage": stage})
            if stage != "COMPLETED":
                parts = smaller_partitions(bounds)
                if parts:
                    state["queue"].extend(parts)
                else:
                    state["unresolved"].append(bounds)
                emit("job_retry_plan", id=job_id, stage=stage, bounds=bounds, retry_bounds=parts)
            save()
        while state["queue"] and len(state["active"]) < concurrency:
            if len(state["finished"]) + len(state["active"]) >= JOB_CAP:
                break
            bounds = state["queue"][0]
            job = start_job(api, bounds)
            state["queue"].pop(0)
            state["active"][job.id] = bounds
            save()
            emit("job_started", id=job.id, url=job.url, bounds=bounds)
        emit("world_progress", running=len(state["active"]), queued=len(state["queue"]),
             completed=sum(item["stage"] == "COMPLETED" for item in state["finished"]),
             failed=sum(item["stage"] != "COMPLETED" for item in state["finished"]),
             unresolved=len(state["unresolved"]), cap=JOB_CAP)
        if state["queue"] and not state["active"]:
            raise RuntimeError("HF job budget exhausted. Saved shards and ledger are ready to resume.")
        if state["active"]:
            time.sleep(20)
    if state["unresolved"]:
        raise RuntimeError(f"Some tiles did not finish: {state['unresolved']}")


def verify(api, output):
    expected = {f"x{x:03d}-y{y:03d}" for x in range(0, 360, 5) for y in range(0, 180, 5)}
    files = {Path(item.path).name: item for item in api.list_bucket_tree(BUCKET, PREFIX, recursive=True)
             if getattr(item, "size", None) is not None}
    for extension in ("json", "parquet"):
        missing = {f"{name}.{extension}" for name in expected} - files.keys()
        if missing:
            raise RuntimeError(f"Missing {len(missing)} {extension} files: {sorted(missing)[:8]}")
    receipts = []
    with TemporaryDirectory(prefix="martwin-global-receipts-") as temp:
        scratch = Path(temp)
        names = sorted(expected)
        for start in range(0, len(names), 100):
            batch = names[start:start + 100]
            api.download_bucket_files(BUCKET, [(files[f"{name}.json"], scratch / f"{name}.json")
                                                for name in batch], raise_on_missing_files=True)
            for name in batch:
                receipt = json.loads((scratch / f"{name}.json").read_text())
                if receipt["shard"] != name or receipt["bytes"] != files[f"{name}.parquet"].size:
                    raise RuntimeError(f"Bucket metadata differs for {name}")
                receipts.append(receipt)
            emit("receipt_verification", complete=len(receipts), total=len(expected))
    count = sum(receipt["cells"] for receipt in receipts)
    if count != GRID_ROWS or any(from_shard["source_etags"] != receipts[0]["source_etags"] for from_shard in receipts):
        raise RuntimeError(f"Unexpected canonical grid count or inconsistent sources: {count}")
    manifest = {
        "status": "verified", "cells": count, "shards": len(receipts), "source_etags": receipts[0]["source_etags"],
        "finite": {kind: sum(r["finite"][kind] for r in receipts) for kind in ("road", "fuel", "grocery", "power")},
        "search_m": {"road": 50000, "fuel": 150000, "grocery": 150000, "power": 150000},
        "measurement": "Straight-line projected distance to a mapped feature within the search limit. "
                       "A null represents no matched mapped feature within that limit.",
        "grid_revision": "228b3b804868b8a660366c1d04ea61d9c85aa07d",
        "license": "ODbL-1.0", "attribution": "© OpenStreetMap contributors, OpenStreetMap US Layercake, GeoMermaids GMWID",
        "shard_receipts": receipts,
    }
    output.write_text(json.dumps(manifest, indent=2) + "\n")
    api.batch_bucket_files(BUCKET, add=[(output, f"{PREFIX}/manifest.json")])
    emit("global_verified", cells=count, shards=len(receipts), finite=manifest["finite"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--concurrency", type=int, default=12)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    api = HfApi()
    run_jobs(api, args.ledger, args.concurrency)
    verify(api, args.manifest)

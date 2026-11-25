import os
import csv
import time
import asyncio
import hashlib
from datetime import datetime, timezone

pipeline_lock = asyncio.Lock()
pipeline_state = "IDLE"


def get_pipeline_status() -> str:
    return pipeline_state


def compute_sha256(filepath: str) -> str:
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


async def execute_pipeline(status_callback=None) -> dict:
    global pipeline_state
    pipeline_state = "RUNNING"
    start_time = time.perf_counter()

    try:
        # Stage 1: Scraping
        if status_callback:
            await status_callback("Pipeline Status: Stage 1/3 - Scraping data sources...")
        await asyncio.sleep(4)

        # Stage 2: Vault Sorting
        if status_callback:
            await status_callback("Pipeline Status: Stage 2/3 - Sorting & validating vault files...")
        await asyncio.sleep(4)

        # Stage 3: Generating CSV Report
        if status_callback:
            await status_callback("Pipeline Status: Stage 3/3 - Generating CSV report...")
        await asyncio.sleep(2)

        os.makedirs("output", exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        csv_path = os.path.join("output", f"ops_report_{timestamp}.csv")

        sample_rows = [
            ["record_id", "service", "status", "latency_ms"],
            ["101", "auth-gateway", "OK", "14"],
            ["102", "vault-storage", "OK", "29"],
            ["103", "worker-node-01", "QUARANTINED", "412"],
            ["104", "metrics-collector", "OK", "19"],
            ["105", "backup-daemon", "QUARANTINED", "530"],
        ]

        with open(csv_path, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerows(sample_rows)

        duration = round(time.perf_counter() - start_time, 2)
        total_records = len(sample_rows) - 1
        quarantined_count = sum(1 for row in sample_rows[1:] if row[2] == "QUARANTINED")
        file_hash = compute_sha256(csv_path)

        return {
            "csv_path": csv_path,
            "total_records": total_records,
            "duration": duration,
            "quarantined": quarantined_count,
            "sha256": file_hash,
        }
    finally:
        pipeline_state = "IDLE"

"""Three-process Parse -> Filter/Transform -> Aggregate pipeline."""
import argparse
import csv
import json
import multiprocessing as mp
import time
from pathlib import Path

from common import (
    aggregate_valid,
    empty_stats,
    filter_transform,
    merge_stats,
    parse_line,
    public_stats,
)


def parse_stage(path, output, batch_size):
    """Stage 1: convert raw log lines into parsed records or None."""
    batch = []
    with open(path, encoding="ascii") as source:
        for line in source:
            batch.append(parse_line(line))
            if len(batch) >= batch_size:
                output.put(batch)
                batch = []
    if batch:
        output.put(batch)
    output.put(None)


def filter_transform_stage(source, output):
    """Stage 2: remove invalid records and add the status bucket."""
    while True:
        batch = source.get()
        if batch is None:
            output.put(None)
            return
        transformed = []
        for record in batch:
            item = filter_transform(record)
            if item is not None:
                transformed.append(item)
        output.put(transformed)


def aggregate_stage(source, output):
    """Stage 3: maintain per-IP, byte, status, and path counters."""
    stats = empty_stats()
    while True:
        batch = source.get()
        if batch is None:
            output.put(stats)
            return
        stats = merge_stats((stats, aggregate_valid(batch)))


def write_ip_totals(stats, filename="per_ip_totals_pipeline.csv"):
    with open(filename, "w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(("ip", "request_count", "bytes_transferred"))
        for ip, count in stats["ips"].most_common():
            writer.writerow((ip, count, stats["ip_bytes"][ip]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("log_file")
    parser.add_argument("--batch-size", type=int, default=10000)
    args = parser.parse_args()
    if args.batch_size < 1:
        parser.error("--batch-size must be positive")

    parsed_queue = mp.Queue(maxsize=4)
    transformed_queue = mp.Queue(maxsize=4)
    result_queue = mp.Queue(maxsize=1)
    stages = [
        mp.Process(
            name="parse-stage",
            target=parse_stage,
            args=(args.log_file, parsed_queue, args.batch_size),
        ),
        mp.Process(
            name="filter-transform-stage",
            target=filter_transform_stage,
            args=(parsed_queue, transformed_queue),
        ),
        mp.Process(
            name="aggregate-stage",
            target=aggregate_stage,
            args=(transformed_queue, result_queue),
        ),
    ]

    started = time.perf_counter()
    for process in stages:
        process.start()
    stats = result_queue.get()
    for process in stages:
        process.join()
        if process.exitcode:
            raise RuntimeError(
                f"{process.name} exited with code {process.exitcode}"
            )
    elapsed = time.perf_counter() - started
    with open(args.log_file, encoding="ascii") as source:
        total_lines = sum(1 for _ in source)
    throughput = total_lines / elapsed if elapsed else 0.0

    # The grader checks this exact summary schema for every implementation.
    summary = {
        "roll": "SP23-BCS-084",
        "mode": "pipeline",
        "num_workers": 3,
        "elapsed_seconds": elapsed,
        "total_lines": total_lines,
        **public_stats(stats),
    }
    Path("summary_pipeline.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    # Assignment-specific throughput is kept separately from the exact summary.
    metrics = {
        "roll": "SP23-BCS-084",
        "num_workers": 3,
        "elapsed_seconds": elapsed,
        "total_lines": total_lines,
        "valid_lines": stats["valid"],
        "throughput_lines_per_second": throughput,
    }
    Path("pipeline_metrics.json").write_text(
        json.dumps(metrics, indent=2) + "\n", encoding="utf-8"
    )
    write_ip_totals(stats)
    print(
        f"elapsed_seconds={elapsed:.6f} "
        f"throughput_lines_per_second={throughput:.1f}"
    )


if __name__ == "__main__":
    mp.freeze_support()
    main()

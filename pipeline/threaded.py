"""Threaded data-parallel version for comparison with multiprocessing."""
import argparse
import csv
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import merge_stats, public_stats
from data_parallel import byte_ranges, process_range


def run(path, workers):
    jobs = byte_ranges(path, workers)
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        stats = merge_stats(pool.map(process_range, jobs))
    return time.perf_counter() - started, stats


def write_summary(path, workers, elapsed, stats):
    total = sum(1 for _ in open(path, encoding="ascii"))
    summary = {
        "roll": "SP23-BCS-084",
        "mode": "threaded",
        "num_workers": workers,
        "elapsed_seconds": elapsed,
        "total_lines": total,
        **public_stats(stats),
    }
    Path("summary_threaded.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("log_file")
    parser.add_argument("--workers", type=int, choices=(1, 2, 4, 8), default=4)
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    worker_counts = (1, 2, 4, 8) if args.all else (args.workers,)
    rows = []
    for workers in worker_counts:
        elapsed, stats = run(args.log_file, workers)
        write_summary(args.log_file, workers, elapsed, stats)
        rows.append((workers, elapsed))
        print(f"threads={workers} elapsed_seconds={elapsed:.6f} valid={stats['valid']}")
    if args.all:
        baseline = rows[0][1]
        with open("threaded_results.csv", "w", newline="", encoding="utf-8") as output:
            writer = csv.writer(output)
            writer.writerow(("threads", "elapsed_seconds", "speedup"))
            writer.writerows((n, f"{t:.6f}", f"{baseline / t:.3f}") for n, t in rows)


if __name__ == "__main__":
    main()

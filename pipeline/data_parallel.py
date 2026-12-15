"""Chunk-based multiprocessing version of the log-processing pipeline."""
import argparse
import csv
import json
import multiprocessing as mp
import os
import time
from pathlib import Path

from common import aggregate, merge_stats, parse_line, public_stats


def byte_ranges(path, workers):
    size = os.path.getsize(path)
    starts = [0]
    with open(path, "rb") as source:
        for i in range(1, workers):
            source.seek(size * i // workers)
            source.readline()
            starts.append(source.tell())
    return [
        (str(path), starts[i], starts[i + 1] if i + 1 < workers else size)
        for i in range(workers)
    ]


def process_range(args):
    filename, start, end = args
    with open(filename, "rb") as source:
        source.seek(start)
        lines = source.read(end - start).decode("ascii").splitlines()
    return aggregate(parse_line(line) for line in lines)


def run(path, workers):
    jobs = byte_ranges(path, workers)
    started = time.perf_counter()
    if workers == 1:
        parts = [process_range(jobs[0])]
    else:
        with mp.Pool(workers) as pool:
            parts = pool.map(process_range, jobs)
    return time.perf_counter() - started, merge_stats(parts)


def write_summary(path, workers, elapsed, stats):
    total = sum(1 for _ in open(path, encoding="ascii"))
    summary = {
        "roll": "SP23-BCS-084",
        "mode": "data_parallel",
        "num_workers": workers,
        "elapsed_seconds": elapsed,
        "total_lines": total,
        "valid_lines": stats["valid"],
        "status_counts": dict(stats["statuses"]),
        "top_ip": stats["ips"].most_common(1)[0][0] if stats["ips"] else None,
        "top_ip_requests": stats["ips"].most_common(1)[0][1] if stats["ips"] else 0,
    }
    Path("summary_data_parallel.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )


def write_ip_totals(stats):
    with open("per_ip_totals.csv", "w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(("ip", "request_count", "bytes_transferred"))
        for ip, count in stats["ips"].most_common():
            writer.writerow((ip, count, stats["ip_bytes"][ip]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("log_file")
    parser.add_argument("--workers", type=int, choices=(1, 2, 4, 8), default=4)
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    workers_list = (1, 2, 4, 8) if args.all else (args.workers,)
    rows = []
    final_stats = None
    for workers in workers_list:
        elapsed, final_stats = run(args.log_file, workers)
        write_summary(args.log_file, workers, elapsed, final_stats)
        rows.append((workers, elapsed))
        print(f"workers={workers} elapsed_seconds={elapsed:.6f} valid={final_stats['valid']}")
    if args.all:
        baseline = rows[0][1]
        with open("results.csv", "w", newline="", encoding="utf-8") as output:
            writer = csv.writer(output)
            writer.writerow(("workers", "elapsed_seconds", "speedup"))
            writer.writerows((n, f"{t:.6f}", f"{baseline / t:.3f}") for n, t in rows)
    write_ip_totals(final_stats)


if __name__ == "__main__":
    main()

"""Three-process Parse -> Filter/Transform -> Aggregate pipeline."""
import argparse
import json
import multiprocessing as mp
import time
from collections import Counter
from pathlib import Path

from common import parse_line


def parse_stage(path, output, batch_size):
    batch = []
    with open(path, encoding="ascii") as source:
        for line in source:
            batch.append(line)
            if len(batch) >= batch_size:
                output.put(batch)
                batch = []
    if batch:
        output.put(batch)
    output.put(None)


def transform_stage(source, output):
    while True:
        batch = source.get()
        if batch is None:
            output.put(None)
            return
        records = [parse_line(line) for line in batch]
        output.put([record for record in records if record is not None])


def aggregate_stage(source, output):
    ips, ip_bytes, statuses, paths = Counter(), Counter(), Counter(), Counter()
    valid = 0
    while True:
        batch = source.get()
        if batch is None:
            break
        for row in batch:
            ips[row["ip"]] += 1
            ip_bytes[row["ip"]] += row["bytes"]
            statuses[row["bucket"]] += 1
            paths[row["path"]] += 1
            valid += 1
    output.put({
        "ips": ips,
        "ip_bytes": ip_bytes,
        "statuses": statuses,
        "paths": paths,
        "valid": valid,
    })


def write_ip_totals(stats):
    import csv
    with open("per_ip_totals_pipeline.csv", "w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(("ip", "request_count", "bytes_transferred"))
        for ip, count in stats["ips"].most_common():
            writer.writerow((ip, count, stats["ip_bytes"][ip]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("log_file")
    parser.add_argument("--batch-size", type=int, default=10000)
    args = parser.parse_args()
    raw_queue = mp.Queue(maxsize=4)
    record_queue = mp.Queue(maxsize=4)
    result_queue = mp.Queue()
    started = time.perf_counter()
    stages = [
        mp.Process(target=parse_stage, args=(args.log_file, raw_queue, args.batch_size)),
        mp.Process(target=transform_stage, args=(raw_queue, record_queue)),
        mp.Process(target=aggregate_stage, args=(record_queue, result_queue)),
    ]
    for process in stages:
        process.start()
    stats = result_queue.get()
    for process in stages:
        process.join()
        if process.exitcode:
            raise RuntimeError(f"pipeline stage exited with code {process.exitcode}")
    elapsed = time.perf_counter() - started
    total = sum(1 for _ in open(args.log_file, encoding="ascii"))
    summary = {
        "roll": "SP23-BCS-084",
        "mode": "pipeline",
        "num_workers": 3,
        "elapsed_seconds": elapsed,
        "total_lines": total,
        "valid_lines": stats["valid"],
        "status_counts": dict(stats["statuses"]),
        "throughput_lines_per_second": total / elapsed if elapsed else 0,
    }
    Path("summary_pipeline.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    write_ip_totals(stats)
    print(
        f"elapsed_seconds={elapsed:.6f} "
        f"throughput_lines_per_second={summary['throughput_lines_per_second']:.1f}"
    )


if __name__ == "__main__":
    main()

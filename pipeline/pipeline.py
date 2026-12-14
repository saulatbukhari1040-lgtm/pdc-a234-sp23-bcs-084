"""Three-stage concurrent Parse -> Filter/Transform -> Aggregate pipeline."""
import argparse
import itertools
import json
import queue
import threading
import time
from collections import Counter
from pathlib import Path

from common import parse_line


def run_pipeline(path, batch_size=5000):
    parsed_queue = queue.Queue(maxsize=4)
    transformed_queue = queue.Queue(maxsize=4)
    result = {}
    started = time.perf_counter()

    def parse_stage():
        with open(path, encoding="ascii") as source:
            while True:
                batch = list(itertools.islice(source, batch_size))
                if not batch:
                    break
                parsed_queue.put(batch)
        parsed_queue.put(None)

    def transform_stage():
        while True:
            batch = parsed_queue.get()
            if batch is None:
                transformed_queue.put(None)
                return
            transformed_queue.put(
                [row for row in (parse_line(line) for line in batch) if row is not None]
            )

    def aggregate_stage():
        ips, statuses, paths = Counter(), Counter(), Counter()
        valid = 0
        while True:
            batch = transformed_queue.get()
            if batch is None:
                break
            for row in batch:
                ips[row["ip"]] += 1
                statuses[row["bucket"]] += 1
                paths[row["path"]] += 1
                valid += 1
        result.update(ips=ips, statuses=statuses, paths=paths, valid=valid)

    stages = [
        threading.Thread(target=parse_stage, name="parse"),
        threading.Thread(target=transform_stage, name="filter-transform"),
        threading.Thread(target=aggregate_stage, name="aggregate"),
    ]
    for stage in stages:
        stage.start()
    for stage in stages:
        stage.join()
    elapsed = time.perf_counter() - started
    return elapsed, result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("log_file")
    parser.add_argument("--batch-size", type=int, default=5000)
    args = parser.parse_args()
    elapsed, stats = run_pipeline(args.log_file, args.batch_size)
    total = sum(1 for _ in open(args.log_file, encoding="ascii"))
    summary = {
        "roll": "SP23-BCS-084", "mode": "pipeline", "num_workers": 3,
        "elapsed_seconds": elapsed,
        "throughput_lines_per_second": total / elapsed if elapsed else 0,
        "total_lines": total, "valid_lines": stats["valid"],
        "status_counts": dict(stats["statuses"])
    }
    Path("summary_pipeline.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"elapsed_seconds={elapsed:.6f} throughput_lines_per_second={summary['throughput_lines_per_second']:.1f}")


if __name__ == "__main__":
    main()

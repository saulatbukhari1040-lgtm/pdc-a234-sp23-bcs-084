"""Threaded data-parallel version for comparison with multiprocessing."""
import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import merge_stats, public_stats
from data_parallel import byte_ranges, process_range


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("log_file")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    jobs = byte_ranges(args.log_file, args.workers)
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        stats = merge_stats(pool.map(process_range, jobs))
    elapsed = time.perf_counter() - start
    total = sum(1 for _ in open(args.log_file, encoding="ascii"))
    summary = {
        "roll": "SP23-BCS-084", "mode": "threaded",
        "num_workers": args.workers, "elapsed_seconds": elapsed,
        "total_lines": total, **public_stats(stats)
    }
    Path("summary_threaded.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"workers={args.workers} elapsed_seconds={elapsed:.6f} valid={stats['valid']}")


if __name__ == "__main__":
    main()

"""Process-based local MapReduce reference benchmark for the generated access log."""
import argparse
import json
import multiprocessing as mp
import re
import statistics
import time
from collections import Counter
from pathlib import Path

PATTERN = re.compile(r'"GET (\S+) HTTP')


def map_chunk(lines):
    counts = Counter()
    for line in lines:
        match = PATTERN.search(line)
        if match:
            counts[match.group(1)] += 1
    return counts


def run_once(log_path, workers):
    started = time.perf_counter()
    lines = log_path.read_text(encoding="ascii").splitlines()
    if workers == 1:
        partials = [map_chunk(lines)]
    else:
        width = (len(lines) + workers - 1) // workers
        chunks = [lines[i:i + width] for i in range(0, len(lines), width)]
        with mp.Pool(workers) as pool:
            partials = pool.map(map_chunk, chunks)
    totals = Counter()
    for partial in partials:
        totals.update(partial)
    elapsed = time.perf_counter() - started
    return elapsed, totals


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("log_file", type=Path)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--roll", default="SP23-BCS-084")
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be positive")

    results = []
    for workers in (1, 2):
        samples, final_totals = [], None
        for _ in range(args.repeat):
            elapsed, totals = run_once(args.log_file, workers)
            samples.append(elapsed)
            final_totals = totals
        median = statistics.median(samples)
        top_path, top_count = final_totals.most_common(1)[0]
        result = {
            "roll": args.roll,
            "workers": workers,
            "elapsed_seconds": median,
            "top_path": top_path,
            "top_count": top_count,
        }
        output = Path(
            "mapreduce/local_metrics_2_workers.json"
            if workers == 2
            else "mapreduce/local_metrics_1_worker.json"
        )
        output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        results.append((workers, median, top_path, top_count, samples))
        print(json.dumps({**result, "samples_seconds": samples}, indent=2))

    baseline = results[0][1]
    with Path("mapreduce/local_results.csv").open("w", encoding="utf-8", newline="") as output:
        output.write("workers,elapsed_seconds,speedup,top_path,top_count\n")
        for workers, elapsed, top_path, top_count, _ in results:
            output.write(f"{workers},{elapsed:.6f},{baseline / elapsed:.3f},{top_path},{top_count}\n")


if __name__ == "__main__":
    mp.freeze_support()
    main()

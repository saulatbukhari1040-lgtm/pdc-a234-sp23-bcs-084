"""PySpark path-count job for a Spark Standalone or YARN cluster."""
import argparse
import json
import re
import time
from pathlib import Path

from pyspark.sql import SparkSession

PATH_PATTERN = re.compile(r'"GET (\S+) HTTP')


def paths_in_line(line):
    match = PATH_PATTERN.search(line)
    return [(match.group(1), 1)] if match else []


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input_log")
    parser.add_argument("--roll", default="SP23-BCS-084")
    parser.add_argument("--workers", type=int, required=True)
    parser.add_argument("--metrics-output", default="mapreduce_metrics.json")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be at least 1")

    spark = (
        SparkSession.builder
        .appName(f"CSC334-Path-Top20-{args.roll}")
        .getOrCreate()
    )
    context = spark.sparkContext
    started = time.perf_counter()
    top = (
        context.textFile(args.input_log, minPartitions=max(args.workers * 2, 2))
        .flatMap(paths_in_line)
        .reduceByKey(lambda left, right: left + right)
        .takeOrdered(20, key=lambda item: -item[1])
    )
    elapsed = time.perf_counter() - started
    result = {
        "roll": args.roll,
        "workers": args.workers,
        "elapsed_seconds": elapsed,
        "top_path": top[0][0] if top else None,
        "top_count": top[0][1] if top else 0,
    }
    metrics_path = Path(args.metrics_output)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2))
    spark.stop()


if __name__ == "__main__":
    main()

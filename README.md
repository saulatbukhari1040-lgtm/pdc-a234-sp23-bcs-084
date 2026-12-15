# CSC334 Parallel and Distributed Computing

**Assignment:** 3 & 4  
**Student:** Saulat Abbas Bukhari (SP23-BCS-084)

Source code and result files for the CPU pipeline, leader election, CUDA blur, cloud/edge program, and MapReduce tasks.

## Project structure

- `pipeline/` — multiprocessing data parallelism, three-process pipeline, and threaded comparison
- `election/` — XML-RPC Bully election node
- `gpu/` — CUDA kernels and per-version `kernel_metrics.json` output locations
- `cloud_edge/` — CPU log processor and timing notes
- `mapreduce/` — Hadoop Streaming mapper/reducer, PySpark job, and local reference benchmark
- `evidence/` — diagrams, charts, election log, and interface screenshots
- `results.csv`, `threaded_results.csv`, `summary_*.json`, `per_ip_totals*.csv` — Part-I output files

## Generate the inputs

```powershell
python gen_log.py SP23-BCS-084 log.txt
python gen_image.py SP23-BCS-084 image.raw
```

## Run the CPU pipeline

```powershell
python pipeline/data_parallel.py log.txt --all
python pipeline/pipeline.py log.txt
python pipeline/threaded.py log.txt --all
```

The `--all` option records timings for 1, 2, 4, and 8 workers or threads. Each implementation writes its `summary_<mode>.json` file. The stage pipeline writes `pipeline_metrics.json` for its throughput and `per_ip_totals_pipeline.csv` for per-IP request and byte totals.

## Run leader election

Start five terminals and launch one node in each, changing `--id` from 0 through 4:

```powershell
python election/node.py --id 0 --count 5 --base-port 9000 --log election_log.txt
```

## Build and run the CUDA kernels

```powershell
nvcc -O3 -std=c++17 gpu/naive.cu -o naive
nvcc -O3 -std=c++17 gpu/optimized.cu -o optimized
nvcc -O3 -std=c++17 gpu/async.cu -o async
```

Run the naive executable first to establish the baseline metric, then run the other variants. Each executable accepts an input image, output image, optional width, and optional roll. Metrics are written to `gpu/naive/kernel_metrics.json`, `gpu/optimized/kernel_metrics.json`, or `gpu/async/kernel_metrics.json`.

```powershell
./naive.exe image.raw naive.raw 4096 SP23-BCS-084
./optimized.exe image.raw optimized.raw 4096 SP23-BCS-084
./async.exe image.raw async.raw 4096 SP23-BCS-084
```

## Edge and MapReduce programs

```powershell
python cloud_edge/program.py log.txt
python mapreduce/local_benchmark.py log.txt --repeat 3
```

The local benchmark writes its results under `mapreduce/local_*` so they remain distinct from a Spark job. For Spark Standalone, start a master and the required worker processes, then submit the PySpark job. Example submissions for one and two workers:

```powershell
spark-submit --master spark://localhost:7077 --conf spark.executor.instances=1 mapreduce/spark_top20.py log.txt --workers 1 --metrics-output mapreduce_metrics_1_worker.json
spark-submit --master spark://localhost:7077 --conf spark.executor.instances=2 mapreduce/spark_top20.py log.txt --workers 2 --metrics-output mapreduce_metrics.json
```

Install/configure Apache Spark with PySpark available to `spark-submit` before running those commands. The job writes `roll`, `workers`, `elapsed_seconds`, `top_path`, and `top_count` to the selected metrics file. For Hadoop Streaming, `mapreduce/mapper.py` emits `(path, 1)` records and `mapreduce/reducer.py` sums and ranks the path counts.

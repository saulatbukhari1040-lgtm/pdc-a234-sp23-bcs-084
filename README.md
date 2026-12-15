# CSC334 Parallel and Distributed Computing

**Assignment:** 3 & 4  
**Student:** Saulat Abbas Bukhari (SP23-BCS-084)

This repository contains the source code and result files for the assignment's CPU pipeline, leader election, CUDA blur, edge program, and MapReduce tasks.

## Project structure

- `pipeline/` — multiprocessing, staged pipeline, and threading implementations
- `election/` — XML-RPC Bully election node
- `gpu/` — naive, shared-memory, and four-stream CUDA kernels
- `cloud_edge/` — CPU log-processing program and timing notes
- `mapreduce/` — Hadoop Streaming mapper and reducer, plus a local worker benchmark
- `evidence/` — diagrams, result charts, election log, and interface screenshots
- `results.csv`, `threaded_results.csv`, `summary_*.json`, `per_ip_totals*.csv` — log-processing results
- `mapreduce_metrics*.json`, `mapreduce_results.csv` — path-count benchmark results

## Requirements

Python 3.10 or later is required for the Python programs. CUDA Toolkit and a compatible NVIDIA GPU are required to compile and run the CUDA kernels. Hadoop Streaming is required to run the mapper and reducer on Hadoop.

## Generate inputs and run the CPU pipeline

```powershell
python gen_log.py SP23-BCS-084 log.txt
python pipeline/data_parallel.py log.txt --all
python pipeline/pipeline.py log.txt
python pipeline/threaded.py log.txt --all
```

The `--all` option records timings for 1, 2, 4, and 8 workers or threads. The pipeline writes per-IP request and byte totals. Each implementation writes its corresponding `summary_<mode>.json` file.

## Run leader election

Start five terminals and launch one node in each, changing `--id` from 0 through 4:

```powershell
python election/node.py --id 0 --count 5 --base-port 9000 --log election_log.txt
```

Each node appends timestamped RPC events to the log file.

## Build the CUDA kernels

```powershell
python gen_image.py SP23-BCS-084 image.raw
nvcc -O3 gpu/naive.cu -o naive
nvcc -O3 gpu/optimized.cu -o optimized
nvcc -O3 gpu/async.cu -o async
```

Each executable accepts an input raw image, an output raw image, and an optional image width.

## Run the edge program and MapReduce benchmark

```powershell
python cloud_edge/program.py log.txt
python mapreduce/local_benchmark.py log.txt --repeat 3
```

For Hadoop Streaming, `mapreduce/mapper.py` emits `(path, 1)` records and `mapreduce/reducer.py` sums and ranks the path counts.

# CSC334 Assignment 3 & 4

**Student:** SP23-BCS-084  
**Course:** Parallel and Distributed Computing

This repository contains programs for log processing, leader election, CUDA image filtering, edge/cloud execution, and MapReduce.

## Repository layout

- gen_log.py, gen_image.py: assignment input generators
- pipeline/: multiprocessing, staged pipeline, and threaded log processors
- election/node.py: XML-RPC Bully election node
- gpu/: naive, shared-memory, and streamed CUDA blur kernels
- cloud_edge/: CPU log-processing program and timing worksheet
- mapreduce/: Hadoop Streaming mapper and reducer
- results.csv, summary_*.json: pipeline timing outputs

## Requirements

Python 3.10 or later is required for Python programs. CUDA Toolkit and an NVIDIA GPU are required for GPU programs. Hadoop Streaming is required for a Hadoop job.

## Log pipeline

    python gen_log.py SP23-BCS-084 log.txt
    python pipeline/data_parallel.py log.txt --all
    python pipeline/pipeline.py log.txt
    python pipeline/threaded.py log.txt --workers 4

## Leader election

Start five terminals and run one node in each terminal, changing --id from 0 through 4:

    python election/node.py --id 0 --count 5 --base-port 9000

The nodes append RPC events to election_log.txt.

## CUDA

    nvcc -O3 gpu/naive.cu -o naive
    nvcc -O3 gpu/optimized.cu -o optimized
    nvcc -O3 gpu/async.cu -o async

Each executable accepts an input raw image, an output raw image, and an optional image width.

## CPU program and Hadoop Streaming

    python cloud_edge/program.py log.txt

The MapReduce mapper and reducer use standard input and output and can be passed to the Hadoop Streaming JAR.

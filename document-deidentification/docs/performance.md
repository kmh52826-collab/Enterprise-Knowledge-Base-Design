# Performance and Resources

Because a large share of the roughly 120,000 files were screen captures and scans, the bottleneck was OCR. The order of the work and the measured results are described below.

## Measure First

- `py-spy dump --pid` / `py-spy record --idle` were used to measure where the processes were waiting.
- A single measurement showed that 83% of the waiting time was spent on the OCR server, and within that, 82% on line recognition (rec). Only after this measurement were the targets for improvement chosen.
- GPU utilization, per-process CPU (20–30 s deltas) and committed memory were monitored together.

## Shared GPU OCR Server (ocr_server.py)

When each worker opened its own GPU sessions, the number of workers on a 12GB GPU could not be raised to 4 or more. OCR was therefore consolidated into a single server.

- It listens on `127.0.0.1` only and uses an authentication key. Nothing is transmitted externally.
- It keeps N sessions open (`_ocr_sess.txt`, 4–5) and serves requests from multiple workers.
- **Each session has a dedicated GPU thread** (work queue).
  - ONNX Runtime CUDA creates separate cuDNN/cuBLAS handles and workspaces **per thread**.
  - When each connection thread ran the sessions directly, 20 workers exceeded 12GB of VRAM. Windows (WDDM) then spilled over to system memory, and each call took 3–5 seconds.
  - After switching to dedicated threads, GPU memory dropped to 3–5GB and call time to about 0.6 seconds.
- **Line-image cache**: identical line images (md5) are not recognized again. The hit rate was about 40%.
  - Recognition batches are split by "count × maximum aspect ratio ≤ 300" (default), because very long lines mixed into one batch cause memory shortages or degrade recognition quality.
  - As a result, the time per call fell from 1.3 seconds to 0.6 seconds, and hourly throughput doubled.
- **On-disk OCR cache** (sqlite): the same image is not read again during reprocessing or re-verification at the gate. Because it contains document text, it is deleted when the work is done.
- An upper limit was set on upscaling in detection preprocessing. The RapidOCR default settings enlarged small images by factors of tens. With the limit, detection pixels fell to 1/10, and recognition of small logo text actually improved.
- If the server dies, the orchestrator restarts it on the same port within 3 seconds. Workers reconnect automatically.
- Approaches tried and abandoned:
  - FP16 conversion: detection broke and recognition became slower.
  - OpenCV OpenCL template matching: results changed (false boxes).
  - Additional CPU sessions: the server monopolized the CPU, making things slower.

## CPU-Side Bottleneck: Logo Matching

Once the GPU issues were fixed, the next bottleneck was the CPU. About 76% of CPU time went to logo matching (over 140 templates × 13 scales × 2 correlation types).

- `_disk_cache.py` wraps the logo-matching function in a **sqlite cache shared across processes**. The key consists of the pixel md5, the parameters and the fingerprint of the loaded templates.
- Because the same header logo recurs in thousands of documents, a match that had taken 1.5 seconds now takes 0.002 seconds. Tests confirmed that the cached results are identical to directly computed ones.

## Parallel Processing

- **Project parallelism**: 8–11 orchestrator workers were used.
- **Project shards**
  - If 1,000 or more files remain, `drive.py --shard k/n` splits them across n processes (default n = remaining count/350, at most 6). Files are assigned by `md5(path) % n`.
  - Each shard writes its own state and replacement-map files, which are merged at the end. If result names collide, both files are reprocessed.
  - New pseudonyms use per-shard number ranges so that they never overlap.
  - If a few large images concentrate in one shard, n is changed to a coprime value and the files are redistributed.
- **Large PDFs**: processed in parallel 40-page chunks. The system-wide concurrency limit is set by 3 lock files.
- **Final gate**: if 150 or more files need re-verification, a process pool (at most 6) is used.

## Office Automation

- Word and Excel use concurrency slots (`DEID_OFFICE_SLOTS`, 4).
- PowerPoint is a single instance. With concurrent conversions, a Quit from one side breaks the other, so a lock ensures that only one conversion runs at a time.
- Conversions run in separate processes with time limits. When a limit is exceeded, **only the Office processes launched by that conversion** are terminated. Office instances opened by the user are left untouched.
- Forcibly terminating a worker leaves COM-launched Office instances orphaned and consuming memory. Therefore, only stale instances carrying the automation flag are cleaned up.

## Memory

- The bottleneck was not physical RAM but the **commit limit** (physical memory + page file). With many shard and gate processes, the remaining commit fell to 1–2GB.
- Countermeasures:
  - Long-running shard processes accumulate large caches, so they were restarted after backing up their state.
  - An upper limit was placed on the OCR server's in-memory cache.
  - A monitoring script reduced the number of shards when commit memory ran low.

## Throughput

| Period | Throughput |
|---|---|
| Initial | About 250 files/hour (GPU 100%, CPU 15–20%) |
| After OCR server improvements | About 2× |
| Segments dominated by scanned PDFs | Much lower (OCR on every page) |

Processing all 119 projects, comprising 121,586 files, took about 3 weeks. This period includes reprocessing after rule revisions, interruptions such as blue-screen reboots, and external storage errors.

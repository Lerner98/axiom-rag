# GPU benchmark and second-start timing: method

Written on 2026-11-30, before any GPU run. The results go into
[benchmark-results.md](benchmark-results.md), and the 8b row goes into the README. If anything
below changes after a run has started, the change and its reason are recorded in the results
file next to the numbers it affects.

## What is measured

| Run | Model | How it is started | Where the result goes |
|---|---|---|---|
| A | `llama3.1:8b` | `Start-Axiom.bat` (auto mode: the one-click GPU path) | README GPU row and benchmark-results.md |
| B | `llama3.2:3b` | `setup.ps1 -Mode gpu -Model llama3.2:3b` | benchmark-results.md only, to compare like for like with the CPU row |

The CPU numbers are measured again on the current code (runs C1 and C2 below). The old CPU numbers stay in benchmark-results.md, labelled "measured before #9".

## Instrument (the same one as the CPU numbers)

- `backend/scripts/benchmark_latency.py`, unmodified, using its default `--runs 1`.
- Document: `sample-docs/northwind-remote-work-policy.md`, uploaded through the HTTP API.
- The script's five fixed questions, sent through `/chat/{id}/stream`.
- Reported exactly as the script prints them: the median time to the first words (`ttft`), the
  median time to the complete answer, and the slowest complete answer of the five.
- The complete-answer time runs until the stream closes, so it includes the answer check.

**Re-measuring CPU on the current code (added 2026-11-30, before any run).** The existing CPU
numbers were recorded before PR #9. Before that change, simple questions with a strong match
skipped the answer check. Since #9, every answer with sources is checked: deterministic checks
first, and the LLM only when the overlap is ambiguous. So that the README's CPU and GPU rows are
measured the same way, the CPU numbers are measured again on this branch's code:

| Run | Model | How it is started | Threads |
|---|---|---|---|
| C1 | `llama3.2:3b` | `setup.ps1 -Mode cpu` | all (`OLLAMA_NUM_THREAD` unset) |
| C2 | `llama3.2:3b` | `setup.ps1 -Mode cpu` | 4 (`OLLAMA_NUM_THREAD=4` in `backend/.env`) |

- The same tool, document and questions as above, on the same PC. GPU unused: `ollama ps` must
  show `100% CPU` right after each run, or the run is invalid.
- The new C1 and C2 numbers replace the CPU rows in the README. The old CPU numbers stay in
  benchmark-results.md, labelled "measured before #9".
- CPU runs don't use the GPU, so they don't wait for the GPU turn. They run only when the
  internet is up, because setup checks online sources while it starts.

## Conditions

- This PC: Intel Core Ultra 9 285K and an NVIDIA RTX 5080 (16 GB). Record the GPU name, the
  driver version (`nvidia-smi`), the Ollama version (`ollama --version`) and each model's ID
  (`ollama list`).
- GPU runs start only after the founder says it is this task's turn on the GPU. Before each run,
  record `nvidia-smi` memory use to show that no other job holds the GPU.
- The app is started through setup, which loads the model with a warm-up request, so no run
  includes loading the model from disk.

## Proof that the model ran on the GPU (required for runs A and B)

1. Before starting: `nvidia-smi --query-gpu=name,driver_version,memory.used,memory.total --format=csv`.
2. Right after the benchmark finishes, while the model is still loaded: `ollama ps` must show
   `100% GPU` in the PROCESSOR column, and the same `nvidia-smi` query must show memory use
   higher than in step 1.
3. **Pass rule:** if `ollama ps` shows anything other than `100% GPU` (for example a CPU/GPU
   split), the run is invalid. It is reported as invalid with that output, not as a GPU number.

The raw output of steps 1 and 2 and the script's full output are kept with the results.

## Second start

- **Definition:** the time from launching setup until it prints `Ready`, on a PC where
  everything is already installed (packages, web interface, model downloaded) and the Ollama
  server is not running beforehand (as after a reboot).
- **CPU:** `Start-Axiom.bat -Mode cpu`. It can run now, because it doesn't use the GPU.
- **GPU:** `Start-Axiom.bat` (auto). It runs during the GPU turn, after one auto start has
  already downloaded `llama3.1:8b`.
- Each is timed three times, and the median is reported. The Hebrew README's step 4 uses the
  slower of the two medians, rounded up to whole seconds.

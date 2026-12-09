# Benchmark Suite

This directory contains the reproducible benchmark script and CSV outputs comparing **Approach A (`FullCopyStore`)** and **Approach B (`PersistentBSTStore`)**.

## How to Run

From the `Persistent-Version-History` project root, run:

```zsh
python3 benchmarks/run_benchmarks.py
```

The script prints summary tables to the terminal and writes three CSV files into `benchmarks/results/`:

- `benchmarks/results/runtime_results.csv`
- `benchmarks/results/memory_results.csv`
- `benchmarks/results/node_sharing_results.csv`

## Benchmark Design

- **Configuration sizes:** `100`, `250`, and `500` keys.
- **Insertion orders:**
  - `shuffled`: Keys shuffled deterministically with `random.Random(42)` to produce a reasonably balanced BST.
  - `sorted`: Keys inserted in ascending alphabetical order, producing a skewed (unbalanced) BST where height $h = n - 1$.
- **Timing methodology:**
  - `5` warm-up batches (discarded) followed by `10` measurement batches.
  - Each batch executes `100` operations for `create_version` and `500` operations for all other operations, producing a measurable total batch duration.
  - Each batch starts from a fresh equivalent store state (outside the timed region) so version stores do not grow unboundedly across unrelated batches or operations.
  - Per-operation time is computed as `total_batch_time / ops_per_batch`, and `statistics.median` across the `10` measurement batches is reported in microseconds (`us`).

## What Each Measurement Means

1. **Runtime (`runtime_results.csv`):**  
   Uses `time.perf_counter()` with batched execution and warm-up (setup kept outside the timed region) to measure seven operations separately: `create_version`, `update_existing`, `insert_new`, `branch_no_update`, `branch_with_update`, `read_existing`, and `retrieve_all`.
2. **Memory (`memory_results.csv`):**  
   Uses Python's `tracemalloc` module after `gc.collect()` to trace memory while creating 1 initial version followed by 100 updates from version `0` (`101` retained versions total). Reports both current retained memory and peak traced memory in KiB.  
   *Note:* These are **Python traced-memory measurements** (heap allocations tracked by `tracemalloc`), not total operating-system process memory (RSS).
3. **New BST Nodes (`node_sharing_results.csv`):**  
   Uses Python object identity (`id(node)`) without modifying `src/persistent_bst.py` to count nodes reachable from the updated root that were not present in the source root. For an update, this equals the copied search path (at most $h + 1$ nodes). For a branch without an update, `0` new nodes are created. This measures newly allocated nodes for one operation, not total nodes retained across all historical versions.

## Benchmark Environment

- **Python Version (logged at runtime):** `Python 3.13.14`
- **Host Environment (retrospectively recorded on the same machine during the same session, 2026-12-09):**
  - **Operating System:** `macOS 27.2.1` (Build `26B131`)
  - **Architecture:** `arm64`
  - **Processor:** `Apple M5`
  - **Installed Memory:** `16 GiB` (`17,179,869,184` bytes)
  - *Note:* `run_benchmarks.py` prints the Python version during execution, whereas OS, CPU, and RAM details were recorded retrospectively on the same host and are not stored in the CSV files.

## Important Notes and Limitations

- **Constant-factor differences:** Python's `dict` and `dict.copy()` are implemented in optimized C, whereas `PersistentBSTStore` traverses and allocates frozen dataclass nodes in Python. Consequently, measured runtime for smaller configurations or skewed trees may favour `FullCopyStore` even where asymptotic complexity differs.
- **Machine and run variance:** Absolute timings depend on CPU speed, background load, OS scheduling, and Python interpreter version.
- **Unbalanced BST:** Approach B intentionally uses an ordinary unbalanced BST; sorted insertions result in $O(n)$ tree height, bounded below Python's recursion limit (`1000`) by capping configuration size at `500`.

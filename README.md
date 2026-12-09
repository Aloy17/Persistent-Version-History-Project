# Persistent Version History

**Subject:** Data Structures and Algorithms (MCA Semester I)  
**Case Study:** 28  
**Topic:** Persistent Data Structures  
**Language:** Python 3.13  

## Problem Statement

A configuration tool must keep earlier versions accessible after updates while allowing users to branch from an old version. This project demonstrates how persistent data structures preserve previous versions without copying the entire structure after every update.

## Project Objectives

1. Implement a **Full-Copy Baseline** using Python dictionaries.
2. Implement a **Persistent Binary Search Tree (BST)** using immutable nodes and path copying.
3. Support version creation, key updates, key reads, full version retrieval, and branching from any previous version.
4. Verify correctness using automated tests, invariants, and a reference oracle.
5. Benchmark runtime, memory consumption, and operation counts across multiple configuration sizes and workloads.

## Planned Approaches

- **Approach A — Full-Copy Baseline (`src/full_copy.py`):** Stores each version as an independent Python `dict`, copying all entries whenever an update or branch creates a new version.
- **Approach B — Path-Copying Persistent BST (`src/persistent_bst.py`):** Stores each version as an immutable BST root, creating new nodes only along the modified search path and safely sharing unchanged subtrees across versions.

## Project Structure

```text
Persistent-Version-History/
│
├── src/
│   ├── full_copy.py          # Approach A: Full-copy baseline implementation
│   └── persistent_bst.py     # Approach B: Persistent BST using path copying
├── tests/
│   ├── test_full_copy.py          # Pytest unit tests for FullCopyStore
│   ├── test_persistent_bst.py     # Pytest unit and sharing tests for PersistentBSTStore
│   └── test_cross_verification.py # Oracle cross-verification, randomized, and edge-case tests
├── benchmarks/
│   ├── README.md                 # Benchmark methodology and notes
│   ├── run_benchmarks.py         # Reproducible runtime, memory, and node-sharing benchmarks
│   ├── plot_results.py           # Generates matplotlib comparison graphs from CSVs
│   └── results/
│       ├── runtime_results.csv
│       ├── memory_results.csv
│       ├── node_sharing_results.csv
│       └── plots/
│           ├── update_runtime_comparison.png
│           ├── read_runtime_comparison.png
│           ├── memory_comparison.png
│           └── node_sharing_comparison.png
├── docs/
│   ├── algorithm_design.md           # Formal problem definition, invariants, pseudocode, and complexity
│   ├── benchmark_analysis.md         # Complete benchmark analysis report (Markdown)
│   └── benchmark_analysis_report.pdf # Formatted 6-page PDF report with embedded graphs
│
├── README.md
├── requirements.txt
└── .gitignore
```

## How the Persistent BST Works

- **Persistent Binary Search Tree (`PersistentBSTStore`):** Each version is represented by a root `Node` in a Binary Search Tree ordered by string keys. An empty version has a root of `None`. Because this is an ordinary (unbalanced) BST, lookup and update take $O(h)$ time where $h$ is the tree height (which can be as large as $n$ if keys are inserted in sorted order).
- **Path Copying:** When a key is inserted or updated from an existing version, only the nodes along the root-to-target search path are newly created. Every untouched child subtree is reused directly from the previous version.
- **Immutable Nodes:** Each `Node` is defined with `@dataclass(frozen=True)`, preventing any in-place modification after creation. This guarantees that sharing subtrees across versions and branches is completely safe.

## Running the Tests

From inside the `Persistent-Version-History` directory:

Run all tests:

```zsh
python3 -m pytest -v
```

Run only the Persistent BST tests:

```zsh
python3 -m pytest -v tests/test_persistent_bst.py
```

Run only the cross-verification tests:

```zsh
python3 -m pytest -v tests/test_cross_verification.py
```

## Running the Benchmarks

From inside the `Persistent-Version-History` directory, run:

```zsh
python3 benchmarks/run_benchmarks.py
```

This generates CSV results in:

- `benchmarks/results/runtime_results.csv`
- `benchmarks/results/memory_results.csv`
- `benchmarks/results/node_sharing_results.csv`

Generate the four comparison graphs from the CSV files:

```zsh
python3 benchmarks/plot_results.py
```

Graphs are saved to `benchmarks/results/plots/`, and the analysis report is available at `docs/benchmark_analysis.md` and `docs/benchmark_analysis_report.pdf`.

## Current Development Status

- **Step 1:** Algorithm design — completed (`docs/algorithm_design.md`).
- **Step 2:** Full-copy baseline — completed (`src/full_copy.py`, `tests/test_full_copy.py`).
- **Step 3:** Persistent BST — completed (`src/persistent_bst.py`, `tests/test_persistent_bst.py`).
- **Step 4:** Comprehensive correctness verification — completed (`tests/test_cross_verification.py`).
- **Step 5:** Benchmarking and performance measurement — completed (`benchmarks/run_benchmarks.py`, `benchmarks/results/*.csv`).
- **Step 6:** Benchmark analysis report and graphs — completed (`benchmarks/plot_results.py`, `docs/benchmark_analysis.md`, `docs/benchmark_analysis_report.pdf`).
- **Pending:** Four-slide presentation and final submission preparation are **not yet complete**.

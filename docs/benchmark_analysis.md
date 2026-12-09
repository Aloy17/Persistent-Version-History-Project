# Benchmark Analysis Report: Persistent Version History

**Subject:** Data Structures and Algorithms (MCA Semester I)  
**Case Study:** 28 — Persistent Version History  
**Topic:** Persistent Data Structures (Full-Copy Baseline vs. Path-Copying Persistent BST)  
**Language:** Python 3.13.14  

---

## 1. Introduction and Problem Definition

Configuration management tools, build systems, and server platforms frequently update key-value settings such as hostnames, ports, timeouts, and feature flags. When an update introduces an error, administrators must be able to inspect or roll back to earlier versions. Equally important, engineers often need to branch from an older stable version to test a variant without disturbing other branches or the main version history.

A naive approach copies the entire configuration whenever a change occurs. While simple, full copying duplicates every unchanged key-value pair on every update. **Persistent data structures** solve this problem by keeping all historical versions accessible while sharing unchanged data safely across versions.

### Project Objectives

1. Implement **Approach A (`FullCopyStore`)** as a dictionary-copying baseline.
2. Implement **Approach B (`PersistentBSTStore`)** manually using an immutable Binary Search Tree (BST) with path copying.
3. Verify correctness and persistence invariants across both implementations using automated tests and a reference oracle.
4. Measure and compare runtime, traced memory consumption, and structural sharing across multiple configuration sizes and key insertion orders.

---

## 2. Algorithms Compared

### 2.1 Approach A — Full-Copy Dictionary (`FullCopyStore`)

Each version ID (`0, 1, 2, ...`) maps to an independent Python `dict`. On every `update` or `branch`, the store calls `dict.copy()` to duplicate all entries, applies the change to the copy, and saves it under a new version ID. Because no memory is shared between versions, historical versions are naturally isolated.

```text
FUNCTION update(versions, version_id, key, value):
    base_dict = versions[version_id]
    new_dict = shallow_copy(base_dict)
    new_dict[key] = value
    new_id = next_version_id()
    versions[new_id] = new_dict
    RETURN new_id
```

### 2.2 Approach B — Persistent BST with Path Copying (`PersistentBSTStore`)

Each version ID maps to the root `Node` of an ordinary Binary Search Tree ordered by string keys. Every `Node` is immutable (`@dataclass(frozen=True)`) with fields `(key, value, left, right)`.

When `update` modifies or inserts a key, `_update_node` traverses from the root to the target position and allocates **new `Node` objects only along the visited search path**. For each newly allocated parent node, the child pointer that was *not* modified points directly to the existing child node from the previous version. Because nodes are immutable, **structural sharing** is completely safe: no later update or branch can ever mutate a shared subtree. A `branch` without an immediate key update simply stores the exact same root reference under a new version ID.

```text
FUNCTION update_node(node, key, value):
    IF node is None:
        RETURN new Node(key, value, None, None)
    IF key == node.key:
        RETURN new Node(key, value, node.left, node.right)
    IF key < node.key:
        RETURN new Node(node.key, node.value,
                        update_node(node.left, key, value), node.right)
    RETURN new Node(node.key, node.value,
                    node.left, update_node(node.right, key, value))
```

---

## 3. Theoretical Complexity Analysis

Let $n$ be the number of keys in a version, $h$ be the height of that version's BST (measured in edges, so a single node has $h = 0$), and $k$ be the number of initial entries inserted one by one during `create_version`.

| Operation | Approach A (`FullCopyStore`) | Approach B (`PersistentBSTStore`) |
| :--- | :--- | :--- |
| `create_version` ($k$ keys) | $O(k)$ time, $O(k)$ space | $O(k \cdot h)$ time upper bound ($O(k \log k)$ typical, $O(k^2)$ worst-case skewed) |
| `update` / `insert` | $O(n)$ time, $O(n)$ space | $O(h)$ time, $O(h)$ space (at most $h + 1$ new nodes) |
| `branch` (no update) | $O(n)$ time, $O(n)$ space | $O(1)$ time, $O(1)$ space (0 new nodes) |
| `branch` (with update) | $O(n)$ time, $O(n)$ space | $O(h)$ time, $O(h)$ space |
| `read` | $O(1)$ average time, $O(1)$ space | $O(h)$ time, $O(1)$ space (iterative) |
| `retrieve` | $O(n)$ time, $O(n)$ space | $O(n)$ time, $O(n)$ space (in-order traversal) |

Because `PersistentBSTStore` uses an ordinary unbalanced BST, its performance depends directly on tree height $h$. We do **not** assume $O(\log n)$ unconditionally: when $n$ keys are inserted in sorted order, the tree degenerates into a single chain with worst-case height $h = n - 1$, making `read` and `update` $O(n)$ and sequential initial construction $O(n^2)$.

---

## 4. Experimental Methodology

All benchmarks were executed on **Python 3.13.14** (recorded directly in the benchmark run output) using `benchmarks/run_benchmarks.py` across three configuration sizes (**100**, **250**, and **500** keys) and two key insertion orders:

### Benchmark Environment

- **Python Version (logged at runtime):** `Python 3.13.14`
- **Host Environment (retrospectively recorded on the same machine during the same session, 2026-12-09):**
  - **Operating System:** `macOS 27.2.1` (Build `26B131`)
  - **Architecture:** `arm64`
  - **Processor:** `Apple M5`
  - **Installed Memory:** `16 GiB` (`17,179,869,184` bytes)
  - *Limitation:* `run_benchmarks.py` logged only the Python version directly at runtime; OS, CPU, and RAM details were inspected retrospectively on the same host rather than recorded inside the CSV files.

- **Deterministic shuffled order (`shuffled`):** Keys shuffled using `random.Random(42)`. This is not guaranteed balanced in general, but for this experiment's key set it produced compact trees of height 10, 15, and 16.
- **Sorted order (`sorted`):** Keys inserted in ascending alphabetical order, intentionally producing maximally skewed trees ($h = n - 1$).

### Timing, Memory, and Node-Sharing Protocols

- **Runtime (`runtime_results.csv`):** Measured with `time.perf_counter()`. Each operation ran **5 warm-up batches** (discarded) followed by **10 measurement batches**. Each batch executed **100 operations** for `create_version` and **500 operations** for all other operations, producing a measurable batch duration from which average time per operation was computed. The **median across the 10 measurement batches** is reported in microseconds ($\mu\text{s}$). Each runtime batch started from a fresh store prepared outside the timed region so version stores did not grow unboundedly across batches, while operations within a batch branched/updated from the same initial version `v0`.
- **Memory (`memory_results.csv`):** Measured with Python's `tracemalloc` after `gc.collect()`. Each approach created 1 initial version followed by 100 updates from `v0`, retaining **101 versions** total. Both current retained memory and peak traced memory are reported in KiB. Note that `tracemalloc` measures **Python traced heap allocations**, not total operating-system process RSS.
- **Node Sharing (`node_sharing_results.csv`):** Without modifying `src/persistent_bst.py`, reachable `id(node)` sets were collected from the source and result roots to count newly allocated nodes (`len(result_ids - source_ids)`), tree height $h$, and the theoretical upper bound $h + 1$.

---

## 5. Results and Graphs

### 5.1 Runtime Results

| Size & Order | Approach | `create_version` ($\mu\text{s}$) | `update_existing` ($\mu\text{s}$) | `branch_no_update` ($\mu\text{s}$) | `read_existing` ($\mu\text{s}$) | `retrieve_all` ($\mu\text{s}$) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| 100 shuffled | `FullCopyStore` | 0.188 | 0.230 | 0.200 | 0.054 | 0.195 |
| 100 shuffled | `PersistentBSTStore` | 210.753 | 1.214 | 0.082 | 0.138 | 4.749 |
| 100 sorted | `FullCopyStore` | 0.162 | 0.194 | 0.188 | 0.055 | 0.204 |
| 100 sorted | `PersistentBSTStore` | 1357.999 | 15.287 | 0.086 | 1.141 | 4.762 |
| 250 shuffled | `FullCopyStore` | 0.265 | 0.301 | 0.311 | 0.062 | 0.398 |
| 250 shuffled | `PersistentBSTStore` | 685.353 | 2.455 | 0.088 | 0.250 | 12.421 |
| 250 sorted | `FullCopyStore` | 0.268 | 0.302 | 0.314 | 0.062 | 0.441 |
| 250 sorted | `PersistentBSTStore` | 8747.017 | 38.886 | 0.086 | 2.953 | 11.798 |
| 500 shuffled | `FullCopyStore` | 0.452 | 0.518 | 0.483 | 0.058 | 0.714 |
| 500 shuffled | `PersistentBSTStore` | 1536.887 | 2.492 | 0.084 | 0.232 | 26.212 |
| 500 sorted | `FullCopyStore` | 0.458 | 0.489 | 0.482 | 0.057 | 0.682 |
| 500 sorted | `PersistentBSTStore` | 36347.113 | 82.404 | 0.091 | 5.458 | 24.556 |

![Runtime Comparison for update_existing](../benchmarks/results/plots/update_runtime_comparison.png)

![Runtime Comparison for read_existing](../benchmarks/results/plots/read_runtime_comparison.png)

**Key Runtime Observations:**

1. **Constant-Factor Effect (C vs. Python):** At 500 shuffled keys, `FullCopyStore` completes `update_existing` in **0.518 µs**, whereas `PersistentBSTStore` takes **2.492 µs** even though the BST only copies 8 nodes. This happens because `dict.copy()` is implemented in optimized C as a contiguous memory copy, whereas `PersistentBSTStore` executes recursive Python method calls and instantiates frozen `@dataclass` objects.
2. **Impact of Tree Skew:** At 500 sorted keys, `PersistentBSTStore` `update_existing` jumps to **82.404 µs** (and `read_existing` jumps from **0.232 µs** to **5.458 µs**) because the BST height grows to **499**, forcing 251 recursive frames and node allocations.
3. **O(1) No-Update Branching:** `PersistentBSTStore` `branch_no_update` remains flat at **0.082–0.091 µs** across every size and order—faster than `FullCopyStore` (`0.188–0.483 µs`), which still must copy the entire dictionary.
4. **Expensive Initial Construction:** `PersistentBSTStore` `create_version` takes **1,536.887 µs** (500 shuffled) and **36,347.113 µs** (500 sorted) because it inserts all $k$ keys sequentially via `_update_node`, exhibiting $O(k \log k)$ vs. $O(k^2)$ growth.

### 5.2 Memory and Structural Sharing Results

| Size & Order | `FullCopyStore` Current (KiB) | `PersistentBSTStore` Current (KiB) | BST Height ($h$) | New Nodes (`update_existing`) | New Nodes (`branch_no_update`) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| 100 shuffled | 337.885 | 60.830 | 10 | 4 | 0 |
| 100 sorted | 337.885 | 538.174 | 99 | 51 | 0 |
| 250 shuffled | 658.244 | 116.689 | 15 | 8 | 0 |
| 250 sorted | 658.244 | 1315.127 | 249 | 126 | 0 |
| 500 shuffled | 1297.385 | 142.080 | 16 | 8 | 0 |
| 500 sorted | 1297.385 | 2610.049 | 499 | 251 | 0 |

![Current Traced Memory Comparison](../benchmarks/results/plots/memory_comparison.png)

![Persistent BST Height and New Nodes Created](../benchmarks/results/plots/node_sharing_comparison.png)

**Memory and Sharing Observations:**

- **Substantial Savings When Tree Is Compact:** At 500 shuffled keys, `PersistentBSTStore` retains 101 versions in **142.080 KiB** compared to **1,297.385 KiB** for `FullCopyStore` (a **9.13× reduction**). Because the tree height is only **16**, each update allocates just **8** new nodes (out of 500) and shares the remaining 492 nodes.
- **Memory Inversion Under Skew:** At 500 sorted keys, the skewed tree has height **499**, so updating the middle key allocates **251** new `Node` objects per version. Because each Python `Node` instance carries object-header overhead larger than a dictionary slot, `PersistentBSTStore` consumes **2,610.049 KiB**—more than double `FullCopyStore`'s **1,297.385 KiB**.
- **Zero-Cost Branches:** A no-update branch (`branch_no_update`) creates **0** new BST nodes in all cases.

---

## 6. Discussion and Trade-offs

Neither approach is universally superior:

- **When `FullCopyStore` is preferable:**
  - Configurations are small to moderate (e.g., $\le 500$ keys) and version histories are short, where C-level `dict.copy()` and $O(1)$ hash lookups dominate.
  - Workloads are read-heavy or require frequent full-configuration `retrieve` calls.
  - Keys arrive in sorted order and the BST is unbalanced, where `PersistentBSTStore` loses both its time and memory advantages.
- **When `PersistentBSTStore` is preferable:**
  - Configurations are large and many versions or branches are retained with small per-version edits, provided the tree height $h$ remains small ($h \ll n$).
  - Workflows frequently create lightweight branches (`branch` without immediate modification), which run in $O(1)$ time with zero new node allocations.

---

## 7. Conclusion and Recommendation

This experiment demonstrates that **path-copying persistence** achieves dramatic memory savings (up to **9.13×** at 500 shuffled keys across 101 versions) and $O(1)$ branching by safely sharing immutable subtrees. However, it also reveals two critical practical lessons: (1) Python-level node allocation has higher constant-factor runtime overhead than C-level `dict.copy()` at small sizes, and (2) an **unbalanced** BST degrades to $O(n)$ height under sorted insertions, erasing memory savings (**2,610.049 KiB** vs. **1,297.385 KiB**).

**Recommendation:** Use `FullCopyStore` for small configurations or read-heavy workloads with few retained versions. Use `PersistentBSTStore` when retaining deep or heavily branched version histories over larger configurations—and for production use, upgrade the tree to a **self-balancing persistent BST** (such as a persistent AVL or Red-Black tree) or a **Hash Array Mapped Trie (HAMT)** to guarantee $O(\log n)$ height regardless of insertion order.

# Viva Preparation & Final Submission Checklist

**Project:** Case Study 28 — Persistent Version History  
**Subject:** Data Structures and Algorithms (MCA Semester I)  
**Language:** Python 3.13  

---

## A. Project Explanation

- **What problem does Persistent Version History solve?**  
  A configuration tool needs to keep every historical version of its settings accessible after updates, and allow users to branch from any earlier version without overwriting or corrupting existing versions or other branches.
- **Why is it called a persistent data structure?**  
  In DSA, a *persistent* data structure always preserves its previous versions when modified. Instead of mutating data in place, every update produces a new version while older versions remain readable and unchanged.
- **What are the two approaches being compared?**  
  1. **Approach A — Full-Copy Baseline (`FullCopyStore`):** Stores each version as a separate Python `dict` and copies the entire dictionary on every update or branch.  
  2. **Approach B — Path-Copying Persistent BST (`PersistentBSTStore`):** Stores each version as the root of an immutable Binary Search Tree and creates new nodes only along the modified search path, sharing all unchanged subtrees across versions.
- **Why was Python chosen?**  
  Python 3.13 provides clean, beginner-friendly syntax, `@dataclass(frozen=True)` for enforcing node immutability, `pytest` for automated testing, `tracemalloc` for built-in heap memory tracing, `time.perf_counter()` / `statistics` for reproducible timing, and `matplotlib` for generating graphs.

---

## B. Implementation Explanation

- **How does `FullCopyStore` work?**  
  It maintains `self.versions` (a dictionary mapping integer IDs `0, 1, 2, ...` to configuration dictionaries) and `self.next_version_id`. Every `update` or `branch` calls `dict.copy()`, modifies the copy if needed, and saves it under a new ID. `retrieve` also returns `dict.copy()` so callers cannot mutate stored state.
- **How does `PersistentBSTStore` work?**  
  It maintains `self.versions` mapping integer IDs `0, 1, 2, ...` to BST root `Node`s (or `None` for an empty configuration). Lookups (`read`) walk the tree iteratively; full exports (`retrieve`) perform an iterative in-order traversal using an explicit stack; updates (`update` and `branch` with a key) call `_update_node` to build a new root via path copying.
- **What is a BST?**  
  A Binary Search Tree is a binary tree where, for every node, all keys in its left subtree are strictly smaller (`<`) than the node's key, and all keys in its right subtree are strictly larger (`>`) than the node's key.
- **What is an immutable node?**  
  Our `Node` class uses `@dataclass(frozen=True)` with fields `key`, `value`, `left`, and `right`. Once created, Python prevents any field from being reassigned (raising `FrozenInstanceError`).
- **What is path copying?**  
  When updating or inserting a key, `_update_node` recursively walks from the root down to the target key position and creates new `Node` objects *only* for the nodes along that search path.
- **What is structural sharing?**  
  Every newly created parent node along the copied path points its unchanged child (`left` or `right`) directly to the existing child `Node` from the previous version. Because nodes are immutable, sharing subtrees between versions is completely safe.
- **How does branching from an old version work?**  
  `branch(source_version_id, key=None, value=None)` looks up `source_version_id`'s root. If `key is None`, it stores the exact same root reference under a new version ID (`O(1)` time, 0 new nodes). If `key` is given, it runs `_update_node` on that old root to create a new branched root.

---

## C. Complexity

Let:
- $n$ = number of keys in the version being operated on.
- $h$ = height of that version's BST (measured in edges; a 1-node tree has $h = 0$).
- $k$ = number of initial entries inserted sequentially during `create_version`.

| Operation | `FullCopyStore` | `PersistentBSTStore` |
| :--- | :--- | :--- |
| **Create initial version (`k` keys)** | $O(k)$ time, $O(k)$ space | $O(k \cdot h)$ time upper bound ($O(k \log k)$ typical, $O(k^2)$ worst-case skewed) |
| **Update an existing key** | $O(n)$ time, $O(n)$ space | $O(h)$ time, $O(h)$ space (at most $h + 1$ new nodes) |
| **Insert a new key** | $O(n)$ time, $O(n)$ space | $O(h)$ time, $O(h)$ space (at most $h + 1$ new nodes) |
| **Branch without an update** | $O(n)$ time, $O(n)$ space | $O(1)$ time, $O(1)$ space (0 new nodes) |
| **Read a key** | $O(1)$ average time, $O(1)$ space | $O(h)$ time, $O(1)$ space (iterative) |
| **Retrieve complete configuration** | $O(n)$ time, $O(n)$ space | $O(n)$ time, $O(n)$ space (in-order traversal) |

**Why can $h$ become $n - 1$?**  
Because `PersistentBSTStore` uses an ordinary (unbalanced) BST, inserting keys in sorted or reverse-sorted order places every new key on the same side of the previous node, forming a single chain of $n$ nodes with height $h = n - 1$.

---

## D. Benchmark Explanation

- **Why were shuffled and sorted insertion orders tested?**  
  To compare a compact tree (`shuffled`, using `random.Random(42)`) against a worst-case skewed tree (`sorted`, ascending alphabetical order) and show how tree height affects performance.
- **What does tree height mean?**  
  The longest path (in edges) from the root to a leaf. In our measurements, 500 `shuffled` keys produced height **16**, while 500 `sorted` keys produced height **499** ($n - 1$).
- **Why is the persistent BST slow for sorted insertion?**  
  With height $h = 499$, `update_existing` must traverse and copy **251** nodes (`82.404 us` at 500 keys) instead of **8** nodes (`2.492 us` for 500 `shuffled`), and `create_version` degrades to $O(k^2)$ (`36,347.113 us` at 500 `sorted` vs. `1,536.887 us` at 500 `shuffled`).
- **Why can the dictionary implementation be faster despite its copying?**  
  Python's `dict` and `dict.copy()` are implemented in optimized C, whereas `PersistentBSTStore` runs recursive Python calls and allocates frozen dataclass objects. At 500 `shuffled` keys, `FullCopyStore` updates in `0.518 us` vs. `2.492 us` for `PersistentBSTStore`.
- **Why does structural sharing reduce memory?**  
  When the tree is compact, each update creates only $O(h)$ new nodes and reuses the rest. Across 101 retained versions at 500 `shuffled` keys, `PersistentBSTStore` uses **142.080 KiB** vs. **1,297.385 KiB** for `FullCopyStore` (a **9.13×** reduction). However, at 500 `sorted` keys, copying 251 Python `Node` objects per version uses **2,610.049 KiB**, exceeding `FullCopyStore`.
- **What does `tracemalloc` measure?**  
  Python's traced heap memory allocations (in KiB), not total operating-system process memory (RSS).
- **What do the measured results actually demonstrate?**  
  Path-copying persistence dramatically reduces memory when tree height is small and makes no-update branching `O(1)` (`0.082–0.091 us`, `0` new nodes), but an unbalanced BST loses its advantage when skewed and Python-level node allocation has higher constant factors than C-level `dict.copy()` at small sizes.

---

## E. Likely Viva Questions

1. **Q: What is a persistent data structure?**  
   A: A data structure that preserves all previous versions whenever it is modified, so older versions remain accessible.
2. **Q: What is the difference between partial and full persistence?**  
   A: Partial persistence allows querying old versions but only updating the latest; full persistence allows querying and branching/updating from *any* historical version. Our project supports branching from any version.
3. **Q: Why did you implement `FullCopyStore` as a baseline?**  
   A: To have a simple, idiomatic reference implementation (oracle) for correctness cross-verification and to measure the real runtime and memory trade-offs against persistence.
4. **Q: How does `FullCopyStore` ensure old versions are not modified?**  
   A: Every `update`, `branch`, `create_version`, and `retrieve` calls `dict.copy()`, so each version owns an independent dictionary.
5. **Q: Why does `PersistentBSTStore` use `@dataclass(frozen=True)`?**  
   A: It makes `Node` instances immutable so shared subtrees can never be altered accidentally after creation.
6. **Q: What happens if someone tries to change `node.value` on a `Node`?**  
   A: Python raises `FrozenInstanceError`.
7. **Q: Explain path copying in one sentence.**  
   A: When updating a key, we only allocate new nodes along the root-to-target search path and reuse all untouched child subtrees from the old version.
8. **Q: How many new nodes are created when updating a key in a BST of height $h$?**  
   A: At most $h + 1$ nodes (one for each node on the path from root to the updated/inserted node). For example, at 500 shuffled keys ($h = 16$), updating the middle key created 8 new nodes.
9. **Q: How many new nodes are created by `branch(v0)` without a key update?**  
   A: Zero. The new version ID simply points to the exact same root `Node` object as `v0`.
10. **Q: Why is `read` implemented iteratively while `_update_node` is recursive?**  
    A: Searching only needs to follow one pointer down without rebuilding parent nodes, so a simple `while` loop uses $O(1)$ space; path copying needs to rebuild parent nodes on the way back up, which recursion expresses cleanly.
11. **Q: Why does `retrieve` use an explicit stack for in-order traversal?**  
    A: It visits all keys in sorted order without hitting recursion overhead or duplicating tree logic.
12. **Q: Can you claim `PersistentBSTStore` is always $O(\log n)$?**  
    A: No. It is an ordinary unbalanced BST, so its operations are $O(h)$, and in the worst case (sorted insertions) $h = n - 1$, which is $O(n)$.
13. **Q: What is the complexity of `create_version` with $k$ keys in `PersistentBSTStore`?**  
    A: $O(k \cdot h)$ upper bound: approximately $O(k \log k)$ when keys produce a compact tree, and $O(k^2)$ when keys are sorted.
14. **Q: How do you handle an invalid version ID or a missing key?**  
    A: Both stores raise `KeyError` with a clear message.
15. **Q: How did you verify that `PersistentBSTStore` is bug-free?**  
    A: With 48 pytest tests: unit tests for both stores, explicit subtree-sharing (`is`) and `FrozenInstanceError` checks, edge cases, and a 150-operation deterministic randomized oracle comparison against `FullCopyStore`.
16. **Q: Why is `FullCopyStore` faster at `update_existing` for 500 shuffled keys (`0.518 us` vs. `2.492 us`)?**  
    A: Because Python's `dict.copy()` is implemented in optimized C, while our BST allocates frozen dataclass nodes in Python.
17. **Q: When does `PersistentBSTStore` beat `FullCopyStore` in memory?**  
    A: When tree height is compact and many versions are retained: at 500 shuffled keys across 101 versions, `PersistentBSTStore` uses `142.080 KiB` vs. `1,297.385 KiB` for `FullCopyStore`.
18. **Q: Why did `PersistentBSTStore` use more memory than `FullCopyStore` at 500 sorted keys?**  
    A: Because the skewed tree had height 499, so each update copied 251 `Node` objects, and Python dataclass objects have more per-node memory overhead than dictionary slots.
19. **Q: Why did you use warm-up and batched timing in `run_benchmarks.py`?**  
    A: Single sub-microsecond calls are noisy due to timer and interpreter overhead; running 5 warm-up batches and taking the median of 10 batches of 100–500 operations gives stable, reproducible per-operation averages.
20. **Q: How could you improve `PersistentBSTStore` for production use?**  
    A: Use a self-balancing persistent tree (such as a persistent AVL or Red-Black tree) to guarantee $O(\log n)$ height even on sorted insertions, and build initial trees from sorted keys in $O(k)$ time.

---

## F. Two-Minute Project Explanation

> "My project is Case Study 28: **Persistent Version History**. It solves a common problem in configuration management: when settings change over time, we want every previous version to stay accessible, and we want to branch from any older version without copying everything or corrupting other branches.
>
> I implemented and compared two approaches in Python 3.13. Approach A, `FullCopyStore`, is a baseline that stores each version as a Python dictionary and calls `dict.copy()` on every update or branch. Approach B, `PersistentBSTStore`, is a manually implemented persistent Binary Search Tree using immutable frozen dataclass nodes and path copying. When a key is updated, it only creates new nodes along the search path from the root to that key, and safely shares all unchanged subtrees with earlier versions. Branching without an update simply reuses the existing root in $O(1)$ time with zero new nodes.
>
> I verified correctness with 48 `pytest` tests, including an oracle comparison across 150 deterministic randomized operations and explicit memory-identity tests proving subtree sharing. Then I benchmarked both stores across 100, 250, and 500 keys in both shuffled and sorted insertion orders.
>
> The results show a clear trade-off rather than a universal winner. For 500 shuffled keys across 101 retained versions, `PersistentBSTStore` used **142.080 KiB** compared to **1,297.385 KiB** for `FullCopyStore`—over 9× less memory—and no-update branching took **0.084 microseconds**. However, for single updates at 500 shuffled keys, `FullCopyStore` was faster (**0.518 microseconds** vs. **2.492 microseconds**) because `dict.copy()` runs in optimized C. And when 500 keys were inserted in sorted order, the unbalanced BST skewed to height 499, making updates take **82.404 microseconds** and memory rise to **2,610.049 KiB**. This demonstrates both the power of structural sharing and why balancing is important in production persistent trees."

---

## G. Demonstration Sequence

Run all commands from the `Persistent-Version-History` project root:

1. **Run the full automated test suite (48 tests):**
   ```zsh
   python3 -m pytest -v
   ```
2. **Demonstrate creating versions, updating an old version, branching, historical preservation, and structural sharing:**
   ```zsh
   python3 -c "
   from src.persistent_bst import PersistentBSTStore
   s = PersistentBSTStore()
   v0 = s.create_version({'m': 1, 'd': 2, 't': 3, 'b': 4, 'f': 5, 'p': 6, 'z': 7})
   v1 = s.update(v0, 'b', 40)
   v2 = s.branch(v0)
   v3 = s.branch(v0, 't', 30)
   print('v0:', s.retrieve(v0))
   print('v1:', s.retrieve(v1))
   print('v2:', s.retrieve(v2))
   print('v3:', s.retrieve(v3))
   print('v2 shares v0 root:', s.versions[v2] is s.versions[v0])
   print('v1 shares v0 right subtree:', s.versions[v1].right is s.versions[v0].right)
   "
   ```
3. **Show the benchmark CSV results and generated graphs:**
   ```zsh
   cat benchmarks/results/memory_results.csv
   cat benchmarks/results/node_sharing_results.csv
   ls -lh benchmarks/results/plots/
   ```
4. **Open the graphs and 6-page PDF report for visual inspection:**
   ```zsh
   open docs/benchmark_analysis_report.pdf
   open benchmarks/results/plots/memory_comparison.png
   ```

---

## Final Submission Checklist

- [x] **Source code:** `src/full_copy.py`, `src/persistent_bst.py`
- [x] **Automated tests:** `tests/test_full_copy.py`, `tests/test_persistent_bst.py`, `tests/test_cross_verification.py` (48 passed)
- [x] **Algorithm design document:** `docs/algorithm_design.md`
- [x] **Benchmark scripts & CSV results:** `benchmarks/run_benchmarks.py`, `benchmarks/plot_results.py`, `benchmarks/README.md`, `benchmarks/results/*.csv`
- [x] **Graphs (4 PNGs):** `benchmarks/results/plots/*.png`
- [x] **Analysis report (Markdown + 6-page PDF):** `docs/benchmark_analysis.md`, `docs/benchmark_analysis_report.pdf`
- [x] **README, requirements, gitignore:** `README.md`, `requirements.txt`, `.gitignore`
- [x] **Viva preparation:** `docs/viva_preparation.md`
- [ ] **Four-slide presentation:** *Paused / not complete (intentionally deferred).*

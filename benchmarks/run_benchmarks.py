"""Reproducible benchmarks comparing FullCopyStore and PersistentBSTStore."""

import csv
import gc
from pathlib import Path
import random
import statistics
import sys
import time
import tracemalloc

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.full_copy import FullCopyStore  # noqa: E402
from src.persistent_bst import PersistentBSTStore  # noqa: E402

CONFIG_SIZES = [100, 250, 500]
INSERTION_ORDERS = ["shuffled", "sorted"]
WARMUP_BATCHES = 5
MEASUREMENT_BATCHES = 10
CREATE_OPS_PER_BATCH = 100
STANDARD_OPS_PER_BATCH = 500
MEMORY_UPDATES = 100
RANDOM_SEED = 42
RESULTS_DIR = PROJECT_ROOT / "benchmarks" / "results"


def build_initial_config(size, order):
    """Build a deterministic initial configuration dictionary."""
    keys = [f"key_{i:04d}" for i in range(size)]
    if order == "sorted":
        ordered_keys = sorted(keys)
    elif order == "shuffled":
        ordered_keys = list(keys)
        rng = random.Random(RANDOM_SEED)
        rng.shuffle(ordered_keys)
    else:
        raise ValueError(f"Unsupported insertion order: {order}")

    return {key: f"val_{idx}" for idx, key in enumerate(ordered_keys)}


def verify_workload_equivalence(initial_config, existing_key, new_key):
    """Verify both stores produce identical results for all 7 operations."""
    full = FullCopyStore()
    bst = PersistentBSTStore()

    vf0 = full.create_version(initial_config)
    vb0 = bst.create_version(initial_config)
    assert vf0 == vb0 == 0
    assert full.retrieve(vf0) == bst.retrieve(vb0) == initial_config

    pairs = [
        (
            full.update(vf0, existing_key, "updated_value"),
            bst.update(vb0, existing_key, "updated_value"),
        ),
        (
            full.update(vf0, new_key, "new_value"),
            bst.update(vb0, new_key, "new_value"),
        ),
        (full.branch(vf0), bst.branch(vb0)),
        (
            full.branch(vf0, existing_key, "branched_value"),
            bst.branch(vb0, existing_key, "branched_value"),
        ),
    ]
    for vid_f, vid_b in pairs:
        assert vid_f == vid_b
        assert full.retrieve(vid_f) == bst.retrieve(vid_b)

    assert full.read(vf0, existing_key) == bst.read(vb0, existing_key)
    assert full.retrieve(vf0) == bst.retrieve(vb0) == initial_config


def time_single_batch(
    store_cls,
    initial_config,
    operation_name,
    existing_key,
    new_key,
    ops_per_batch,
):
    """Prepare a fresh store outside timing, run one batch, return avg us."""
    if operation_name == "create_version":
        stores = [store_cls() for _ in range(ops_per_batch)]
        start = time.perf_counter()
        for store in stores:
            store.create_version(initial_config)
        end = time.perf_counter()
        return ((end - start) / ops_per_batch) * 1_000_000.0

    store = store_cls()
    v0 = store.create_version(initial_config)

    start = time.perf_counter()
    if operation_name == "update_existing":
        for _ in range(ops_per_batch):
            store.update(v0, existing_key, "updated_value")
    elif operation_name == "insert_new":
        for _ in range(ops_per_batch):
            store.update(v0, new_key, "new_value")
    elif operation_name == "branch_no_update":
        for _ in range(ops_per_batch):
            store.branch(v0)
    elif operation_name == "branch_with_update":
        for _ in range(ops_per_batch):
            store.branch(v0, existing_key, "branched_value")
    elif operation_name == "read_existing":
        for _ in range(ops_per_batch):
            store.read(v0, existing_key)
    elif operation_name == "retrieve_all":
        for _ in range(ops_per_batch):
            store.retrieve(v0)
    else:
        raise ValueError(f"Unknown operation: {operation_name}")
    end = time.perf_counter()

    return ((end - start) / ops_per_batch) * 1_000_000.0


def measure_operation_median_us(
    store_cls,
    initial_config,
    operation_name,
    existing_key,
    new_key,
    ops_per_batch,
):
    """Run warm-up and measurement batches, returning the median us/op."""
    for _ in range(WARMUP_BATCHES):
        time_single_batch(
            store_cls,
            initial_config,
            operation_name,
            existing_key,
            new_key,
            ops_per_batch,
        )

    batch_averages = []
    for _ in range(MEASUREMENT_BATCHES):
        avg_us = time_single_batch(
            store_cls,
            initial_config,
            operation_name,
            existing_key,
            new_key,
            ops_per_batch,
        )
        batch_averages.append(avg_us)

    return statistics.median(batch_averages)


def benchmark_runtime_for_case(size, order, initial_config):
    """Measure batched runtime of all 7 operations for both stores."""
    sorted_keys = sorted(initial_config.keys())
    existing_key = sorted_keys[size // 2]
    new_key = "key_extra_new"

    verify_workload_equivalence(initial_config, existing_key, new_key)

    operations = [
        ("create_version", CREATE_OPS_PER_BATCH),
        ("update_existing", STANDARD_OPS_PER_BATCH),
        ("insert_new", STANDARD_OPS_PER_BATCH),
        ("branch_no_update", STANDARD_OPS_PER_BATCH),
        ("branch_with_update", STANDARD_OPS_PER_BATCH),
        ("read_existing", STANDARD_OPS_PER_BATCH),
        ("retrieve_all", STANDARD_OPS_PER_BATCH),
    ]

    rows = []
    for approach_name, store_cls in [
        ("FullCopyStore", FullCopyStore),
        ("PersistentBSTStore", PersistentBSTStore),
    ]:
        for op_name, ops_per_batch in operations:
            median_us = measure_operation_median_us(
                store_cls,
                initial_config,
                op_name,
                existing_key,
                new_key,
                ops_per_batch,
            )
            rows.append(
                {
                    "config_size": size,
                    "insertion_order": order,
                    "approach": approach_name,
                    "operation": op_name,
                    "batches": MEASUREMENT_BATCHES,
                    "ops_per_batch": ops_per_batch,
                    "repetitions": MEASUREMENT_BATCHES * ops_per_batch,
                    "median_time_us": round(median_us, 3),
                }
            )

    return rows


def benchmark_memory_for_case(size, order, initial_config):
    """Measure traced Python memory after 1 initial + 100 update versions."""
    sorted_keys = sorted(initial_config.keys())
    target_key = sorted_keys[size // 2]

    rows = []
    final_states = {}
    version_counts = {}

    for approach_name, store_cls in [
        ("FullCopyStore", FullCopyStore),
        ("PersistentBSTStore", PersistentBSTStore),
    ]:
        gc.collect()
        tracemalloc.start()

        store = store_cls()
        v0 = store.create_version(initial_config)
        for step in range(MEMORY_UPDATES):
            store.update(v0, target_key, f"mem_val_{step}")

        current_bytes, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        version_counts[approach_name] = len(store.versions)
        final_states[approach_name] = (
            store.retrieve(v0),
            store.retrieve(MEMORY_UPDATES),
        )

        rows.append(
            {
                "config_size": size,
                "insertion_order": order,
                "approach": approach_name,
                "versions_retained": len(store.versions),
                "current_memory_kib": round(current_bytes / 1024.0, 3),
                "peak_memory_kib": round(peak_bytes / 1024.0, 3),
            }
        )

    assert version_counts["FullCopyStore"] == 1 + MEMORY_UPDATES
    assert version_counts["PersistentBSTStore"] == 1 + MEMORY_UPDATES
    assert final_states["FullCopyStore"] == final_states["PersistentBSTStore"]
    return rows


def collect_node_ids(root):
    """Return a set of object IDs for all nodes reachable from root."""
    if root is None:
        return set()
    ids = set()
    stack = [root]
    while stack:
        node = stack.pop()
        ids.add(id(node))
        if node.left is not None:
            stack.append(node.left)
        if node.right is not None:
            stack.append(node.right)
    return ids


def tree_height(root):
    """Return the height of the BST in edges (-1 for empty, 0 for 1 node)."""
    if root is None:
        return -1
    max_depth = 0
    stack = [(root, 0)]
    while stack:
        node, depth = stack.pop()
        if depth > max_depth:
            max_depth = depth
        if node.left is not None:
            stack.append((node.left, depth + 1))
        if node.right is not None:
            stack.append((node.right, depth + 1))
    return max_depth


def benchmark_node_sharing_for_case(size, order, initial_config):
    """Count newly created reachable BST nodes for update and no-op branch."""
    sorted_keys = sorted(initial_config.keys())
    target_key = sorted_keys[size // 2]

    store = PersistentBSTStore()
    v0 = store.create_version(initial_config)
    source_root = store.versions[v0]
    source_ids = collect_node_ids(source_root)
    height = tree_height(source_root)
    theoretical_max = height + 1

    # Operation 1: update an existing key
    v_upd = store.update(v0, target_key, "updated")
    upd_ids = collect_node_ids(store.versions[v_upd])
    new_on_update = len(upd_ids - source_ids)

    assert new_on_update > 0
    assert new_on_update <= theoretical_max

    # Operation 2: branch without update
    v_br = store.branch(v0)
    br_ids = collect_node_ids(store.versions[v_br])
    new_on_branch = len(br_ids - source_ids)

    assert new_on_branch == 0

    return [
        {
            "config_size": size,
            "insertion_order": order,
            "operation": "update_existing",
            "source_reachable_nodes": len(source_ids),
            "result_reachable_nodes": len(upd_ids),
            "new_nodes_created": new_on_update,
            "tree_height_h": height,
            "theoretical_max_h_plus_1": theoretical_max,
        },
        {
            "config_size": size,
            "insertion_order": order,
            "operation": "branch_no_update",
            "source_reachable_nodes": len(source_ids),
            "result_reachable_nodes": len(br_ids),
            "new_nodes_created": new_on_branch,
            "tree_height_h": height,
            "theoretical_max_h_plus_1": theoretical_max,
        },
    ]


def write_csv(filepath, fieldnames, rows):
    """Write rows to a CSV file with explicit headers."""
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, mode="w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=fieldnames, lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


def print_summary(runtime_rows, memory_rows, node_rows):
    """Print readable benchmark summary tables to stdout."""
    print("=" * 78)
    print("PERSISTENT VERSION HISTORY — BENCHMARK SUMMARY")
    print(f"Python Version: {sys.version.split()[0]}")
    print(
        f"Runtime Timing: {WARMUP_BATCHES} warm-up batches, "
        f"{MEASUREMENT_BATCHES} measurement batches "
        f"({CREATE_OPS_PER_BATCH} ops/batch for create_version, "
        f"{STANDARD_OPS_PER_BATCH} ops/batch otherwise)"
    )
    print(f"Memory Workload: 1 initial version + {MEMORY_UPDATES} updates")
    print("=" * 78)

    print("\n[1] Runtime Results (median of batch averages, microseconds/op)")
    header = (
        f"{'Size':>5} {'Order':<9} {'Approach':<19} "
        f"{'Operation':<19} {'Median (us)':>12}"
    )
    print(header)
    print("-" * len(header))
    for row in runtime_rows:
        print(
            f"{row['config_size']:>5} {row['insertion_order']:<9} "
            f"{row['approach']:<19} {row['operation']:<19} "
            f"{row['median_time_us']:>12.3f}"
        )

    print("\n[2] Memory Results (tracemalloc KiB, 101 retained versions)")
    mem_header = (
        f"{'Size':>5} {'Order':<9} {'Approach':<19} "
        f"{'Current (KiB)':>14} {'Peak (KiB)':>12}"
    )
    print(mem_header)
    print("-" * len(mem_header))
    for row in memory_rows:
        print(
            f"{row['config_size']:>5} {row['insertion_order']:<9} "
            f"{row['approach']:<19} {row['current_memory_kib']:>14.3f} "
            f"{row['peak_memory_kib']:>12.3f}"
        )

    print("\n[3] Persistent BST New-Node Results")
    node_header = (
        f"{'Size':>5} {'Order':<9} {'Operation':<17} "
        f"{'SrcNodes':>9} {'NewNodes':>9} {'Height(h)':>10} {'h+1':>6}"
    )
    print(node_header)
    print("-" * len(node_header))
    for row in node_rows:
        print(
            f"{row['config_size']:>5} {row['insertion_order']:<9} "
            f"{row['operation']:<17} {row['source_reachable_nodes']:>9} "
            f"{row['new_nodes_created']:>9} {row['tree_height_h']:>10} "
            f"{row['theoretical_max_h_plus_1']:>6}"
        )


def main():
    """Run all benchmarks, verify invariants, and save CSV outputs."""
    runtime_rows = []
    memory_rows = []
    node_rows = []

    for size in CONFIG_SIZES:
        for order in INSERTION_ORDERS:
            config = build_initial_config(size, order)
            if order == "sorted":
                keys = list(config.keys())
                assert keys == sorted(keys)
            else:
                assert list(config.keys()) == list(
                    build_initial_config(size, order).keys()
                )

            runtime_rows.extend(
                benchmark_runtime_for_case(size, order, config)
            )
            memory_rows.extend(
                benchmark_memory_for_case(size, order, config)
            )
            node_rows.extend(
                benchmark_node_sharing_for_case(size, order, config)
            )

    write_csv(
        RESULTS_DIR / "runtime_results.csv",
        [
            "config_size",
            "insertion_order",
            "approach",
            "operation",
            "batches",
            "ops_per_batch",
            "repetitions",
            "median_time_us",
        ],
        runtime_rows,
    )
    write_csv(
        RESULTS_DIR / "memory_results.csv",
        [
            "config_size",
            "insertion_order",
            "approach",
            "versions_retained",
            "current_memory_kib",
            "peak_memory_kib",
        ],
        memory_rows,
    )
    write_csv(
        RESULTS_DIR / "node_sharing_results.csv",
        [
            "config_size",
            "insertion_order",
            "operation",
            "source_reachable_nodes",
            "result_reachable_nodes",
            "new_nodes_created",
            "tree_height_h",
            "theoretical_max_h_plus_1",
        ],
        node_rows,
    )

    print_summary(runtime_rows, memory_rows, node_rows)


if __name__ == "__main__":
    main()

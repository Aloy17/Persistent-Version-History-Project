"""Generate matplotlib comparison graphs from benchmark CSV results."""

import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = PROJECT_ROOT / "benchmarks" / "results"
PLOTS_DIR = RESULTS_DIR / "plots"


def load_csv(filepath):
    """Load a CSV file as a list of dictionaries."""
    with open(filepath, mode="r", newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _filter_runtime(rows, approach, order, operation):
    """Return sorted (sizes, values) for one runtime series."""
    filtered = [
        r for r in rows
        if r["approach"] == approach
        and r["insertion_order"] == order
        and r["operation"] == operation
    ]
    filtered.sort(key=lambda r: int(r["config_size"]))
    sizes = [int(r["config_size"]) for r in filtered]
    values = [float(r["median_time_us"]) for r in filtered]
    return sizes, values


def plot_runtime_operation(rows, operation, title, filename):
    """Plot runtime comparison across sizes and insertion orders."""
    fig, ax = plt.subplots(figsize=(8.5, 5.0))

    series_specs = [
        ("FullCopyStore", "shuffled", "FullCopyStore (shuffled)", "o", "-"),
        ("FullCopyStore", "sorted", "FullCopyStore (sorted)", "s", "--"),
        ("PersistentBSTStore", "shuffled", "PersistentBSTStore (shuffled)",
         "^", "-"),
        ("PersistentBSTStore", "sorted", "PersistentBSTStore (sorted)",
         "D", "--"),
    ]

    for approach, order, label, marker, linestyle in series_specs:
        sizes, values = _filter_runtime(rows, approach, order, operation)
        ax.plot(
            sizes,
            values,
            marker=marker,
            linestyle=linestyle,
            linewidth=2,
            markersize=7,
            label=label,
        )
        for x, y in zip(sizes, values):
            ax.annotate(
                f"{y:.3f}",
                (x, y),
                textcoords="offset points",
                xytext=(0, 7),
                ha="center",
                fontsize=8,
            )

    ax.set_yscale("log")
    ax.set_xticks([100, 250, 500])
    ax.set_title(title, fontsize=12, fontweight="bold", pad=12)
    ax.set_xlabel("Configuration Size (number of keys)", fontsize=10)
    ax.set_ylabel("Median Time per Operation (microseconds, log scale)",
                  fontsize=10)
    ax.grid(True, which="both", linestyle=":", alpha=0.6)
    ax.legend(loc="best", fontsize=9)
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / filename, dpi=180)
    plt.close(fig)


def plot_memory_comparison(memory_rows):
    """Plot current traced memory across sizes, approaches, and orders."""
    sizes = [100, 250, 500]
    x_positions = list(range(len(sizes)))
    bar_width = 0.19

    series_specs = [
        ("FullCopyStore", "shuffled", "FullCopyStore (shuffled)", -1.5),
        ("FullCopyStore", "sorted", "FullCopyStore (sorted)", -0.5),
        ("PersistentBSTStore", "shuffled", "PersistentBSTStore (shuffled)",
         0.5),
        ("PersistentBSTStore", "sorted", "PersistentBSTStore (sorted)", 1.5),
    ]

    fig, ax = plt.subplots(figsize=(9.0, 5.2))

    for approach, order, label, offset in series_specs:
        vals = []
        for size in sizes:
            match = [
                float(r["current_memory_kib"])
                for r in memory_rows
                if int(r["config_size"]) == size
                and r["approach"] == approach
                and r["insertion_order"] == order
            ]
            vals.append(match[0])

        positions = [x + offset * bar_width for x in x_positions]
        bars = ax.bar(positions, vals, width=bar_width, label=label)
        for bar in bars:
            height = bar.get_height()
            ax.annotate(
                f"{height:.1f}",
                (bar.get_x() + bar.get_width() / 2.0, height),
                textcoords="offset points",
                xytext=(0, 4),
                ha="center",
                fontsize=7.5,
            )

    ax.set_xticks(x_positions)
    ax.set_xticklabels([f"{s} keys" for s in sizes])
    ax.set_title(
        "Current Traced Memory After 101 Retained Versions",
        fontsize=12,
        fontweight="bold",
        pad=12,
    )
    ax.set_xlabel("Configuration Size", fontsize=10)
    ax.set_ylabel("Current Traced Memory (KiB)", fontsize=10)
    ax.set_ylim(0, max(float(r["current_memory_kib"]) for r in memory_rows)
                * 1.15)
    ax.grid(True, axis="y", linestyle=":", alpha=0.6)
    ax.legend(loc="upper left", fontsize=9)
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "memory_comparison.png", dpi=180)
    plt.close(fig)


def plot_node_sharing(node_rows):
    """Plot BST height and new nodes created by update_existing."""
    sizes = [100, 250, 500]
    x_positions = list(range(len(sizes)))
    bar_width = 0.32

    update_rows = [
        r for r in node_rows if r["operation"] == "update_existing"
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.0, 4.8))

    for ax, metric_key, ylabel, panel_title in [
        (ax1, "tree_height_h", "BST Height h (edges)",
         "BST Height by Insertion Order"),
        (ax2, "new_nodes_created", "New Nodes Created per Update",
         "New Nodes Created by update_existing\n(branch_no_update = 0)"),
    ]:
        for order, offset, label in [
            ("shuffled", -0.5, "Shuffled order"),
            ("sorted", 0.5, "Sorted order"),
        ]:
            vals = []
            for size in sizes:
                match = [
                    int(r[metric_key])
                    for r in update_rows
                    if int(r["config_size"]) == size
                    and r["insertion_order"] == order
                ]
                vals.append(match[0])

            positions = [x + offset * bar_width for x in x_positions]
            bars = ax.bar(positions, vals, width=bar_width, label=label)
            for bar in bars:
                h_val = bar.get_height()
                ax.annotate(
                    f"{int(h_val)}",
                    (bar.get_x() + bar.get_width() / 2.0, h_val),
                    textcoords="offset points",
                    xytext=(0, 4),
                    ha="center",
                    fontsize=8.5,
                )

        ax.set_xticks(x_positions)
        ax.set_xticklabels([f"{s} keys" for s in sizes])
        ax.set_title(panel_title, fontsize=11, fontweight="bold", pad=10)
        ax.set_xlabel("Configuration Size", fontsize=9.5)
        ax.set_ylabel(ylabel, fontsize=9.5)
        ax.set_ylim(0, max(int(r[metric_key]) for r in update_rows) * 1.15)
        ax.grid(True, axis="y", linestyle=":", alpha=0.6)
        ax.legend(loc="upper left", fontsize=8.5)

    fig.suptitle(
        "Persistent BST Structural Sharing: Height vs. New Nodes per Update",
        fontsize=12.5,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    fig.savefig(
        PLOTS_DIR / "node_sharing_comparison.png",
        dpi=180,
        bbox_inches="tight",
    )
    plt.close(fig)


def main():
    """Load CSV benchmark data and generate all four PNG graphs."""
    PLOTS_DIR.mkdir(parents=True, exist_ok=True)

    runtime_rows = load_csv(RESULTS_DIR / "runtime_results.csv")
    memory_rows = load_csv(RESULTS_DIR / "memory_results.csv")
    node_rows = load_csv(RESULTS_DIR / "node_sharing_results.csv")

    plot_runtime_operation(
        runtime_rows,
        "update_existing",
        "Runtime Comparison: update_existing Across Configuration Sizes",
        "update_runtime_comparison.png",
    )
    plot_runtime_operation(
        runtime_rows,
        "read_existing",
        "Runtime Comparison: read_existing Across Configuration Sizes",
        "read_runtime_comparison.png",
    )
    plot_memory_comparison(memory_rows)
    plot_node_sharing(node_rows)

    print(f"Generated 4 graphs in {PLOTS_DIR}")


if __name__ == "__main__":
    main()

"""
benchmark.py
============
Runtime experiments for the DAA project.

For graph sizes 10, 50, 100, 200, 500 and 1000 we generate connected random
graphs, run each shortest-path algorithm several times with time.perf_counter()
and report the average runtime. Floyd-Warshall is O(V^3), so it is capped at
200 nodes to keep the experiment practical.

Running `python benchmark.py` saves:
    report/benchmark_results.csv
    report/images/runtime_vs_nodes.png
    report/images/runtime_log_scale.png
    report/images/sample_city_graph.png
"""

from __future__ import annotations

import os
import time
from typing import List, Optional, Sequence

import matplotlib
matplotlib.use("Agg")                         # headless: safe without a display
import matplotlib.pyplot as plt
import pandas as pd

from algorithms import a_star, bellman_ford, dijkstra, floyd_warshall
from graph_utils import graph_to_tables, random_graph, sample_city

REPORT_DIR = os.path.join(os.path.dirname(__file__), "report")
IMAGES_DIR = os.path.join(REPORT_DIR, "images")
DEFAULT_SIZES = [10, 50, 100, 200, 500, 1000]
FW_LIMIT = 200
ALGORITHMS = [
    ("Dijkstra", dijkstra),
    ("Bellman-Ford", bellman_ford),
    ("A* Search", a_star),
    ("Floyd-Warshall", floyd_warshall),
]


def _density_for(n: int) -> float:
    """Keep edge count ~O(n) so every algorithm finishes in reasonable time."""
    return min(0.2, 4.0 / n)


def _time_call(func, g, source: str, target: str, repeats: int) -> tuple:
    """Time `repeats` calls and return mean and min durations in ms (O(repeats))."""
    durations = []
    result = func(g, source, target, "distance", None)  # warm-up (imports/JIT noise)
    for _ in range(repeats):
        start = time.perf_counter()
        result = func(g, source, target, "distance", None)
        durations.append((time.perf_counter() - start) * 1000.0)
    return sum(durations) / len(durations), min(durations), result


def run_benchmark(
    sizes: Optional[Sequence[int]] = None,
    repeats: int = 2,
    seed: int = 42,
) -> pd.DataFrame:
    """Run all algorithms on growing graphs; return one row per (algorithm, size).

    Time: sum of the algorithm complexities over all sizes and repeats.
    Space: O(V^2) because Floyd-Warshall builds a distance matrix.
    """
    sizes = list(sizes or DEFAULT_SIZES)
    rows = []
    for n in sizes:
        g = random_graph(n, _density_for(n), seed + n)
        source, target = g.start_node, g.hospitals[0]
        edges = len(g.edges)
        for name, func in ALGORITHMS:
            if name == "Floyd-Warshall" and n > FW_LIMIT:
                rows.append({
                    "algorithm": name, "nodes": n, "edges": edges,
                    "avg_time_ms": None, "min_time_ms": None,
                    "avg_nodes_explored": None, "status": "skipped (> 200 nodes)",
                })
                continue
            avg, low, result = _time_call(func, g, source, target, repeats)
            rows.append({
                "algorithm": name, "nodes": n, "edges": edges,
                "avg_time_ms": round(avg, 4), "min_time_ms": round(low, 4),
                "avg_nodes_explored": result["nodes_explored"],
                "status": "ok" if result["found"] else result["note"],
            })
    return pd.DataFrame(rows)


def plot_runtime(results: pd.DataFrame, log_scale: bool = False) -> plt.Figure:
    """Line chart of average runtime vs number of nodes (O(rows))."""
    fig, ax = plt.subplots(figsize=(9, 5))
    for name, _ in ALGORITHMS:
        data = results[results["algorithm"] == name]
        data = data[data["avg_time_ms"].notna()]
        if not data.empty:
            ax.plot(data["nodes"], data["avg_time_ms"], marker="o", label=name)
    ax.set_xlabel("Number of nodes (V)")
    ax.set_ylabel("Average runtime (ms)" + (" - log scale" if log_scale else ""))
    ax.set_title("Runtime vs graph size" + (" (log scale)" if log_scale else ""))
    if log_scale:
        ax.set_yscale("log")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    return fig


def draw_sample_city(path: Optional[List[str]] = None) -> plt.Figure:
    """Draw the built-in city with networkx/matplotlib (for the report)."""
    import networkx as nx

    g = sample_city()
    nxg = nx.Graph()
    for name, data in g.nodes.items():
        nxg.add_node(name, pos=(data["x"], data["y"]), hospital=data["is_hospital"])
    for key in g.edges:
        u, v = tuple(key)
        nxg.add_edge(u, v, weight=g.edges[key]["distance_km"])

    pos = nx.get_node_attributes(nxg, "pos")
    fig, ax = plt.subplots(figsize=(10, 7))
    nx.draw_networkx_edges(nxg, pos, ax=ax, edge_color="lightgrey")
    labels = nx.get_edge_attributes(nxg, "weight")
    nx.draw_networkx_edge_labels(
        nxg, pos, edge_labels={k: f"{v:.1f}" for k, v in labels.items()},
        ax=ax, font_size=7,
    )
    hospitals = [n for n, d in nxg.nodes(data=True) if d["hospital"]]
    others = [n for n in nxg.nodes if n not in hospitals]
    nx.draw_networkx_nodes(nxg, pos, nodelist=others, node_color="skyblue", ax=ax)
    nx.draw_networkx_nodes(
        nxg, pos, nodelist=hospitals, node_color="red",
        node_shape="s", ax=ax, label="Hospital",
    )
    nx.draw_networkx_labels(nxg, pos, ax=ax, font_size=7)
    if path and len(path) > 1:
        route_edges = list(zip(path, path[1:]))
        nx.draw_networkx_edges(
            nxg, pos, edgelist=route_edges, edge_color="red", width=3, ax=ax,
        )
    ax.set_title("Built-in sample city graph (edge labels = km)")
    ax.axis("off")
    fig.tight_layout()
    return fig


def save_report_assets(
    sizes: Optional[Sequence[int]] = None, repeats: int = 2
) -> pd.DataFrame:
    """Generate CSV and PNG files in report/; return the results DataFrame."""
    os.makedirs(IMAGES_DIR, exist_ok=True)
    results = run_benchmark(sizes, repeats)
    results.to_csv(os.path.join(REPORT_DIR, "benchmark_results.csv"), index=False)
    plot_runtime(results).savefig(
        os.path.join(IMAGES_DIR, "runtime_vs_nodes.png"), dpi=150,
        bbox_inches="tight",
    )
    plot_runtime(results, log_scale=True).savefig(
        os.path.join(IMAGES_DIR, "runtime_log_scale.png"), dpi=150,
        bbox_inches="tight",
    )
    _sample = sample_city()
    from algorithms import dijkstra
    demo = dijkstra(_sample, _sample.start_node, _sample.hospitals[0])
    draw_sample_city(demo["path"]).savefig(
        os.path.join(IMAGES_DIR, "sample_city_graph.png"), dpi=150,
        bbox_inches="tight",
    )
    return results


if __name__ == "__main__":
    table = save_report_assets()
    print(table.to_string(index=False))
    print(f"\nSaved results and charts to {REPORT_DIR}")

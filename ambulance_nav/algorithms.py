"""
algorithms.py
=============
Hand-written shortest-path algorithms for the ambulance navigation project.

IMPORTANT: networkx shortest-path functions are NEVER used here. Only heapq
(from the Python standard library) is used for the priority queue.

Every algorithm returns the same result dictionary:
    {
      "path": [node, ...],          # [] when unreachable
      "cost": float,                # km (distance mode) or hours (time mode)
      "nodes_explored": int,        # simple work counter for comparison
      "found": bool,                # was a path found?
      "distances": dict,            # best known distances from the source
      "note": str,                  # friendly error/unreachable message
    }

Complexities are stated next to each function and shown in the UI.
"""

from __future__ import annotations

import heapq
import itertools
import math
from typing import Dict, List, Optional, Sequence, Set

from graph_utils import DEFAULT_SPEED_KMH, Graph

INF = float("inf")


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------
def _blocked_set(blocked: Optional[Set[frozenset]]) -> Set[frozenset]:
    return blocked or set()


def _result(
    path: Sequence[str] = (),
    cost: float = INF,
    explored: int = 0,
    found: bool = False,
    distances: Optional[Dict[str, float]] = None,
    prev: Optional[Dict[str, str]] = None,
    note: str = "",
) -> dict:
    """Build a uniform result dictionary (O(length of path))."""
    return {
        "path": list(path),
        "cost": cost,
        "nodes_explored": explored,
        "found": found,
        "distances": distances or {},
        "prev": prev or {},
        "note": note,
    }


def _reconstruct(prev: Dict[str, str], source: str, target: str) -> List[str]:
    """Walk predecessor links back from target to source (O(path length))."""
    path = [target]
    while path[-1] != source:
        parent = prev.get(path[-1])
        if parent is None:
            return []
        path.append(parent)
    path.reverse()
    return path


def _check_endpoints(g: Graph, source: str, target: Optional[str]) -> Optional[dict]:
    """Return an error result if endpoints are missing, otherwise None."""
    if source not in g.nodes:
        return _result(note=f"Source '{source}' is not in the graph.")
    if target is not None and target not in g.nodes:
        return _result(note=f"Destination '{target}' is not in the graph.")
    return None


def max_effective_speed(g: Graph) -> float:
    """Largest road speed actually present; used to keep A* admissible (O(E))."""
    speeds = [e["speed_kmh"] / e["traffic_factor"] for e in g.edges.values()]
    return max(speeds) if speeds else DEFAULT_SPEED_KMH


# ---------------------------------------------------------------------------
# 1. Dijkstra - the main algorithm
# ---------------------------------------------------------------------------
def dijkstra(
    g: Graph,
    source: str,
    target: Optional[str] = None,
    mode: str = "distance",
    blocked: Optional[Set[frozenset]] = None,
) -> dict:
    """Shortest path with a binary min-heap (priority queue).

    Time:  O((V + E) log V) with a heap  (O(V^2) with a plain array scan).
    Space: O(V + E) for distances, predecessors and the heap.
    Works only with non-negative weights, which our roads always have.
    """
    error = _check_endpoints(g, source, target)
    if error:
        return error
    blocked = _blocked_set(blocked)
    tie = itertools.count()                      # deterministic tie-breaking
    dist: Dict[str, float] = {source: 0.0}
    prev: Dict[str, str] = {}
    heap = [(0.0, next(tie), source)]
    settled: Set[str] = set()

    while heap:
        d, _, u = heapq.heappop(heap)
        if u in settled:                         # skip stale heap entries
            continue
        settled.add(u)
        if target is not None and u == target:
            break
        for v, edge in g.neighbours(u, blocked):
            nd = d + g.edge_cost(u, v, mode)
            if nd < dist.get(v, INF):
                dist[v] = nd
                prev[v] = u
                heapq.heappush(heap, (nd, next(tie), v))

    explored = len(settled)
    if target is None:
        return _result(distances=dist, prev=prev, explored=explored, found=True)
    if target not in dist:
        return _result(distances=dist, prev=prev, explored=explored,
                       note="Destination is unreachable (roads may be blocked).")
    return _result(
        path=_reconstruct(prev, source, target), cost=dist[target],
        explored=explored, found=True, distances=dist, prev=prev,
    )


# ---------------------------------------------------------------------------
# 2. Bellman-Ford - comparison algorithm
# ---------------------------------------------------------------------------
def bellman_ford(
    g: Graph,
    source: str,
    target: Optional[str] = None,
    mode: str = "distance",
    blocked: Optional[Set[frozenset]] = None,
) -> dict:
    """Relax every road V-1 times; can also detect negative cycles.

    Time:  O(V * E).   Space: O(V).
    Slower than Dijkstra here, but the only simple choice if roads could have
    negative weights (e.g. toll rebates).
    """
    error = _check_endpoints(g, source, target)
    if error:
        return error
    blocked = _blocked_set(blocked)
    arcs = [
        (u, v, g.edge_cost(u, v, mode))
        for u in g.adj
        for v, _edge in g.neighbours(u, blocked)
    ]
    dist: Dict[str, float] = {n: INF for n in g.nodes}
    dist[source] = 0.0
    prev: Dict[str, str] = {}
    touched: Set[str] = set()

    for _ in range(len(g.nodes) - 1):
        changed = False
        for u, v, w in arcs:
            if dist[u] + w < dist[v] - 1e-12:
                dist[v] = dist[u] + w
                prev[v] = u
                touched.add(v)
                changed = True
        if not changed:                         # early exit when settled
            break

    # One more pass detects a negative cycle reachable from the source.
    for u, v, w in arcs:
        if dist[u] + w < dist[v] - 1e-12:
            return _result(distances=dist, explored=len(touched),
                           note="Negative cycle detected - no finite shortest path.")

    if target is None:
        return _result(distances=dist, explored=len(touched), found=True)
    if dist[target] == INF:
        return _result(distances=dist, explored=len(touched),
                       note="Destination is unreachable (roads may be blocked).")
    return _result(
        path=_reconstruct(prev, source, target), cost=dist[target],
        explored=len(touched), found=True, distances=dist,
    )


# ---------------------------------------------------------------------------
# 3. A* search - comparison algorithm
# ---------------------------------------------------------------------------
def a_star(
    g: Graph,
    source: str,
    target: Optional[str] = None,
    mode: str = "distance",
    blocked: Optional[Set[frozenset]] = None,
) -> dict:
    """A* = Dijkstra + an admissible Euclidean heuristic.

    h(n) = straight-line km to the goal  (distance mode)
         = straight-line km / fastest road speed  (time mode)
    Because a straight line is never longer than a real road path and no road
    is faster than the fastest road, h never overestimates => optimal path.

    Time: O((V + E) log V) typical, but often explores far fewer nodes.
    Space: O(V).
    """
    error = _check_endpoints(g, source, target)
    if error:
        return error
    if target is None:                          # a heuristic needs a goal
        return dijkstra(g, source, None, mode, blocked)

    blocked = _blocked_set(blocked)
    tx, ty = g.nodes[target]["x"], g.nodes[target]["y"]
    speed = max_effective_speed(g) if mode == "time" else 1.0

    def heuristic(node: str) -> float:
        nx, ny = g.nodes[node]["x"], g.nodes[node]["y"]
        return math.hypot(nx - tx, ny - ty) / speed

    tie = itertools.count()
    gscore: Dict[str, float] = {source: 0.0}
    came_from: Dict[str, str] = {}
    heap = [(heuristic(source), next(tie), source)]
    closed: Set[str] = set()

    while heap:
        _f, _, u = heapq.heappop(heap)
        if u in closed:
            continue
        closed.add(u)
        if u == target:
            break
        for v, _edge in g.neighbours(u, blocked):
            tentative = gscore[u] + g.edge_cost(u, v, mode)
            if tentative < gscore.get(v, INF):
                gscore[v] = tentative
                came_from[v] = u
                heapq.heappush(heap, (tentative + heuristic(v), next(tie), v))

    if target not in gscore:
        return _result(explored=len(closed),
                       note="Destination is unreachable (roads may be blocked).")
    return _result(
        path=_reconstruct(came_from, source, target), cost=gscore[target],
        explored=len(closed), found=True, distances=gscore,
    )


# ---------------------------------------------------------------------------
# 4. Floyd-Warshall - all pairs, comparison
# ---------------------------------------------------------------------------
def floyd_warshall(
    g: Graph,
    source: str,
    target: Optional[str] = None,
    mode: str = "distance",
    blocked: Optional[Set[frozenset]] = None,
) -> dict:
    """All-pairs shortest paths via dynamic programming.

    Time:  O(V^3).   Space: O(V^2).
    Too slow for big road networks, but gives every pair at once and also
    works with negative (non-cycle) weights.
    """
    error = _check_endpoints(g, source, target)
    if error:
        return error
    blocked = _blocked_set(blocked)
    names = list(g.nodes)
    index = {name: i for i, name in enumerate(names)}
    n = len(names)
    dist = [[INF] * n for _ in range(n)]
    nxt: List[List[Optional[int]]] = [[None] * n for _ in range(n)]
    for i in range(n):
        dist[i][i] = 0.0
        nxt[i][i] = i
    for key, _edge in g.edges.items():
        u, v = tuple(key)
        if key in blocked or u not in index or v not in index:
            continue
        i, j = index[u], index[v]
        cost = g.edge_cost(u, v, mode) if v in g.adj[u] else g.edge_cost(v, u, mode)
        if cost < dist[i][j]:
            dist[i][j] = dist[j][i] = cost
            nxt[i][j] = j
            nxt[j][i] = i

    for k in range(n):
        for i in range(n):
            if dist[i][k] == INF:
                continue
            for j in range(n):
                if dist[k][j] == INF:
                    continue
                if dist[i][k] + dist[k][j] < dist[i][j]:
                    dist[i][j] = dist[i][k] + dist[k][j]
                    nxt[i][j] = nxt[i][k]

    si = index[source]
    distances = {name: dist[si][j] for name, j in index.items()}
    if target is None:
        return _result(distances=distances, explored=n, found=True)

    ti = index[target]
    if dist[si][ti] == INF:
        return _result(distances=distances, explored=n,
                       note="Destination is unreachable (roads may be blocked).")
    path = [source]                 # standard next-hop chain reconstruction
    i, j = si, ti
    while i != j:
        step = nxt[i][j]
        if step is None:
            return _result(distances=distances, explored=n,
                           note="Could not rebuild path.")
        i = step
        path.append(names[i])
    return _result(path=path, cost=dist[si][ti], explored=n, found=True,
                   distances=distances)


# ---------------------------------------------------------------------------
# 5. Extra feature: nearest hospital from one Dijkstra run
# ---------------------------------------------------------------------------
def nearest_hospital(
    g: Graph,
    source: str,
    mode: str = "distance",
    blocked: Optional[Set[frozenset]] = None,
) -> dict:
    """Find the closest hospital using ONE Dijkstra run over all nodes.

    Time: O((V + E) log V), the same as one Dijkstra (not one run per hospital).
    Space: O(V).
    """
    if source not in g.nodes:
        return _result(note=f"Source '{source}' is not in the graph.")
    hospitals = g.hospitals
    if not hospitals:
        return _result(note="This graph has no hospitals.")

    result = dijkstra(g, source, None, mode, blocked)   # single run
    best = min(hospitals, key=lambda h: result["distances"].get(h, INF))
    if result["distances"].get(best, INF) == INF:
        return _result(explored=result["nodes_explored"],
                       note="No hospital is reachable (roads may be blocked).")
    path = _reconstruct(result["prev"], source, best)
    return _result(
        path=path, cost=result["distances"][best],
        explored=result["nodes_explored"], found=True,
        distances=result["distances"], prev=result["prev"],
        note=f"Nearest hospital: {best}",
    )


# ---------------------------------------------------------------------------
# 6. Dispatcher + information shown in the UI
# ---------------------------------------------------------------------------
def run_algorithm(
    algorithm: str,
    g: Graph,
    source: str,
    target: Optional[str],
    mode: str = "distance",
    blocked: Optional[Set[frozenset]] = None,
) -> dict:
    """Call one algorithm by its display name (O(1) dispatch)."""
    functions = {
        "Dijkstra": dijkstra,
        "Bellman-Ford": bellman_ford,
        "A* Search": a_star,
        "Floyd-Warshall": floyd_warshall,
    }
    if algorithm not in functions:
        return _result(note=f"Unknown algorithm: {algorithm}")
    return functions[algorithm](g, source, target, mode, blocked)


ALGORITHM_INFO = {
    "Dijkstra": {
        "time": "O((V + E) log V)",
        "space": "O(V + E)",
        "best": "O(E log V) with a heap",
        "average": "O((V + E) log V)",
        "worst": "O((V + E) log V)",
        "note": "Main algorithm. Needs non-negative weights; uses a min-heap.",
    },
    "Bellman-Ford": {
        "time": "O(V · E)",
        "space": "O(V)",
        "best": "O(E) when no relaxations change (early exit)",
        "average": "O(V · E)",
        "worst": "O(V · E), plus negative-cycle detection",
        "note": "Works with negative edges, so useful for toll rebates.",
    },
    "A* Search": {
        "time": "O((V + E) log V) worst, often much less",
        "space": "O(V)",
        "best": "O(E) on a direct route (few nodes expanded)",
        "average": "Depends on heuristic quality",
        "worst": "O((V + E) log V) if h = 0",
        "note": "Fastest here because the straight-line heuristic guides it.",
    },
    "Floyd-Warshall": {
        "time": "O(V³)",
        "space": "O(V²)",
        "best": "O(V³)",
        "average": "O(V³)",
        "worst": "O(V³)",
        "note": "All-pairs answer; only practical for small graphs (~<= 200).",
    },
}

DIJKSTRA_PSEUDOCODE = """\
function Dijkstra(Graph, source, destination):
    dist[source]  <- 0                      # best known cost so far
    dist[others]  <- infinity
    push (0, source) into a MIN-HEAP        # priority queue
    visited <- empty set

    while heap is not empty:
        (d, u) <- pop smallest from heap
        if u in visited: continue           # ignore old entries
        visited.add(u)
        if u == destination: break          # its cost is final

        for each neighbour v of u:          # skip blocked roads
            new_cost <- d + cost(u, v)      # km, or hours with traffic
            if new_cost < dist[v]:
                dist[v] <- new_cost
                previous[v] <- u
                push (new_cost, v) into heap

    rebuild path by following previous[] from destination back to source
    return path, dist[destination], number_of_visited_nodes
"""

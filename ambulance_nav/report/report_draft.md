# Intelligent Ambulance Navigation and Route Optimization System

*A Design and Analysis of Algorithms (DAA) minor project report*

---

## 1. Abstract

Emergency response depends on choosing the **nearest hospital** and reaching
it in the least possible time. This project's primary feature answers exactly
that question: from the ambulance's current location, a single Dijkstra search
over a weighted city graph ranks every hospital and sends the ambulance to the
best one. Locations are vertices; roads are edges carrying distance in km and a
traffic factor. If a road is blocked, the same search is rerun and the app
shows the original route, the detour, the extra distance/time and any change
of destination. Supporting analysis is provided by three more hand-written
shortest-path algorithms — Bellman-Ford, A* and Floyd-Warshall — together with
runtime experiments and complexity theory. Data can come from an editable
table, CSV upload or a live OpenStreetMap network converted into our own
adjacency-list structure. The Streamlit interface puts the dispatch flow in
the very first tab; the remaining tabs explain and validate the decision.
Results show Dijkstra is the best general choice for non-negative road costs,
A* explores far fewer nodes, Bellman-Ford is slower but handles negative
weights, and Floyd-Warshall is impractical beyond a few hundred nodes.

## 2. Problem Statement

Given the ambulance's current location and a city road network (edges with a
length in km and a traffic multiplier), the **primary problem** is:

1. find the **nearest hospital** in one Dijkstra run, optimising either
   *fastest time* (default) or *shortest distance*;
2. display the chosen hospital, the full route, its distance and its estimated
   time, and rank all other hospitals so the choice is explainable;
3. when a road is blocked, recompute and report the detour, the extra
   distance/time and any change of destination.

Supporting questions answered in the remaining tabs are:

4. Do Bellman-Ford, A* and Floyd-Warshall give the same cost on the same graph?
5. How does measured runtime grow with graph size, and does theory predict it?

All core shortest-path algorithms must be implemented manually; library
shortest-path routines may not be used.

## 3. Objectives

- **Primary:** from the ambulance location, run one Dijkstra search and send it
  to the nearest hospital by time (default) or distance, with a ranked list of
  all hospitals and a clearly marked route.
- **Primary:** handle a blocked road by recomputing the route and explaining the
  detour and any change of destination.
- Build a graph data model where nodes carry coordinates and hospital flags and
  edges carry distance, traffic and speed; support manual entry, CSV and OSM
  map data in the same structure.
- **Supporting:** implement Bellman-Ford, A* and Floyd-Warshall manually and
  verify they agree with Dijkstra on the same graph.
- **Supporting:** measure runtime for 10–1000 nodes and explain growth with
  complexity analysis.

## 4. Real-world Relevance

Ambulance dispatch is a classic shortest-path problem. Distance alone is not
enough: a shorter road through a congested market may take longer than a longer
open road. Weighting edges by traffic converts the problem into minimum-time
routing. Finding the nearest hospital from a single search saves computation,
and quickly recomputing after a road closure (accident, flood, construction) is
essential in practice. The same model applies to fire brigades, delivery
vehicles, bus routing and disaster evacuation planning.

## 5. Data Sources and Input Methods

All three modes produce the **same** `Graph` object, so the algorithms never
need to know where the data came from.

### 5.1 Manual Entry
An editable `st.data_editor` table of locations (`name, x, y, is_hospital`)
and one of roads (`from, to, distance_km, traffic_factor`), with add/remove row
buttons and a "Load sample city" button. A random graph generator (node count
and density) is also provided. Validation rejects empty or duplicate names,
unknown node names in roads, duplicate roads, non-numeric values and
non-positive distances.

### 5.2 CSV Upload
The user uploads `nodes.csv` and `edges.csv`; downloadable templates are
available in the sidebar and working examples are in `sample_data/`. The same
validation is applied. Example:

```csv
name,x,y,is_hospital
Ambulance Station,0,0,False
Hospital A,8,6,True
```

```csv
from,to,distance_km,traffic_factor
Ambulance Station,Hospital A,8.0,1.2
```

### 5.3 Real Map Mode (OpenStreetMap)
A place name and a radius (default 2000 m, maximum 3000 m) are geocoded with
`geopy`/Nominatim; `osmnx` downloads the drivable network. Our converter
`osm_to_graph()` creates adjacency-list nodes with local x/y in km (for A*) and
keeps latitude/longitude for drawing. Edge length comes from the OSM `length`
tag in metres (converted to km); speed comes from `maxspeed` (mph converted to
km/h, default 50 km/h when missing). Hospitals are fetched with the OSM tag
`amenity=hospital` and snapped to road nodes. The ambulance start is geocoded
from a typed place or chosen from the node list and snapped to the nearest
road node. Downloads are cached with `st.cache_data`; if the network is
unavailable, the app warns and falls back to the sample city. Only Dijkstra,
Bellman-Ford and A* are used here; Floyd-Warshall is skipped.

## 6. System Design (Modules)

```
                +-------------------+
                |  Data Source UI   |
                | manual | CSV | OSM|
                +---------+---------+
                          v
                +-------------------+
                |   graph_utils.py  |
                | Graph (adjacency) |
                | validate / convert|
                +---------+---------+
                          v
                +-------------------+
                |  algorithms.py    |
                | Dijkstra | BF | A*| | Floyd-Warshall
                | nearest hospital  | | blocked roads
                +---------+---------+
                          v
              +------------------------+
              |       app.py (UI)      |
              | Route | Compare | Bench|
              | Theory                |
              +---------+--------------+
                        v
              +-------------------------+
              | benchmark.py -> report/ |
              | CSV + PNG charts        |
              +-------------------------+
```

| Module | Responsibility |
| --- | --- |
| `graph_utils.py` | Own `Graph` class, sample city, random generator, validation, CSV templates, OSM conversion, geocoding/snapping, drawing helpers. |
| `algorithms.py` | All shortest-path logic, nearest hospital, result format, complexity metadata. |
| `app.py` | Title page, Data Source sidebar and five tabs; the first tab (**Emergency Dispatch**) is the primary nearest-hospital flow, and the rest are supporting analysis. Timings use `time.perf_counter()`. |
| `benchmark.py` | Scalability experiments and report asset generation. |
| `tests.py` | Correctness checks. |

## 7. Algorithms (Pseudocode and Explanation)

### 7.1 Dijkstra with a min-heap — main algorithm
Repeatedly settle the unsettled node with the smallest known distance. A
binary heap gives O(log V) extract/min and insert. When a shorter route to a
neighbour is found, update it and push a new heap entry; stale entries are
ignored with a `visited` set.

```
dist[source] = 0; dist[others] = infinity
push (0, source) into min-heap; visited = {}
while heap not empty:
    (d, u) = pop smallest; if u visited: continue
    visited.add(u); if u == destination: break
    for each neighbour v of u (skip blocked roads):
        nd = d + cost(u, v)          // km, or hours with traffic
        if nd < dist[v]:
            dist[v] = nd; previous[v] = u; push (nd, v)
return reconstructed path, dist[destination], |visited|
```

### 7.2 Bellman-Ford
Relax every edge V-1 times. After V-1 rounds, if any edge can still be
relaxed, a negative cycle exists. It is slower than Dijkstra but tolerates
negative edge weights.

```
for i = 1 .. V-1:
    changed = false
    for each directed edge (u, v, w):
        if dist[u] + w < dist[v]: dist[v] = dist[u] + w; previous[v] = u; changed = true
    if not changed: break
if any edge still relaxable: report negative cycle
```

### 7.3 A* Search
Same as Dijkstra but nodes are ordered by `f(n) = g(n) + h(n)`, where `g` is
the cost so far and `h` is the straight-line distance to the destination.
In distance mode `h` is Euclidean km; in time mode it is Euclidean km divided
by the fastest effective road speed. This never overestimates the true cost
(admissible), so A* remains optimal but usually expands far fewer nodes.

```
open = [(h(source), source)]; g[source] = 0; closed = {}
while open not empty:
    u = pop node with smallest f; if u in closed: continue
    closed.add(u); if u == destination: break
    for each neighbour v:
        if g[u] + cost(u,v) < g[v]:
            g[v] = g[u] + cost(u,v); previous[v] = u
            push (g[v] + h(v), v)
```

### 7.4 Floyd-Warshall
Dynamic programming over an intermediate vertex `k`: `dist[i][j]` may improve
via `k`. `next[i][j]` records the next hop so any path can be reconstructed.
It answers all pairs at once but needs O(V³) time and O(V²) memory.

```
dist[i][j] = direct edge cost (or infinity); dist[i][i] = 0
for k in vertices:
    for i in vertices:
        for j in vertices:
            if dist[i][k] + dist[k][j] < dist[i][j]:
                dist[i][j] = dist[i][k] + dist[k][j]; next[i][j] = next[i][k]
```

### 7.5 Extras
- **Nearest hospital (primary):** run Dijkstra once from the ambulance with no
  fixed target, take the minimum final cost among hospital nodes, and rank all
  hospitals from that same result — O((V+E) log V) instead of one search per
  hospital. With a blocked road, rerun and compare the original and detour
  routes; if the chosen hospital changes, say so explicitly.
- **Blocked road:** the blocked pair is stored as a canonical `frozenset{u,v}`;
  every algorithm skips it, producing a detour or a clear "unreachable" result.

## 8. Time and Space Complexity

| Algorithm | Best | Average | Worst | Space | Note |
| --- | --- | --- | --- | --- | --- |
| Dijkstra + heap | O(E log V) | O((V+E) log V) | O((V+E) log V) | O(V+E) | With an array instead of a heap: O(V²). |
| Bellman-Ford | O(E) early exit | O(V·E) | O(V·E) | O(V) | Also detects negative cycles. |
| A* | O(E) direct route | depends on h | O((V+E) log V) | O(V) | h = 0 degenerates to Dijkstra. |
| Floyd-Warshall | O(V³) | O(V³) | O(V³) | O(V²) | All-pairs; small graphs only. |

Road weights are non-negative, so Dijkstra is valid. A* is fastest when a good
geometric heuristic exists (real maps). Bellman-Ford would be preferred if
toll rebates created negative edges. Floyd-Warshall is useful when many
source-destination queries must be answered on a small graph.

## 9. Sample Inputs and Outputs

Input: built-in sample city (18 nodes, 33 roads, hospitals A/B/C), source
`Ambulance Station`, destination `Mall`, mode *distance*.

```
Route : Ambulance Station → Station Road → Industrial Area → Bridge → Mall
Cost  : 18.79 km
Nodes explored: Dijkstra 17, Bellman-Ford 17, A* 7, Floyd-Warshall 18
```

All four algorithms report **18.79 km**; A* explores the fewest nodes.

**Primary flow — Emergency Dispatch**, ambulance at `Ambulance Station`, mode
*distance* (the UI default is *fastest time*):

```
Go to  : Hospital A
Route  : Ambulance Station → Station Road → Bus Stand → Hospital A
Cost   : 11.09 km
```

The ranked table (all hospitals from the same single Dijkstra run) is:

| Hospital | Distance (km) | Time (min) | Route |
| --- | --- | --- | --- |
| Hospital A (chosen) | 11.09 | 14.7 | Station → Station Road → Bus Stand → Hospital A |
| Hospital B | 14.10 | 16.9 | Station → Station Road → Hospital B |
| Hospital C | 13.03 | 15.6 | Station → Residential Area → Lake View → Hospital C |

Blocking `Ambulance Station ↔ Station Road` makes the app show the original
route, the detour and the extra km/minutes, and states explicitly if the
nearest hospital changes. Blocking every road out of the source produces
"Destination is unreachable (roads may be blocked)" without crashing.

The graph and highlighted route are saved in
`report/images/sample_city_graph.png`.

## 10. Experimental Results

Benchmark: connected random graphs of sizes 10, 50, 100, 200, 500 and 1000;
each result is the average of several runs measured with
`time.perf_counter()` (with a warm-up call). Full data:
`report/benchmark_results.csv`.

| Nodes | Edges | Dijkstra (ms) | Bellman-Ford (ms) | A* (ms) | Floyd-Warshall (ms) |
| --- | --- | --- | --- | --- | --- |
| 10 | 19 | 0.05 | 0.10 | 0.10 | 0.56 |
| 50 | 133 | 0.56 | 1.82 | 0.30 | 121.08 |
| 100 | 283 | 0.48 | 1.21 | 0.19 | 496.23 |
| 200 | 614 | 0.07 | 4.14 | 0.04 | 2,007.89 |
| 500 | 1463 | 0.70 | 21.35 | 0.19 | skipped (> 200) |
| 1000 | 3031 | 6.69 | 18.67 | 2.82 | skipped (> 200) |

Charts:

- `report/images/runtime_vs_nodes.png` — runtime vs nodes (linear axis).
- `report/images/runtime_log_scale.png` — the same data on a log y-axis.
- `report/images/sample_city_graph.png` — sample city with a highlighted route.

![Runtime vs nodes](images/runtime_vs_nodes.png)

![Runtime log scale](images/runtime_log_scale.png)

## 11. Comparison and Discussion

- **Cost:** all four algorithms produce the same optimal cost, which validates
  the implementations (also checked in `tests.py`).
- **Work done:** A* expands dramatically fewer nodes than Dijkstra on both the
  sample graph and larger random graphs because the Euclidean lower bound
  focuses the search toward the hospital.
- **Runtime:** Dijkstra and A* stay close to O((V+E) log V) and scale to 1000
  nodes. Bellman-Ford grows roughly with V·E and becomes tens of milliseconds
  at 1000 nodes. Floyd-Warshall's cubic growth is dramatic: about 2 seconds at
  200 nodes, hence the deliberate cap.
- **Robustness:** blocking roads and unreachable destinations are handled with
  explicit messages rather than exceptions crashing the app.
- **Note on timings:** very small graphs have runtimes of a fraction of a
  millisecond, so Python/Streamlit overhead can dominate; the charts and the
  log-scale view make the asymptotic trends clearer.

## 12. Conclusion

The project successfully solves its primary problem: sending an ambulance to
the nearest hospital from one Dijkstra run, with an explainable ranking of all
hospitals and a detour report when a road is closed. Dijkstra with a heap is
the most dependable choice
for non-negative road weights; A* is preferable when coordinates are available
because it reaches the same answer while exploring fewer nodes; Bellman-Ford is
the theoretical fallback for negative edges; Floyd-Warshall is useful only for
all-pairs queries on small graphs. Supporting manual, CSV and live OSM inputs
shows that the same algorithms work on both a classroom example and a real
city map.

## 13. Limitations and Future Scope

**Limitations**

- Real map mode needs internet access; the app falls back to the sample city
  when downloads fail.
- One-way streets are simplified to two-way roads so that a blocked road has a
  single canonical identity.
- Traffic factors are static; A*'s heuristic assumes coordinate units are km.
- Emergency Dispatch handles one ambulance at a time; it picks the best
  hospital automatically rather than letting the user choose a destination.

**Future Scope**

- Live traffic data (speed feeds) to update edge weights in real time.
- Real maps with turn restrictions, one-way roads and live road closures.
- Multiple ambulances with assignment (Hungarian method) and load balancing.
- Time-dependent shortest paths (rush-hour schedules) and ETA prediction.
- Bidirectional A* and contraction hierarchies for very large networks.

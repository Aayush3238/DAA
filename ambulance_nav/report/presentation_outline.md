# Presentation Outline (12 slides)

Project: **Intelligent Ambulance Navigation and Route Optimization System**

---

### Slide 1 — Title
**Intelligent Ambulance Navigation and Route Optimization System**
A DAA minor project — graph-based shortest paths.

*Speaker notes:* "Good morning. Our project finds the shortest and fastest route
for an ambulance to reach a hospital using algorithms we implemented ourselves,
not library functions."

### Slide 2 — Problem and Motivation
- Every second matters in an emergency.
- Shortest distance ≠ fastest time (traffic).
- Need to react when a road is blocked.

*Speaker notes:* "A 5 km road through a crowded market can be slower than an
8 km open road. So we model both distance and traffic."

### Slide 3 — Objectives
- Model the city as a weighted graph.
- Implement Dijkstra, Bellman-Ford, A*, Floyd-Warshall manually.
- Nearest hospital in one search; block a road and recompute.
- Compare algorithms theoretically and experimentally.

### Slide 4 — Data Sources and Input Methods
- **Manual:** editable locations/roads tables + sample city + random graph.
- **CSV:** `nodes.csv`, `edges.csv` with downloadable templates.
- **Real map:** OSMnx drivable network + geopy geocoding + hospital fetch.
- All three produce the same internal adjacency-list graph.

*Speaker notes:* "This was an important change request: data is not hardcoded.
Whatever the source, we convert everything into our own Graph class."

### Slide 5 — Graph Model and Cost
- Node = location (x, y, is_hospital).
- Edge = road (distance_km, traffic_factor, speed_kmh).
- Distance mode: cost = km.
- Time mode: cost = km × traffic / speed (hours → minutes).

*Speaker notes:* "Our roads are stored once as a canonical pair of endpoints,
so blocking a road is unambiguous."

### Slide 6 — Dijkstra (Main Algorithm)
- Min-heap (`heapq`) of (distance, node).
- Settle the closest node, relax its neighbours.
- Stale heap entries skipped with a visited set.
- Stops early when the destination is settled.

*Speaker notes:* "Heap gives O((V+E) log V); with a plain array scan it would be
O(V²). Dijkstra requires non-negative weights, which our roads satisfy."

### Slide 7 — Other Algorithms
- Bellman-Ford: relax all edges V-1 times, O(V·E), handles negative weights.
- A*: `f = g + h` with Euclidean lower bound; optimal, fewer nodes explored.
- Floyd-Warshall: all-pairs DP, O(V³), O(V²) space, small graphs only.

*Speaker notes:* "We implemented all of them so we can compare cost and work."

### Slide 8 — Extras
- Nearest hospital: one Dijkstra run, then minimum distance among hospitals.
- Blocked road: canonical edge key removed by every algorithm → detour.
- Unreachable destinations → friendly message, no crash.

### Slide 9 — Demo: Route Finder
(Show the Streamlit app.)
- Load sample city, choose source/destination, mode, algorithm.
- Highlighted red route on the graph.
- Path, km, minutes, nodes explored, milliseconds.
- Show nearest hospital and a blocked-road detour.

*Speaker notes:* "Notice A* explores only 7 nodes where Dijkstra explores 17,
yet both return the same 18.79 km route."

### Slide 10 — Comparison Tab
- Table: path cost, time (ms), nodes explored, theoretical complexity.
- Bar chart of measured runtimes.

*Speaker notes:* "All algorithms agree on cost — this validates the code.
Differences are in how much work they do."

### Slide 11 — Performance Analysis
- Graph sizes 10 → 1000, average of several runs, `perf_counter`.
- Line chart (linear and log scale) saved in `report/images/`.
- Floyd-Warshall capped at 200 nodes.

*Speaker notes:* "Dijkstra and A* stay nearly flat, Bellman-Ford grows, and
Floyd-Warshall shoots up cubically — exactly as the theory predicts."

### Slide 12 — Conclusion, Limitations, Future Scope
- Conclusion: Dijkstra is the reliable main choice; A* explores less; BF is the
  fallback for negative edges; FW only for small graphs.
- Limitations: static traffic, simplified one-way roads, offline fallback.
- Future: live traffic, real maps, multiple ambulances, bidirectional A*.

*Speaker notes:* "Theory and experiment agree. Thank you — questions?"

# Presentation Outline (12 slides)

Project: **Intelligent Ambulance Navigation and Route Optimization System**

---

### Slide 1 — Title
**Intelligent Ambulance Navigation and Route Optimization System**
A DAA minor project — **send an ambulance to the nearest hospital** using
graph shortest paths written by hand.

*Speaker notes:* "Good morning. Our main question is simple: an ambulance is
somewhere in the city — which hospital should it go to, and how does it get
there fastest? We answer it with our own shortest-path code, not library calls."

### Slide 2 — Problem and Motivation
- Every second matters in an emergency.
- The nearest hospital by km is not always the nearest by time (traffic).
- The answer must be explainable, and must survive a road closure.
- Distance alone ≠ fastest time.

*Speaker notes:* "A 5 km road through a crowded market can be slower than an
8 km open road. So we weight roads by traffic and optimise for time by default."

### Slide 3 — Objectives (primary first)
**Primary**
- From the ambulance location, run **one Dijkstra search** and choose the
  hospital with the minimum cost.
- Show the route, distance, time and a ranking of all hospitals.
- Recompute and explain the detour when a road is blocked.

**Supporting analysis**
- Implement Bellman-Ford, A* and Floyd-Warshall manually and compare them.
- Benchmark runtimes and explain them with complexity theory.

### Slide 4 — Demo: Emergency Dispatch (primary feature)
(Open the app first tab — no other tab needed for the core task.)
- Select the ambulance's current location.
- Toggle **Fastest time** (default) / **Shortest distance**.
- Press **Find Nearest Hospital**.
- Big "Go to: Hospital A", route as text, km and minutes.
- Red route on the graph with the chosen hospital marked by a star.

*Speaker notes:* "This is the first screen a user sees. One click gives the
dispatch decision. The answer is 14.7 minutes to Hospital A on our sample city."

### Slide 5 — Sample Data and Input Sources
- **Sample city:** 18 named locations, 33 roads, 3 hospitals; start =
  *Ambulance Station*. Road distance = straight-line km, traffic 1.0–1.6.
- **Manual:** editable locations/roads tables + random graph generator.
- **CSV:** `nodes.csv`, `edges.csv` with downloadable templates.
- **Real map:** OSMnx drivable roads + geopy geocoding + hospital fetch.
- All sources become the same internal adjacency-list graph.

*Speaker notes:* "Data is not hardcoded. Whatever the source, we convert it to
our own Graph class, so the dispatch algorithm never changes."

### Slide 6 — Graph Model and Cost
- Node = location (x, y, is_hospital).
- Edge = road (distance_km, traffic_factor, speed_kmh).
- Distance mode: cost = km.
- Time mode: cost = km × traffic / speed (hours → minutes).
- Roads stored once as a canonical pair → blocking is unambiguous.

### Slide 7 — Dijkstra: the engine of the primary feature
- Min-heap (`heapq`) of (cost, node); settle closest node first.
- Relax neighbours; skip stale heap entries with a visited set.
- **One run with no fixed target** gives final costs to *all* hospitals;
  take the minimum instead of running Dijkstra once per hospital.
- O((V+E) log V), needs non-negative weights — true for our roads.

*Speaker notes:* "This is the key design choice: a single Dijkstra run answers
the nearest-hospital question and also gives us the ranking table for free."

### Slide 8 — Ranking and Blocked-Road Detour
- Ranked table of all hospitals (name, km, minutes, route); chosen row
  highlighted, unreachable shown as "Unreachable".
- Block/unblock a road in Emergency Dispatch — recomputation is automatic.
- Show original route vs detour, extra km/minutes, and explicitly say if the
  destination changed, e.g. "Detour changes destination from Hospital B to
  Hospital A".

*Speaker notes:* "This makes the decision auditable: the dispatcher sees why
one hospital won, and what changes when a road is closed."

### Slide 9 — Other Algorithms (supporting)
- Bellman-Ford: relax all edges V−1 times, O(V·E), handles negative weights.
- A*: `f = g + h` with Euclidean lower bound; optimal, fewer nodes explored.
- Floyd-Warshall: all-pairs DP, O(V³), O(V²) space, small graphs only.

*Speaker notes:* "They are not needed for the primary dispatch decision; they
validate it and show the trade-offs we studied in DAA."

### Slide 10 — Algorithm Comparison Tab
- Same source and destination for all algorithms.
- Table: path cost, time (ms), nodes explored, theoretical complexity.
- Bar chart of measured runtimes.
- All algorithms agree on cost — validates the implementations.

### Slide 11 — Performance Analysis Tab
- Graph sizes 10 → 1000, average of several runs, `time.perf_counter`.
- Line charts (linear and log) saved in `report/images/`; CSV download.
- Floyd-Warshall capped at 200 nodes.

*Speaker notes:* "Dijkstra and A* stay nearly flat, Bellman-Ford grows, and
Floyd-Warshall shoots up cubically — exactly as theory predicts."

### Slide 12 — Conclusion, Limitations, Future Scope
- Conclusion: one Dijkstra run reliably picks the nearest hospital; A* explores
  less; BF is the fallback for negative edges; FW only for small graphs.
- Limitations: static traffic, simplified one-way roads, offline map fallback,
  one ambulance at a time.
- Future: live traffic, real maps with closures, multiple ambulances,
  bidirectional A*.

*Speaker notes:* "Our primary goal is solved and explainable; the rest of the
project tests and documents the algorithm choices behind it. Thank you —
questions?"

# Likely Viva Questions and Short Answers

**Primary feature:** the first tab, *Emergency Dispatch*, sends an ambulance to
the nearest hospital. The other tabs are supporting analysis.

1. **What is the primary goal of your project?**
   To take the ambulance's current location and, with **one Dijkstra run**,
   choose the hospital with the minimum cost (fastest time by default, or
   shortest distance), then display the route and explain the choice.

2. **What exactly does the Emergency Dispatch tab show?**
   Ambulance location selector, time/distance toggle, a *Find Nearest Hospital*
   button, a big "Go to: &lt;Hospital&gt;" answer, the route as text, distance in
   km, time in minutes, a highlighted graph/map and a ranked table of every
   hospital.

3. **How do you find the nearest hospital without running Dijkstra once per
   hospital?**
   Run Dijkstra from the ambulance with no fixed target. When it finishes,
   `dist[]` holds the best cost to every node. Take the minimum over hospital
   nodes. Cost: one O((V+E) log V) run, not H runs.

4. **How do you rank all hospitals from that single run?**
   The same result keeps `dist` and predecessor links. For each hospital we
   read its cost, rebuild its route, compute km and minutes, sort ascending and
   highlight the chosen row; unreachable hospitals are marked "Unreachable".

5. **Why is "Fastest time" the default mode?**
   In an emergency, arrival time matters more than distance. Time per road is
   `distance_km × traffic_factor / speed_kmh`, so congestion is included.

6. **What happens when a road is blocked?**
   Emergency Dispatch stores the road as a canonical `frozenset({u,v})`,
   reruns the search and shows the original route, the detour, the extra km and
   minutes, and explicitly says if the destination changed, e.g. "Detour changes
   destination from Hospital B to Hospital A".

7. **How did you represent the graph in memory?**
   An adjacency list: `Graph.nodes` maps a name to (x, y, is_hospital) and
   `Graph.adj[u]` maps each neighbour `v` to (distance_km, traffic_factor,
   speed_kmh).

8. **Why use an adjacency list rather than a matrix?**
   Road networks are sparse. A list uses O(V+E) memory and visits only existing
   roads; a matrix always uses O(V²).

9. **Why is Dijkstra suitable here?**
   All weights (km or time) are non-negative. With a min-heap it runs in
   O((V+E) log V) and settles each node once.

10. **Why does Dijkstra fail with negative weights?**
    Once a node is settled its cost is assumed final. A later negative edge
    could reduce it, breaking that assumption.

11. **Heap vs array in Dijkstra?**
    Heap extract-min/insert are O(log V) → O((V+E) log V). Scanning an array is
    O(V) per extraction → O(V²).

12. **How do you handle stale heap entries?**
    A `visited` set: a second pop of the same node is skipped. Dijkstra also
    stops early when the target is settled in the point-to-point version.

13. **Difference between Dijkstra and A\*?**
    Dijkstra orders by cost so far `g(n)`; A* orders by `f(n)=g(n)+h(n)` with a
    Euclidean lower bound. With an admissible h it is still optimal but expands
    fewer nodes.

14. **What makes the A* heuristic admissible?**
    A straight line is never longer than a real route. In time mode we divide
    by the fastest effective road speed, so h never overestimates.

15. **When would you use Bellman-Ford instead?**
    When edges can be negative (toll rebates) or a negative cycle must be
    detected. It costs O(V·E), so it is only a supporting comparison here.

16. **Why is Floyd-Warshall skipped for live maps?**
    O(V³) time and O(V²) space; a real road network has thousands of nodes. We
    cap it at 200 nodes and keep it in the comparison tab only.

17. **How did you convert map data into a graph?**
    OSMnx downloads the drivable network; we store lat/lon plus local x/y in km,
    convert OSM length (metres) to km, read `maxspeed` (fallback 50 km/h) and
    build our own adjacency list. Hospitals come from `amenity=hospital` and the
    ambulance start is geocoded with Nominatim and snapped to the nearest node.
    No OSM shortest-path function is used.

18. **How do you verify the nearest-hospital result is correct?**
    `tests.py` compares it with the minimum cost obtained by separate Dijkstra
    runs to each hospital (both modes), checks a blocked-road detour avoids the
    closed road and costs no less, and checks all algorithms agree on cost.

19. **What did the experiments show?**
    Dijkstra and A* scale close to O((V+E) log V), Bellman-Ford grows roughly
    with V·E and Floyd-Warshall grows cubically. Charts and CSV are in
    `report/`.

20. **What sample data did you use?**
    A built-in 18-location city with 33 roads and 3 hospitals, starting at
    *Ambulance Station*. Distances are straight-line km; traffic factors are
    1.0–1.6. The same data is in `sample_data/nodes.csv` and `edges.csv`.

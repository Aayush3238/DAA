# Likely Viva Questions and Short Answers

1. **What is the goal of your project?**
   To find the shortest and fastest ambulance route to a hospital using
   graph shortest-path algorithms implemented manually.

2. **How did you represent the graph in memory?**
   An adjacency list: `Graph.nodes` maps a name to its attributes (x, y,
   is_hospital) and `Graph.adj[u]` maps each neighbour `v` to the road
   attributes (distance_km, traffic_factor, speed_kmh).

3. **Why use an adjacency list instead of an adjacency matrix?**
   Road networks are sparse (few roads per location). A list uses O(V + E)
   memory and iterates only existing roads; a matrix always uses O(V²).

4. **Why is Dijkstra suitable here?**
   All edge weights (km or time) are non-negative. Dijkstra requires exactly
   that, and with a min-heap runs in O((V+E) log V), the best general choice.

5. **Why does Dijkstra fail with negative weights?**
   Once a node is settled, its distance is assumed final. A later negative edge
   could reduce it, breaking that assumption and giving a wrong answer.

6. **Heap vs array in Dijkstra — complexity difference?**
   Extract-min and insert are O(log V) with a binary heap → O((V+E) log V).
   Scanning an array is O(V) per extraction → O(V²).

7. **How do you handle stale entries in the heap?**
   A `visited`/settled set: when a node is popped for the second time we skip it.
   We also break early when the target is settled.

8. **How does your time mode work?**
   Time (hours) = distance_km × traffic_factor / speed_kmh. Traffic factor ≥ 1
   slows a road. The UI converts hours to minutes for display.

9. **Difference between Dijkstra and A\*?**
   Dijkstra expands nodes by cost so far `g(n)`; A* expands by `f(n)=g(n)+h(n)`
   where h is an estimate to the goal. With an admissible Euclidean h, A* is
   still optimal but explores fewer nodes.

10. **What makes the A* heuristic admissible?**
    Straight-line distance is never greater than any real route. In time mode
    we divide by the fastest effective road speed, so h never exceeds the true
    remaining time. Therefore A* never overestimates.

11. **When would you use Bellman-Ford instead of Dijkstra?**
    When edges can be negative (e.g. toll rebates) or when we must detect a
    negative cycle. It costs O(V·E), so it is slower.

12. **Why is Floyd-Warshall skipped in map mode?**
    It is O(V³) time and O(V²) space. A city map can have thousands of nodes,
    so it would be far too slow; we limit it to about 200 nodes.

13. **How did you find the nearest hospital efficiently?**
    One Dijkstra run from the ambulance with no fixed target, then take the
    smallest final distance among hospital nodes — not one run per hospital.

14. **How do you handle a blocked road?**
    Each road is stored once as `frozenset({u,v})`. Selected roads are skipped
    by all algorithms, which then recompute a detour; if nothing remains, we
    display "Destination is unreachable".

15. **How did you convert map data into a graph?**
    OSMnx downloads the drivable network. We walk its nodes/edges, store node
    lat/lon plus local x/y in km, convert OSM `length` (metres) to km, read
    `maxspeed` (with a 50 km/h fallback), and build our own adjacency list.
    Hospitals come from `amenity=hospital` and are snapped to road nodes;
    Nominatim geocodes the typed start place. No OSM shortest-path function is
    used — only our own Dijkstra/Bellman-Ford/A*.

16. **(Bonus) How do you know your algorithms are correct?**
    `tests.py` checks that Dijkstra, Bellman-Ford, A* and Floyd-Warshall return
    the same cost on the same graph (in both distance and time modes), that
    paths start and end correctly, that blocking works, and that an
    unreachable node returns infinity with no exception.

17. **(Bonus) What did the experiments show?**
    Dijkstra and A* scale close to O((V+E) log V); Bellman-Ford grows roughly
    with V·E; Floyd-Warshall grows cubically (seconds at 200 nodes). Charts and
    CSV are saved in `report/`.

# Intelligent Ambulance Navigation and Route Optimization System

A DAA minor project that models a city as a weighted graph and finds the best
ambulance route to a hospital using **hand-written** shortest-path algorithms.
No `networkx` shortest-path function is used; `networkx` is used only to draw
the graph, and `heapq` provides the priority queue for Dijkstra/A*.

## 1. Run it

```bash
cd ambulance_nav
pip install -r requirements.txt
streamlit run app.py
```

Open the URL shown in the terminal (normally <http://localhost:8501>).

Run the unit tests:

```bash
python -m unittest tests -v
```

Generate the report tables and charts from scratch:

```bash
python benchmark.py
```

## 1b. Deploying on Render (health endpoint)

`serve.py` starts the same app and adds `GET /health` (and `/healthz`), which
returns `{"status": "ok", "service": "ambulance-nav"}` with HTTP 200.

```bash
python serve.py          # Render supplies PORT; locally defaults to 8501
curl http://localhost:8501/health
```

In the Render dashboard (or with the included `render.yaml`):

- **Build command:** `pip install -r requirements.txt`
- **Start command:** `python serve.py`
- **Health Check Path:** `/health`

Render probes that path every few seconds. The probes are inbound HTTP GETs,
which keep a Free web service from spinning down after 15 idle minutes. If you
also use an external uptime monitor (e.g. UptimeRobot), point it at the same
URL and check for HTTP 200.

## 2. What is in each file

| File | Purpose |
| --- | --- |
| `app.py` | Streamlit UI: title/home page with the team details, sidebar controls and five tabs (Route Finder, Algorithm Comparison, Performance Analysis, Complexity and Theory, **About & Sample Data**). The last tab explains what was built, shows the 18-location sample dataset and a worked route example. |
| `algorithms.py` | Dijkstra (min-heap), Bellman-Ford, A* (Euclidean heuristic), Floyd-Warshall, nearest-hospital, dispatcher and complexity text. Each returns `path`, `cost`, `nodes_explored`, `found`, `distances`. |
| `graph_utils.py` | Our own `Graph` class (adjacency list), sample city (18 nodes), random graph generator, table validation, CSV templates, OSM-to-graph conversion, geocoding/snapping and drawing helpers. |
| `benchmark.py` | Timing experiments with `time.perf_counter()`, averaged over several runs; writes `report/benchmark_results.csv` and three PNGs in `report/images/`. |
| `tests.py` | `unittest` cases: all algorithms agree on cost (distance and time), valid path reconstruction, nearest hospital, blocked roads, and an unreachable node. |
| `sample_data/nodes.csv`, `sample_data/edges.csv` | Example CSV files in the documented format; also downloadable as templates from the UI. |
| `report/report_draft.md` | Full project report draft. |
| `report/presentation_outline.md` | 10-12 slide outline with speaker notes. |
| `report/viva_questions.md` | 15 likely viva questions with short answers. |
| `requirements.txt` | Python dependencies. |

## 3. Three data input modes (sidebar → **Data Source**)

### a) Manual Entry
- **Load sample city** resets a built-in 18-location graph (3 hospitals).
- **Random graph** lets you choose node count (5-100) and edge density.
- Two `st.data_editor` tables are editable directly:
  - Locations: `name, x, y (km), is_hospital`
  - Roads: `from, to, distance_km, traffic_factor`
- `＋` / `－` buttons add or remove rows. Input is validated on every rerun:
  negative or missing distances, unknown node names, duplicate names/roads and
  non-numeric values are reported as clear error messages.

### b) CSV Upload
Upload both files (download templates from the sidebar):

`nodes.csv`
```csv
name,x,y,is_hospital
Ambulance Station,0,0,False
Hospital A,8,6,True
```
`edges.csv`
```csv
from,to,distance_km,traffic_factor
Ambulance Station,Hospital A,8.0,1.2
```
The same validation rules apply. Real example files live in `sample_data/`.

### c) Real Map Mode (OpenStreetMap)
- Type a place/area (e.g. `Connaught Place, New Delhi`) and a radius in metres
  (default 2000, maximum 3000), then press **Fetch map data**.
- `osmnx` downloads the drivable network; `graph_utils.osm_to_graph()` converts
  it into **our own** adjacency list: length in km, speed from the OSM
  `maxspeed` tag (fallback 50 km/h), and lat/lon kept for drawing.
- Hospitals (`amenity=hospital`) are fetched with OSMnx and shown in the
  destination dropdown. The ambulance start can be typed (geocoded with
  `geopy` Nominatim) or chosen from the loaded nodes, then snapped to the
  nearest road node.
- Dijkstra, Bellman-Ford and A* run on this converted graph; Floyd-Warshall is
  skipped because it is O(V³). The route is drawn with `folium` through
  `streamlit-folium`.
- Downloads are cached with `st.cache_data`. If there is no internet, the
  place is invalid or no hospital is found, the app shows a warning and falls
  back to the sample city.

## 4. Cost model

- **Shortest distance:** edge weight = `distance_km`.
- **Fastest time:** travel time in hours = `distance_km × traffic_factor /
  speed_kmh`; traffic_factor ≥ 1 means congestion. Displayed cost is minutes.
- A road can be blocked from the sidebar; all algorithms then skip that road
  and a detour is recomputed. Selecting **Nearest hospital** runs a single
  Dijkstra from the ambulance and compares the final distances of all
  hospitals.

## 5. Algorithms at a glance

| Algorithm | Time | Space | Role |
| --- | --- | --- | --- |
| Dijkstra + heap | O((V+E) log V) | O(V+E) | Main algorithm (non-negative weights) |
| Bellman-Ford | O(V·E) | O(V) | Comparison; handles negative edges |
| A* | O((V+E) log V), often fewer nodes | O(V) | Comparison; Euclidean heuristic |
| Floyd-Warshall | O(V³) | O(V²) | All-pairs comparison, small graphs only |

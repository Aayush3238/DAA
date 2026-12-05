"""
graph_utils.py
==============
Graph data model and data-source helpers for the "Intelligent Ambulance
Navigation and Route Optimization System".

The project deliberately uses its OWN graph structure (an adjacency list) so
that the shortest-path algorithms can be written by hand. networkx is used by
the UI *only* to draw pictures, never to compute routes.

Data model
----------
* A node is a location: name, x/y coordinates (in km), is_hospital flag.
  When a node comes from OpenStreetMap we also keep lat/lon for map drawing.
* An edge is a road: distance_km, traffic_factor (>= 1 means slower traffic),
  speed_kmh (base speed). Travel time in hours = distance_km * traffic_factor
  / speed_kmh.
* Roads are stored canonically as frozenset({u, v}) so that (A, B) and (B, A)
  are the same road. This makes "block this road" unambiguous.

Every public function documents its purpose and its complexity.
"""

from __future__ import annotations

import math
import random
import re
from typing import Dict, Iterable, List, Optional, Tuple

import pandas as pd

DEFAULT_SPEED_KMH = 50.0          # Fallback speed when OSM has no maxspeed tag
NODE_COLUMNS = ["name", "x", "y", "is_hospital"]
EDGE_COLUMNS = ["from", "to", "distance_km", "traffic_factor"]


# ---------------------------------------------------------------------------
# 1. The graph structure
# ---------------------------------------------------------------------------
class Graph:
    """Small adjacency-list graph written from scratch (no networkx required).

    Complexity: add_node O(1), add_edge O(1), neighbours O(deg(u)).
    """

    def __init__(self) -> None:
        self.nodes: Dict[str, dict] = {}            # name -> attributes
        self.adj: Dict[str, Dict[str, dict]] = {}   # name -> {neighbour: edge}
        self.edges: Dict[frozenset, dict] = {}      # canonical road key -> edge

    def add_node(
        self,
        name: str,
        x: float,
        y: float,
        is_hospital: bool = False,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
    ) -> None:
        """Insert a location once; later calls only refresh its attributes."""
        self.nodes[str(name)] = {
            "x": float(x),
            "y": float(y),
            "is_hospital": bool(is_hospital),
            "lat": lat,
            "lon": lon,
        }
        self.adj.setdefault(str(name), {})

    def add_edge(
        self,
        u: str,
        v: str,
        distance_km: float,
        traffic_factor: float = 1.0,
        speed_kmh: float = DEFAULT_SPEED_KMH,
        bidirectional: bool = True,
    ) -> None:
        """Insert a weighted road, keeping the shorter road if duplicated.

        traffic_factor >= 1 slows a road down (1 = free flowing).
        """
        u, v = str(u), str(v)
        if u == v:
            return
        if u not in self.nodes or v not in self.nodes:
            raise ValueError(f"Unknown node in road: {u} <-> {v}")
        if distance_km <= 0:
            raise ValueError("distance_km must be positive")
        if traffic_factor <= 0:
            raise ValueError("traffic_factor must be positive")

        edge = {
            "distance_km": float(distance_km),
            "traffic_factor": float(traffic_factor),
            "speed_kmh": float(speed_kmh),
        }
        key = frozenset((u, v))
        existing = self.edges.get(key)
        if existing is not None and existing["distance_km"] <= edge["distance_km"]:
            return
        self.edges[key] = edge
        self.adj[u][v] = edge
        if bidirectional:
            self.adj[v][u] = edge

    def neighbours(self, u: str, blocked: Optional[set] = None):
        """Yield (neighbour, edge) pairs, skipping roads in `blocked`.

        `blocked` contains canonical frozenset({u, v}) keys.
        """
        for v, edge in self.adj.get(u, {}).items():
            if blocked and frozenset((u, v)) in blocked:
                continue
            yield v, edge

    def edge_cost(self, u: str, v: str, mode: str = "distance") -> float:
        """Return the weight of road u->v in the chosen mode (O(1)).

        distance mode -> km.  time mode -> hours (including traffic).
        """
        edge = self.adj[u][v]
        if mode == "distance":
            return edge["distance_km"]
        effective_speed = edge["speed_kmh"] / edge["traffic_factor"]
        return edge["distance_km"] / effective_speed

    @property
    def start_node(self) -> Optional[str]:
        """Return the ambulance station if one is present, else the first node."""
        for name, data in self.nodes.items():
            if "ambulance" in name.lower():
                return name
        return next(iter(self.nodes), None)

    @property
    def hospitals(self) -> List[str]:
        """Names of all hospitals in the graph."""
        return [n for n, d in self.nodes.items() if d["is_hospital"]]

    def __len__(self) -> int:
        return len(self.nodes)


# ---------------------------------------------------------------------------
# 2. Built-in sample city and random generator
# ---------------------------------------------------------------------------
def sample_city() -> Graph:
    """Build an 18-location example city with 3 hospitals (O(V + E)).

    Coordinates are in km, so straight-line (Euclidean) distance is a valid
    lower bound for A* in distance mode.
    """
    g = Graph()
    places = [
        ("Ambulance Station", 0, 0, False),
        ("Hospital A", 8, 6, True),
        ("Hospital B", 14, 1, True),
        ("Hospital C", 4, 12, True),
        ("Market", 3, 4, False),
        ("Station Road", 5, 1, False),
        ("Central Park", 6, 8, False),
        ("School", 10, 10, False),
        ("Railway Station", 12, 3, False),
        ("Mall", 16, 7, False),
        ("Lake View", 2, 10, False),
        ("Industrial Area", 9, 2, False),
        ("Bus Stand", 7, 3, False),
        ("University", 15, 12, False),
        ("Residential Area", 1, 6, False),
        ("Bridge", 11, 6, False),
        ("Civic Center", 8, 11, False),
        ("Outpost", 17, 3, False),
    ]
    for name, x, y, hospital in places:
        g.add_node(name, x, y, hospital)

    # (from, to, traffic_factor). Distance is derived from coordinates.
    roads = [
        ("Ambulance Station", "Station Road", 1.0),
        ("Ambulance Station", "Market", 1.3),
        ("Ambulance Station", "Residential Area", 1.0),
        ("Station Road", "Bus Stand", 1.2),
        ("Station Road", "Industrial Area", 1.4),
        ("Station Road", "Hospital B", 1.0),
        ("Market", "Central Park", 1.2),
        ("Market", "Bus Stand", 1.1),
        ("Market", "Residential Area", 1.0),
        ("Market", "Lake View", 1.3),
        ("Residential Area", "Lake View", 1.0),
        ("Lake View", "Hospital C", 1.0),
        ("Lake View", "Central Park", 1.5),
        ("Central Park", "Hospital A", 1.1),
        ("Central Park", "Civic Center", 1.0),
        ("Central Park", "School", 1.2),
        ("Bus Stand", "Industrial Area", 1.6),
        ("Bus Stand", "Hospital A", 1.2),
        ("Industrial Area", "Hospital B", 1.3),
        ("Industrial Area", "Bridge", 1.4),
        ("Hospital A", "Bridge", 1.0),
        ("Hospital A", "School", 1.0),
        ("Hospital A", "Civic Center", 1.1),
        ("Bridge", "Railway Station", 1.2),
        ("Bridge", "Mall", 1.3),
        ("Railway Station", "Hospital B", 1.1),
        ("Railway Station", "Outpost", 1.0),
        ("Mall", "University", 1.2),
        ("Mall", "Outpost", 1.0),
        ("School", "University", 1.0),
        ("School", "Civic Center", 1.0),
        ("Civic Center", "Hospital C", 1.2),
        ("Hospital B", "Outpost", 1.0),
    ]
    for u, v, traffic in roads:
        a, b = g.nodes[u], g.nodes[v]
        distance = round(math.hypot(a["x"] - b["x"], a["y"] - b["y"]), 2)
        g.add_edge(u, v, distance, traffic)
    return g


def random_graph(n: int = 12, density: float = 0.2, seed: int = 42) -> Graph:
    """Create a connected random graph with random hospitals (O(n^2) worst case).

    A random spanning tree guarantees connectivity; extra roads are added
    independently with probability `density`.
    """
    rng = random.Random(seed)
    g = Graph()
    g.add_node("Ambulance Station", 0, 0, False)
    for i in range(1, n):
        g.add_node(f"Location {i + 1}", rng.uniform(0, 100), rng.uniform(0, 100), False)
    for h in rng.sample(range(1, n), k=min(3, max(1, n - 1))):
        g.nodes[f"Location {h + 1}"]["is_hospital"] = True

    def connect(u: str, v: str) -> None:
        a, b = g.nodes[u], g.nodes[v]
        distance = round(math.hypot(a["x"] - b["x"], a["y"] - b["y"]) * 0.5, 2)
        g.add_edge(u, v, distance, round(rng.uniform(1.0, 2.0), 2))

    names = list(g.nodes)
    for i in range(1, n):                       # spanning tree
        connect(names[i], names[rng.randrange(i)])
    for i in range(n):                          # optional extra roads
        for j in range(i + 1, n):
            if rng.random() < density:
                connect(names[i], names[j])
    return g


# ---------------------------------------------------------------------------
# 3. Tables <-> graph, validation, CSV
# ---------------------------------------------------------------------------
def graph_to_tables(g: Graph) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Convert a Graph into the two editable DataFrames (O(V + E))."""
    nodes = pd.DataFrame(
        [
            {
                "name": name,
                "x": d["x"],
                "y": d["y"],
                "is_hospital": d["is_hospital"],
            }
            for name, d in g.nodes.items()
        ],
        columns=NODE_COLUMNS,
    )
    edges = pd.DataFrame(
        [
            {
                "from": next(iter(key)),
                "to": list(key)[1],
                "distance_km": d["distance_km"],
                "traffic_factor": d["traffic_factor"],
            }
            for key, d in g.edges.items()
        ],
        columns=EDGE_COLUMNS,
    )
    return nodes, edges


def _to_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def graph_from_tables(
    nodes_df: pd.DataFrame, edges_df: pd.DataFrame
) -> Tuple[Optional[Graph], List[str]]:
    """Validate the two tables and build a Graph, returning (graph, errors).

    Validation checks: required columns, empty/duplicate names, numeric
    coordinates, positive distances, positive traffic factors and known node
    names. Complexity O(V + E).
    """
    errors: List[str] = []
    if nodes_df is None or edges_df is None:
        return None, ["Both tables must be provided."]

    for col in NODE_COLUMNS:
        if col not in nodes_df.columns:
            errors.append(f"Locations table is missing column '{col}'.")
    for col in EDGE_COLUMNS:
        if col not in edges_df.columns:
            errors.append(f"Roads table is missing column '{col}'.")
    if errors:
        return None, errors

    g = Graph()
    for i, row in nodes_df.iterrows():
        name = str(row["name"]).strip() if pd.notna(row["name"]) else ""
        if not name:
            errors.append(f"Row {i + 1}: location name is empty.")
            continue
        if name in g.nodes:
            errors.append(f"Duplicate location name '{name}'.")
            continue
        try:
            x, y = float(row["x"]), float(row["y"])
        except (TypeError, ValueError):
            errors.append(f"'{name}': x and y must be numbers.")
            continue
        g.add_node(name, x, y, _to_bool(row["is_hospital"]))

    seen_roads = set()
    for i, row in edges_df.iterrows():
        u = str(row["from"]).strip() if pd.notna(row["from"]) else ""
        v = str(row["to"]).strip() if pd.notna(row["to"]) else ""
        if u not in g.nodes or v not in g.nodes:
            errors.append(f"Road {i + 1} uses an unknown location: '{u}' -> '{v}'.")
            continue
        if u == v:
            errors.append(f"Road {i + 1}: a road cannot start and end at '{u}'.")
            continue
        key = frozenset((u, v))
        if key in seen_roads:
            errors.append(f"Duplicate road '{u}' <-> '{v}'.")
            continue
        seen_roads.add(key)
        try:
            distance = float(row["distance_km"])
            traffic = float(row["traffic_factor"])
        except (TypeError, ValueError):
            errors.append(f"Road '{u}' <-> '{v}': distance and traffic must be numbers.")
            continue
        if distance <= 0:
            errors.append(f"Road '{u}' <-> '{v}': distance_km must be positive.")
            continue
        if traffic <= 0:
            errors.append(f"Road '{u}' <-> '{v}': traffic_factor must be positive.")
            continue
        g.add_edge(u, v, distance, traffic)

    if len(g.nodes) == 0:
        errors.append("Add at least one location.")
    return (g if not errors else None), errors


def nodes_csv_template() -> str:
    """Return a downloadable nodes.csv template (O(1))."""
    nodes, _ = graph_to_tables(sample_city())
    return nodes.to_csv(index=False)


def edges_csv_template() -> str:
    """Return a downloadable edges.csv template (O(1))."""
    _, edges = graph_to_tables(sample_city())
    return edges.to_csv(index=False)


def graph_from_csv(nodes_file, edges_file) -> Tuple[Optional[Graph], List[str]]:
    """Read uploaded CSV files and validate them like the manual tables."""
    try:
        nodes_df = pd.read_csv(nodes_file)
        edges_df = pd.read_csv(edges_file)
    except Exception as exc:                     # malformed CSV etc.
        return None, [f"Could not read CSV files: {exc}"]
    return graph_from_tables(nodes_df, edges_df)


# ---------------------------------------------------------------------------
# 4. OpenStreetMap -> our own graph
# ---------------------------------------------------------------------------
class MapDataError(Exception):
    """Raised when map download / geocoding fails (offline, bad place, etc.)."""


def _parse_maxspeed(tag) -> float:
    """Turn an OSM maxspeed tag into km/h, with a safe fallback."""
    if tag is None:
        return DEFAULT_SPEED_KMH
    if isinstance(tag, (list, tuple)):
        tag = tag[0] if tag else None
    match = re.search(r"(\d+(?:\.\d+)?)", str(tag))
    if not match:
        return DEFAULT_SPEED_KMH
    speed = float(match.group(1))
    if "mph" in str(tag).lower():
        speed *= 1.60934
    return speed if 1 <= speed <= 200 else DEFAULT_SPEED_KMH


def osm_to_graph(osm_graph, default_speed: float = DEFAULT_SPEED_KMH) -> Graph:
    """Convert an OSMnx drivable graph into OUR adjacency-list graph.

    OSM lengths are metres; we store km. Nodes get local x/y in km (for the
    Euclidean A* heuristic) and keep lat/lon for drawing. One-way information
    is intentionally ignored: every road becomes two-way so the canonical
    "block this road" feature stays simple.

    Complexity O(V + E).
    """
    g = Graph()
    lats = [data.get("y", 0) for _, data in osm_graph.nodes(data=True)]
    lons = [data.get("x", 0) for _, data in osm_graph.nodes(data=True)]
    if not lats:
        raise MapDataError("The downloaded map has no road nodes.")
    lat0 = sum(lats) / len(lats)
    lon0 = sum(lons) / len(lons)
    kx = 111.32 * math.cos(math.radians(lat0))   # km per degree longitude
    ky = 110.57                                   # km per degree latitude

    for node, data in osm_graph.nodes(data=True):
        lat, lon = float(data.get("y", lat0)), float(data.get("x", lon0))
        g.add_node(
            str(node),
            x=(lon - lon0) * kx,
            y=(lat - lat0) * ky,
            is_hospital=False,
            lat=lat,
            lon=lon,
        )

    # MultiDiGraph needs keys=True; plain DiGraph/Graph does not.
    try:
        edge_iter = osm_graph.edges(data=True, keys=True)
        use_key = True
    except TypeError:
        edge_iter = osm_graph.edges(data=True)
        use_key = False

    for item in edge_iter:
        if use_key:
            u, v, _key, data = item
        else:
            u, v, data = item
        length_m = data.get("length", None)
        if length_m is None:
            continue
        g.add_edge(
            str(u),
            str(v),
            float(length_m) / 1000.0,
            traffic_factor=1.0,
            speed_kmh=_parse_maxspeed(data.get("maxspeed", None)) or default_speed,
            bidirectional=True,
        )
    return g


def geocode_place(query: str) -> Tuple[float, float]:
    """Geocode a place name to (latitude, longitude) using Nominatim.

    Complexity: one network request. Raises MapDataError on failure.
    """
    if not query or not str(query).strip():
        raise MapDataError("Please enter a place name.")
    try:
        from geopy.geocoders import Nominatim
        from geopy.exc import GeopyError

        locator = Nominatim(user_agent="daa_ambulance_navigation_project")
        location = locator.geocode(str(query), timeout=15)
        if location is None:
            raise MapDataError(f"Place not found: '{query}'")
        return float(location.latitude), float(location.longitude)
    except MapDataError:
        raise
    except Exception as exc:                     # no internet, timeouts, etc.
        raise MapDataError(f"Geocoding failed: {exc}")


def fetch_osm_data(place: str, radius_m: int):
    """Download roads + hospitals near a place and convert them to our Graph.

    Returns (graph, info) where info holds the centre, snapped start node and
    a list of hospital records. Cached by the UI with st.cache_data.

    Complexity: network bound (download), then O(V + E) conversion.
    """
    try:
        import osmnx as ox
    except ImportError as exc:
        raise MapDataError(f"osmnx is not installed: {exc}")
    ox.settings.requests_timeout = 20          # fail fast instead of hanging
    lat, lon = geocode_place(place)
    centre = (lat, lon)

    # The public Overpass server is sometimes slow; try a mirror as a fallback.
    original_endpoint = ox.settings.overpass_url
    endpoints = [
        original_endpoint,
        "https://overpass.kumi.systems/api/interpreter",
    ]
    osm = None
    last_exc = None
    for endpoint in endpoints:
        ox.settings.overpass_url = endpoint
        try:
            osm = ox.graph_from_point(centre, dist=radius_m, network_type="drive")
            break
        except Exception as exc:                # timeout / HTTP error / offline
            last_exc = exc
    ox.settings.overpass_url = original_endpoint
    if osm is None:
        raise MapDataError(f"Could not download roads: {last_exc}")

    graph = osm_to_graph(osm)

    hospitals: List[dict] = []
    try:
        tags = ox.features_from_point(centre, tags={"amenity": "hospital"}, dist=radius_m)
        if tags is not None and not tags.empty and "geometry" in tags.columns:
            for name, row in tags.iterrows():
                geom = row["geometry"]
                if geom is None or geom.is_empty:
                    continue
                c = geom.centroid
                h_lat, h_lon = c.y, c.x
                node = str(ox.distance.nearest_nodes(osm, X=h_lon, Y=h_lat))
                label = str(row.get("name", f"Hospital {name}"))
                hospitals.append(
                    {"name": label, "lat": h_lat, "lon": h_lon, "node": node}
                )
    except Exception:
        hospitals = []                           # hospital layer is optional

    # Give hospitals their flag in OUR graph and remember their real coordinates.
    for h in hospitals:
        if h["node"] in graph.nodes:
            graph.nodes[h["node"]]["is_hospital"] = True
            graph.nodes[h["node"]].setdefault("hospital_name", h["name"])

    start_node = str(ox.distance.nearest_nodes(osm, X=lon, Y=lat))
    return graph, {
        "centre": centre,
        "start_node": start_node,
        "hospitals": hospitals,
        "node_count": len(graph.nodes),
        "edge_count": len(graph.edges),
    }


def snap_place_to_node(osm_graph, place: str) -> str:
    """Geocode a typed place and snap it to the nearest road node."""
    lat, lon = geocode_place(place)
    try:
        import osmnx as ox
        return str(ox.distance.nearest_nodes(osm_graph, X=lon, Y=lat))
    except Exception as exc:
        raise MapDataError(f"Could not snap start point: {exc}")


def snap_point_to_graph(g: Graph, lat: float, lon: float) -> Optional[str]:
    """Nearest node of OUR graph to a lat/lon point (O(V)).

    Used after map conversion so no OSMnx shortest-path helper is needed.
    """
    nodes = [n for n, d in g.nodes.items() if d["lat"] is not None and d["lon"] is not None]
    if not nodes:
        return None
    lat0 = sum(g.nodes[n]["lat"] for n in nodes) / len(nodes)
    lon0 = sum(g.nodes[n]["lon"] for n in nodes) / len(nodes)
    kx, ky = 111.32 * math.cos(math.radians(lat0)), 110.57
    px, py = (lon - lon0) * kx, (lat - lat0) * ky
    return min(
        nodes,
        key=lambda n: math.hypot(
            (g.nodes[n]["lon"] - lon0) * kx - px,
            (g.nodes[n]["lat"] - lat0) * ky - py,
        ),
    )


# ---------------------------------------------------------------------------
# 5. Drawing helpers (networkx/matplotlib ONLY for visualisation)
# ---------------------------------------------------------------------------
def draw_graph(
    g: Graph,
    path: Optional[Sequence[str]] = None,
    mode: str = "distance",
    chosen: Optional[str] = None,
):
    """Return a matplotlib figure of the graph with the route in red.

    networkx is used only for layout/drawing here - never for path finding.
    Complexity O(V + E).
    """
    import networkx as nx
    import matplotlib.pyplot as plt

    nxg = nx.Graph()
    for name, data in g.nodes.items():
        nxg.add_node(name, pos=(data["x"], data["y"]), hospital=data["is_hospital"])
    for key in g.edges:
        u, v = tuple(key)
        nxg.add_edge(u, v, km=round(g.edges[key]["distance_km"], 1))

    pos = nx.get_node_attributes(nxg, "pos")
    fig, ax = plt.subplots(figsize=(10, 6))
    nx.draw_networkx_edges(nxg, pos, ax=ax, edge_color="lightgrey")
    nx.draw_networkx_edge_labels(
        nxg, pos,
        edge_labels={
            (u, v): f"{d['km']:.1f}" for u, v, d in nxg.edges(data=True)
        },
        ax=ax, font_size=6,
    )
    hospitals = [n for n, d in nxg.nodes(data=True) if d["hospital"]]
    others = [n for n in nxg.nodes if n not in hospitals]
    nx.draw_networkx_nodes(nxg, pos, nodelist=others, node_color="#6baed6", ax=ax)
    nx.draw_networkx_nodes(
        nxg, pos, nodelist=hospitals, node_color="#e6550d",
        node_shape="s", ax=ax,
    )
    if path:
        if path and path[0] in nxg:
            nx.draw_networkx_nodes(
                nxg, pos, nodelist=[path[0]], node_color="#31a354", ax=ax,
            )
        if path and path[-1] in nxg:
            nx.draw_networkx_nodes(
                nxg, pos, nodelist=[path[-1]], node_color="#d62728", ax=ax,
            )
        if chosen and chosen in nxg:               # make the picked hospital obvious
            cx, cy = pos[chosen]
            nx.draw_networkx_nodes(
                nxg, pos, nodelist=[chosen], node_color="#e6550d",
                node_shape="*", node_size=520, ax=ax,
                edgecolors="darkred", linewidths=1.5,
            )
            ax.annotate(
                "Selected hospital", xy=(cx, cy), xytext=(10, 10),
                textcoords="offset points", fontsize=8, color="darkred",
                fontweight="bold",
            )
        route_edges = list(zip(path, path[1:]))
        nx.draw_networkx_edges(nxg, pos, edgelist=route_edges,
                               edge_color="red", width=3, ax=ax)
    nx.draw_networkx_labels(nxg, pos, ax=ax, font_size=7)
    ax.set_title("Road network (edge labels = km, squares = hospitals)")
    ax.axis("off")
    fig.tight_layout()
    return fig


def folium_map(g: Graph, path: Optional[Sequence[str]] = None,
               centre=None, chosen: Optional[str] = None):
    """Return a folium map with the route highlighted (O(V + E))."""
    import folium

    if centre is None:
        centre = next(
            ((d["lat"], d["lon"]) for d in g.nodes.values()
             if d["lat"] is not None and d["lon"] is not None),
            (28.63, 77.22),
        )
    fmap = folium.Map(location=centre, zoom_start=14, tiles="OpenStreetMap")
    for name, data in g.nodes.items():
        if data["lat"] is None or data["lon"] is None:
            continue
        colour = "red" if data["is_hospital"] else "blue"
        folium.CircleMarker(
            location=(data["lat"], data["lon"]), radius=4,
            color=colour, fill=True, fill_opacity=0.8,
            popup=folium.Popup(str(name), max_width=250),
        ).add_to(fmap)
    if path:
        points = [
            (g.nodes[n]["lat"], g.nodes[n]["lon"])
            for n in path if g.nodes[n]["lat"] is not None
        ]
        if len(points) > 1:
            folium.PolyLine(points, color="red", weight=5, opacity=0.9,
                            tooltip="Ambulance route").add_to(fmap)
            folium.Marker(points[0], icon=folium.Icon(color="green"),
                          tooltip="Ambulance").add_to(fmap)
            end_name = chosen or (path[-1] if path else "Hospital")
            folium.Marker(
                points[-1],
                icon=folium.Icon(color="red", icon="star", prefix="glyphicon"),
                tooltip=f"Selected hospital: {end_name}",
            ).add_to(fmap)
    return fmap

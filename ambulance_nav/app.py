"""
app.py
======
Streamlit UI for the "Intelligent Ambulance Navigation and Route Optimization
System".

Sidebar: pick a data source (manual table / CSV / live OpenStreetMap).
The first tab, Emergency Dispatch, is the primary feature: one Dijkstra run
finds the nearest hospital from the ambulance's current location. The other
tabs provide supporting algorithm comparison, benchmarks, theory and data
explanations.

All route logic lives in algorithms.py; this file only drives the UI.
"""

from __future__ import annotations

import time
from typing import Optional

import pandas as pd
import streamlit as st

from algorithms import (
    ALGORITHM_INFO,
    DIJKSTRA_PSEUDOCODE,
    dijkstra,
    nearest_hospital,
    run_algorithm,
)
from graph_utils import (
    Graph,
    MapDataError,
    draw_graph,
    edges_csv_template,
    folium_map,
    geocode_place,
    graph_from_csv,
    graph_from_tables,
    graph_to_tables,
    nodes_csv_template,
    random_graph,
    sample_city,
    snap_point_to_graph,
)

st.set_page_config(page_title="Ambulance Navigation (DAA Project)", layout="wide")


# ---------------------------------------------------------------------------
# Light-touch styling (no extra dependencies) and landing page
# ---------------------------------------------------------------------------
APP_CSS = """
<style>
  .block-container { padding-top: 2.4rem; padding-bottom: 3rem; max-width: 1180px; }
  [data-testid="stSidebar"] { background: #f7f9fc; border-right: 1px solid #e3e8f0; }
  [data-testid="stSidebar"] h1 { color: #0b3d91; }
  .hero { padding: 1.2rem 0 0.4rem; }
  .hero-badge {
    display: inline-block; background: #eaf1ff; color: #0b3d91;
    padding: 0.3rem 0.8rem; border-radius: 999px; font-size: 0.8rem;
    font-weight: 700; letter-spacing: 0.12em; margin-bottom: 0.9rem;
  }
  .hero h1 { font-size: 2.5rem; line-height: 1.18; color: #10243e; margin-bottom: 0.5rem; }
  .hero h1 span { color: #e8562a; }
  .hero-sub { color: #5a6779; font-size: 1.04rem; max-width: 780px; line-height: 1.55; }
  .team-grid { display: flex; flex-wrap: wrap; gap: 1rem; margin: 1.6rem 0 1rem; }
  .team-card {
    flex: 1 1 230px; background: #fff; border: 1px solid #e3e8f0;
    border-radius: 14px; padding: 1.1rem 1.2rem;
    box-shadow: 0 5px 18px rgba(15, 40, 80, 0.06);
  }
  .team-avatar {
    width: 42px; height: 42px; border-radius: 12px; background: #0b3d91;
    color: #fff; display: inline-flex; align-items: center; justify-content: center;
    font-weight: 700; margin-bottom: 0.7rem;
  }
  .team-name { font-weight: 700; color: #10243e; font-size: 1rem; }
  .team-role { color: #7a8699; font-size: 0.8rem; margin-bottom: 0.45rem; }
  .team-roll {
    font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
    font-size: 0.93rem; color: #334155;
  }
  .chip-row { display: flex; flex-wrap: wrap; gap: 0.5rem; margin: 0.8rem 0 1.4rem; }
  .chip {
    background: #f1f5f9; color: #475569; border-radius: 999px;
    padding: 0.28rem 0.7rem; font-size: 0.8rem; font-weight: 600;
  }
  .home-foot { color: #8492a6; font-size: 0.82rem; margin-top: 1rem; }
  .info-box {
    background: #f8fbff; border: 1px solid #dce8f7; border-left: 4px solid #0b3d91;
    border-radius: 10px; padding: 0.9rem 1.1rem; margin: 0.8rem 0 1rem;
    color: #334155; line-height: 1.6;
  }
  .go-to {
    background: linear-gradient(120deg, #0b3d91, #1e6fd9);
    color: #fff; padding: 1.1rem 1.4rem; border-radius: 14px;
    font-size: 1.9rem; font-weight: 700; letter-spacing: -0.02em;
    box-shadow: 0 6px 20px rgba(11, 61, 145, 0.22); margin: 0.7rem 0 1rem;
  }
  .go-to small { display: block; font-size: 0.85rem; font-weight: 500; opacity: 0.85; }
  .route-line {
    background: #fff; border: 1px solid #e3e8f0; border-radius: 10px;
    padding: 0.8rem 1rem; font-family: ui-monospace, Consolas, monospace;
    color: #10243e; margin: 0.6rem 0;
  }
  .detour-box {
    background: #fff7ed; border: 1px solid #fed7aa; border-left: 4px solid #e8562a;
    border-radius: 10px; padding: 0.9rem 1.1rem; margin: 0.9rem 0;
    color: #7c2d12; line-height: 1.6;
  }
  .stMetric {
    background: #fff; border: 1px solid #e3e8f0; border-radius: 12px;
    padding: 0.6rem 0.8rem; box-shadow: 0 3px 12px rgba(15, 40, 80, 0.05);
  }
  .stButton > button { border-radius: 10px; }
  .stTabs [data-baseweb="tab"] { font-weight: 600; }
  hr { border-color: #e3e8f0; }
</style>
"""


def render_home() -> None:
    """Show the title slide with team details and the entry button."""
    st.markdown(
        """
        <div class="hero">
          <div class="hero-badge">DAA MINOR PROJECT</div>
          <h1>Intelligent Ambulance Navigation<br><span>&amp; Route Optimization System</span></h1>
          <p class="hero-sub">
            Find the shortest and fastest hospital route with graph algorithms
            written from scratch — Dijkstra, Bellman-Ford, A* and Floyd-Warshall.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="team-grid">
          <div class="team-card">
            <div class="team-avatar">AK</div>
            <div class="team-name">Aayush Kumar</div>
            <div class="team-role">Team Member</div>
            <div class="team-roll">08514802724</div>
          </div>
          <div class="team-card">
            <div class="team-avatar">AA</div>
            <div class="team-name">Aryan Agrawal</div>
            <div class="team-role">Team Member</div>
            <div class="team-roll">08714802724</div>
          </div>
          <div class="team-card">
            <div class="team-avatar">YS</div>
            <div class="team-name">Yashasvi Saroha</div>
            <div class="team-role">Team Member</div>
            <div class="team-roll">09614802724</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="chip-row">
          <span class="chip">Manual table input</span>
          <span class="chip">CSV upload</span>
          <span class="chip">Live OpenStreetMap</span>
          <span class="chip">Nearest hospital</span>
          <span class="chip">Blocked-road detours</span>
        </div>
        <p class="home-foot">DAA project · Python + Streamlit · Algorithms written from scratch</p>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("What did we build? (quick overview)"):
        st.markdown(
            "- **Model:** a city as a graph — locations are nodes, roads are "
            "weighted edges (distance in km + traffic factor).\n"
            "- **Algorithms:** Dijkstra with a heap, Bellman-Ford, A* and "
            "Floyd-Warshall, all implemented by hand.\n"
            "- **Extras:** nearest hospital in one search, blocked-road detours, "
            "and live OpenStreetMap input.\n"
            "- **Sample data:** an 18-location city with 33 roads and 3 "
            "hospitals, also available as CSV files in `sample_data/`.\n"
            "- **After entering:** use the *About & Sample Data* tab for a full "
            "walkthrough of the dataset and results."
        )

    left, middle, right = st.columns([1, 2, 1])
    with middle:
        if st.button("Go ahead & test the website →", type="primary", width="stretch"):
            st.session_state["page"] = "app"
            st.rerun()


st.markdown(APP_CSS, unsafe_allow_html=True)
if st.session_state.get("page", "home") == "home":
    render_home()
    st.stop()

st.markdown("### 🚑 Project Workspace")
st.caption(
    "DAA project · Aayush Kumar (08514802724), Aryan Agrawal (08714802724), "
    "Yashasvi Saroha (09614802724)"
)
st.divider()

with st.expander("How to use this app (30-second guide)"):
    st.markdown(
        "1. Pick a **Data Source** in the sidebar: editable manual tables, CSV "
        "upload, or a live OpenStreetMap area.\n"
        "2. In **Emergency Dispatch**, choose the ambulance's current location "
        "and whether to optimise time or distance, then press *Find Nearest "
        "Hospital*.\n"
        "3. Optionally **block a road** there to see the original route, the "
        "detour and any change of destination.\n"
        "4. The other tabs compare algorithms, show benchmarks and explain the "
        "sample data and theory."
    )


# ---------------------------------------------------------------------------
# Session state helpers
# ---------------------------------------------------------------------------
def load_sample_into_state() -> None:
    """Reset the editable tables to the built-in sample city (O(V + E))."""
    nodes, edges = graph_to_tables(sample_city())
    st.session_state["nodes_df"] = nodes
    st.session_state["edges_df"] = edges


if "nodes_df" not in st.session_state or "edges_df" not in st.session_state:
    load_sample_into_state()


@st.cache_data(show_spinner=False)
def cached_fetch(place: str, radius: int):
    """Cache OSM downloads so repeated runs do not hit the network again."""
    from graph_utils import fetch_osm_data
    return fetch_osm_data(place, radius)


def add_row(which: str) -> None:
    """Append an empty row to one of the editable tables (O(1))."""
    key = "nodes_df" if which == "nodes" else "edges_df"
    cols = list(st.session_state[key].columns)
    blank = {c: (False if c == "is_hospital" else "") for c in cols}
    st.session_state[key] = pd.concat(
        [st.session_state[key], pd.DataFrame([blank])], ignore_index=True
    )


def remove_last_row(which: str) -> None:
    """Remove the last row of one editable table (O(1))."""
    key = "nodes_df" if which == "nodes" else "edges_df"
    if len(st.session_state[key]) > 0:
        st.session_state[key] = st.session_state[key].iloc[:-1].reset_index(drop=True)


def show_cost(cost: float, mode: str) -> str:
    """Format a cost for display: km or minutes (O(1))."""
    if cost == float("inf"):
        return "unreachable"
    return f"{cost:.2f} km" if mode == "distance" else f"{cost * 60:.2f} min"


def path_metrics(g: Graph, path) -> tuple[float, float]:
    """Return (km, minutes) for a path using the graph's edge data (O(path))."""
    if len(path) < 2:
        return 0.0, 0.0
    km = sum(
        g.edges[frozenset((u, v))]["distance_km"]
        for u, v in zip(path, path[1:])
    )
    minutes = sum(g.edge_cost(u, v, "time") for u, v in zip(path, path[1:])) * 60.0
    return km, minutes


def path_from_previous(prev: dict, source: str, target: str) -> list[str]:
    """Rebuild a route from Dijkstra's predecessor links (O(path length))."""
    path = [target]
    seen: set = set()
    while path[-1] != source:
        node = path[-1]
        if node in seen:
            return []
        seen.add(node)
        parent = prev.get(node)
        if parent is None:
            return []
        path.append(parent)
    path.reverse()
    return path


def hospital_ranking(g: Graph, source: str, mode: str, result: dict) -> pd.DataFrame:
    """Rank every hospital by the cost from ONE Dijkstra run (O(H · path))."""
    rows = []
    for hospital in g.hospitals:
        cost = result["distances"].get(hospital, float("inf"))
        if cost == float("inf"):
            rows.append({
                "Hospital": hospital, "Distance (km)": "Unreachable",
                "Time (min)": "Unreachable", "Route": "—",
                "_cost": float("inf"),
            })
            continue
        path = path_from_previous(result["prev"], source, hospital)
        km, minutes = path_metrics(g, path)
        rows.append({
            "Hospital": hospital,
            "Distance (km)": round(km, 2),
            "Time (min)": round(minutes, 1),
            "Route": " → ".join(path),
            "_cost": cost,
        })
    table = pd.DataFrame(rows).sort_values("_cost").drop(columns="_cost")
    return table.reset_index(drop=True)


# ---------------------------------------------------------------------------
# Sidebar - data source
# ---------------------------------------------------------------------------
st.sidebar.title("⚙️ Control Panel")
if st.sidebar.button("← Back to home", width="stretch"):
    st.session_state["page"] = "home"
    st.rerun()
st.sidebar.divider()
source = st.sidebar.radio(
    "Data Source",
    ["Manual Entry", "CSV Upload", "Real Map (OpenStreetMap)"],
    help="Choose how the road network is supplied.",
)

graph: Optional[Graph] = None
errors: list[str] = []
info: dict = {}
is_map = False

if source == "Manual Entry":
    with st.sidebar.expander("Build / edit the city", expanded=True):
        quick = st.radio("Quick graph", ["Sample city", "Random graph"], horizontal=True)
        if quick == "Sample city":
            if st.button("Load sample city", width="stretch"):
                load_sample_into_state()
                st.rerun()
        else:
            n_nodes = st.slider("Number of nodes", 5, 100, 12)
            density = st.slider("Edge density", 0.05, 0.5, 0.20, 0.05)
            if st.button("Generate random graph", width="stretch"):
                g = random_graph(n_nodes, density, seed=int(time.time()))
                st.session_state["nodes_df"], st.session_state["edges_df"] = graph_to_tables(g)
                st.rerun()

        st.caption("Locations: name, x, y (km), is_hospital")
        edited_nodes = st.data_editor(
            st.session_state["nodes_df"], key="nodes_edit",
            num_rows="dynamic", width="stretch",
        )
        st.session_state["nodes_df"] = edited_nodes
        c1, c2 = st.columns(2)
        if c1.button("＋ Location"):
            add_row("nodes")
            st.rerun()
        if c2.button("－ Location"):
            remove_last_row("nodes")
            st.rerun()

        st.caption("Roads: from, to, distance_km, traffic_factor")
        edited_edges = st.data_editor(
            st.session_state["edges_df"], key="edges_edit",
            num_rows="dynamic", width="stretch",
        )
        st.session_state["edges_df"] = edited_edges
        c3, c4 = st.columns(2)
        if c3.button("＋ Road"):
            add_row("edges")
            st.rerun()
        if c4.button("－ Road"):
            remove_last_row("edges")
            st.rerun()

    graph, errors = graph_from_tables(
        st.session_state["nodes_df"], st.session_state["edges_df"]
    )

elif source == "CSV Upload":
    st.sidebar.markdown(
        "**nodes.csv:** `name,x,y,is_hospital`  \n"
        "**edges.csv:** `from,to,distance_km,traffic_factor`  \n"
        "Coordinates are in km; `is_hospital` is True/False."
    )
    st.sidebar.download_button(
        "Download nodes.csv template", nodes_csv_template(),
        file_name="nodes.csv", mime="text/csv",
    )
    st.sidebar.download_button(
        "Download edges.csv template", edges_csv_template(),
        file_name="edges.csv", mime="text/csv",
    )
    nodes_file = st.sidebar.file_uploader("Upload nodes.csv", type="csv", key="nf")
    edges_file = st.sidebar.file_uploader("Upload edges.csv", type="csv", key="ef")
    if nodes_file and edges_file:
        graph, errors = graph_from_csv(nodes_file, edges_file)
        if not errors:
            st.sidebar.success(f"Loaded {len(graph.nodes)} locations, {len(graph.edges)} roads.")
    else:
        errors = ["Upload both nodes.csv and edges.csv (templates are above)."]

else:  # Real Map Mode
    place = st.sidebar.text_input(
        "Place or area", "Connaught Place, New Delhi"
    )
    radius = st.sidebar.slider("Radius (metres)", 500, 3000, 2000, 100)
    start_query = st.sidebar.text_input(
        "Ambulance start place (optional, e.g. 'India Gate')"
    )
    if st.sidebar.button("Fetch map data", width="stretch"):
        with st.spinner("Downloading drivable roads and hospitals..."):
            try:
                mg, mi = cached_fetch(place, radius)
                if start_query.strip():
                    try:
                        lat, lon = geocode_place(start_query)
                        snapped = snap_point_to_graph(mg, lat, lon)
                        if snapped:
                            mi["start_node"] = snapped
                    except MapDataError as exc:
                        st.sidebar.warning(str(exc))
                if not mi["hospitals"]:
                    raise MapDataError("No hospitals found inside the radius.")
                st.session_state["map_graph"] = mg
                st.session_state["map_info"] = mi
                st.session_state["map_fallback"] = False
                st.sidebar.success(
                    f"Map ready: {mi['node_count']} nodes, {mi['edge_count']} roads, "
                    f"{len(mi['hospitals'])} hospitals."
                )
            except MapDataError as exc:
                st.sidebar.warning(
                    f"Map mode unavailable ({exc}). Falling back to the sample city."
                )
                load_sample_into_state()
                fallback_graph, fallback_errors = graph_from_tables(
                    st.session_state["nodes_df"], st.session_state["edges_df"]
                )
                st.session_state["map_graph"] = fallback_graph
                st.session_state["map_info"] = {}
                st.session_state["map_fallback"] = True

    if st.session_state.get("map_graph") is not None:
        graph = st.session_state["map_graph"]
        info = st.session_state.get("map_info", {})
        is_map = not st.session_state.get("map_fallback", False)
        if st.session_state.get("map_fallback"):
            st.sidebar.info("Using the sample city because the map could not be loaded.")
    else:
        errors = ["Press 'Fetch map data' to load a road network."]


if errors:
    st.sidebar.error("Input problems:\n- " + "\n- ".join(errors))


# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "🚨 Emergency Dispatch",
    "⚖️ Algorithm Comparison",
    "📈 Performance Analysis",
    "📚 Complexity and Theory",
    "ℹ️ About & Sample Data",
])


# ------------------------------- Tab 1 -------------------------------------
with tab1:
    st.header("Emergency Dispatch")
    st.markdown(
        """
        <div class="info-box">
          <strong>Primary feature:</strong> from the ambulance's current location,
          one Dijkstra search finds the best route to the <em>nearest hospital</em>.
          Choose a mode below and press the button — the answer appears instantly.
        </div>
        """,
        unsafe_allow_html=True,
    )

    if graph is None or len(graph.nodes) == 0:
        st.warning("Choose a valid data source in the sidebar to begin.")
    else:
        locations = list(graph.nodes)
        default_start = graph.start_node if graph.start_node in locations else locations[0]

        left, right = st.columns([2, 1])
        with left:
            ambulance = st.selectbox(
                "Ambulance's current location", locations,
                index=locations.index(default_start), key="dispatch_start",
            )
        with right:
            mode_label = st.radio(
                "Optimise for", ["Fastest time", "Shortest distance"],
                horizontal=True, key="dispatch_mode",
            )
        mode = "time" if mode_label == "Fastest time" else "distance"
        st.caption(
            "Algorithm used: **Dijkstra with a min-heap** (one run for all "
            "hospitals). See the *Complexity and Theory* tab for why."
        )

        st.markdown("**Block a road** (the route recomputes automatically)")
        road_options = {
            f"{u} ↔ {v}": frozenset((u, v))
            for key in graph.edges for u, v in [tuple(key)]
        }
        blocked_state = {
            key for key in st.session_state.get("dispatch_blocked", set())
            if key in set(road_options.values())
        }
        st.session_state["dispatch_blocked"] = blocked_state
        selected_road = st.selectbox("Select a road", options=list(road_options.keys()))
        b1, b2, b3 = st.columns(3)
        if b1.button("Block road", width="stretch"):
            blocked_state.add(road_options[selected_road])
            st.session_state["dispatch_blocked"] = blocked_state
            st.rerun()
        if b2.button("Unblock road", width="stretch"):
            blocked_state.discard(road_options[selected_road])
            st.session_state["dispatch_blocked"] = blocked_state
            st.rerun()
        if b3.button("Clear all", width="stretch"):
            st.session_state["dispatch_blocked"] = set()
            st.rerun()
        if blocked_state:
            active_labels = [
                label for label, key in road_options.items() if key in blocked_state
            ]
            st.caption("Blocked: " + ", ".join(active_labels))

        find = st.button("Find Nearest Hospital", type="primary", width="stretch")
        signature = (
            id(graph), ambulance, mode,
            tuple(sorted(tuple(sorted(k)) for k in blocked_state)),
        )
        if find or st.session_state.get("dispatch_signature") != signature:
            t0 = time.perf_counter()
            baseline = nearest_hospital(graph, ambulance, mode, set())
            current = nearest_hospital(graph, ambulance, mode, blocked_state)
            exec_ms = (time.perf_counter() - t0) * 1000.0
            st.session_state["dispatch_result"] = {
                "baseline": baseline, "current": current, "exec_ms": exec_ms,
            }
            st.session_state["dispatch_signature"] = signature

        data = st.session_state.get("dispatch_result", {})
        current = data.get("current")
        baseline = data.get("baseline")
        exec_ms = data.get("exec_ms", 0.0)

        if current is None:
            st.info("Press **Find Nearest Hospital** to see the dispatch plan.")
        elif not current.get("found"):
            st.warning(current.get("note", "No hospital is reachable."))
        else:
            chosen = current["path"][-1]
            route = current["path"]
            km, minutes = path_metrics(graph, route)
            st.markdown(
                f'<div class="go-to">Go to: {chosen}'
                f'<small>Nearest hospital by {mode_label.lower()}</small></div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<div class="route-line">{" → ".join(route)}</div>',
                unsafe_allow_html=True,
            )
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Total distance", f"{km:.2f} km")
            m2.metric("Estimated time", f"{minutes:.1f} min")
            m3.metric("Nodes explored", current["nodes_explored"])
            m4.metric("Execution time", f"{exec_ms:.3f} ms")

            if blocked_state and baseline and baseline.get("found"):
                original_hospital = baseline["path"][-1]
                original_km, original_min = path_metrics(graph, baseline["path"])
                change = (
                    f"**Detour changes destination from {original_hospital} "
                    f"to {chosen}.**"
                    if original_hospital != chosen
                    else f"The destination stays **{chosen}**, but the route changes."
                )
                st.markdown(
                    f"""
                    <div class="detour-box">
                      <strong>Original route (no blockage):</strong>
                      {" → ".join(baseline['path'])}<br>
                      <strong>Detour now:</strong> {" → ".join(route)}<br>
                      Extra distance: <strong>{km - original_km:+.2f} km</strong> ·
                      Extra time: <strong>{minutes - original_min:+.1f} min</strong>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                st.markdown(change)

            st.subheader("Route on the map")
            try:
                if is_map:
                    from streamlit_folium import st_folium
                    fmap = folium_map(graph, route, info.get("centre"), chosen)
                    st_folium(fmap, width=750, height=520)
                else:
                    st.pyplot(draw_graph(graph, route, chosen=chosen))
            except ImportError:
                st.warning("streamlit-folium not installed - showing a coordinate plot.")
                st.pyplot(draw_graph(graph, route, chosen=chosen))

            st.subheader("All hospitals ranked by your chosen mode")

            def highlight_chosen(row):
                colour = "#fff0f0" if row["Hospital"] == chosen else ""
                return [f"background-color: {colour}"] * len(row) if colour else [""] * len(row)

            ranking = hospital_ranking(graph, ambulance, mode, current)
            st.dataframe(ranking.style.apply(highlight_chosen, axis=1), width="stretch")


# ------------------------------- Tab 2 -------------------------------------
with tab2:
    st.header("Algorithm Comparison")
    st.caption(
        "Supporting analysis: all algorithms solve the same source/destination "
        "pair on the same graph. Floyd-Warshall is skipped in Real Map Mode "
        "because it is O(V³)."
    )
    if graph is None or len(graph.nodes) == 0:
        st.warning("Choose a valid data source in the sidebar to begin.")
    else:
        locations = list(graph.nodes)
        fallback_start = graph.start_node if graph.start_node in locations else locations[0]
        c1, c2, c3 = st.columns([2, 2, 1])
        cmp_start = c1.selectbox(
            "Source", locations,
            index=locations.index(fallback_start), key="cmp_start",
        )
        cmp_dest = c2.selectbox(
            "Destination", ["Nearest hospital"] + locations, key="cmp_dest",
        )
        cmp_mode_label = c3.radio(
            "Mode", ["Shortest distance", "Fastest time"], key="cmp_mode",
        )
        cmp_mode = "distance" if cmp_mode_label == "Shortest distance" else "time"

        if st.button("Run all algorithms", width="stretch"):
            target = None if cmp_dest == "Nearest hospital" else cmp_dest
            names = (
                ["Dijkstra", "Bellman-Ford", "A* Search"] if is_map
                else list(ALGORITHM_INFO.keys())
            )
            rows = []
            for name in names:
                t0 = time.perf_counter()
                r = (
                    nearest_hospital(graph, cmp_start, cmp_mode) if target is None
                    else run_algorithm(name, graph, cmp_start, target, cmp_mode)
                )
                elapsed = (time.perf_counter() - t0) * 1000.0
                rows.append({
                    "Algorithm": name,
                    "Path cost": round(r["cost"], 5) if r["found"] else None,
                    "Time (ms)": round(elapsed, 4),
                    "Nodes explored": r["nodes_explored"],
                    "Theoretical complexity": ALGORITHM_INFO[name]["time"],
                    "Status": "ok" if r["found"] else r["note"],
                })
            st.session_state["comparison"] = pd.DataFrame(rows)
            st.session_state["comparison_mode"] = cmp_mode

    if "comparison" in st.session_state:
        table = st.session_state["comparison"].copy()
        if st.session_state.get("comparison_mode") == "time":
            table["Path cost"] = table["Path cost"].apply(
                lambda c: None if pd.isna(c) else round(c * 60, 3)
            )
            table = table.rename(columns={"Path cost": "Path cost (min)"})
        else:
            table = table.rename(columns={"Path cost": "Path cost (km)"})
        st.dataframe(table, width="stretch")
        chart_data = st.session_state["comparison"].set_index("Algorithm")["Time (ms)"]
        st.bar_chart(chart_data)


# ------------------------------- Tab 3 -------------------------------------
with tab3:
    # Imported here so the home page and Emergency Dispatch load without pandas'
    # plotting stack being initialised (matplotlib is relatively slow to import).
    import benchmark

    st.header("Performance Analysis")
    st.caption(
        "Average runtime over several runs for growing random graphs, measured "
        "with time.perf_counter(). Floyd-Warshall stops at 200 nodes (O(V³))."
    )
    sizes = st.multiselect(
        "Graph sizes", benchmark.DEFAULT_SIZES, default=benchmark.DEFAULT_SIZES
    )
    repeats = st.slider("Runs per measurement", 1, 5, 2)
    if st.button("Run benchmark and save report assets", width="stretch"):
        if not sizes:
            st.warning("Select at least one graph size.")
        else:
            with st.spinner("Timing algorithms - this can take a few seconds..."):
                results = benchmark.save_report_assets(sizes, repeats)
            st.session_state["benchmark"] = results
            st.success("Saved CSV and PNG charts into the report/ folder.")
    if "benchmark" in st.session_state:
        df = st.session_state["benchmark"]
        st.dataframe(df, width="stretch")
        log_scale = st.checkbox("Logarithmic y-axis")
        st.pyplot(benchmark.plot_runtime(df, log_scale))
        st.download_button(
            "Download results CSV",
            df.to_csv(index=False).encode("utf-8"),
            file_name="benchmark_results.csv",
            mime="text/csv",
        )


# ------------------------------- Tab 4 -------------------------------------
with tab4:
    st.header("Complexity and Theory")
    st.subheader("Dijkstra's algorithm (pseudocode)")
    st.code(DIJKSTRA_PSEUDOCODE, language="text")

    st.subheader("Complexity of every algorithm")
    theory = pd.DataFrame(
        [
            {
                "Algorithm": name,
                "Best": data["best"],
                "Average": data["average"],
                "Worst": data["worst"],
                "Space": data["space"],
                "Notes": data["note"],
            }
            for name, data in ALGORITHM_INFO.items()
        ]
    )
    st.table(theory)

    st.subheader("Why these algorithms?")
    st.markdown(
        "- **Dijkstra is the main choice.** Every road cost (km, or time with "
        "traffic) is non-negative, which is exactly what Dijkstra requires. A "
        "binary min-heap gives O((V+E) log V) instead of the O(V²) array scan.\n"
        "- **Bellman-Ford** is the safe fallback if roads ever had negative "
        "weights (for example a toll rebate); it also detects negative cycles, "
        "but costs O(V·E).\n"
        "- **A\\*** uses a straight-line (Euclidean) lower bound. It is "
        "admissible, so the answer is still optimal, and it usually explores far "
        "fewer nodes on a real map.\n"
        "- **Floyd-Warshall** answers all-pairs queries in O(V³) with O(V²) "
        "memory. It is great for a small city graph but impractical for a large "
        "road network.\n"
        "- **Nearest hospital** needs only one Dijkstra run: read the final "
        "distances of all hospital nodes and take the minimum, instead of "
        "running Dijkstra once per hospital."
    )


# ------------------------------- Tab 5 -------------------------------------
with tab5:
    st.header("About the Project & Sample Data")
    st.markdown(
        """
        <div class="info-box">
          <strong>In one line:</strong> we turn a city into a weighted graph and
          find the best ambulance route with shortest-path algorithms written by
          hand. This tab explains the work, the data and how to read the numbers.
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.subheader("1. What we did")
    st.markdown(
        "- **`graph_utils.py`** builds and validates the graph: nodes are places "
        "(with x/y in km and a hospital flag), edges are roads (distance in km, "
        "traffic factor and base speed).\n"
        "- **`algorithms.py`** implements Dijkstra (min-heap), Bellman-Ford, A* "
        "(Euclidean heuristic) and Floyd-Warshall manually — no library "
        "shortest-path function is used. It also finds the nearest hospital in "
        "one Dijkstra run and recomputes around blocked roads.\n"
        "- **`app.py`** provides the sidebar and five tabs; it measures runtime "
        "with `time.perf_counter()`.\n"
        "- **`benchmark.py`** runs the timing experiment from 10 to 1000 nodes "
        "and saves the CSV and PNG charts used in the report.\n"
        "- **`tests.py`** checks that all four algorithms agree on the same "
        "optimal cost and that unreachable locations are handled safely."
    )

    st.subheader("2. Sample city data used in the demo")
    demo_graph = sample_city()
    demo_nodes, demo_edges = graph_to_tables(demo_graph)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Locations", len(demo_nodes))
    c2.metric("Roads", len(demo_edges))
    c3.metric("Hospitals", len(demo_graph.hospitals))
    c4.metric("Default speed", "50 km/h")
    st.caption(
        "Each road distance is the straight-line distance between its two "
        "locations, rounded to 2 decimals. Traffic factors (1.0–1.6) make "
        "congested roads slower in *Fastest time* mode. The same data is in "
        "`sample_data/nodes.csv` and `sample_data/edges.csv`."
    )
    st.dataframe(demo_nodes, width="stretch")
    with st.expander("Show all 33 roads (distance_km, traffic_factor)"):
        st.dataframe(demo_edges, width="stretch")

    st.subheader("3. Worked example")
    demo_result = dijkstra(demo_graph, demo_graph.start_node, "Mall")
    st.code(
        " → ".join(demo_result["path"])
        + f"\nCost: {demo_result['cost']:.2f} km | "
        + f"Nodes explored: {demo_result['nodes_explored']} | "
        + f"Algorithm: Dijkstra",
        language="text",
    )
    st.caption(
        "Travel time (hours) = distance_km × traffic_factor / speed_kmh, so the "
        "time-minimising route can differ from the km-minimising route. A road "
        "blocked in Emergency Dispatch is skipped by every algorithm."
    )

    st.subheader("4. Other input options")
    st.markdown(
        "- **CSV upload:** `nodes.csv` (`name,x,y,is_hospital`) and `edges.csv` "
        "(`from,to,distance_km,traffic_factor`); templates are downloadable in "
        "the sidebar.\n"
        "- **Real map:** place + radius → OSMnx drivable roads converted into "
        "our own graph; OSM `maxspeed` gives speed (fallback 50 km/h) and "
        "hospitals come from `amenity=hospital`.\n"
        "- **Manual entry:** edit the two tables directly; invalid distances, "
        "unknown names or duplicates are reported immediately."
    )

    st.subheader("5. Team")
    st.table(
        pd.DataFrame(
            [
                {"Name": "Aayush Kumar", "Enrollment No.": "08514802724"},
                {"Name": "Aryan Agrawal", "Enrollment No.": "08714802724"},
                {"Name": "Yashasvi Saroha", "Enrollment No.": "09614802724"},
            ]
        )
    )

"""
tests.py
========
Simple unittest suite (standard library, no extra dependency).

Run with:  python -m unittest tests -v
It checks that every algorithm agrees on the shortest cost, that the nearest
hospital matches the best individual hospital path, that blocking a road
forces a detour, and that an unreachable destination is handled safely.
"""

import math
import unittest

from algorithms import (
    a_star,
    bellman_ford,
    dijkstra,
    floyd_warshall,
    nearest_hospital,
)
from graph_utils import Graph, sample_city


class ShortestPathTests(unittest.TestCase):
    def setUp(self):
        self.g = sample_city()
        self.source = self.g.start_node
        self.target = "Mall"

    def test_all_algorithms_agree_distance(self):
        results = [
            dijkstra(self.g, self.source, self.target),
            bellman_ford(self.g, self.source, self.target),
            a_star(self.g, self.source, self.target),
            floyd_warshall(self.g, self.source, self.target),
        ]
        costs = [r["cost"] for r in results]
        self.assertTrue(all(r["found"] for r in results))
        self.assertTrue(all(math.isclose(c, costs[0]) for c in costs), costs)
        for r in results:                       # each path must start/end correctly
            self.assertEqual(r["path"][0], self.source)
            self.assertEqual(r["path"][-1], self.target)

    def test_all_algorithms_agree_time(self):
        results = [
            fn(self.g, self.source, self.target, "time")
            for fn in (dijkstra, bellman_ford, a_star, floyd_warshall)
        ]
        costs = [r["cost"] for r in results]
        self.assertTrue(all(math.isclose(c, costs[0]) for c in costs), costs)

    def test_paths_are_valid(self):
        result = dijkstra(self.g, self.source, self.target)
        self.assertEqual(result["path"][0], self.source)
        self.assertEqual(result["path"][-1], self.target)
        recomputed = sum(
            self.g.edge_cost(u, v, "distance")
            for u, v in zip(result["path"], result["path"][1:])
        )
        self.assertAlmostEqual(recomputed, result["cost"], places=6)

    def test_nearest_hospital(self):
        result = nearest_hospital(self.g, self.source)
        self.assertTrue(result["found"])
        self.assertIn(result["path"][-1], self.g.hospitals)
        # It must be no worse than any other hospital reached from the same run.
        for h in self.g.hospitals:
            self.assertLessEqual(result["cost"], result["distances"][h] + 1e-9)

    def test_nearest_hospital_matches_minimum_of_individual_paths(self):
        """The single-run result must equal the best individual Dijkstra run."""
        for mode in ("distance", "time"):
            individual = {
                h: dijkstra(self.g, self.source, h, mode)["cost"]
                for h in self.g.hospitals
            }
            expected_hospital = min(individual, key=individual.get)
            result = nearest_hospital(self.g, self.source, mode)
            self.assertTrue(result["found"])
            self.assertEqual(result["path"][-1], expected_hospital)
            self.assertAlmostEqual(
                result["cost"], individual[expected_hospital], places=9
            )

    def test_blocked_road_detour(self):
        """Blocking a road used by the best route forces a valid detour."""
        original = nearest_hospital(self.g, self.source)
        blocked_edge = frozenset((original["path"][0], original["path"][1]))
        detour = nearest_hospital(self.g, self.source, blocked={blocked_edge})
        self.assertTrue(detour["found"])
        self.assertGreaterEqual(detour["cost"], original["cost"] - 1e-9)
        used_edges = {
            frozenset((u, v)) for u, v in zip(detour["path"], detour["path"][1:])
        }
        self.assertNotIn(blocked_edge, used_edges)  # detour avoids the closure
        self.assertIn(detour["path"][-1], self.g.hospitals)

    def test_blocked_road_forces_detour_or_unreachable(self):
        # Block every road out of the source: destination becomes unreachable.
        blocked = {
            frozenset((self.source, v)) for v in self.g.adj[self.source]
        }
        result = dijkstra(self.g, self.source, self.target, blocked=blocked)
        self.assertFalse(result["found"])
        self.assertEqual(result["path"], [])

        # Blocking one road on the direct first hop must not make it cheaper.
        normal = dijkstra(self.g, self.source, self.target)["cost"]
        one = next(iter(blocked))
        detour = dijkstra(self.g, self.source, self.target, blocked={one})["cost"]
        self.assertGreaterEqual(detour, normal - 1e-9)

    def test_no_path_small_graph(self):
        g = Graph()
        g.add_node("A", 0, 0)
        g.add_node("B", 1, 1)
        g.add_node("C", 2, 2, True)
        g.add_edge("A", "B", 1.0)
        for fn in (dijkstra, bellman_ford, a_star, floyd_warshall):
            result = fn(g, "A", "C")
            self.assertFalse(result["found"], fn.__name__)
            self.assertEqual(result["path"], [], fn.__name__)
            self.assertEqual(result["cost"], math.inf, fn.__name__)
        self.assertFalse(nearest_hospital(g, "A")["found"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

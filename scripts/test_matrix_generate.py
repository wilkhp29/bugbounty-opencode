#!/usr/bin/env python3
"""Tests for bb_matrix_generate — >=6 tests + acceptance."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bb_matrix_generate import generate_matrix


class TestMatrixGenerate(unittest.TestCase):
    def test_routes_list_of_strings(self):
        world = {"routes": ["/api/items", "/api/orders"]}
        q = generate_matrix(world)
        routes = {a["route"] for a in q}
        self.assertEqual(routes, {"/api/items", "/api/orders"})

    def test_endpoints_dict_shape(self):
        world = {"endpoints": [{"path": "/api/x", "methods": ["POST", "GET"]}]}
        q = generate_matrix(world)
        methods = {a["method"] for a in q if a["route"] == "/api/x"}
        self.assertEqual(methods, {"POST", "GET"})

    def test_dedup_by_route_method_class_limit(self):
        world = {"routes": ["/a", "/a", "/a"]}
        q = generate_matrix(world)
        keys = [(a["route"], a["method"], a["classe"], a["limite"]) for a in q]
        self.assertEqual(len(keys), len(set(keys)))

    def test_default_methods_get(self):
        world = {"routes": ["/z"]}
        q = generate_matrix(world)
        self.assertTrue(all(a["method"] == "GET" for a in q))

    def test_custom_methods_classes_limits(self):
        world = {"routes": ["/w"]}
        q = generate_matrix(world, methods=["PUT"], classes=["A"],
                            limits=["boundary"])
        self.assertEqual(len(q), 1)
        self.assertEqual(q[0], {"route": "/w", "method": "PUT",
                                "classe": "A", "limite": "boundary"})

    def test_observations_contribute_endpoints(self):
        world = {"observations": [
            {"endpoint": "/obs/1"}, {"endpoint": "/obs/2"}]}
        q = generate_matrix(world)
        routes = {a["route"] for a in q}
        self.assertEqual(routes, {"/obs/1", "/obs/2"})

    def test_empty_world_empty_queue(self):
        self.assertEqual(generate_matrix({}), [])

    def test_acceptance_full_queue_retained(self):
        """Acceptance: 2 routes x 1 method x 2 classes x 2 limits = 8."""
        world = {"routes": ["/r1", "/r2"]}
        q = generate_matrix(world, methods=["GET"], classes=["A", "B"],
                            limits=["default", "boundary"])
        self.assertEqual(len(q), 8)
        # Dedup key uniqueness.
        keys = {(a["route"], a["method"], a["classe"], a["limite"])
                for a in q}
        self.assertEqual(len(keys), 8)
        # Full queue retained (no truncation).
        self.assertEqual(len(q), 8)


if __name__ == "__main__":
    unittest.main()

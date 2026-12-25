"""
Edge-case tests for the graph engine.

The worked examples in test_graph_engine.py prove the headline rules.
These cover the documented rejection cases from DESIGN.md section 3
(self-dependencies, duplicate edges) and the boundary behaviour the API
layer relies on: cyclic input to topological sort, zero/negative shifts
at convergence points, missing status/duration data, and empty graphs.
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from app.graph_engine import (
    build_adjacency, creates_cycle, topological_order, propagate_shift,
    compute_blocked_status, critical_path,
)


def test_self_dependency_rejected():
    forward, _ = build_adjacency(["A", "B"], [("A", "B")])
    assert creates_cycle(forward, "A", "A") is True


def test_duplicate_edges_do_not_corrupt_graph():
    task_ids = ["A", "B", "C", "D"]
    edges = [("A", "B"), ("A", "C"), ("B", "D"), ("C", "D")]
    forward, reverse = build_adjacency(task_ids, edges + edges)
    order = topological_order(task_ids, forward)
    assert order.index("A") < order.index("D")
    result = propagate_shift(task_ids, forward, reverse, "A", 3)
    assert result == {"A": 3, "B": 3, "C": 3, "D": 3}


def test_topological_order_raises_on_cycle():
    forward, _ = build_adjacency(["A", "B"], [("A", "B"), ("B", "A")])
    with pytest.raises(ValueError):
        topological_order(["A", "B"], forward)


def test_propagate_zero_delta_is_noop():
    task_ids = ["A", "B"]
    forward, reverse = build_adjacency(task_ids, [("A", "B")])
    assert propagate_shift(task_ids, forward, reverse, "A", 0) == {}


def test_negative_shift_gated_by_unchanged_prerequisite():
    # B finishes 2 days early, but D also waits on C, which did not move:
    # D must stay put (max of incoming shifts, not the negative one alone).
    task_ids = ["A", "B", "C", "D"]
    edges = [("A", "B"), ("A", "C"), ("B", "D"), ("C", "D")]
    forward, reverse = build_adjacency(task_ids, edges)
    result = propagate_shift(task_ids, forward, reverse, "B", -2)
    assert result == {"B": -2}


def test_blocked_status_no_prerequisites_is_ready():
    _, reverse = build_adjacency(["A"], [])
    status = compute_blocked_status(["A"], reverse, {"A": "Backlog"})
    assert status["A"] == "Ready"


def test_blocked_status_unknown_prerequisite_status_is_blocked():
    _, reverse = build_adjacency(["A", "B"], [("A", "B")])
    status = compute_blocked_status(["A", "B"], reverse, {"B": "Backlog"})
    assert status["B"] == "Blocked"


def test_critical_path_empty_graph():
    assert critical_path([], {}, {}) == ([], 0)


def test_critical_path_single_task():
    forward, _ = build_adjacency(["A"], [])
    assert critical_path(["A"], forward, {"A": 4}) == (["A"], 4)


def test_critical_path_missing_duration_counts_as_zero():
    # A has no recorded duration, so it counts as 0 and adds nothing:
    # the critical path is just B, with B's own duration as the total.
    task_ids = ["A", "B"]
    forward, _ = build_adjacency(task_ids, [("A", "B")])
    path, total = critical_path(task_ids, forward, {"B": 3})
    assert path == ["B"]
    assert total == 3


def test_edge_to_unknown_task_raises_value_error():
    # A stale edge (e.g. prerequisite deleted) must fail loudly with the
    # unknown id named, not as a bare KeyError.
    with pytest.raises(ValueError, match="unknown task 'Z'"):
        build_adjacency(["A", "B"], [("A", "Z")])


def test_edge_from_unknown_task_raises_value_error():
    with pytest.raises(ValueError, match="unknown task 'Z'"):
        build_adjacency(["A", "B"], [("Z", "B")])


def test_propagate_shift_unknown_task_raises_value_error():
    task_ids = ["A", "B"]
    forward, reverse = build_adjacency(task_ids, [("A", "B")])
    with pytest.raises(ValueError, match="Unknown task 'Z'"):
        propagate_shift(task_ids, forward, reverse, "Z", 2)

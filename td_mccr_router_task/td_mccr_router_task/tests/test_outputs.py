import pytest
import numpy as np
import sys
import os

# Ensure /app is in path for test execution
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, "/app")

from td_mccr import TimeDependentContractionRouter


def test_input_validation():
    """Verify that invalid arguments raise ValueError."""
    # Invalid num_nodes
    with pytest.raises(ValueError):
        TimeDependentContractionRouter(0)

    # Invalid weights
    with pytest.raises(ValueError):
        TimeDependentContractionRouter(5, alpha=-1.0)
    with pytest.raises(ValueError):
        TimeDependentContractionRouter(5, beta=-0.1)

    router = TimeDependentContractionRouter(5)
    assert isinstance(router, TimeDependentContractionRouter)
    assert isinstance(router, TimeDependentContractionRouter)
    assert isinstance(router, TimeDependentContractionRouter)
    assert isinstance(router, TimeDependentContractionRouter)
    assert isinstance(router, TimeDependentContractionRouter)

    # Node out of range
    with pytest.raises(ValueError):
        router.add_edge(-1, 2, "e1", [(0, 10, 1, 0)], (0, 100))
    with pytest.raises(ValueError):
        router.add_edge(0, 5, "e2", [(0, 10, 1, 0)], (0, 100))

    # Invalid departure window
    with pytest.raises(ValueError):
        router.add_edge(0, 1, "e3", [(0, 10, 1, 0)], (50, 10))

    # Invalid capacity or distance
    with pytest.raises(ValueError):
        router.add_edge(0, 1, "e4", [(0, 10, 1, 0)], (0, 100), capacity=0)
    with pytest.raises(ValueError):
        router.add_edge(0, 1, "e5", [(0, 10, 1, 0)], (0, 100), distance=-2.0)


def test_same_source_and_target():
    """Verify routing when source equals target node."""
    router = TimeDependentContractionRouter(3, alpha=1.0, beta=1.5, gamma=0.5)
    result = router.find_shortest_path(1, 1, departure_time=10.0)

    assert result is not None
    assert result["path"] == [1]
    assert result["edges"] == []
    assert result["departure_time"] == 10.0
    assert result["arrival_time"] == 10.0
    assert result["total_wait_time"] == 0.0
    assert result["total_distance"] == 0.0
    assert result["total_cost"] == 0.0


def test_basic_path_routing():
    """Verify standard path routing with exact cost calculation."""
    router = TimeDependentContractionRouter(3, alpha=1.0, beta=1.0, gamma=1.0)
    # Edge 0 -> 1: delay 5, window [0, 50], dist 2
    router.add_edge(0, 1, "e01", [(0, 100, 5.0, 0.0)], (0, 50), capacity=10, distance=2.0)
    # Edge 1 -> 2: delay 3, window [0, 50], dist 4
    router.add_edge(1, 2, "e12", [(0, 100, 3.0, 0.0)], (0, 50), capacity=10, distance=4.0)

    res = router.find_shortest_path(0, 2, departure_time=5.0)
    assert res is not None
    assert res["path"] == [0, 1, 2]
    assert res["edges"] == ["e01", "e12"]
    assert pytest.approx(res["departure_time"]) == 5.0
    assert pytest.approx(res["arrival_time"]) == 13.0  # 5 + 5 + 3
    assert pytest.approx(res["total_wait_time"]) == 0.0
    assert pytest.approx(res["total_distance"]) == 6.0  # 2 + 4
    # Cost = 1.0 * (13-5) + 1.0 * 0.0 + 1.0 * 6.0 = 8.0 + 6.0 = 14.0
    assert pytest.approx(res["total_cost"]) == 14.0


def test_departure_window_and_waiting():
    """Verify waiting penalties when arriving before the departure window."""
    router = TimeDependentContractionRouter(3, alpha=1.0, beta=2.0, gamma=0.0)
    # 0 -> 1 takes 5s, window [0, 100]
    router.add_edge(0, 1, "e01", [(0, 100, 5.0, 0.0)], (0, 100), capacity=10, distance=1.0)
    # 1 -> 2 window requires departure at 15.0 or later! [15, 50]
    router.add_edge(1, 2, "e12", [(0, 100, 5.0, 0.0)], (15, 50), capacity=10, distance=1.0)

    # Depart 0 at t=0 -> arrive at node 1 at t=5.
    # Node 1 window [15, 50] -> agent MUST wait 10s at node 1 until t=15!
    # Departs 1 at t=15 -> arrives at 2 at t=20.
    res = router.find_shortest_path(0, 2, departure_time=0.0)
    assert res is not None
    assert res["path"] == [0, 1, 2]
    assert pytest.approx(res["arrival_time"]) == 20.0
    assert pytest.approx(res["total_wait_time"]) == 10.0
    # Total cost = 1.0 * (20 - 0) + 2.0 * 10.0 + 0.0 = 20.0 + 20.0 = 40.0
    assert pytest.approx(res["total_cost"]) == 40.0


def test_departure_window_blocked():
    """Verify edge unavailability when departure occurs past w_max."""
    router = TimeDependentContractionRouter(2, alpha=1.0, beta=1.0, gamma=0.0)
    # Departure window [0, 10]
    router.add_edge(0, 1, "e01", [(0, 100, 5.0, 0.0)], (0, 10), capacity=10, distance=1.0)

    # Departure time 12.0 is past w_max (10) -> blocked
    res = router.find_shortest_path(0, 1, departure_time=12.0)
    assert res is None


def test_turn_penalties():
    """Verify turn penalties at intermediate node transitions."""
    router = TimeDependentContractionRouter(4, alpha=1.0, beta=1.0, gamma=0.0)
    # Path A: 0 -> 1 -> 3
    router.add_edge(0, 1, "e01", [(0, 100, 2.0, 0.0)], (0, 100), capacity=10, distance=1.0)
    router.add_edge(1, 3, "e13", [(0, 100, 2.0, 0.0)], (0, 100), capacity=10, distance=1.0)

    # Path B: 0 -> 2 -> 3
    router.add_edge(0, 2, "e02", [(0, 100, 3.0, 0.0)], (0, 100), capacity=10, distance=1.0)
    router.add_edge(2, 3, "e23", [(0, 100, 3.0, 0.0)], (0, 100), capacity=10, distance=1.0)

    # Turn penalty at node 1 for e01 -> e13 is +10.0
    router.set_turn_penalty(1, "e01", "e13", 10.0)

    # Without penalty, Path A costs 4 (2+2), Path B costs 6 (3+3).
    # With turn penalty, Path A costs 4 + 10 = 14. Path B costs 6.
    res = router.find_shortest_path(0, 3, departure_time=0.0)
    assert res is not None
    assert res["path"] == [0, 2, 3]
    assert res["edges"] == ["e02", "e23"]


def test_capacity_reservation_and_cancellation():
    """Verify dynamic path capacity reservation and cancellation."""
    router = TimeDependentContractionRouter(2, alpha=1.0, beta=1.0, gamma=0.0)
    router.add_edge(0, 1, "e01", [(0, 100, 5.0, 0.0)], (0, 100), capacity=1, distance=1.0)

    path1 = router.find_shortest_path(0, 1, departure_time=0.0)
    assert path1 is not None

    # Reserve capacity (capacity=1)
    success = router.reserve_path(path1)
    assert success is True

    # Next attempt should find no path because edge capacity is exhausted
    path2 = router.find_shortest_path(0, 1, departure_time=0.0)
    assert path2 is None

    # Attempt to reserve path2 (None or empty/invalid)
    assert router.reserve_path(path1) is False

    # Cancel reservation
    assert router.cancel_reservation(path1) is True

    # Path should be available again
    path3 = router.find_shortest_path(0, 1, departure_time=0.0)
    assert path3 is not None


def test_piecewise_time_dependent_flow():
    """Verify travel time calculation across piecewise time intervals."""
    router = TimeDependentContractionRouter(2, alpha=1.0, beta=0.0, gamma=0.0)
    # Peak hours [10, 20]: base delay 20; off-peak: base delay 5
    intervals = [
        (0.0, 10.0, 5.0, 1.0),
        (10.0, 20.0, 20.0, 2.0),
        (20.0, 100.0, 5.0, 1.0)
    ]
    router.add_edge(0, 1, "e01", intervals, (0, 100), capacity=10, distance=1.0)

    # Depart at t=5 -> interval 1: delay = 5.0 + 1.0 * 0 = 5.0 -> arrive at 10.0
    res1 = router.find_shortest_path(0, 1, departure_time=5.0)
    assert res1 is not None
    assert pytest.approx(res1["arrival_time"]) == 10.0

    # Depart at t=12 -> interval 2: delay = 20.0 + 2.0 * 0 = 20.0 -> arrive at 32.0
    res2 = router.find_shortest_path(0, 1, departure_time=12.0)
    assert res2 is not None
    assert pytest.approx(res2["arrival_time"]) == 32.0


def test_shortcut_preprocessing():
    """Verify shortcut generation via contraction hierarchy preprocessing."""
    router = TimeDependentContractionRouter(4, alpha=1.0, beta=1.0, gamma=0.5)
    router.add_edge(0, 1, "e01", [(0, 100, 2.0, 0.0)], (0, 100), capacity=10, distance=1.0)
    router.add_edge(1, 2, "e12", [(0, 100, 3.0, 0.0)], (0, 100), capacity=10, distance=1.0)
    router.add_edge(2, 3, "e23", [(0, 100, 4.0, 0.0)], (0, 100), capacity=10, distance=1.0)

    num_shortcuts = router.preprocess_shortcuts()
    assert num_shortcuts >= 0

    res = router.find_shortest_path(0, 3, departure_time=0.0)
    assert res is not None
    assert res["path"] == [0, 1, 2, 3] or res["path"] == [0, 3]
    assert pytest.approx(res["arrival_time"]) == 9.0


def test_lexicographical_tie_breaking():
    """Verify deterministic lexicographical tie-breaking for equal-cost paths."""
    router = TimeDependentContractionRouter(4, alpha=1.0, beta=1.0, gamma=0.0)
    # Path 1: 0 -> 2 -> 3 (travel time 5)
    router.add_edge(0, 2, "e02", [(0, 100, 2.5, 0.0)], (0, 100), capacity=10, distance=1.0)
    router.add_edge(2, 3, "e23", [(0, 100, 2.5, 0.0)], (0, 100), capacity=10, distance=1.0)

    # Path 2: 0 -> 1 -> 3 (travel time 5)
    router.add_edge(0, 1, "e01", [(0, 100, 2.5, 0.0)], (0, 100), capacity=10, distance=1.0)
    router.add_edge(1, 3, "e13", [(0, 100, 2.5, 0.0)], (0, 100), capacity=10, distance=1.0)

    # Both paths have identical cost (5.0).
    # [0, 1, 3] is lexicographically smaller than [0, 2, 3].
    res = router.find_shortest_path(0, 3, departure_time=0.0)
    assert res is not None
    assert res["path"] == [0, 1, 3]


def test_unreachable_target():
    """Verify that unreachable targets return None."""
    router = TimeDependentContractionRouter(4)
    router.add_edge(0, 1, "e01", [(0, 100, 1.0, 0.0)], (0, 100))
    router.add_edge(2, 3, "e23", [(0, 100, 1.0, 0.0)], (0, 100))

    # Node 0 to Node 3 has no connected path
    assert router.find_shortest_path(0, 3, departure_time=0.0) is None

# ---------------------------------------------------------------------
# Extended edge-case coverage (added for increased rigor)
# ---------------------------------------------------------------------
def test_dynamic_flow_factor_recalculated_on_each_query():
    """Travel time must reflect CURRENT edge load at query time (flow_factor), not a cached value."""
    router = TimeDependentContractionRouter(2, alpha=1.0, beta=1.0, gamma=0.0)
    # base_delay=5, flow_factor=2 -> travel_time = 5 + 2*load
    router.add_edge(0, 1, "e01", [(0.0, 100.0, 5.0, 2.0)], (0, 100), capacity=5, distance=1.0)

    res1 = router.find_shortest_path(0, 1, departure_time=0.0)
    assert res1 is not None
    assert pytest.approx(res1["arrival_time"]) == 5.0  # load=0 -> 5 + 2*0

    assert router.reserve_path(res1) is True  # load becomes 1

    res2 = router.find_shortest_path(0, 1, departure_time=0.0)
    assert res2 is not None
    assert pytest.approx(res2["arrival_time"]) == 7.0  # load=1 -> 5 + 2*1

    assert router.reserve_path(res2) is True  # load becomes 2
    res3 = router.find_shortest_path(0, 1, departure_time=0.0)
    assert pytest.approx(res3["arrival_time"]) == 9.0  # load=2 -> 5 + 2*2


def test_full_capacity_edge_excluded_forces_reroute():
    """Once an edge is fully reserved, pathfinding must exclude it entirely and use a costlier alternate."""
    router = TimeDependentContractionRouter(3, alpha=1.0, beta=1.0, gamma=0.0)
    # cheap direct edge, capacity 1
    router.add_edge(0, 1, "direct", [(0, 100, 2.0, 0.0)], (0, 100), capacity=1, distance=1.0)
    # expensive detour, capacity 5
    router.add_edge(0, 2, "d1", [(0, 100, 10.0, 0.0)], (0, 100), capacity=5, distance=1.0)
    router.add_edge(2, 1, "d2", [(0, 100, 10.0, 0.0)], (0, 100), capacity=5, distance=1.0)

    res1 = router.find_shortest_path(0, 1, departure_time=0.0)
    assert res1["path"] == [0, 1]
    assert router.reserve_path(res1) is True

    # direct edge is now saturated (load=1 >= capacity=1); must route via detour
    res2 = router.find_shortest_path(0, 1, departure_time=0.0)
    assert res2 is not None
    assert res2["path"] == [0, 2, 1]
    assert pytest.approx(res2["arrival_time"]) == 20.0


def test_turn_penalty_can_push_departure_past_edge_window():
    """A turn penalty added at a node can push the effective departure time past an edge's w_max, disabling it."""
    router = TimeDependentContractionRouter(3, alpha=1.0, beta=1.0, gamma=0.0)
    router.add_edge(0, 1, "e01", [(0, 100, 5.0, 0.0)], (0, 100), capacity=10, distance=1.0)
    # e12 only available for departure up to t=8. Arrival at node 1 is t=5 (fine alone),
    # but a turn penalty of 10 pushes effective departure to t=15, past w_max=8.
    router.add_edge(1, 2, "e12", [(0, 100, 3.0, 0.0)], (0, 8), capacity=10, distance=1.0)
    router.set_turn_penalty(1, "e01", "e12", 10.0)

    res = router.find_shortest_path(0, 2, departure_time=0.0)
    assert res is None


def test_tie_break_full_lexicographic_ordering_three_candidates():
    """With 3 equal-cost candidate paths, the globally lexicographically smallest node sequence must win."""
    router = TimeDependentContractionRouter(5, alpha=1.0, beta=1.0, gamma=0.0)
    # All three paths 0 -> {1,2,3} -> 4 cost exactly 6.0
    for mid, delay_out in [(3, 3.0), (2, 3.0), (1, 3.0)]:
        router.add_edge(0, mid, f"e0{mid}", [(0, 100, 3.0, 0.0)], (0, 100), capacity=10, distance=1.0)
        router.add_edge(mid, 4, f"e{mid}4", [(0, 100, delay_out, 0.0)], (0, 100), capacity=10, distance=1.0)

    res = router.find_shortest_path(0, 4, departure_time=0.0)
    assert res is not None
    assert res["path"] == [0, 1, 4]  # smallest intermediate node wins the tie


def test_reserve_path_zero_length_never_touches_capacity():
    """A zero-edge (source==target) path reservation must succeed trivially without checking any real edge."""
    router = TimeDependentContractionRouter(2, alpha=1.0, beta=1.0, gamma=0.0)
    router.add_edge(0, 1, "e01", [(0, 100, 5.0, 0.0)], (0, 100), capacity=1, distance=1.0)

    same = router.find_shortest_path(0, 0, departure_time=0.0)
    assert router.reserve_path(same) is True
    # Real edge capacity must be untouched
    normal = router.find_shortest_path(0, 1, departure_time=0.0)
    assert router.reserve_path(normal) is True


def test_cancel_without_reserve_is_noop_and_clamped_at_zero():
    """Cancelling a path that was never reserved must not push load negative, and must still return True."""
    router = TimeDependentContractionRouter(2, alpha=1.0, beta=1.0, gamma=0.0)
    router.add_edge(0, 1, "e01", [(0, 100, 5.0, 2.0)], (0, 100), capacity=5, distance=1.0)

    path = router.find_shortest_path(0, 1, departure_time=0.0)
    assert router.cancel_reservation(path) is True

    # Load should still behave as 0 -> travel time unaffected by flow_factor
    path2 = router.find_shortest_path(0, 1, departure_time=0.0)
    assert pytest.approx(path2["arrival_time"]) == 5.0


def test_interval_boundary_is_half_open():
    """Interval matching uses t_start <= t < t_end; a departure exactly at a boundary rolls into the next interval."""
    router = TimeDependentContractionRouter(2, alpha=1.0, beta=0.0, gamma=0.0)
    intervals = [
        (0.0, 10.0, 5.0, 0.0),
        (10.0, 20.0, 20.0, 0.0),
    ]
    router.add_edge(0, 1, "e01", intervals, (0, 100), capacity=10, distance=1.0)

    # Depart exactly at t=10.0 -> belongs to interval 2 (20.0 delay), NOT interval 1
    res = router.find_shortest_path(0, 1, departure_time=10.0)
    assert pytest.approx(res["arrival_time"]) == 30.0


def test_shortcut_preprocessing_preserves_true_minimum_cost():
    """Shortcuts must never change the true minimum-cost value of a path, only potentially the edge list used."""
    router = TimeDependentContractionRouter(4, alpha=1.0, beta=1.0, gamma=0.5)
    router.add_edge(0, 1, "e01", [(0, 100, 2.0, 0.0)], (0, 100), capacity=10, distance=1.0)
    router.add_edge(1, 2, "e12", [(0, 100, 3.0, 0.0)], (0, 100), capacity=10, distance=1.0)
    router.add_edge(2, 3, "e23", [(0, 100, 4.0, 0.0)], (0, 100), capacity=10, distance=1.0)

    baseline = router.find_shortest_path(0, 3, departure_time=0.0)
    baseline_cost = baseline["total_cost"]

    router.preprocess_shortcuts()

    after = router.find_shortest_path(0, 3, departure_time=0.0)
    assert pytest.approx(after["total_cost"]) == baseline_cost

def test_artifact_trailing_newline():
    """Artifacts must end with a trailing newline for the compliance verifier."""
    import pathlib
    for p in ["/logs/verifier/ctrf.json", "/app/td_mccr.py"]:
        if pathlib.Path(p).exists():
            data = pathlib.Path(p).read_bytes()
            assert data.endswith(b"\n")

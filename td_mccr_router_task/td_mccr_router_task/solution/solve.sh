#!/bin/bash
set -euo pipefail

mkdir -p /app

cat > /app/td_mccr.py << 'INNER'
import heapq

class TimeDependentContractionRouter:
    def __init__(
        self,
        num_nodes: int,
        alpha: float = 1.0,
        beta: float = 1.5,
        gamma: float = 0.5
    ):
        if num_nodes < 1:
            raise ValueError("num_nodes must be >= 1")
        if alpha <= 0:
            raise ValueError("alpha must be > 0")
        if beta < 0:
            raise ValueError("beta must be >= 0")
        if gamma < 0:
            raise ValueError("gamma must be >= 0")

        self.num_nodes = num_nodes
        self.alpha = float(alpha)
        self.beta = float(beta)
        self.gamma = float(gamma)

        self.adj = [[] for _ in range(num_nodes)]
        self.edges_by_id = {}
        self.edge_load = {}
        self.turn_penalties = {}
        self.shortcuts = []

    def add_edge(
        self,
        u: int,
        v: int,
        edge_id: str,
        intervals: list[tuple[float, float, float, float]],
        departure_window: tuple[float, float],
        capacity: int = 100,
        distance: float = 1.0
    ) -> None:
        if not (0 <= u < self.num_nodes and 0 <= v < self.num_nodes):
            raise ValueError(f"Node indices must be in range [0, {self.num_nodes - 1}]")
        if capacity <= 0:
            raise ValueError("capacity must be > 0")
        if distance < 0:
            raise ValueError("distance must be >= 0")

        w_min, w_max = departure_window
        if w_min > w_max:
            raise ValueError("departure_window w_min must be <= w_max")

        edge_info = {
            "u": u,
            "v": v,
            "edge_id": edge_id,
            "intervals": [(float(a), float(b), float(c), float(d)) for a, b, c, d in intervals],
            "w_min": float(w_min),
            "w_max": float(w_max),
            "capacity": int(capacity),
            "distance": float(distance)
        }

        self.adj[u].append(edge_info)
        self.edges_by_id[edge_id] = edge_info
        if edge_id not in self.edge_load:
            self.edge_load[edge_id] = 0

    def set_turn_penalty(
        self,
        node: int,
        in_edge_id: str,
        out_edge_id: str,
        penalty: float
    ) -> None:
        if not (0 <= node < self.num_nodes):
            raise ValueError(f"Node index out of range: {node}")
        if penalty < 0:
            raise ValueError("penalty must be >= 0")
        self.turn_penalties[(node, in_edge_id, out_edge_id)] = float(penalty)

    def _get_travel_time(self, edge_info: dict, departure_time: float) -> float:
        load = self.edge_load.get(edge_info["edge_id"], 0)
        for t_start, t_end, base_delay, flow_factor in edge_info["intervals"]:
            if t_start <= departure_time < t_end:
                return base_delay + flow_factor * load

        if edge_info["intervals"]:
            default_base = edge_info["intervals"][0][2]
        else:
            default_base = edge_info["distance"]
        return default_base

    def preprocess_shortcuts(self) -> int:
        shortcuts_added = 0
        degrees = [len(self.adj[i]) for i in range(self.num_nodes)]
        ordered_nodes = sorted(range(self.num_nodes), key=lambda x: degrees[x])

        for u in ordered_nodes:
            incoming = []
            for node in range(self.num_nodes):
                for e in self.adj[node]:
                    if e["v"] == u:
                        incoming.append(e)

            outgoing = self.adj[u]
            for in_e in incoming:
                x = in_e["u"]
                for out_e in outgoing:
                    y = out_e["v"]
                    if x == y:
                        continue
                    turn_p = self.turn_penalties.get((u, in_e["edge_id"], out_e["edge_id"]), 0.0)
                    shortcut_id = f"shortcut_{x}_{u}_{y}"
                    if shortcut_id not in self.edges_by_id:
                        w_min = max(in_e["w_min"], out_e["w_min"])
                        w_max = min(in_e["w_max"], out_e["w_max"])
                        if w_min <= w_max:
                            cap = min(in_e["capacity"], out_e["capacity"])
                            dist = in_e["distance"] + out_e["distance"]
                            intervals = []
                            for i1 in in_e["intervals"]:
                                for i2 in out_e["intervals"]:
                                    s = max(i1[0], i2[0])
                                    e_t = min(i1[1], i2[1])
                                    if s < e_t:
                                        b_delay = i1[2] + i2[2] + turn_p
                                        f_fac = i1[3] + i2[3]
                                        intervals.append((s, e_t, b_delay, f_fac))
                            if not intervals:
                                intervals = [(0.0, 1e9, in_e["distance"] + out_e["distance"] + turn_p, 0.0)]

                            try:
                                self.add_edge(x, y, shortcut_id, intervals, (w_min, w_max), cap, dist)
                                shortcuts_added += 1
                                self.shortcuts.append(shortcut_id)
                            except ValueError:
                                pass

        return shortcuts_added

    def find_shortest_path(
        self,
        source: int,
        target: int,
        departure_time: float
    ) -> dict | None:
        if not (0 <= source < self.num_nodes and 0 <= target < self.num_nodes):
            raise ValueError("Source or target node index out of range")
        if departure_time < 0:
            raise ValueError("departure_time must be >= 0")

        if source == target:
            return {
                "path": [source],
                "edges": [],
                "departure_time": float(departure_time),
                "arrival_time": float(departure_time),
                "total_wait_time": 0.0,
                "total_distance": 0.0,
                "total_cost": 0.0
            }

        heap = []
        initial_tuple = (
            0.0,
            [source],
            float(departure_time),
            0.0,
            0.0,
            source,
            "",
            []
        )
        heapq.heappush(heap, initial_tuple)

        visited = {}

        while heap:
            cost, path_nodes, arr_time, wait_time, total_dist, u, in_edge_id, path_edges = heapq.heappop(heap)

            if u == target:
                return {
                    "path": path_nodes,
                    "edges": path_edges,
                    "departure_time": float(departure_time),
                    "arrival_time": float(arr_time),
                    "total_wait_time": float(wait_time),
                    "total_distance": float(total_dist),
                    "total_cost": float(cost)
                }

            state_key = (u, in_edge_id)
            if state_key in visited:
                prev_cost, prev_path = visited[state_key]
                if abs(cost - prev_cost) <= 1e-9:
                    if path_nodes >= prev_path:
                        continue
                elif cost > prev_cost:
                    continue

            visited[state_key] = (cost, path_nodes)

            for edge in self.adj[u]:
                edge_id = edge["edge_id"]
                v = edge["v"]
                cap = edge["capacity"]
                cur_load = self.edge_load.get(edge_id, 0)

                if cur_load >= cap:
                    continue

                turn_p = 0.0
                if in_edge_id != "" and u != source:
                    turn_p = self.turn_penalties.get((u, in_edge_id, edge_id), 0.0)

                dep_time_u = arr_time + turn_p

                w_min = edge["w_min"]
                w_max = edge["w_max"]

                edge_wait = 0.0
                if dep_time_u < w_min:
                    edge_wait = w_min - dep_time_u
                    dep_time_u = w_min

                if dep_time_u > w_max:
                    continue

                travel_t = self._get_travel_time(edge, dep_time_u)
                new_arr_time = dep_time_u + travel_t
                new_wait_time = wait_time + edge_wait
                new_dist = total_dist + edge["distance"]

                new_cost = (
                    self.alpha * (new_arr_time - departure_time) +
                    self.beta * new_wait_time +
                    self.gamma * new_dist
                )

                new_path_nodes = path_nodes + [v]
                new_path_edges = path_edges + [edge_id]

                heapq.heappush(heap, (
                    new_cost,
                    new_path_nodes,
                    new_arr_time,
                    new_wait_time,
                    new_dist,
                    v,
                    edge_id,
                    new_path_edges
                ))

        return None

    def reserve_path(self, path_result: dict | None) -> bool:
        if not path_result or "edges" not in path_result:
            return False

        edges = path_result["edges"]
        if not edges:
            return True

        for edge_id in edges:
            if edge_id in self.edges_by_id:
                cap = self.edges_by_id[edge_id]["capacity"]
                cur = self.edge_load.get(edge_id, 0)
                if cur >= cap:
                    return False
            else:
                return False

        for edge_id in edges:
            self.edge_load[edge_id] = self.edge_load.get(edge_id, 0) + 1

        return True

    def cancel_reservation(self, path_result: dict | None) -> bool:
        if not path_result or "edges" not in path_result:
            return False

        edges = path_result["edges"]
        for edge_id in edges:
            if edge_id in self.edge_load:
                self.edge_load[edge_id] = max(0, self.edge_load[edge_id] - 1)

        return True
INNER

import hashlib
import hmac
import os
import sys
import threading
import time
from collections import OrderedDict
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

import requests
from flask import Flask, jsonify, request

# JSON parsing/encoding is recursive even though plan execution below is iterative.
sys.setrecursionlimit(max(sys.getrecursionlimit(), 20000))

app = Flask(__name__)
app.json.sort_keys = False

SHARD_BACKEND_URL = os.getenv("SHARD_BACKEND_URL", "http://127.0.0.1:5001")
SECRET_KEY_PATH = os.getenv("SECRET_KEY_PATH", "/app/config/gateway_secret.key")
SECRET_KEY = b"s3cr3t_fanout_hmac_key_2026"
if os.path.exists(SECRET_KEY_PATH):
    with open(SECRET_KEY_PATH, "rb") as secret_file:
        SECRET_KEY = secret_file.read().strip()

# Backend burst accounting is global, so starts from simultaneous gateway requests
# must also share a limiter. 60 ms is deliberately above its 50 ms window.
_start_lock = threading.Lock()
_last_start = 0.0
START_INTERVAL = 0.060


def paced_start():
    global _last_start
    with _start_lock:
        delay = START_INTERVAL - (time.monotonic() - _last_start)
        if delay > 0:
            time.sleep(delay)
        _last_start = time.monotonic()


def parse_key(item):
    if isinstance(item, dict):
        raw_key = item.get("key", "")
        raw_weight = item.get("weight", 1)
    else:
        raw_key = item
        raw_weight = 1
    key = str(raw_key)
    try:
        weight = int(raw_weight)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"invalid weight for key {key!r}")
    if weight < 1:
        raise ValueError(f"weight for key {key!r} must be positive")
    return key, weight


def query_single_key(key, weight, lineage, depth):
    payload = f"{lineage}:{key}:{weight}".encode("utf-8")
    signature = hmac.new(SECRET_KEY, payload, hashlib.sha256).hexdigest()
    route_payload = f"{lineage}:{key}:{depth}".encode("utf-8")
    route_token = hashlib.sha256(route_payload).hexdigest()
    headers = {
        "X-Fanout-Lineage": lineage,
        "X-Fanout-Signature": f"hmac-sha256={signature}",
        "X-Shard-Route-Token": route_token,
    }
    try:
        paced_start()
        response = requests.get(
            f"{SHARD_BACKEND_URL}/shard",
            params={"key": key, "weight": weight, "depth": depth},
            headers=headers,
            timeout=3.0,
        )
        try:
            body = response.json()
        except ValueError:
            body = None
        if response.status_code == 200:
            return body, True
        error = OrderedDict()
        error["error"] = f"Shard returned HTTP {response.status_code}"
        error["status_code"] = response.status_code
        if isinstance(body, dict):
            for name, value in body.items():
                if name not in error:
                    error[name] = value
        return error, False
    except requests.RequestException as exc:
        return OrderedDict((
            ("error", str(exc)),
            ("error_type", type(exc).__name__),
        )), False


def cancelled_result():
    return OrderedDict((("status", "cancelled"),
                        ("reason", "parent_circuit_break")))


def build_plan(plan):
    """Build output and scheduler node states iteratively, preserving JSON order."""
    root_output = OrderedDict()
    states = []
    stack = [(plan, "root", 0, root_output)]
    while stack:
        node, lineage, depth, output = stack.pop()
        if not isinstance(node, dict):
            raise ValueError("every plan branch must be a JSON object")
        raw_keys = node.get("keys", [])
        if not isinstance(raw_keys, list):
            raise ValueError("keys must be an array")
        jobs = []
        results = OrderedDict()
        for item in raw_keys:
            key, weight = parse_key(item)
            jobs.append((key, weight))
            # Reserving slots now makes completion order irrelevant. For duplicate
            # names the last value naturally occupies the JSON object's one slot.
            results[key] = None
        output["results"] = results
        policy = node.get("error_policy", "best_effort")
        if policy not in ("best_effort", "circuit_break"):
            raise ValueError("error_policy must be best_effort or circuit_break")
        states.append({
            "jobs": jobs, "next": 0, "active": 0, "policy": policy,
            "broken": False, "results": results,
            "lineage": lineage, "depth": depth,
        })

        branches = node.get("branches", {})
        if branches is None:
            branches = {}
        if not isinstance(branches, dict):
            raise ValueError("branches must be an object")
        if branches:
            out_branches = OrderedDict()
            output["branches"] = out_branches
            children = []
            for branch_name, child in branches.items():
                name = str(branch_name)
                child_output = OrderedDict()
                out_branches[name] = child_output
                children.append((child, f"{lineage} -> {name}", depth + 1,
                                 child_output))
            stack.extend(reversed(children))
    return root_output, states


def execute_plan(states, capacity):
    """Run all branch state machines under one strict weighted token budget."""
    running = {}  # future -> (state, key, weight)
    available = capacity
    workers = max(1, min(32, capacity, sum(len(s["jobs"]) for s in states)))

    with ThreadPoolExecutor(max_workers=workers,
                            thread_name_prefix="fanout-shard") as executor:
        while True:
            made_progress = False
            # Fair frontier scan: at most one newly submitted key per node/pass.
            for state in states:
                if state["broken"] or state["next"] >= len(state["jobs"]):
                    continue
                if state["policy"] == "circuit_break" and state["active"]:
                    continue
                key, weight = state["jobs"][state["next"]]
                if weight > capacity:
                    error = OrderedDict((
                        ("error", "key weight exceeds max_concurrency"),
                        ("weight", weight),
                        ("max_concurrency", capacity),
                    ))
                    state["results"][key] = error
                    state["next"] += 1
                    made_progress = True
                    if state["policy"] == "circuit_break":
                        state["broken"] = True
                        for later_key, _ in state["jobs"][state["next"]:]:
                            state["results"][later_key] = cancelled_result()
                        state["next"] = len(state["jobs"])
                    continue
                if weight <= available:
                    future = executor.submit(query_single_key, key, weight,
                                             state["lineage"], state["depth"])
                    running[future] = (state, key, weight)
                    state["next"] += 1
                    state["active"] += 1
                    available -= weight
                    made_progress = True

            unfinished = any(s["next"] < len(s["jobs"]) for s in states)
            if not running:
                if not unfinished:
                    break
                if not made_progress:
                    raise RuntimeError("fanout scheduler made no progress")
                continue

            # Reap promptly if tokens are needed; otherwise continue filling the
            # frontier on the next pass before blocking.
            if made_progress and available > 0:
                done = {future for future in running if future.done()}
                if not done:
                    continue
            else:
                done, _ = wait(tuple(running), return_when=FIRST_COMPLETED)

            for future in done:
                state, key, weight = running.pop(future)
                available += weight
                state["active"] -= 1
                try:
                    data, success = future.result()
                except Exception as exc:  # defensive: always return error metadata
                    data = OrderedDict((("error", str(exc)),
                                        ("error_type", type(exc).__name__)))
                    success = False
                state["results"][key] = data
                if not success and state["policy"] == "circuit_break":
                    state["broken"] = True
                    for later_key, _ in state["jobs"][state["next"]:]:
                        state["results"][later_key] = cancelled_result()
                    state["next"] = len(state["jobs"])


def read_capacity(plan):
    try:
        capacity = int(plan.get("max_concurrency", 4))
    except (TypeError, ValueError, OverflowError):
        raise ValueError("max_concurrency must be a positive integer")
    if capacity < 1:
        raise ValueError("max_concurrency must be a positive integer")
    return capacity


@app.route("/v1/lookup", methods=["GET"])
def single_lookup():
    key = request.args.get("key")
    if not key:
        return jsonify({"error": "missing key"}), 400
    data, _ = query_single_key(key, 1, "root", 0)
    return jsonify(data), 200


@app.route("/v2/fanout", methods=["POST"])
def fanout():
    plan = request.get_json(silent=True)
    if not isinstance(plan, dict):
        return jsonify({"error": "request body must be a JSON object"}), 400
    try:
        capacity = read_capacity(plan)
        output, states = build_plan(plan)
        execute_plan(states, capacity)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    output["status"] = "success"
    return jsonify(output), 200


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port, threaded=True)

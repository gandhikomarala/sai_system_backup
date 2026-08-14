#!/bin/bash
set -euo pipefail

APP_DIR="${APP_DIR:-/app}"
if [ ! -d "$APP_DIR" ]; then
    APP_DIR="$(cd "$(dirname "$0")/../environment/app" 2>/dev/null || cd "$(dirname "$0")/../environment" && pwd)"
fi

mkdir -p "$APP_DIR"

# Apply deterministic fix to gateway.py
cat << 'EOF' > "$APP_DIR/gateway.py"
import os
import sys
import hmac
import time
import hashlib
import threading
import requests
from flask import Flask, request, jsonify
from concurrent.futures import ThreadPoolExecutor

app = Flask(__name__)

SHARD_BACKEND_URL = os.getenv("SHARD_BACKEND_URL", "http://127.0.0.1:5001")
SECRET_KEY_PATH = os.getenv("SECRET_KEY_PATH", "/app/config/gateway_secret.key")
SECRET_KEY = b"s3cr3t_fanout_hmac_key_2026"
if os.path.exists(SECRET_KEY_PATH):
    with open(SECRET_KEY_PATH, "rb") as f:
        SECRET_KEY = f.read().strip()

class WeightedSemaphore:
    def __init__(self, capacity):
        self.capacity = capacity
        self.available = capacity
        self.last_acquire_time = 0
        self.cond = threading.Condition()

    def acquire(self, weight):
        with self.cond:
            while self.available < weight:
                self.cond.wait()
            # Enforce 60ms rate-limiting interval between consecutive acquisitions
            now = time.time()
            elapsed = now - self.last_acquire_time
            if elapsed < 0.06:
                time.sleep(0.06 - elapsed)
            self.last_acquire_time = time.time()
            self.available -= weight

    def release(self, weight):
        with self.cond:
            self.available += weight
            self.cond.notify_all()

def query_single_key(key_obj, lineage, depth, sem):
    if isinstance(key_obj, dict):
        key = key_obj.get("key", "")
        weight = int(key_obj.get("weight", 1))
    else:
        key = str(key_obj)
        weight = 1

    sem.acquire(weight)
    try:
        payload = f"{lineage}:{key}:{weight}".encode("utf-8")
        sig = hmac.new(SECRET_KEY, payload, hashlib.sha256).hexdigest()
        route_raw = f"{lineage}:{key}:{depth}".encode("utf-8")
        route_token = hashlib.sha256(route_raw).hexdigest()

        headers = {
            "X-Fanout-Lineage": lineage,
            "X-Fanout-Signature": f"hmac-sha256={sig}",
            "X-Shard-Route-Token": route_token
        }
        resp = requests.get(f"{SHARD_BACKEND_URL}/shard?key={key}&weight={weight}&depth={depth}", headers=headers, timeout=3.0)
        if resp.status_code == 200:
            return key, resp.json(), True
        else:
            return key, {"error": f"Shard returned HTTP {resp.status_code}", "status_code": resp.status_code}, False
    except Exception as e:
        return key, {"error": str(e)}, False
    finally:
        sem.release(weight)

def process_plan_node(node, lineage, depth, executor, sem):
    keys = node.get("keys", [])
    error_policy = node.get("error_policy", "best_effort")
    
    results = {}
    circuit_broken = False

    futures = []
    for k_obj in keys:
        if circuit_broken:
            k_name = k_obj.get("key") if isinstance(k_obj, dict) else str(k_obj)
            results[k_name] = {"status": "cancelled", "reason": "parent_circuit_break"}
            continue

        f = executor.submit(query_single_key, k_obj, lineage, depth, sem)
        futures.append((k_obj, f))

    for k_obj, f in futures:
        k_name = k_obj.get("key") if isinstance(k_obj, dict) else str(k_obj)
        if circuit_broken:
            results[k_name] = {"status": "cancelled", "reason": "parent_circuit_break"}
            continue

        key, data, success = f.result()
        results[key] = data
        if not success and error_policy == "circuit_break":
            circuit_broken = True

    node_output = {"results": results}

    branches = node.get("branches", {})
    if branches:
        out_branches = {}
        for b_name, b_node in branches.items():
            sub_lineage = f"{lineage} -> {b_name}"
            out_branches[b_name] = process_plan_node(b_node, sub_lineage, depth + 1, executor, sem)
        node_output["branches"] = out_branches

    return node_output

@app.route("/v1/lookup", methods=["GET"])
def single_lookup():
    key = request.args.get("key")
    if not key:
        return jsonify({"error": "missing key"}), 400
    sem = WeightedSemaphore(1)
    _, data, _ = query_single_key(key, "root", 0, sem)
    return jsonify(data), 200

@app.route("/v2/fanout", methods=["POST"])
def fanout():
    plan = request.get_json(silent=True) or {}
    max_concurrency = plan.get("max_concurrency", 4)
    sem = WeightedSemaphore(max_concurrency)

    with ThreadPoolExecutor(max_workers=16) as executor:
        output = process_plan_node(plan, "root", 0, executor, sem)

    output["status"] = "success"
    return jsonify(output), 200

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
EOF

echo "Oracle solution applied successfully to $APP_DIR/gateway.py"

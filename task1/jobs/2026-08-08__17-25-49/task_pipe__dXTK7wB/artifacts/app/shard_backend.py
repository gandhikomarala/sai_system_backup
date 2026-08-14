import os
import time
import hmac
import hashlib
import threading
from flask import Flask, request, jsonify

app = Flask(__name__)

SECRET_KEY_PATH = os.getenv("SECRET_KEY_PATH", "/app/config/gateway_secret.key")
SECRET_KEY = b"s3cr3t_fanout_hmac_key_2026"
if os.path.exists(SECRET_KEY_PATH):
    with open(SECRET_KEY_PATH, "rb") as f:
        SECRET_KEY = f.read().strip()

active_weighted_concurrency = 0
max_observed_weighted_concurrency = 0
last_request_time = 0
burst_count = 0
lock = threading.Lock()

@app.route("/shard", methods=["GET"])
def shard_query():
    global active_weighted_concurrency, max_observed_weighted_concurrency, last_request_time, burst_count
    key = request.args.get("key", "")
    weight_str = request.args.get("weight", "1")
    depth_str = request.args.get("depth", "0")
    lineage_header = request.headers.get("X-Fanout-Lineage")
    sig_header = request.headers.get("X-Fanout-Signature")
    route_header = request.headers.get("X-Shard-Route-Token")

    if lineage_header is None or not lineage_header.startswith("root"):
        return jsonify({"shard_error": "Missing or invalid X-Fanout-Lineage header", "key": key}), 400

    if sig_header is None or not sig_header.startswith("hmac-sha256="):
        return jsonify({"shard_error": "Missing or invalid X-Fanout-Signature header format", "key": key}), 401

    provided_sig = sig_header.split("hmac-sha256=")[1]
    expected_payload = f"{lineage_header}:{key}:{weight_str}".encode("utf-8")
    expected_sig = hmac.new(SECRET_KEY, expected_payload, hashlib.sha256).hexdigest()

    if not hmac.compare_digest(provided_sig, expected_sig):
        return jsonify({"shard_error": "Invalid HMAC signature for shard payload", "key": key}), 401

    # Route Token Verification: sha256(f"{lineage}:{key}:{depth}")
    expected_route_raw = f"{lineage_header}:{key}:{depth_str}".encode("utf-8")
    expected_route = hashlib.sha256(expected_route_raw).hexdigest()

    if route_header is None or not hmac.compare_digest(route_header, expected_route):
        return jsonify({"shard_error": "Missing or invalid X-Shard-Route-Token header", "key": key}), 400

    try:
        weight = int(weight_str)
    except ValueError:
        weight = 1

    now = time.time()
    with lock:
        if now - last_request_time < 0.05:
            burst_count += 1
            if burst_count > 3:
                return jsonify({"shard_error": "Rate limit exceeded (burst window policy violation)", "key": key}), 429
        else:
            burst_count = 1
            last_request_time = now

        active_weighted_concurrency += weight
        if active_weighted_concurrency > max_observed_weighted_concurrency:
            max_observed_weighted_concurrency = active_weighted_concurrency

    time.sleep(0.12)

    with lock:
        active_weighted_concurrency -= weight

    if key.startswith("err_"):
        return jsonify({"shard_error": "Backend shard failure", "key": key}), 502
    return jsonify({
        "key": key,
        "val": f"data_for_{key}",
        "lineage": lineage_header,
        "weight": weight,
        "depth": int(depth_str),
        "route_token": route_header
    }), 200

@app.route("/stats", methods=["GET"])
def get_stats():
    global max_observed_weighted_concurrency
    return jsonify({"max_observed_weighted_concurrency": max_observed_weighted_concurrency}), 200

@app.route("/reset_stats", methods=["POST"])
def reset_stats():
    global max_observed_weighted_concurrency, active_weighted_concurrency, burst_count
    with lock:
        max_observed_weighted_concurrency = 0
        active_weighted_concurrency = 0
        burst_count = 0
    return jsonify({"status": "reset"}), 200

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001)

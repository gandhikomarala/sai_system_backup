import os
import sys
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

# Shard endpoints mock config
SHARD_BACKEND_URL = os.getenv("SHARD_BACKEND_URL", "http://127.0.0.1:5001")

@app.route("/v1/lookup", methods=["GET"])
def single_lookup():
    key = request.args.get("key")
    if not key:
        return jsonify({"error": "missing key"}), 400
    try:
        resp = requests.get(f"{SHARD_BACKEND_URL}/shard?key={key}", timeout=2.0)
        return jsonify(resp.json()), resp.status_code
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/v2/fanout", methods=["POST"])
def fanout():
    # Unimplemented endpoint causing property tests to fail
    return jsonify({"error": "Endpoint /v2/fanout not implemented"}), 501

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

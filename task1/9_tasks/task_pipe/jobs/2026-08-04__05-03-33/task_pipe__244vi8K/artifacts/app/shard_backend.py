import os
from flask import Flask, request, jsonify

app = Flask(__name__)

@app.route("/shard", methods=["GET"])
def shard_query():
    key = request.args.get("key", "")
    if key.startswith("err_"):
        return jsonify({"shard_error": "Backend shard failure", "key": key}), 502
    return jsonify({"key": key, "val": f"data_for_{key}"}), 200

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001)

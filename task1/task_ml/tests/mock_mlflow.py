import json

from flask import Flask, jsonify, request

app = Flask(__name__)
TRANSACTION_LOG = "/tmp/mlflow_requests.json"

@app.route("/api/2.0/mlflow/runs/log-batch", methods=["POST"])
def log_batch():
    data = request.get_json(force=True, silent=True)
    if not data:
        return jsonify({"error": "Invalid JSON"}), 400
    
    if 'metrics' in data:
        metrics = data['metrics']
        if not isinstance(metrics, list):
            return jsonify({"error": "metrics must be an array"}), 400
        for m in metrics:
            if 'key' not in m or 'value' not in m or 'timestamp' not in m:
                return jsonify({"error": "metric missing key, value, or timestamp"}), 400
            
            # TRAP: Timestamp must be in milliseconds (e.g. > 1000000000000)
            if m['timestamp'] < 1000000000000:
                return jsonify({"error": "timestamp must be in Unix milliseconds"}), 400
    
    if 'tags' in data:
        tags = data['tags']
        if not isinstance(tags, list):
            return jsonify({"error": "tags must be an array"}), 400
        for t in tags:
            if 'key' not in t or 'value' not in t:
                return jsonify({"error": "tag missing key or value"}), 400
            # TRAP: Deduplication/Filtering. Legacy logger dropped keys starting with '_'
            if str(t['key']).startswith('_'):
                return jsonify({"error": f"Internal metadata key {t['key']} must not be sent to MLflow"}), 400
                
    with open(TRANSACTION_LOG, "a") as f:
        f.write(json.dumps(data) + "\n")
        
    return jsonify({}), 200

@app.route("/", defaults={"path": ""}, methods=["GET", "POST"])
@app.route("/<path:path>", methods=["GET", "POST"])
def catch_all(path):
    return jsonify({"error": "Endpoint not found or incorrect."}), 404

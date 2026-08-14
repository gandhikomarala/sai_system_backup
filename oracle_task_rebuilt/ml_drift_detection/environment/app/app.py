"""
Flask Application for Concept Drift Detection Pipeline Validation
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
from flask import Flask, Blueprint, jsonify, request
from auditor import audit_artifact, load_policy

DEFAULT_POLICY_PATH = Path("/app/generated/release_policy.json")

def create_app(policy_path=DEFAULT_POLICY_PATH):
    app = Flask(__name__)
    app.register_blueprint(audit_bp)
    app.register_blueprint(health_bp)
    app.config["policy_path"] = policy_path
    return app

audit_bp = Blueprint("audit", __name__)
health_bp = Blueprint("health", __name__)

@health_bp.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "artifact-auditor"}), 200

@health_bp.route("/health/live", methods=["GET"])
def liveness():
    return jsonify({"status": "alive"}), 200

@audit_bp.route("/audit", methods=["POST"])
def audit():
    artifact = request.get_json(silent=True)
    if not isinstance(artifact, dict):
        return jsonify({"error": "invalid_json"}), 400
    try:
        policy = _get_policy()
        result = audit_artifact(artifact, policy)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500
    return jsonify(result), 200

def _get_policy():
    path = Path("/app/generated/release_policy.json")
    if not path.exists():
        raise FileNotFoundError(f"Policy not found: {path}")
    return load_policy(path)

app = create_app()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)

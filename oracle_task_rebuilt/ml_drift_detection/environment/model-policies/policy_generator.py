"""
Policy Generator - Combines tier configurations into validation manifest.
"""
import json
import os
from pathlib import Path

CONFIG_PATH = Path(__file__).parent / "tier_config.json"
OUTPUT_PATH = Path("/app/generated/release_policy.json")

def generate_policy():
    with open(CONFIG_PATH) as f:
        config = json.load(f)
    
    policy = {
        "policy_version": "2.0",
        "generated_at": "2026-07-01T00:00:00Z",
        "supported_tiers": config["dependency_chain"],
        "tier_tags": config["tier_tags"],
        "tier_policies": config["tier_policies"],
        "framework": {
            "name": "validation-framework",
            "version": "v1.0.0",
            "primary_repository": "https://github.com/example/repo.git",
        }
    }
    
    os.makedirs(str(OUTPUT_PATH.parent), exist_ok=True)
    with open(OUTPUT_PATH, "w") as f:
        json.dump(policy, f, indent=2)
    print(f"Policy generated: {OUTPUT_PATH}")

if __name__ == "__main__":
    generate_policy()

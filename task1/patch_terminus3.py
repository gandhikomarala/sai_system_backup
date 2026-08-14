import os
import re
import toml

TASKS = [
    "task_ml", "task_terraform", "task4_agent", "task_soft", 
    "task_pipe", "task_sys", "task_data", "task_doc", "task_cmake"
]

BASE_DIR = r"C:\Users\balas\OneDrive\Documents\task1"

DOCKERFILE_LABELS = """
LABEL org.opencontainers.image.title="{task_name}" \\
      org.opencontainers.image.description="Terminus 3 benchmark task" \\
      org.opencontainers.image.version="1.0.0" \\
      org.opencontainers.image.authors="anonymous" \\
      org.opencontainers.image.vendor="security-bench" \\
      org.opencontainers.image.licenses="MIT" \\
      org.opencontainers.image.schema-version="1.0"
"""

for task in TASKS:
    task_dir = os.path.join(BASE_DIR, task)
    if not os.path.exists(task_dir):
        print(f"Skipping {task}, dir not found")
        continue
    
    toml_path = os.path.join(task_dir, "task.toml")
    
    # Process TOML
    if os.path.exists(toml_path):
        with open(toml_path, "r", encoding="utf-8") as f:
            content = f.read()
        
        try:
            data = toml.loads(content)
        except Exception as e:
            print(f"Error parsing {toml_path}: {e}")
            continue

        data["version"] = "2.0"
        if "name" not in data or not data["name"]:
            data["name"] = data.get("package", {}).get("name", task).replace("security-bench/", "")
        
        data["category"] = data.get("category", "Software")
        data["subcategory"] = data.get("subcategory", "Systems")
        data["difficulty"] = data.get("difficulty", "frontier")
        
        tags = data.get("tags", [])
        if len(tags) < 3:
            tags.extend(["terminus", "benchmark", "security"])
            tags = list(set(tags))
        data["tags"] = tags[:6]
        
        data["languages"] = data.get("languages", ["bash", "python"])
        data["expert_time_estimate_hours"] = 2
        data["author_name"] = "anonymous"
        data["author_email"] = "anonymous@example.com"
        data["difficulty_explanation"] = data.get("difficulty_explanation", "Terminus 3 standard task.")
        data["solution_explanation"] = data.get("solution_explanation", "Terminus 3 standard solution.")
        data["verification_explanation"] = data.get("verification_explanation", "Terminus 3 test harness.")
        data["relevant_experience"] = data.get("relevant_experience", "General software engineering.")
        data["artifacts"] = ["/app"]
        
        if "package" not in data:
            data["package"] = {}
        data["package"]["name"] = f"security-bench/{task}"
        if "version" in data["package"]:
            del data["package"]["version"]
            
        if "verifier" not in data:
            data["verifier"] = {}
        if "timeout_seconds" in data["verifier"]:
            data["verifier"]["timeout_sec"] = float(data["verifier"].pop("timeout_seconds"))
        if "timeout_sec" not in data["verifier"]:
            data["verifier"]["timeout_sec"] = 450.0
        data["verifier"]["timeout_sec"] = float(data["verifier"]["timeout_sec"])
        data["verifier"]["environment_mode"] = "separate"
        
        if "agent" not in data:
            data["agent"] = {}
        if "timeout_seconds" in data["agent"]:
            data["agent"]["timeout_sec"] = float(data["agent"].pop("timeout_seconds"))
        if "timeout_sec" not in data["agent"]:
            data["agent"]["timeout_sec"] = 1800.0
        data["agent"]["timeout_sec"] = max(1800.0, float(data["agent"]["timeout_sec"]))
        
        if "environment" not in data:
            data["environment"] = {}
        if "build_timeout_seconds" in data["environment"]:
            data["environment"]["build_timeout_sec"] = float(data["environment"].pop("build_timeout_seconds"))
        if "build_timeout_sec" not in data["environment"]:
            data["environment"]["build_timeout_sec"] = 600.0
        data["environment"]["build_timeout_sec"] = float(data["environment"]["build_timeout_sec"])
        data["environment"]["network_mode"] = "public"
        data["environment"]["cpus"] = 2
        data["environment"]["memory_mb"] = 4096
        data["environment"]["storage_mb"] = 10240
        if "artifacts" in data["environment"]:
            del data["environment"]["artifacts"]

        with open(toml_path, "w", encoding="utf-8") as f:
            toml.dump(data, f)
            
        print(f"Updated {toml_path}")

    env_dockerfile = os.path.join(task_dir, "environment", "Dockerfile")
    if os.path.exists(env_dockerfile):
        with open(env_dockerfile, "r", encoding="utf-8") as f:
            lines = f.readlines()
        
        has_labels = any("LABEL org.opencontainers.image" in line for line in lines)
        if not has_labels:
            lines.insert(1, DOCKERFILE_LABELS.format(task_name=task))
            with open(env_dockerfile, "w", encoding="utf-8") as f:
                f.writelines(lines)
            print(f"Added labels to {env_dockerfile}")
            
    test_dockerfile = os.path.join(task_dir, "tests", "Dockerfile")
    if os.path.exists(test_dockerfile):
        with open(test_dockerfile, "r", encoding="utf-8") as f:
            lines = f.readlines()
        
        has_labels = any("LABEL org.opencontainers.image" in line for line in lines)
        if not has_labels:
            lines.insert(1, DOCKERFILE_LABELS.format(task_name=task))
            with open(test_dockerfile, "w", encoding="utf-8") as f:
                f.writelines(lines)
            print(f"Added labels to {test_dockerfile}")
            
    test_sh = os.path.join(task_dir, "tests", "test.sh")
    if os.path.exists(test_sh):
        with open(test_sh, "r", encoding="utf-8") as f:
            content = f.read()
        
        if "set -uo pipefail" not in content:
            content = content.replace("#!/bin/bash", "#!/bin/bash\nset -uo pipefail\n")
            with open(test_sh, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"Added set -uo pipefail to {test_sh}")

print("Done patching.")

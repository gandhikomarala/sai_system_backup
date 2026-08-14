import subprocess
import os

tasks = [
    "task_ml",
    "task_terraform",
    "task4_agent",
    "task_soft",
    "task_pipe",
    "task_sys",
    "task_data",
    "task_doc",
    "task_cmake"
]

base_dir = "/mnt/c/Users/balas/OneDrive/Documents/task1"

for t in tasks:
    t_path = os.path.join(base_dir, t)
    tag_name = f"hb__{t}"
    print(f"Building Docker image '{tag_name}' for {t}...")
    cmd = ["docker", "build", "-t", tag_name, "-f", "tests/Dockerfile", "."]
    res = subprocess.run(cmd, cwd=t_path, capture_output=True, text=True)
    if res.returncode == 0:
        print(f"  ✅ Built {tag_name} successfully.")
    else:
        print(f"  ❌ Error building {tag_name}: {res.stderr[:200]}")

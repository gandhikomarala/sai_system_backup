#!/usr/bin/env python3
import subprocess
import os

base = "/mnt/c/Users/balas/OneDrive/Documents/task1"
tasks = ["task_ml", "task_terraform", "task4_agent", "task_soft", "task_pipe", "task_sys", "task_data", "task_doc", "task_cmake"]

for t in tasks:
    outzip = f"{base}/{t}.zip"
    # Remove existing zip
    if os.path.exists(outzip):
        os.remove(outzip)
    
    result = subprocess.run(
        ["zip", "-r", outzip, t,
         "--exclude", f"{t}/jobs/*",
         "--exclude", "*/node_modules/*",
         "--exclude", "*/__pycache__/*",
         "--exclude", "*.pyc",
         "--exclude", "*.class"],
        cwd=base,
        capture_output=True,
        text=True
    )
    if result.returncode == 0:
        size = os.path.getsize(outzip)
        print(f"✅ {t}.zip ({size // 1024} KB)")
    else:
        print(f"❌ {t}: {result.stderr[-200:]}")

import os
import re

TASKS = [
    "task_ml", "task_terraform", "task4_agent", "task_soft", 
    "task_pipe", "task_sys", "task_data", "task_doc", "task_cmake"
]

BASE_DIR = r"C:\Users\balas\OneDrive\Documents\task1"

def clean_dockerfile(filepath):
    if not os.path.exists(filepath):
        return
    
    with open(filepath, "r", encoding="utf-8") as f:
        lines = f.readlines()
        
    changed = False
    new_lines = []
    
    for line in lines:
        new_line = line
        
        # Remove reserved dirs from mkdir
        if "RUN mkdir" in new_line:
            new_line = re.sub(r'\s+/tests(?!\S)', '', new_line)
            new_line = re.sub(r'\s+/logs/verifier(?!\S)', '', new_line)
        
        # Remove reserved dirs from rm
        if "RUN rm " in new_line:
            new_line = re.sub(r'\s+/logs/verifier/\*(?!\S)', '', new_line)
            new_line = re.sub(r'\s+/tests/\*(?!\S)', '', new_line)
            
        if new_line != line:
            changed = True
            
        new_lines.append(new_line)
        
    if changed:
        with open(filepath, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
        print(f"Cleaned {filepath}")

for task in TASKS:
    task_dir = os.path.join(BASE_DIR, task)
    if not os.path.exists(task_dir):
        continue
    
    clean_dockerfile(os.path.join(task_dir, "environment", "Dockerfile"))
    clean_dockerfile(os.path.join(task_dir, "tests", "Dockerfile"))

print("Done cleaning Dockerfiles.")

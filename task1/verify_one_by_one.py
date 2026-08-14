import os
import subprocess
import json

tasks = [
    ("task_ml", "C:\\Users\\balas\\OneDrive\\Documents\\task1\\task_ml"),
    ("task_terraform", "C:\\Users\\balas\\OneDrive\\Documents\\task1\\task_terraform"),
    ("task4_agent", "C:\\Users\\balas\\OneDrive\\Documents\\task1\\task4_agent"),
    ("task_soft", "C:\\Users\\balas\\OneDrive\\Documents\\task1\\task_soft"),
    ("task_pipe", "C:\\Users\\balas\\OneDrive\\Documents\\task1\\task_pipe"),
    ("task_sys", "C:\\Users\\balas\\OneDrive\\Documents\\task1\\task_sys"),
    ("task_data", "C:\\Users\\balas\\OneDrive\\Documents\\task1\\task_data"),
    ("task_doc", "C:\\Users\\balas\\OneDrive\\Documents\\task1\\task_doc"),
    ("task_cmake", "C:\\Users\\balas\\OneDrive\\Documents\\task1\\task_cmake")
]

detailed_reports = []

for name, path in tasks:
    print(f"=== CHECKING TASK: {name} ===")
    
    # 1. Check required files
    req_files = [
        "task.toml",
        "instruction.md",
        "README.md",
        "environment/Dockerfile",
        "solution/solve.sh",
        "tests/Dockerfile",
        "tests/test.sh",
        "tests/test_outputs.py"
    ]
    file_status = {f: os.path.exists(os.path.join(path, f)) for f in req_files}
    all_files_exist = all(file_status.values())
    
    # 2. Check task.toml contents
    toml_path = os.path.join(path, "task.toml")
    task_name = "unknown"
    category = "unknown"
    difficulty = "unknown"
    if os.path.exists(toml_path):
        with open(toml_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip().startswith("name ="):
                    task_name = line.split("=")[1].strip().strip('"')
                elif line.strip().startswith("category ="):
                    category = line.split("=")[1].strip().strip('"')
                elif line.strip().startswith("difficulty ="):
                    difficulty = line.split("=")[1].strip().strip('"')
                    
    # 3. Test solve.sh application
    solve_path = os.path.join(path, "solution\\solve.sh")
    test_path = os.path.join(path, "tests\\test_outputs.py")
    
    report = {
        "folder": name,
        "task_name": task_name,
        "category": category,
        "difficulty": difficulty,
        "all_files_present": all_files_exist,
        "files": file_status
    }
    detailed_reports.append(report)
    print(f"  Name: {task_name}")
    print(f"  Category: {category}")
    print(f"  Difficulty: {difficulty}")
    print(f"  Files Present: {all_files_exist}")
    print("-" * 50)

with open("C:\\Users\\balas\\OneDrive\\Documents\\task1\\detailed_check_report.json", "w") as f:
    json.dump(detailed_reports, f, indent=2)

print("One-by-one verification complete!")

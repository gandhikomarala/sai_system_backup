import os
import subprocess

tasks = [
    ("task_frontend", "/mnt/c/Users/balas/OneDrive/Documents/task1/task_frontend"),
    ("task_sw", "/mnt/c/Users/balas/OneDrive/Documents/task1/task_sw"),
    ("task_etl", "/mnt/c/Users/balas/OneDrive/Documents/task1/task_etl"),
    ("task_redis", "/mnt/c/Users/balas/OneDrive/Documents/task1/task_redis")
]

for name, path in tasks:
    sol = os.path.join(path, "solution/solve.sh")
    app = os.path.join(path, "environment/app")
    test = os.path.join(path, "tests/test_outputs.py")
    
    print("=" * 65)
    print(f"Testing {name}...")
    res_sol = subprocess.run([sol], capture_output=True, text=True)
    print(f"solve.sh exit code: {res_sol.returncode}")
    if res_sol.returncode != 0:
        print(f"solve.sh stdout: {res_sol.stdout}")
        print(f"solve.sh stderr: {res_sol.stderr}")
        
    cwd = app if os.path.exists(app) else path
    res_py = subprocess.run(["python3", "-m", "pytest", test, "-v"], capture_output=True, text=True, cwd=cwd)
    print(f"pytest exit code: {res_py.returncode}")
    if res_py.returncode != 0:
        print(f"pytest stdout: {res_py.stdout}")
        print(f"pytest stderr: {res_py.stderr}")

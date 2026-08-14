import os
import subprocess

tasks = [
    ("task_ml", "/mnt/c/Users/balas/OneDrive/Documents/task1/task_ml"),
    ("task_terraform", "/mnt/c/Users/balas/OneDrive/Documents/task1/task_terraform"),
    ("task4_agent", "/mnt/c/Users/balas/OneDrive/Documents/task1/task4_agent"),
    ("task_soft", "/mnt/c/Users/balas/OneDrive/Documents/task1/task_soft"),
    ("task_pipe", "/mnt/c/Users/balas/OneDrive/Documents/task1/task_pipe"),
    ("task_sys", "/mnt/c/Users/balas/OneDrive/Documents/task1/task_sys"),
    ("task_data", "/mnt/c/Users/balas/OneDrive/Documents/task1/task_data"),
    ("task_doc", "/mnt/c/Users/balas/OneDrive/Documents/task1/task_doc"),
    ("task_cmake", "/mnt/c/Users/balas/OneDrive/Documents/task1/task_cmake")
]

print("=" * 65)
print(f"{'TASK FOLDER':15} | {'SOLUTION':8} | {'TEST.SH VERIFIER':18}")
print("=" * 65)

for name, path in tasks:
    sol = os.path.join(path, "solution/solve.sh")
    app = os.path.join(path, "environment/app")
    test_sh = os.path.join(path, "tests/test.sh")
    test_py = os.path.join(path, "tests/test_outputs.py")
    
    # 1. Apply solution
    res_sol = subprocess.run([sol], capture_output=True, text=True)
    sol_status = "OK" if res_sol.returncode == 0 else "ERROR"
    
    # 2. Run test.sh if exists, else pytest
    cwd = app if os.path.exists(app) else path
    env = os.environ.copy()
    env["TEST_DIR"] = os.path.join(path, "tests")
    
    if os.path.exists(test_sh):
        res_test = subprocess.run(["bash", test_sh], capture_output=True, text=True, cwd=cwd, env=env)
    else:
        res_test = subprocess.run(["python3", "-m", "pytest", test_py, "-v"], capture_output=True, text=True, cwd=cwd)
        
    status = "PASSED (100%)" if res_test.returncode == 0 else "FAILED"
    print(f"{name:15} | {sol_status:8} | {status:18}")
print("=" * 65)

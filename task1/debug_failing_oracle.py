import subprocess

failing = ["task_terraform", "task4_agent", "task_pipe", "task_sys", "task_cmake"]

for t in failing:
    print(f"\n==================================================")
    print(f"       DEBUGGING ORACLE ON: {t}")
    print(f"==================================================")
    sol_host = f"/mnt/c/Users/balas/OneDrive/Documents/task1/{t}/solution/solve.sh"
    cmd = [
        "docker", "run", "--rm",
        "-v", f"{sol_host}:/tests/solve.sh",
        "hb__" + t,
        "bash", "-c", "bash -x /tests/solve.sh; /tests/test.sh; cat /logs/verifier/reward.txt 2>/dev/null"
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    print("STDOUT:")
    print(res.stdout[-1500:] if len(res.stdout) > 1500 else res.stdout)
    print("STDERR:")
    print(res.stderr[-1500:] if len(res.stderr) > 1500 else res.stderr)

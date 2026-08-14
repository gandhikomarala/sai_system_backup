import subprocess

for t in ['task4_agent', 'task_soft', 'task_pipe']:
    print(f"\n=== DEBUGGING ORACLE: {t} ===")
    sol = f"/mnt/c/Users/balas/OneDrive/Documents/task1/{t}/solution/solve.sh"
    res = subprocess.run([
        'docker', 'run', '--rm',
        '-v', f"{sol}:/tests/solve.sh",
        'hb__' + t,
        'bash', '-c', 'bash -x /tests/solve.sh; /tests/test.sh; cat /logs/verifier/reward.txt'
    ], capture_output=True, text=True)
    print("STDOUT:", res.stdout[-1500:])
    print("STDERR:", res.stderr[-1500:])

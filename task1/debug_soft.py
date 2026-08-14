import subprocess

print("\n=== DEBUGGING task_soft BASELINE ===")
# Run without solve.sh - just run the test
res = subprocess.run([
    'docker', 'run', '--rm',
    'hb__task_soft',
    'bash', '-c', '/tests/test.sh; cat /logs/verifier/reward.txt'
], capture_output=True, text=True)
print("STDOUT:", res.stdout[-3000:])
print("STDERR:", res.stderr[-2000:])

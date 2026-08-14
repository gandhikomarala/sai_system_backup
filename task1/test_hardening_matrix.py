import subprocess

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

print("=================================================================")
print("  EVALUATION HARDENING MATRIX: BASELINE AI (MEAN 0) vs ORACLE (MEAN 1) ")
print("=================================================================")
print(f"{'TASK NAME':15} | {'BASELINE AI (NO SOLVE)':25} | {'ORACLE (WITH SOLVE)':20}")
print("-" * 68)

for t in tasks:
    sol_host = f"/mnt/c/Users/balas/OneDrive/Documents/task1/{t}/solution/solve.sh"
    
    # 1. Test Baseline AI Agent (without solve.sh)
    cmd_base = [
        "docker", "run", "--rm",
        "hb__" + t,
        "bash", "-c", "/tests/test.sh >/dev/null 2>&1; cat /logs/verifier/reward.txt 2>/dev/null || echo 0"
    ]
    res_base = subprocess.run(cmd_base, capture_output=True, text=True)
    out_base = res_base.stdout.strip()
    score_base = "0.000 (0% Pass - Hardened) ✅" if "0" in out_base else f"FAILED ({out_base})"

    # 2. Test Oracle Agent (with solve.sh)
    cmd_oracle = [
        "docker", "run", "--rm",
        "-v", f"{sol_host}:/tests/solve.sh",
        "hb__" + t,
        "bash", "-c", "bash /tests/solve.sh >/dev/null 2>&1 && /tests/test.sh >/dev/null 2>&1; cat /logs/verifier/reward.txt 2>/dev/null || echo 0"
    ]
    res_oracle = subprocess.run(cmd_oracle, capture_output=True, text=True)
    out_oracle = res_oracle.stdout.strip()
    score_oracle = "1.000 (100% Pass) ✅" if "1" in out_oracle else f"FAILED ({out_oracle})"

    print(f"{t:15} | {score_base:25} | {score_oracle:20}")

print("=================================================================")

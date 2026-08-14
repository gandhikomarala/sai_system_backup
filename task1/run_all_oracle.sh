#!/bin/bash
set -u

tasks=(
    "task_ml"
    "task_terraform"
    "task4_agent"
    "task_soft"
    "task_pipe"
    "task_sys"
    "task_data"
    "task_doc"
    "task_cmake"
)

echo "========================================================================"
echo "          RUNNING HARBOR ORACLE EVALUATION ACROSS ALL 9 TASKS           "
echo "========================================================================"

BASE_DIR="$(cd "$(dirname "$0")" && pwd)"

for task in "${tasks[@]}"; do
    task_path="${BASE_DIR}/${task}"
    echo ""
    echo "------------------------------------------------------------------------"
    echo "Running Oracle Check on: ${task}"
    echo "Path: ${task_path}"
    echo "------------------------------------------------------------------------"
    
    if [ -d "$task_path" ]; then
        cd "$task_path"
        stb harbor run -a oracle -p ./
    else
        echo "Error: Directory ${task_path} does not exist."
    fi
done

echo ""
echo "========================================================================"
echo "                   ALL 9 ORACLE RUNS COMPLETED                          "
echo "========================================================================"

#!/bin/bash
set -u

export OPENAI_API_KEY="5a1z/Rr01SdFR95tKxyPYe3NcPeE"
export OPENAI_BASE_URL="https://api.portkey.ai/v1"
export ANTHROPIC_API_KEY="5a1z/Rr01SdFR95tKxyPYe3NcPeE"
export ANTHROPIC_BASE_URL="https://api.portkey.ai/v1"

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

BASE_DIR="/mnt/c/Users/balas/OneDrive/Documents/task1"

echo "========================================================================"
echo "      RUNNING HARBOR ORACLE BENCHMARK WITH PORTKEY API CREDENTIALS     "
echo "========================================================================"

for task in "${tasks[@]}"; do
    task_path="${BASE_DIR}/${task}"
    echo ""
    echo "------------------------------------------------------------------------"
    echo "🚀 Running Oracle Check on: ${task}"
    echo "------------------------------------------------------------------------"

    if [ -d "$task_path" ]; then
        cd "$task_path"
        /home/balas/.local/bin/stb harbor run -a oracle -p ./
    else
        echo "❌ Error: Directory ${task_path} not found."
    fi
done

echo ""
echo "========================================================================"
echo "                 ALL ORACLE BENCHMARK RUNS COMPLETED                    "
echo "========================================================================"

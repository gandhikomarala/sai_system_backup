#!/bin/bash
set -u

# Disable telemetry timeout
export DISABLE_TELEMETRY=1
export PORTKEY_API_KEY=""

# Model specification (e.g. @anthropic/claude-opus-5 or claude-3-5-sonnet)
MODEL="${1:-@anthropic/claude-opus-5}"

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
echo "          RUNNING CLAUDE AGENT EVALUATION ACROSS ALL 9 TASKS            "
echo "          Model: ${MODEL}                                              "
echo "========================================================================"

for task in "${tasks[@]}"; do
    task_path="${BASE_DIR}/${task}"
    echo ""
    echo "------------------------------------------------------------------------"
    echo "🤖 Running Claude Agent Check on: ${task}"
    echo "------------------------------------------------------------------------"

    if [ -d "$task_path" ]; then
        cd "$task_path"
        stb harbor run -m "$MODEL" -p ./ || harbor run -m "$MODEL" -p ./
    else
        echo "❌ Error: Directory ${task_path} not found."
    fi
done

echo ""
echo "========================================================================"
echo "                   ALL 9 CLAUDE RUNS COMPLETED                          "
echo "========================================================================"

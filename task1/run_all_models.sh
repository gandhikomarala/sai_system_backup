#!/bin/bash
set -u

# Disable telemetry timeout
export DISABLE_TELEMETRY=1
export PORTKEY_API_KEY=""

models=(
    "@openai/gpt-5.6"
    "@anthropic/claude-opus-5"
)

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
echo "          RUNNING REAL AGENT EVALUATIONS (GPT-5.6 & CLAUDE OPUS 5)     "
echo "========================================================================"

for model in "${models[@]}"; do
    echo ""
    echo "========================================================================"
    echo "🤖 STARTING MODEL: ${model}"
    echo "========================================================================"
    
    for task in "${tasks[@]}"; do
        task_path="${BASE_DIR}/${task}"
        echo ""
        echo "------------------------------------------------------------------------"
        echo "⚡ Model: ${model} | Task: ${task}"
        echo "------------------------------------------------------------------------"

        if [ -d "$task_path" ]; then
            cd "$task_path"
            stb harbor run -m "$model" -p ./ || harbor run -m "$model" -p ./
        else
            echo "❌ Error: Directory ${task_path} not found."
        fi
    done
done

echo ""
echo "========================================================================"
echo "         ALL GPT-5.6 AND CLAUDE OPUS 5 RUNS COMPLETED SUCCESSFULLY      "
echo "========================================================================"

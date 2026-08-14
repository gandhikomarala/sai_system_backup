#!/bin/bash
STB="/home/balas/.local/share/uv/tools/snorkelai-stb/bin/stb"

echo "=== TASK TERRAFORM (ORACLE) ==="
$STB harbor run -a oracle -p /mnt/c/Users/balas/OneDrive/Documents/task1/task_terraform -o /tmp/results_tf_oracle

echo "=== TASK TERRAFORM (GPT-5.5) ==="
$STB harbor run -m @openai/gpt-5.5 -p /mnt/c/Users/balas/OneDrive/Documents/task1/task_terraform -o /tmp/results_tf_gpt

echo "=== TASK TERRAFORM (CLAUDE) ==="
$STB harbor run -m @anthropic/claude-opus-4-8 -p /mnt/c/Users/balas/OneDrive/Documents/task1/task_terraform -o /tmp/results_tf_claude

echo "=== TASK4 AGENT (ORACLE) ==="
$STB harbor run -a oracle -p /mnt/c/Users/balas/OneDrive/Documents/task1/task4_agent -o /tmp/results_agent_oracle

echo "=== TASK4 AGENT (GPT-5.5) ==="
$STB harbor run -m @openai/gpt-5.5 -p /mnt/c/Users/balas/OneDrive/Documents/task1/task4_agent -o /tmp/results_agent_gpt

echo "=== TASK4 AGENT (CLAUDE) ==="
$STB harbor run -m @anthropic/claude-opus-4-8 -p /mnt/c/Users/balas/OneDrive/Documents/task1/task4_agent -o /tmp/results_agent_claude

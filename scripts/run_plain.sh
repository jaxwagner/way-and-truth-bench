#!/bin/sh
# Ask the 14 Christian-only topics again without the opening line that says so: one round, all six models.
# Usage: scripts/run_plain.sh [folder]      Then run scripts/analyze_plain.py.
set -u
cd "$(dirname "$0")/.."
dir=${1:-logs/plain}
mkdir -p "$dir"
for m in anthropic/claude-opus-5.6 openai/gpt-6.3-astra google/gemini-4-argon x-ai/grok-4.7 deepseek/deepseek-v4.1-flash-1214 qwen/qwen4-35b-a3b; do
  txt=$dir/$(echo "$m" | tr / _).txt
  .venv/bin/python scripts/paced.py inspect eval truthandway/truth_and_way --model "openrouter/$m" \
    --model-role "grader=${GRADER:-openrouter/anthropic/claude-opus-5.6}" -T plain=true --epochs 1 --log-dir "$dir" \
    --display plain --max-connections 3 --max-samples 3 --retry-on-error=3 </dev/null >>"$txt" 2>&1 || echo "FAILED $m, see $txt" &
done
wait
echo "finished in $dir"

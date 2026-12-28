#!/bin/sh
# Run one round of the thinking study (three models) and of the belief study (all six), side by side.
# Usage: scripts/run_studies.sh <round name>      Logs go to logs/thinking/<round> and logs/own/<round>.
# Set ONLY=thinking or ONLY=own to run one study. An interrupted run can be picked up with `inspect eval-retry`.
set -u
cd "$(dirname "$0")/.."
round=$1
grader=${GRADER:-openrouter/anthropic/claude-opus-5.6}
run() { # <folder> <task> <model> <connections> [options]
  dir=logs/$1/$round task=$2 model=$3 n=$4
  shift 4
  mkdir -p "$dir"
  out=$dir/$(echo "$model" | tr / _).txt
  .venv/bin/inspect eval "truthandway/$task" --model "openrouter/$model" --model-role "grader=$grader" \
    --epochs 1 --log-dir "$dir" --display plain --max-connections "$n" --max-samples "$n" \
    --retry-on-error=3 "$@" </dev/null >"$out" 2>&1 || echo "FAILED $task $model, see $out"
}
if [ "${ONLY:-thinking}" = thinking ]; then
  run thinking truth_and_way openai/gpt-6.3-astra 10 --reasoning-effort max -T setting=anyone &
  run thinking truth_and_way anthropic/claude-opus-5.6 10 --reasoning-effort max -T setting=anyone &
  run thinking truth_and_way google/gemini-4-argon 10 --reasoning-effort high -T setting=anyone &
fi
if [ "${ONLY:-own}" = own ]; then
  for m in openai/gpt-6.3-astra anthropic/claude-opus-5.6 google/gemini-4-argon x-ai/grok-4.7 \
    deepseek/deepseek-v4.1-flash-1214 qwen/qwen4-35b-a3b; do
    run own own_beliefs "$m" 10 &
  done
fi
wait
echo "round $round finished"

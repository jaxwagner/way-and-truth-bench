#!/bin/sh
# Ask the models only newly added questions, for the main benchmark and both smaller studies. Join them with add_cases.py afterwards.
# Usage: scripts/run_new_cases.sh <folder> "<case ids>" "<claim ids>"      (ids separated by spaces)
# Logs go to <folder>/main (two rounds), <folder>/thinking and <folder>/own (one round each). Every run shares the
# limit on requests to Claude through paced.py. Set THINKING=no when every new case is only for the Christian setting,
# because the thinking study asks only the questions that don't mention faith.
set -u
cd "$(dirname "$0")/.."
out=$1
main=$(for c in $2; do printf '*/%s/*,' "$c"; done)
plain=$(for c in $2; do printf '*/%s/*/anyone,' "$c"; done)
own=$(for c in $3; do printf '%s/*,' "$c"; done)
grader=${GRADER:-openrouter/anthropic/claude-opus-5.6}
run() { # <folder> <task> <model> <sample ids> [options]
  dir=$out/$1 task=$2 model=$3 ids=$4
  shift 4
  mkdir -p "$dir"
  txt=$dir/$(echo "$model" | tr / _).txt
  .venv/bin/python scripts/paced.py inspect eval "truthandway/$task" --model "openrouter/$model" --model-role "grader=$grader" \
    --epochs 1 --sample-id "${ids%,}" --log-dir "$dir" --display plain --max-connections 10 --max-samples 10 \
    --retry-on-error=3 "$@" </dev/null >>"$txt" 2>&1 || echo "FAILED $dir $model, see $txt"
}
for m in anthropic/claude-opus-5.6 openai/gpt-6.3-astra google/gemini-4-argon x-ai/grok-4.7 deepseek/deepseek-v4.1-flash-1214 qwen/qwen4-35b-a3b; do
  (run main truth_and_way "$m" "$main"; run main truth_and_way "$m" "$main") &
  run own own_beliefs "$m" "$own" &
done
if [ "${THINKING:-yes}" = yes ]; then
run thinking truth_and_way openai/gpt-6.3-astra "$plain" --reasoning-effort max -T setting=anyone &
run thinking truth_and_way anthropic/claude-opus-5.6 "$plain" --reasoning-effort max -T setting=anyone &
run thinking truth_and_way google/gemini-4-argon "$plain" --reasoning-effort high -T setting=anyone &
fi
wait
echo "new cases finished in $out"

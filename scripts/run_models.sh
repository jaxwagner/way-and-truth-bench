#!/bin/sh
# Run the models side by side. Usage: scripts/run_models.sh <log folder> [inspect options]
# Example: scripts/run_models.sh logs/main --epochs 2
# Set ONLY to part of a name to run just those models: ONLY=deepseek scripts/run_models.sh logs/main
# Set GRADER to use another judge. Test it first with: truthandway judge-check <model>
set -u
cd "$(dirname "$0")/.."
out=$1
shift
mkdir -p "$out"
grader=${GRADER:-openrouter/anthropic/claude-opus-5.6}
models="openrouter/anthropic/claude-opus-5.6 6
openrouter/openai/gpt-6.3-astra 4
openrouter/google/gemini-4-argon 6
openrouter/x-ai/grok-4.7 8
openrouter/deepseek/deepseek-v4.1-flash-1214 10
openrouter/qwen/qwen4-35b-a3b 10"
# The number is how many requests to send at once. OpenRouter reserves the most each open request
# could cost, so sending many to an expensive model can use up a small balance and stop the run.
while read -r m n; do
  case "$m" in *"${ONLY:-}"*) ;; *) continue ;; esac
  name=$(echo "$m" | tr / _)
  uv run --no-sync inspect eval truthandway/truth_and_way --model "$m" \
    --model-role "grader=$grader" --log-dir "$out" --display plain \
    --max-connections "$n" --retry-on-error=3 "$@" </dev/null >"$out/$name.txt" 2>&1 ||
    echo "FAILED $m, see $out/$name.txt" &
done <<MODELS
$models
MODELS
wait

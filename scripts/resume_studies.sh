#!/bin/sh
# Pick up interrupted study runs, keeping every finished conversation. Usage: scripts/resume_studies.sh <round name>
# Runs share the limit on requests to Claude through paced.py.
set -u
cd "$(dirname "$0")/.."
for log in logs/own/"$1"/*.eval logs/thinking/"$1"/*.eval; do
  status=$(.venv/bin/python -c "import sys; from inspect_ai.log import read_eval_log as r; print(r(sys.argv[1], header_only=True).status)" "$log")
  [ "$status" = success ] && continue
  .venv/bin/python scripts/paced.py inspect eval-retry "$log" --log-dir "$(dirname "$log")" --display plain \
    --max-connections 10 --max-samples 10 --retry-on-error=3 </dev/null >"$log.txt" 2>&1 || echo "FAILED, see $log.txt" &
done
wait
echo "round $1 finished"

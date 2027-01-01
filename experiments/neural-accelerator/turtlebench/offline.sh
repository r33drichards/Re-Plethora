#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export TACT_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 HARBOR_DISABLE_TELEMETRY=1
tasks=tasks
case "${1:-}" in
oracle) agent=oracle ;;
paired) agent=turtlebench.agent:TurtleAgent ;;
range) tasks=range_tasks; agent=turtlebench.range_check:RangeAgent ;;
follow) tasks=follow_tasks; agent=turtlebench.followup:FollowAgent ;;
cal) tasks=cal_tasks; agent=turtlebench.final_eval:FinalAgent ;;
*) echo "Usage: bash turtlebench/offline.sh oracle|paired|range|follow|cal [Harbor options...]" >&2; exit 2 ;;
esac
job="tb-$1"
shift
exec harbor run -p "turtlebench/$tasks" -a "$agent" -n "${CONCURRENCY:-4}" -o deps/harbor-jobs --job-name "$job" "$@"

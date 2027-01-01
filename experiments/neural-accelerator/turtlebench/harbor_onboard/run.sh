#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" HARBOR_DISABLE_TELEMETRY=1
exec deps/harbor/bin/harbor run -p turtlebench/harbor_onboard/tasks \
  -a turtlebench.harbor_onboard.agent:OnboardAgent -n 1 -o deps/harbor-jobs \
  --job-name "${1:-tb-onboard-$(date +%s)}"

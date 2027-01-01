#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../server"
case ${1-} in
    probe|bench|check|harvest|primitive|baselines|finish) ;;
    *) echo "Usage: $0 probe|bench|check|harvest|primitive|baselines|finish" >&2; exit 1 ;;
esac
if [[ -e next ]]; then echo 'A stage is already queued.' >&2; exit 1; fi
echo "$1" > next.part
mv next.part next

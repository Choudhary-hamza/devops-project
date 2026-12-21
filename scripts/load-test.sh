#!/usr/bin/env bash
# Usage: scripts/load-test.sh <label> <users> <minutes>     fixed load
#        STEPPED=1 scripts/load-test.sh <label>              stepped load (12 min)
# Results: results/<label>_stats.csv (+ history, failures) -> compare with scripts/compare.py
set -euo pipefail
cd "$(dirname "$0")/.."
label=${1:?label}; users=${2:-10}; minutes=${3:-3}
node=$(kubectl get nodes -o jsonpath='{.items[0].status.addresses[?(@.type=="InternalIP")].address}')
mkdir -p results
args=(-u "$users" -r 5 -t "${minutes}m")
[ "${STEPPED:-0}" = 1 ] && args=()
echo "Load test '$label' against http://$node:30080 ..."
docker run --rm --network host -e STEPPED="${STEPPED:-0}" -u "$(id -u)" \
  -v "$PWD/load:/mnt/load:ro" -v "$PWD/results:/mnt/results" locustio/locust \
  -f /mnt/load/locustfile.py --headless -H "http://$node:30080" "${args[@]}" \
  --csv "/mnt/results/$label" --only-summary

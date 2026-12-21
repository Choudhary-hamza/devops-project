#!/usr/bin/env bash
# Records HPA state every 10 s to results/hpa-<time>.csv (Ctrl+C to stop). Run next to a load test.
set -uo pipefail
cd "$(dirname "$0")/.."
mkdir -p results
out="results/hpa-$(date +%H%M%S).csv"
echo "time,cpu_percent_of_request,current_replicas,desired_replicas,ready_orders_pods" | tee "$out"
while true; do
  read -r cpu cur des < <(kubectl -n microshop get hpa orders-hpa \
    -o jsonpath='{.status.currentMetrics[0].resource.current.averageUtilization} {.status.currentReplicas} {.status.desiredReplicas}')
  ready=$(kubectl -n microshop get pods -l app=orders --no-headers 2>/dev/null | grep -c ' 1/1 ')
  echo "$(date +%T),${cpu:-?},${cur:-?},${des:-?},$ready" | tee -a "$out"
  sleep 10
done

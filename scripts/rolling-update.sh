#!/usr/bin/env bash
# Rolling update demo: switches the frontend to another image tag while requesting the app
# every 0.2 s, then shows that no request failed and which versions answered.
# Usage: scripts/rolling-update.sh <tag>     (any tag on DockerHub, e.g. from an older build: 12-ab34cd5)
set -uo pipefail
cd "$(dirname "$0")/.."
tag=${1:?usage: $0 <image-tag>}
mkdir -p results
node=$(kubectl get nodes -o jsonpath='{.items[0].status.addresses[?(@.type=="InternalIP")].address}')
image=$(kubectl -n microshop get deploy frontend -o jsonpath='{.spec.template.spec.containers[0].image}')
log="results/rolling-$(date +%H%M%S).log"

( while true; do
    r=$(curl -s -m 3 -w ' %{http_code}' "http://$node:30080/health")
    v=$(grep -o '"version": *"[^"]*"' <<<"$r" | cut -d'"' -f4)
    echo "$(date +%T) ${v:-none} ${r##* }"
    sleep 0.2
  done ) > "$log" &
probe=$!
trap 'kill $probe 2>/dev/null' EXIT

echo "== Current image: $image"
kubectl -n microshop set image deployment/frontend frontend="${image%:*}:$tag"
kubectl -n microshop annotate deployment/frontend kubernetes.io/change-cause="update frontend to $tag" --overwrite
kubectl -n microshop rollout status deployment/frontend --timeout=300s
sleep 3; kill $probe
kubectl -n microshop rollout history deployment/frontend
kubectl -n microshop get pods -l app=frontend -o wide
echo "== Responses during the rollout ($log): <version> <http code>"
awk '{print $2, $3}' "$log" | sort | uniq -c
echo "Roll back with: kubectl -n microshop rollout undo deployment/frontend"

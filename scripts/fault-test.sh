#!/usr/bin/env bash
# Fault tolerance demo: keeps requesting the app while (1) a users pod is force-killed and
# (2) a frontend container crashes. Kubernetes replaces/restarts them; the app stays up.
set -uo pipefail
cd "$(dirname "$0")/.."
mkdir -p results
node=$(kubectl get nodes -o jsonpath='{.items[0].status.addresses[?(@.type=="InternalIP")].address}')
log="results/fault-$(date +%H%M%S).log"

( while true; do echo "$(date +%T) $(curl -s -o /dev/null -m 3 -w '%{http_code}' "http://$node:30080/")"; sleep 0.2; done ) > "$log" &
probe=$!
trap 'kill $probe 2>/dev/null' EXIT

echo "== Before"; kubectl -n microshop get pods -o wide
victim=$(kubectl -n microshop get pods -l app=users -o name | head -1)
echo "== $(date +%T) Force-killing $victim (simulated node/pod crash)"
kubectl -n microshop delete "$victim" --grace-period=0 --force
sleep 3; kubectl -n microshop get pods -l app=users
echo "== Waiting for the replacement pod to be Ready"
kubectl -n microshop wait --for=condition=Available deployment/users --timeout=120s
kubectl -n microshop get pods -l app=users

crash=$(kubectl -n microshop get pods -l app=frontend -o name | head -1)
echo "== $(date +%T) Crashing the container in $crash (process killed -> kubelet restarts it)"
kubectl -n microshop exec "${crash#pod/}" -- sh -c 'kill 1'
sleep 20
kubectl -n microshop get pods -l app=frontend   # RESTARTS column goes up by 1

sleep 5; kill $probe
echo "== Availability during the test ($log):"
awk '{print $2}' "$log" | sort | uniq -c
echo "== After"; kubectl -n microshop get pods -o wide

#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ -n "${WSL_DISTRO_NAME:-}" ]] && command -v powershell.exe >/dev/null 2>&1; then
  WIN_SCRIPT="$(wslpath -w "$ROOT_DIR/scripts/reset.ps1")"
  exec powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$WIN_SCRIPT"
fi

for tool in kubectl; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "Required command not found: $tool" >&2
    exit 1
  fi
done

kubectl config use-context kind-code-redd >/dev/null
for scenario in \
  "$ROOT_DIR/scenarios/S06-network-latency.yaml" \
  "$ROOT_DIR/scenarios/S07-network-partition.yaml" \
  "$ROOT_DIR/scenarios/S14-payment-pod-failure.yaml" \
  "$ROOT_DIR/scenarios/B03-stress-time.yaml"; do
  kubectl delete --filename "$scenario" --ignore-not-found
done

for deployment in checkout payment; do
  kubectl rollout restart "deployment/$deployment" --namespace default
  kubectl rollout status "deployment/$deployment" --namespace default --timeout=3m
done

kubectl wait --for=condition=Ready pods --all --namespace default --timeout=20m
echo 'Chaos experiments removed; all demo pods are Ready.'

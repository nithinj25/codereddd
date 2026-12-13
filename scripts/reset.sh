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

kubectl wait --for=condition=Available deployments --all --namespace default --timeout=20m
while IFS= read -r stateful_set; do
  [[ -z "$stateful_set" ]] || kubectl rollout status "$stateful_set" --namespace default --timeout=20m
done < <(kubectl get statefulsets --namespace default -o name)
AGENT_READY="$(kubectl get daemonset/otel-collector-agent --namespace default -o jsonpath='{.status.numberReady}')"
AGENT_DESIRED="$(kubectl get daemonset/otel-collector-agent --namespace default -o jsonpath='{.status.desiredNumberScheduled}')"
if (( ${AGENT_READY:-0} < ${AGENT_DESIRED:-0} )); then
  echo "Warning: OpenTelemetry collector agents ready ${AGENT_READY:-0}/${AGENT_DESIRED:-0}; the report pipeline remains available." >&2
fi
if command -v curl >/dev/null 2>&1; then
  curl --fail --silent --show-error --max-time 3 --request POST http://127.0.0.1:9000/demo/recovered >/dev/null \
    || echo 'Warning: cluster reset succeeded, but the investigator did not record recovery.' >&2
fi
echo 'Chaos experiments removed; demo deployments and stateful services are recovered.'

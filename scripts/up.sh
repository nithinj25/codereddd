#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
KIND_NAME="code-redd"
CHART_VERSION="0.42.6"
CHART_REPO="https://open-telemetry.github.io/opentelemetry-helm-charts"
CHAOS_CHART_VERSION="2.8.9"

if [[ -n "${WSL_DISTRO_NAME:-}" ]] && command -v powershell.exe >/dev/null 2>&1; then
  WIN_SCRIPT="$(wslpath -w "$ROOT_DIR/scripts/up.ps1")"
  exec powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$WIN_SCRIPT"
fi

for tool in docker kind helm kubectl; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "Required command not found: $tool" >&2
    exit 1
  fi
done

docker info >/dev/null
DOCKER_SERVER_VERSION="$(docker info --format '{{.ServerVersion}}')"
INVESTIGATOR_IMAGE="code-redd/investigator:demo"
INVESTIGATOR_CONTAINER="code-redd-investigator"
docker rm --force "$INVESTIGATOR_CONTAINER" >/dev/null 2>&1 || true
docker build \
  --tag "$INVESTIGATOR_IMAGE" \
  --file "$ROOT_DIR/investigator/Dockerfile" \
  "$ROOT_DIR"
docker run --detach \
  --name "$INVESTIGATOR_CONTAINER" \
  --restart unless-stopped \
  --label app.kubernetes.io/name=code-redd-investigator \
  --publish 9000:9000 \
  --env CODE_REDD_RUNTIME=docker \
  --env CODE_REDD_CONTAINER_NAME="$INVESTIGATOR_CONTAINER" \
  --env CODE_REDD_IMAGE="$INVESTIGATOR_IMAGE" \
  --env "CODE_REDD_DOCKER_ENGINE=Docker Desktop $DOCKER_SERVER_VERSION" \
  --env CODE_REDD_CLUSTER=code-redd \
  --env 'CODE_REDD_RESOURCE_CAP=10 GB RAM / 6 CPU' \
  --env CODE_REDD_OTEL_CHART_VERSION=0.42.6 \
  "$INVESTIGATOR_IMAGE" >/dev/null
for attempt in $(seq 1 20); do
  if docker logs "$INVESTIGATOR_CONTAINER" 2>&1 | grep -q 'Demo investigator listening'; then
    break
  fi
  sleep 1
done
if ! docker inspect --format '{{.State.Running}}' "$INVESTIGATOR_CONTAINER" | grep -qx true; then
  echo 'Docker investigator failed to start; inspect docker logs code-redd-investigator' >&2
  exit 1
fi

if ! kind get clusters 2>/dev/null | grep -Fxq "$KIND_NAME"; then
  kind create cluster \
    --name "$KIND_NAME" \
    --config "$ROOT_DIR/deploy/kind.yaml" \
    --wait 5m
fi

kind export kubeconfig --name "$KIND_NAME"
kubectl config use-context "kind-$KIND_NAME" >/dev/null
kubectl wait --for=condition=Ready nodes --all --timeout=5m
kubectl wait --for=condition=Available deployments --all --namespace default --timeout=20m
while IFS= read -r stateful_set; do
  [[ -z "$stateful_set" ]] || kubectl rollout status "$stateful_set" --namespace default --timeout=20m
done < <(kubectl get statefulsets --namespace default -o name)
AGENT_READY="$(kubectl get daemonset/otel-collector-agent --namespace default -o jsonpath='{.status.numberReady}')"
AGENT_DESIRED="$(kubectl get daemonset/otel-collector-agent --namespace default -o jsonpath='{.status.desiredNumberScheduled}')"
if (( ${AGENT_READY:-0} < ${AGENT_DESIRED:-0} )); then
  echo "Warning: OpenTelemetry collector agents ready ${AGENT_READY:-0}/${AGENT_DESIRED:-0}; one node agent is degraded." >&2
fi

helm repo add open-telemetry "$CHART_REPO" --force-update
helm repo update open-telemetry

PROMETHEUS_CONFIG_HASH="$(sha256sum "$ROOT_DIR/deploy/otel-demo-values.yaml" "$ROOT_DIR/deploy/alerts.yaml" | sha256sum | cut -d ' ' -f1)"
PROMETHEUS_MARKER_DIR="${TMPDIR:-/tmp}/code-redd"
PROMETHEUS_MARKER="$PROMETHEUS_MARKER_DIR/prometheus-config.sha256"
PREVIOUS_PROMETHEUS_CONFIG_HASH=""
if [[ -f "$PROMETHEUS_MARKER" ]]; then
  PREVIOUS_PROMETHEUS_CONFIG_HASH="$(<"$PROMETHEUS_MARKER")"
fi
PROMETHEUS_WAS_PRESENT=false
if kubectl get deployment/prometheus --namespace default >/dev/null 2>&1; then
  PROMETHEUS_WAS_PRESENT=true
fi

helm upgrade --install otel-demo open-telemetry/opentelemetry-demo \
  --version "$CHART_VERSION" \
  --namespace default \
  --values "$ROOT_DIR/deploy/otel-demo-values.yaml" \
  --values "$ROOT_DIR/deploy/alerts.yaml"

if [[ "$PROMETHEUS_WAS_PRESENT" == true && "$PREVIOUS_PROMETHEUS_CONFIG_HASH" != "$PROMETHEUS_CONFIG_HASH" ]]; then
  kubectl rollout restart deployment/prometheus -n default
  kubectl rollout status deployment/prometheus -n default --timeout=10m
fi
mkdir -p "$PROMETHEUS_MARKER_DIR"
printf '%s\n' "$PROMETHEUS_CONFIG_HASH" > "$PROMETHEUS_MARKER"
kubectl wait --for=condition=Ready pods --all --timeout=20m

helm repo add chaos-mesh https://charts.chaos-mesh.org --force-update
helm repo update chaos-mesh
helm upgrade --install chaos-mesh chaos-mesh/chaos-mesh \
  --version "$CHAOS_CHART_VERSION" \
  --namespace chaos-mesh \
  --create-namespace \
  --values "$ROOT_DIR/deploy/chaos-mesh-values.yaml"
kubectl rollout status deployment/chaos-controller-manager -n chaos-mesh --timeout=10m
kubectl rollout status deployment/chaos-dashboard -n chaos-mesh --timeout=10m
kubectl rollout status daemonset/chaos-daemon -n chaos-mesh --timeout=10m

if pgrep -f "[w]atch_status.py" >/dev/null 2>&1; then
  pkill -f "[w]atch_status.py" || true
fi
nohup python3 "$ROOT_DIR/scripts/watch_status.py" >/dev/null 2>&1 </dev/null &

echo "Frontend: http://localhost:8080"
echo "Docker investigator report UI: http://localhost:9000"
echo 'Live dashboard checks kind nodes, demo pods, telemetry, Prometheus, Alertmanager, and Chaos Mesh every 5 seconds.'
echo 'Chaos Mesh: kubectl port-forward -n chaos-mesh svc/chaos-dashboard 2333:2333'

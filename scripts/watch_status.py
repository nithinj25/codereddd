#!/usr/bin/env python3
"""Publish a small, read-only Kubernetes readiness snapshot to the demo UI."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
from urllib.request import Request, urlopen


STATUS_URL = "http://127.0.0.1:9000/system/status"
INTERVAL_SECONDS = 5


def kubectl_command() -> str:
    found = shutil.which("kubectl") or shutil.which("kubectl.exe")
    if found:
        return found
    program_files = os.environ.get("ProgramFiles")
    if program_files:
        candidate = Path(program_files) / "Docker" / "Docker" / "resources" / "bin" / "kubectl.exe"
        if candidate.exists():
            return str(candidate)
    raise RuntimeError("kubectl was not found on PATH")


def kubectl_json(kubectl: str, *arguments: str) -> dict[str, object]:
    result = subprocess.run(
        [kubectl, *arguments, "-o", "json", "--request-timeout=5s"],
        capture_output=True,
        text=True,
        check=True,
    )
    value = json.loads(result.stdout)
    if not isinstance(value, dict):
        raise ValueError("kubectl returned an unexpected JSON value")
    return value


def pod_ready(pod: dict[str, object]) -> bool:
    status = pod.get("status", {})
    if not isinstance(status, dict):
        return False
    conditions = status.get("conditions", [])
    return any(
        isinstance(condition, dict)
        and condition.get("type") == "Ready"
        and condition.get("status") == "True"
        for condition in conditions
    )


def group_status(pods: list[dict[str, object]], predicate, label: str) -> dict[str, object]:
    selected = [pod for pod in pods if predicate(pod)]
    ready = sum(pod_ready(pod) for pod in selected)
    total = len(selected)
    state = "healthy" if total and ready == total else "degraded" if ready else "starting" if total else "missing"
    names = [str(pod.get("metadata", {}).get("name", "pod")) for pod in selected]
    return {
        "label": label,
        "state": state,
        "ready": ready,
        "total": total,
        "detail": f"{ready}/{total} ready" if total else "No matching pods found",
        "pods": names,
    }


def collect_snapshot(kubectl: str) -> dict[str, object]:
    node_items = kubectl_json(kubectl, "get", "nodes").get("items", [])
    pod_items = kubectl_json(kubectl, "get", "pods", "--all-namespaces").get("items", [])
    if not isinstance(node_items, list) or not isinstance(pod_items, list):
        raise ValueError("Kubernetes returned an unexpected resource list")

    nodes = []
    for node in node_items:
        if not isinstance(node, dict):
            continue
        metadata = node.get("metadata", {})
        name = str(metadata.get("name", "unknown")) if isinstance(metadata, dict) else "unknown"
        conditions = node.get("status", {}).get("conditions", [])
        ready = any(
            isinstance(condition, dict)
            and condition.get("type") == "Ready"
            and condition.get("status") == "True"
            for condition in conditions
        )
        nodes.append({"name": name, "ready": ready})
    ready_nodes = sum(node["ready"] for node in nodes)

    pods = [pod for pod in pod_items if isinstance(pod, dict)]

    def named(prefixes: tuple[str, ...], namespaces: tuple[str, ...] = ("default",)):
        return lambda pod: (
            str(pod.get("metadata", {}).get("namespace", "")) in namespaces
            and (not prefixes or str(pod.get("metadata", {}).get("name", "")).startswith(prefixes))
        )

    default_pods = [pod for pod in pods if pod.get("metadata", {}).get("namespace") == "default"]
    default_ready = sum(pod_ready(pod) for pod in default_pods)
    components = {
        "storefront": group_status(
            pods,
            named(("frontend-", "frontend-proxy-", "checkout-", "payment-")),
            "Storefront, checkout, payment",
        ),
        "telemetry": group_status(
            pods,
            named(("otel-collector-agent-", "otel-demo-kube-state-metrics-")),
            "Collector agents and kube-state-metrics",
        ),
        "prometheus": group_status(pods, named(("prometheus-",)), "Prometheus server"),
        "alertmanager": group_status(pods, named(("otel-demo-alertmanager-",)), "Alertmanager"),
        "chaos_mesh": group_status(pods, named((), ("chaos-mesh",)), "Chaos Mesh"),
    }
    all_healthy = ready_nodes == len(nodes) and bool(nodes) and all(
        component["state"] == "healthy" for component in components.values()
    )
    has_degradation = ready_nodes < len(nodes) or any(
        component["state"] in {"degraded", "missing"} for component in components.values()
    )
    return {
        "state": "healthy" if all_healthy else "degraded" if has_degradation else "starting",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "cluster": {"ready": ready_nodes, "total": len(nodes), "nodes": nodes},
        "workloads": {"ready": default_ready, "total": len(default_pods)},
        "components": components,
        "error": "",
    }


def post_snapshot(snapshot: dict[str, object]) -> None:
    body = json.dumps(snapshot).encode("utf-8")
    request = Request(STATUS_URL, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(request, timeout=3) as response:
        response.read()


def main() -> None:
    kubectl = kubectl_command()
    failures = 0
    while True:
        try:
            post_snapshot(collect_snapshot(kubectl))
            failures = 0
        except Exception as error:  # Keep the dashboard useful while the cluster is starting or stopping.
            failures += 1
            try:
                post_snapshot({
                    "state": "unknown",
                    "checked_at": datetime.now(timezone.utc).isoformat(),
                    "cluster": {"ready": 0, "total": 0, "nodes": []},
                    "workloads": {"ready": 0, "total": 0},
                    "components": {},
                    "error": str(error),
                })
            except Exception:
                pass
            if failures >= 24:
                return
        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass

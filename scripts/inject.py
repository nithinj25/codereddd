#!/usr/bin/env python3
"""Apply one of the four provisional demo chaos scenarios."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from json import dumps
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent.parent
SCENARIOS = {
    "S06": ROOT / "scenarios" / "S06-network-latency.yaml",
    "S07": ROOT / "scenarios" / "S07-network-partition.yaml",
    "S14": ROOT / "scenarios" / "S14-payment-pod-failure.yaml",
    "B03": ROOT / "scenarios" / "B03-stress-time.yaml",
}
SCENARIO_DETAILS = {
    "S06": {
        "title": "Checkout to payment latency",
        "fault_type": "NetworkChaos · delay",
        "target_services": ("checkout", "payment"),
        "expected_alert": "HighSpanP95Latency",
    },
    "S07": {
        "title": "Checkout to payment network partition",
        "fault_type": "NetworkChaos · partition",
        "target_services": ("checkout", "payment"),
        "expected_alert": "HighSpanErrorRate",
    },
    "S14": {
        "title": "Payment pod failure",
        "fault_type": "PodChaos · pod-failure",
        "target_services": ("payment",),
        "expected_alert": "HighSpanErrorRate",
    },
    "B03": {
        "title": "Payment CPU stress and time offset",
        "fault_type": "StressChaos + TimeChaos",
        "target_services": ("payment",),
        "expected_alert": "ContainerCpuHigh",
    },
}


def kubectl_command() -> str:
    for name in ("kubectl", "kubectl.exe"):
        found = shutil.which(name)
        if found:
            return found
    raise RuntimeError("kubectl was not found on PATH; run scripts/up.sh first")


def target_pods(kubectl: str, services: tuple[str, ...]) -> list[str]:
    pods: list[str] = []
    for service in services:
        result = subprocess.run(
            [
                kubectl,
                "get",
                "pods",
                "--namespace",
                "default",
                "--selector",
                f"app.kubernetes.io/component={service}",
                "--output",
                "custom-columns=NAME:.metadata.name",
                "--no-headers",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 0:
            pods.extend(line.strip() for line in result.stdout.splitlines() if line.strip())
    return pods


def record_scenario(kubectl: str, scenario_id: str) -> None:
    details = SCENARIO_DETAILS[scenario_id]
    services = details["target_services"]
    context = {
        "id": scenario_id,
        "title": details["title"],
        "fault_type": details["fault_type"],
        "namespace": "default",
        "target": " → ".join(services),
        "target_pods": target_pods(kubectl, services),
        "expected_alert": details["expected_alert"],
        "injected_at": datetime.now(timezone.utc).isoformat(),
    }
    body = dumps(context).encode("utf-8")
    request = Request(
        "http://127.0.0.1:9000/demo/scenario",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=3) as response:
            response.read()
        print("Recorded the scenario target in the Docker investigator report.")
    except (OSError, URLError, TimeoutError) as error:
        print(f"Warning: fault was applied, but its target was not sent to the report UI: {error}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("id", type=str.upper, choices=sorted(SCENARIOS))
    args = parser.parse_args()

    kubectl = kubectl_command()
    scenario_file = str(SCENARIOS[args.id])
    print(f"Applying {args.id}; see scenarios/catalog.md for its provisional meaning.")
    subprocess.run(
        [kubectl, "delete", "--filename", scenario_file, "--ignore-not-found"],
        cwd=ROOT,
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    result = subprocess.run([kubectl, "apply", "--filename", scenario_file], cwd=ROOT, check=False)
    if result.returncode == 0:
        record_scenario(kubectl, args.id)
    return result.returncode


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError) as error:
        print(f"inject: {error}", file=sys.stderr)
        raise SystemExit(1)

#!/usr/bin/env python3
"""Apply one of the four provisional demo chaos scenarios."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
SCENARIOS = {
    "S06": ROOT / "scenarios" / "S06-network-latency.yaml",
    "S07": ROOT / "scenarios" / "S07-network-partition.yaml",
    "S14": ROOT / "scenarios" / "S14-payment-pod-failure.yaml",
    "B03": ROOT / "scenarios" / "B03-stress-time.yaml",
}


def kubectl_command() -> str:
    for name in ("kubectl", "kubectl.exe"):
        found = shutil.which(name)
        if found:
            return found
    raise RuntimeError("kubectl was not found on PATH; run scripts/up.sh first")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("id", type=str.upper, choices=sorted(SCENARIOS))
    args = parser.parse_args()

    command = [kubectl_command(), "apply", "--filename", str(SCENARIOS[args.id])]
    print(f"Applying {args.id}; see scenarios/catalog.md for its provisional meaning.")
    result = subprocess.run(command, cwd=ROOT, check=False)
    return result.returncode


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError) as error:
        print(f"inject: {error}", file=sys.stderr)
        raise SystemExit(1)

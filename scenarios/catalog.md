# Demo scenario catalog

The shared repository did not contain an investigator or scenario catalog when checked, and no authoritative public specification for these four IDs was found. The IDs below are therefore local demo mappings inferred from the requested Chaos Mesh types. Treat them as provisional until the investigator's canonical scenario list is available.

| ID | Demo failure | Target | Expected alert | Live check |
| --- | --- | --- | --- | --- |
| S06 | Add 900 ms latency from checkout to payment | `NetworkChaos` | `HighSpanP95Latency` for checkout (3000 ms threshold) | Applied, but alert did not fire; checkout p95 stayed near 2.4 s |
| S07 | Partition checkout from payment for the demo window | `NetworkChaos` | `HighSpanErrorRate` for checkout | Not verified after this mapping change |
| S14 | Make the payment pod unavailable | `PodChaos` | `HighSpanErrorRate` for checkout or payment; a Kubernetes replica alert may also appear | Verified; checkout error alert reached the investigator webhook |
| B03 | Stress payment CPU and offset its realtime clock by two minutes | `StressChaos` + `TimeChaos` | `ContainerCpuHigh` for payment; the time offset is an additional fault signal | Verified in a prior live run |

Each manifest has a five-minute duration; the one-minute Prometheus rate windows and short hold are designed for a live demo while still smoothing individual requests. Trace rules watch only checkout and payment, the targeted services in these inferred scenarios. `scripts/reset.sh` removes the experiments, restarts the checkout and payment workloads to clear any lingering pod-network or process-level fault state, then waits for those deployments to return to Ready.

## Scope notes

- All faults target resources in the `default` demo namespace and are created in the `chaos-mesh` namespace.
- Network faults affect only checkout traffic to payment; they do not alter the rest of the demo network.
- S07's one-way partition is intentionally severe to make the fault easy to observe in a short recording.
- The payment container has no readiness probe in the pinned demo chart, so S14 is judged primarily by trace errors rather than assuming Kubernetes will mark the paused container unready.

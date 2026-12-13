# Code Redd demo run sheet

## Before recording

From PowerShell in the repo root, run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\up.ps1
```

Open these pages:

- OpenTelemetry Demo: [http://localhost:8080](http://localhost:8080)
- Demo Investigator: [http://localhost:9000](http://localhost:9000)

The investigator page and report engine run in the Docker container `code-redd-investigator`. The page shows the Docker image/container identity, the kind node layout, the alert path, and a downloadable JSON report with the live Chaos Mesh target pod, raw webhook labels, timestamps, evidence ID/hash, and verified-versus-correlated claims.

The dashboard polls a read-only Kubernetes status watcher every five seconds. It shows Ready nodes, demo pods, telemetry sources, Prometheus, Alertmanager, and Chaos Mesh. The incident path and event timeline then light up as the real scenario, alert, webhook, report, and reset events arrive. The alert timestamp comes from Prometheus; webhook receipt and report creation times come from the investigator container.

`inject.py` now chooses a Ready, non-terminating target pod and scopes the Chaos Mesh fault to that exact pod. The same pod name is attached to the scenario report and shown in the live timeline.

The **Presenter guide** gives the next action and a sentence to say. The four demo buttons start disabled; they unlock only when the expected live alert arrives and each can be recorded once per injection. The guide marks the run complete when `reset.ps1` reports recovery. Interactions are visibly simulated and do not call Gemini or change Kubernetes.

## Recording sequence

1. Show the healthy storefront and the Demo Investigator page.
2. In a second PowerShell window, run `python .\scripts\inject.py S14`.
3. Wait for the live `HighSpanErrorRate` alert for checkout to appear on the investigator page.
4. Show that the report identifies the faulting namespace, workload and pod from the injection script, then open the raw Alertmanager payload and point out the evidence hash.
5. Click **Blind-spot escalation**, **Handled 429 retry**, **Block unsafe action**, and **Approve demo action**. Each is visibly marked simulated and can only be recorded once for this injection.
6. Run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\reset.ps1` and show the workloads returning to Ready.

For a CPU-focused take, use `B03`; the expected alert is `ContainerCpuHigh` for payment. Keep `S06` and `S07` out of the recording until their checkout-to-payment network effects produce a repeatable alert on this machine.

## Observed timings

- Fresh `up.ps1` run: about 75 seconds on this machine; image pulls are already cached.
- Alert delivery depends on the scenario and scrape timing; the latest exact-target S14 run alerted in about 25 seconds.
- Reset: about 15–20 seconds in the latest runs, including restarting checkout/payment and waiting for Ready.
- Expected recording flow: about 2–3 minutes, plus presenter time.

## Honest demo boundary

The live parts are cluster setup, Chaos Mesh injection, Prometheus alerting, Alertmanager delivery, and workload reset. The demo page uses deterministic text based on the real alert payload. Blind-spot escalation, the 429 retry, approval, and blocked action are explicitly simulated; no LLM request, evidence database, or Kubernetes remediation is executed by those buttons.

## Current validation note

`S14` is the recommended recording path. `B03` has also fired its expected CPU alert in a previous live check. The `S06` NetworkChaos applied, but checkout p95 stayed near 2.4 seconds and its 3-second alert did not fire within 120 seconds. `S07` is still a provisional mapping. The IDs were not defined in the shared repository or an authoritative public scenario list.

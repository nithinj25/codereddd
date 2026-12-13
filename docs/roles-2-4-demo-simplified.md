# Simplified Roles 2–4 for the recording

This is a small demo cut of the supplied role spec. It keeps the moments the audience needs to understand and defers the production-sized tool set, models, UI, and executor.

## Role 2 — Evidence

- Take the live Alertmanager alert as the first evidence item.
- Show its evidence ID, SHA-256, alert name, service/container, and time.
- Label the alert itself **Verified** and the suggested cause **Correlated**.
- Use the **blind-spot escalation** demo button to show: “Payment spans are missing; H1 remains unverified.”

## Role 3 — Diagnosis

- Show one short rule-based hypothesis for the real alert: checkout errors point toward a failing dependency; high p95 points toward a slow downstream call; payment CPU points toward saturation.
- Keep confidence and evidence labels visible; do not claim that the hypothesis is proven.
- Use the **handled 429** demo button to show a retry with backoff and no duplicate action. It is a scripted example, not a live Gemini request.

## Role 4 — Human control

- Use the Docker-hosted investigator page with the incident timeline, report provenance, raw alert labels, evidence, hypothesis, and decision buttons.
- Click **Block unsafe action** and show that setting payment replicas to zero is denied.
- Explain that the approve button records a demo decision only. Use `scripts/reset.ps1` for the real recovery step.

## One-sentence handoff between roles

“The platform raises the alert; evidence shows exactly what fired; the diagnosis is a hypothesis until checked; and the human can block a risky action before the platform is reset.”

## Deferred from this demo cut

The 12 read-only tools, Drain3, a persistent evidence database, full Gemini gateway and validators, challenger tests, LangGraph workflow, signed approval tokens, separate executor, real remediation, the full React UI, all 22 scenario fixtures, and overnight scoring remain follow-up work. The live Role 1 cluster and the `S14` recording path are ready; `S06` still needs a reliable latency signal and `S07` remains provisional.

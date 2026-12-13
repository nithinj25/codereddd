#!/usr/bin/env python3
"""Small local webhook receiver for Alertmanager demo alerts."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from collections import deque
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Lock


HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Code Redd | Demo Investigator</title>
  <style>
    :root { color-scheme: dark; font: 15px/1.5 system-ui, sans-serif; background: #10151d; color: #edf2f8; }
    body { max-width: 1080px; margin: 0 auto; padding: 32px 20px; }
    header, section { background: #18212c; border: 1px solid #2b394a; border-radius: 12px; padding: 20px; margin-bottom: 16px; }
    header { display:flex; align-items:center; justify-content:space-between; gap:16px; }
    h1,h2,p { margin-top:0; } h1 { font-size:24px; margin-bottom:4px; } h2 { font-size:17px; }
    .muted { color:#a8b7c8; } .badge { border-radius:99px; padding:4px 10px; background:#684a13; color:#ffe3a3; font-size:12px; white-space:nowrap; }
    .grid { display:grid; grid-template-columns:1.4fr 1fr; gap:16px; }
    article { border-top:1px solid #2b394a; padding:16px 0 4px; }
    pre { white-space:pre-wrap; overflow-wrap:anywhere; color:#cce5ff; background:#101820; padding:14px; border-radius:8px; }
    button { border:0; border-radius:8px; padding:10px 12px; margin:3px; background:#2f73c9; color:white; font-weight:600; cursor:pointer; }
    button.secondary { background:#465467; } button.danger { background:#9c3e48; }
    #result { min-height:24px; color:#9fe1b0; }
    @media (max-width:760px) { .grid { grid-template-columns:1fr; } header { align-items:flex-start; flex-direction:column; } }
  </style>
</head>
<body>
  <header>
    <div><h1>Code Redd · Demo Investigator</h1><div class="muted">Live Alertmanager events with a small evidence and decision view</div></div>
    <span class="badge">DEMO MODE · actions are simulated</span>
  </header>
  <div class="grid">
    <section><h2>Live incidents</h2><div id="incidents" class="muted">Waiting for POST /alerts…</div></section>
    <section>
      <h2>Recording controls</h2>
      <p class="muted">These three buttons add clearly marked demo events for the shortened Roles 2–4 story.</p>
      <button data-event="blindspot">Show blind-spot escalation</button>
      <button data-event="429">Show handled 429</button>
      <button class="danger" data-event="block">Block unsafe action</button>
      <button class="secondary" data-event="approve">Approve demo action</button>
      <p id="result"></p>
    </section>
  </div>
  <section><h2>What this demo proves</h2><p class="muted">Alerts arrive live from Prometheus. Evidence IDs and hashes are derived from the received alert. The diagnosis is a deterministic demo hint. The buttons simulate blind-spot, model retry, and human-gate moments; no LLM request or Kubernetes remediation runs here.</p></section>
  <script>
    async function refresh() {
      const response = await fetch('/incidents');
      const data = await response.json();
      const items = [...data.events, ...data.incidents].sort((a,b) => b.created_at.localeCompare(a.created_at));
      const root = document.getElementById('incidents');
      if (!items.length) { root.textContent = 'Waiting for POST /alerts…'; return; }
      root.replaceChildren(...items.map(item => {
        const article = document.createElement('article');
        const title = document.createElement('strong');
        title.textContent = item.title;
        const detail = document.createElement('pre');
        detail.textContent = JSON.stringify(item, null, 2);
        article.append(title, detail);
        return article;
      }));
    }
    document.querySelectorAll('button[data-event]').forEach(button => button.addEventListener('click', async () => {
      const response = await fetch('/demo-event', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({kind:button.dataset.event})});
      const result = await response.json();
      document.getElementById('result').textContent = result.message;
      await refresh();
    }));
    refresh();
    setInterval(refresh, 3000);
  </script>
</body>
</html>"""


INCIDENTS: deque[dict[str, object]] = deque(maxlen=30)
DEMO_EVENTS: deque[dict[str, object]] = deque(maxlen=30)
STATE_LOCK = Lock()
RESET_AT = datetime.min.replace(tzinfo=timezone.utc)


def diagnosis(alertname: str, service: str, container: str) -> str:
    if alertname == "HighSpanP95Latency":
        return f"Latency is elevated in {service or 'the emitting service'}; inspect its downstream calls."
    if alertname == "HighSpanErrorRate":
        return f"Errors are elevated in {service or 'the emitting service'}; correlate its dependencies."
    if alertname == "ContainerCpuHigh":
        return f"CPU is high in {container or 'the labeled container'}; compare it with request load."
    if alertname == "DeploymentReplicasUnavailable":
        return "A deployment has fewer available replicas than desired."
    return f"Prometheus reported {alertname or 'an alert'}; inspect the attached evidence."


class AlertReceiver(BaseHTTPRequestHandler):
    server_version = "code-redd-demo-investigator/1.0"

    def do_GET(self) -> None:
        if self.path == "/healthz":
            self._send_json(200, {"ok": True, "service": "code-redd-demo-investigator"})
            return
        if self.path == "/incidents":
            with STATE_LOCK:
                value = {"incidents": list(INCIDENTS), "events": list(DEMO_EVENTS)}
            self._send_json(200, value)
            return
        if self.path == "/":
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_error(404)

    def do_POST(self) -> None:
        if self.path == "/demo/reset":
            global RESET_AT
            with STATE_LOCK:
                INCIDENTS.clear()
                DEMO_EVENTS.clear()
                RESET_AT = datetime.now(timezone.utc)
            self._send_json(200, {"status": "cleared"})
            return
        if self.path not in {"/alerts", "/demo-event"}:
            self.send_error(404)
            return

        try:
            payload = self._read_json_body()
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
            self.send_error(400, "Expected a JSON request body")
            return

        if self.path == "/demo-event":
            self._demo_event(payload)
            return

        alert_count = len(payload.get("alerts", [])) if isinstance(payload, dict) else 0
        record = {
            "received_at": datetime.now(timezone.utc).isoformat(),
            "source": self.client_address[0],
            "alert_count": alert_count,
            "payload": payload,
        }
        for alert in payload.get("alerts", []) if isinstance(payload, dict) else []:
            self._record_alert(alert)
        print(json.dumps(record, separators=(",", ":")), flush=True)
        self._send_json(200, {"status": "logged", "alert_count": alert_count, "incidents_url": "/incidents"})

    def _read_json_body(self) -> object:
        length = int(self.headers.get("Content-Length", "0"))
        return json.loads(self.rfile.read(length))

    def _record_alert(self, alert: object) -> None:
        if not isinstance(alert, dict):
            return
        started_at = alert.get("startsAt")
        if isinstance(started_at, str):
            try:
                alert_started = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
            except ValueError:
                alert_started = RESET_AT
            if alert_started < RESET_AT:
                return
        labels = alert.get("labels", {})
        annotations = alert.get("annotations", {})
        if not isinstance(labels, dict):
            labels = {}
        if not isinstance(annotations, dict):
            annotations = {}
        evidence = {"labels": labels, "annotations": annotations, "status": alert.get("status")}
        evidence_hash = sha256(json.dumps(evidence, sort_keys=True).encode("utf-8")).hexdigest()
        fingerprint = str(alert.get("fingerprint") or evidence_hash[:16])
        alertname = str(labels.get("alertname", ""))
        service = str(labels.get("service_name", ""))
        container = str(labels.get("container", ""))
        created_at = datetime.now(timezone.utc).isoformat()
        with STATE_LOCK:
            existing = next((item for item in INCIDENTS if item.get("fingerprint") == fingerprint), None)
            if existing is None:
                existing = {
                    "id": f"INC-{len(INCIDENTS) + 1:04d}",
                    "evidence_id": f"E-{len(INCIDENTS) + 1:04d}",
                    "fingerprint": fingerprint,
                    "created_at": created_at,
                }
                INCIDENTS.appendleft(existing)
            existing.update({
                "title": str(annotations.get("summary") or alertname or "Alert received"),
                "status": str(alert.get("status", "unknown")),
                "alertname": alertname,
                "service": service,
                "container": container,
                "verified": f"Prometheus reported {alertname} for {service or container or 'the demo cluster'}.",
                "correlated": diagnosis(alertname, service, container),
                "coverage": f"Partial · one direct signal ({labels.get('signal', 'unknown')})",
                "evidence_sha256": evidence_hash,
                "created_at": created_at,
            })

    def _demo_event(self, payload: object) -> None:
        kind = payload.get("kind") if isinstance(payload, dict) else None
        events = {
            "blindspot": ("Blind-spot escalation · SIMULATED", "Payment spans are missing; H1 stays unverified and needs human review."),
            "429": ("Model 429 retry · SIMULATED", "A 429 was handled with backoff; the demo records one retry and no duplicate action."),
            "block": ("Unsafe action blocked · SIMULATED", "Setting payment replicas to zero was denied by the demo policy."),
            "approve": ("Human approval · SIMULATED", "A safe action was approved in the demo panel; no Kubernetes change was executed."),
        }
        if kind not in events:
            self.send_error(400, "Unknown demo event")
            return
        title, detail = events[kind]
        event = {"title": title, "detail": detail, "created_at": datetime.now(timezone.utc).isoformat(), "demo_only": True}
        with STATE_LOCK:
            DEMO_EVENTS.appendleft(event)
        self._send_json(200, {"status": "recorded", "message": title})

    def _send_json(self, status: int, value: dict[str, object]) -> None:
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format_string: str, *args: object) -> None:
        print(
            "%s - %s" % (self.log_date_time_string(), format_string % args),
            flush=True,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=9000)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), AlertReceiver)
    print(f"Demo investigator listening on {args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

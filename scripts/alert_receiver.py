#!/usr/bin/env python3
"""Small local webhook receiver for Alertmanager demo alerts."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from collections import deque
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import socket
from threading import Lock
from urllib.parse import unquote


HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#0b1020">
  <title>Code Redd | Incident Command</title>
  <style>
    :root{color-scheme:dark;--bg:#0b1020;--panel:#111a2c;--panel2:#151f33;--line:#263550;--ink:#f2f6ff;--muted:#9aabc4;--blue:#75a9ff;--cyan:#61e1d2;--amber:#ffc66d;--red:#ff7888;--green:#69deb0;font:14px/1.5 Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;background:var(--bg);color:var(--ink)}
    *{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 8% -10%,#1d3151 0,transparent 34%),radial-gradient(ellipse at 100% 20%,#162442 0,transparent 28%),var(--bg);min-height:100vh}button{font:inherit}a{color:inherit}.shell{max-width:1440px;margin:auto;padding:24px clamp(16px,3vw,42px) 56px}.topbar{display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid #ffffff12;padding:0 0 18px;margin-bottom:28px}.brand{display:flex;align-items:center;gap:12px;text-decoration:none}.brand-mark{display:grid;place-items:center;width:40px;height:40px;border-radius:13px;background:linear-gradient(145deg,#69e3d2,#4985ff);color:#071122;font-weight:900;letter-spacing:-1px;box-shadow:0 8px 28px #54b3e444}.brand-name{font-weight:800;letter-spacing:.15em;font-size:12px}.brand-sub{color:var(--muted);font-size:11px;letter-spacing:.08em}.top-actions{display:flex;align-items:center;gap:9px;flex-wrap:wrap}.pill,.chip{display:inline-flex;align-items:center;gap:7px;border:1px solid var(--line);border-radius:99px;padding:6px 11px;font-size:11px;font-weight:750;letter-spacing:.07em;text-transform:uppercase}.pill.live{color:var(--green);border-color:#2d705a;background:#10291f}.pill.demo{color:var(--amber);border-color:#705a32;background:#2d2414}.dot{width:7px;height:7px;border-radius:50%;background:currentColor;box-shadow:0 0 12px currentColor}.hero{display:flex;align-items:flex-end;justify-content:space-between;gap:24px;margin:0 0 25px}.eyebrow,.section-label{font-size:10px;font-weight:800;letter-spacing:.16em;text-transform:uppercase;color:var(--cyan)}h1{font-size:clamp(32px,4vw,48px);line-height:1.06;letter-spacing:-.045em;margin:8px 0 11px}.hero p{max-width:690px;color:var(--muted);margin:0}.hero-side{min-width:255px;background:linear-gradient(140deg,#172d3b,#152033);border:1px solid #33606b;border-radius:16px;padding:15px 17px;box-shadow:0 12px 36px #0003}.hero-side strong{display:block;font-size:13px}.hero-side small{display:block;color:var(--muted);margin-top:5px;overflow-wrap:anywhere}.hero-side .docker-label{color:var(--cyan);font-size:10px;letter-spacing:.13em;font-weight:850;margin-bottom:6px}.panel{background:linear-gradient(145deg,#121c2e,#101827);border:1px solid var(--line);border-radius:17px;box-shadow:0 16px 42px #0002}.runtime{padding:18px 20px;margin-bottom:17px}.section-head{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:14px}.section-head h2,.section-head h3{font-size:13px;margin:0;letter-spacing:.02em}.section-head small{color:var(--muted)}.runtime-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}.runtime-card{border:1px solid #263550;background:#0c1423;border-radius:12px;padding:13px 14px;min-width:0}.runtime-card .k{font-size:10px;color:var(--muted);text-transform:uppercase;letter-spacing:.12em}.runtime-card strong{display:block;margin:5px 0 3px;font-size:13px;overflow-wrap:anywhere}.runtime-card small{display:block;color:var(--muted);font-size:11px;overflow-wrap:anywhere}.flow{padding:18px 20px;margin-bottom:18px}.flowline{display:grid;grid-template-columns:repeat(5,1fr);gap:8px}.flowstep{position:relative;display:flex;align-items:center;gap:10px;min-width:0}.flowstep:not(:last-child):after{content:"";height:1px;background:#334563;flex:1;margin-right:4px}.flowicon{width:31px;height:31px;display:grid;place-items:center;flex:0 0 31px;border-radius:10px;background:#142b35;color:var(--cyan);font-weight:900;border:1px solid #2e5f68}.flowtext{min-width:0}.flowtext b{display:block;font-size:11px;white-space:nowrap}.flowtext small{display:block;color:var(--muted);font-size:10px;white-space:nowrap}.flowstep.done .flowicon{background:#103025;color:var(--green);border-color:#2e725b}.content{display:grid;grid-template-columns:minmax(260px,.78fr) minmax(0,1.7fr);gap:17px;align-items:start}.feed,.report{padding:19px}.count{color:var(--muted);font-size:11px}.incident-list{display:flex;flex-direction:column;gap:8px;max-height:445px;overflow:auto}.incident-row{width:100%;text-align:left;color:var(--ink);background:#0b1423;border:1px solid #24334d;border-radius:12px;padding:12px;cursor:pointer;transition:.16s}.incident-row:hover,.incident-row.selected{border-color:#608de0;background:#14213a;transform:translateY(-1px)}.incident-row-top{display:flex;justify-content:space-between;gap:8px;align-items:center}.incident-row strong{font-size:12px}.incident-row p{font-size:12px;font-weight:700;margin:8px 0 3px}.incident-row small{color:var(--muted);font-size:10px}.state{font-size:9px;text-transform:uppercase;letter-spacing:.1em;border-radius:99px;padding:4px 7px;background:#173a2c;color:var(--green);white-space:nowrap}.state.resolved{background:#252f40;color:#bdc8d8}.state.pending{background:#352b18;color:var(--amber)}.empty{border:1px dashed #34425a;border-radius:13px;padding:22px;color:var(--muted);font-size:12px}.actions{border-top:1px solid var(--line);margin-top:18px;padding-top:16px}.actions p{color:var(--muted);font-size:11px;margin:6px 0 12px}.button-grid{display:grid;grid-template-columns:1fr 1fr;gap:7px}.btn{border:1px solid #365383;background:#1a3155;color:#eaf1ff;border-radius:9px;padding:9px 10px;text-align:left;cursor:pointer;font-weight:700;font-size:11px}.btn:hover{background:#234376}.btn.warn{border-color:#725637;background:#332719}.btn.danger{border-color:#70404b;background:#321d28}.btn.secondary{border-color:#3b485d;background:#202a3a}.sim-tag{font-size:9px;color:var(--amber);letter-spacing:.1em;font-weight:800}.report-head{display:flex;justify-content:space-between;align-items:flex-start;gap:14px;border-bottom:1px solid var(--line);padding-bottom:16px}.report-head h2{font-size:18px;letter-spacing:-.02em;margin:6px 0 4px}.report-head p{margin:0;color:var(--muted);font-size:11px}.report-tools{display:flex;gap:7px;flex-wrap:wrap;justify-content:flex-end}.download{border:1px solid #3a557e;background:#1a3155;color:#eef4ff;border-radius:9px;padding:8px 10px;font-size:10px;font-weight:800;cursor:pointer}.download:hover{background:#244476}.report-id{font:700 10px ui-monospace,monospace;color:var(--cyan);letter-spacing:.08em}.report-stats{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:14px 0}.stat{background:#0b1423;border:1px solid #24334d;border-radius:11px;padding:10px 11px;min-width:0}.stat small{display:block;color:var(--muted);font-size:9px;text-transform:uppercase;letter-spacing:.1em}.stat strong{display:block;margin-top:5px;font-size:12px;overflow-wrap:anywhere}.details-grid{display:grid;grid-template-columns:1fr 1fr;gap:9px;margin:12px 0}.detail-card{border:1px solid #273751;border-radius:12px;background:#0c1525;padding:13px}.detail-card h3{font-size:10px;text-transform:uppercase;letter-spacing:.12em;margin:0 0 8px;color:var(--muted)}.detail-card p{margin:0;font-size:12px;overflow-wrap:anywhere}.detail-card.verified{border-color:#255c59;background:#0d2428}.detail-card.verified h3{color:var(--cyan)}.detail-card.hypothesis{border-color:#66502f;background:#241e15}.detail-card.hypothesis h3{color:var(--amber)}.resource-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.resource{padding:9px 10px;background:#0b1423;border:1px solid #24334d;border-radius:9px;min-width:0}.resource small{display:block;color:var(--muted);font-size:9px;text-transform:uppercase;letter-spacing:.08em}.resource b{display:block;font-size:11px;margin-top:4px;overflow-wrap:anywhere}.hashbox{margin-top:10px;padding:11px 12px;background:#0a1220;border:1px solid #24334d;border-radius:10px}.hashbox small{display:block;color:var(--muted);font-size:9px;text-transform:uppercase;letter-spacing:.1em}.hashbox code{display:block;color:#adc9ff;margin-top:5px;font-size:10px;overflow-wrap:anywhere}.provenance{margin-top:11px;border:1px solid #254655;background:#0d1d29;border-radius:11px;padding:11px 12px;display:flex;justify-content:space-between;gap:12px;align-items:center}.provenance strong{display:block;font-size:11px;color:#c9fff6}.provenance small{color:var(--muted);font-size:10px}.provenance .pill{font-size:9px;color:var(--cyan);border-color:#2c5b63;white-space:nowrap}.raw{margin-top:11px;border-top:1px solid var(--line);padding-top:10px}.raw summary{cursor:pointer;color:#bdcce2;font-size:11px;font-weight:700}.raw pre{max-height:280px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;color:#b6cae7;background:#09111f;border:1px solid #202f47;border-radius:10px;padding:12px;font-size:10px}.events{margin-top:16px;padding-top:13px;border-top:1px solid var(--line)}.event-list{display:flex;flex-direction:column;gap:6px}.event-row{display:flex;gap:9px;border:1px solid #293951;border-radius:9px;padding:8px 10px;background:#0b1423}.event-row b{font-size:10px}.event-row small{display:block;color:var(--muted);font-size:9px}.event-icon{color:var(--amber)}.footnote{color:var(--muted);font-size:10px;margin:14px 0 0}.toast{position:fixed;bottom:20px;right:20px;max-width:360px;background:#172c37;border:1px solid #3c746c;color:#d7fff7;padding:12px 15px;border-radius:11px;box-shadow:0 10px 35px #0008;opacity:0;transform:translateY(8px);transition:.2s;pointer-events:none}.toast.show{opacity:1;transform:none}.loading{color:var(--muted);font-size:11px}.disabled{opacity:.55;pointer-events:none}
    .guide{padding:18px 20px;margin-bottom:18px;border-color:#355570}.guide-opening{display:flex;gap:12px;align-items:baseline;border:1px solid #2e5e67;background:#0d2228;border-radius:10px;padding:10px 12px;margin-bottom:12px}.guide-opening small{color:var(--cyan);font-size:9px;font-weight:850;letter-spacing:.12em;white-space:nowrap}.guide-opening strong{font-size:12px}.guide-layout{display:grid;grid-template-columns:minmax(230px,.8fr) minmax(0,1.7fr);gap:12px}.guide-steps{display:flex;flex-direction:column;gap:6px}.guide-step{display:flex;align-items:center;gap:9px;background:#0b1423;border:1px solid #24334d;border-radius:10px;padding:9px 11px;color:var(--muted);font-size:11px}.guide-step.active{border-color:#4d8b9b;background:#102532;color:var(--ink)}.guide-step.done{color:#9fe6c9;border-color:#28523f}.guide-step .step-num{display:grid;place-items:center;width:22px;height:22px;border-radius:7px;background:#1d2b40;font-size:10px;font-weight:800}.guide-card{background:#0d1727;border:1px solid #2a3c57;border-radius:12px;padding:15px 16px;min-height:200px}.guide-card .guide-eyebrow{color:var(--cyan);font-size:9px;font-weight:850;letter-spacing:.15em;text-transform:uppercase}.guide-card h3{margin:6px 0 10px;font-size:16px}.guide-card blockquote{margin:5px 0 13px;padding:10px 12px;border-left:3px solid var(--cyan);background:#11232b;color:#e1fff7;border-radius:0 8px 8px 0;font-size:13px}.guide-card .say-label,.guide-card .do-label{font-size:9px;text-transform:uppercase;letter-spacing:.12em;color:var(--muted);font-weight:800}.guide-command{display:flex;align-items:center;justify-content:space-between;gap:10px;background:#080f1b;border:1px solid #25344a;border-radius:8px;padding:8px 10px;margin-top:5px}.guide-command code{font-size:10px;overflow-wrap:anywhere;color:#c4d7ff}.guide-command button{background:#1b3150;color:white;border:1px solid #36547d;border-radius:7px;padding:6px 9px;font-size:10px;font-weight:750;cursor:pointer;flex:0 0 auto}.guide-rules{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}.guide-rule{font-size:10px;border-radius:99px;padding:5px 9px;border:1px solid #2b4654;background:#10232a;color:#bff9ef}.guide-rule.hypothesis{border-color:#65512f;background:#292216;color:#ffe0a5}.guide-rule.simulated{border-color:#67404b;background:#2b1b24;color:#ffc1ca}.btn:disabled{opacity:.4;cursor:not-allowed;filter:saturate(.4)}
    @media(max-width:1000px){.runtime-grid{grid-template-columns:1fr 1fr}.content{grid-template-columns:1fr}.incident-list{max-height:260px}.hero{align-items:flex-start;flex-direction:column}.hero-side{width:100%}.guide-layout{grid-template-columns:1fr 1.4fr}}
    @media(max-width:650px){.shell{padding:16px 12px 38px}.topbar{align-items:flex-start;gap:12px}.top-actions{justify-content:flex-end}.brand-sub{display:none}.runtime-grid{grid-template-columns:1fr 1fr}.flowline{grid-template-columns:1fr;gap:10px}.flowstep:not(:last-child):after{display:none}.report-stats{grid-template-columns:1fr 1fr}.details-grid{grid-template-columns:1fr}.resource-grid{grid-template-columns:1fr 1fr}.report-head{flex-direction:column}.report-tools{justify-content:flex-start}.provenance{align-items:flex-start;flex-direction:column}.guide-layout{grid-template-columns:1fr}.guide-command{align-items:flex-start;flex-direction:column}}
    .system-grid{grid-template-columns:repeat(4,minmax(0,1fr))}.runtime-card .health-state{display:inline-flex;align-items:center;gap:6px;margin-top:9px;padding:3px 7px;border-radius:99px;font-size:9px;font-weight:850;letter-spacing:.08em;text-transform:uppercase}.health-state:before{content:"";width:6px;height:6px;border-radius:50%;background:currentColor}.runtime-card.healthy{border-color:#285640}.runtime-card.healthy .health-state{background:#123324;color:var(--green)}.runtime-card.degraded{border-color:#705a32}.runtime-card.degraded .health-state{background:#302719;color:var(--amber)}.runtime-card.degraded .health-state:before{background:var(--amber)}.runtime-card.starting,.runtime-card.unknown,.runtime-card.missing{border-color:#44516a}.runtime-card.starting .health-state,.runtime-card.unknown .health-state{background:#202a3b;color:#c1cee2}.runtime-card.missing .health-state{background:#351e28;color:var(--red)}
    .flowline{grid-template-columns:repeat(7,minmax(0,1fr));gap:6px}.flowstep{align-items:flex-start;padding:3px 0}.flowstep:not(:last-child):after{margin-top:15px;min-width:8px}.flowstep .flowtext b{white-space:normal}.flowstep .flowtext small{white-space:normal}.flowstep.waiting .flowicon{background:#182233;color:#9aabc4;border-color:#35425a}.flowstep.active .flowicon{background:#352b18;color:var(--amber);border-color:#806335;animation:flow-pulse 1.5s ease-in-out infinite}.flowstep.done .flowicon{background:#103025;color:var(--green);border-color:#2e725b}.flow-caption{max-width:55%;text-align:right}.process-panel{padding:18px 20px;margin-bottom:18px}.process-banner{border:1px solid #2e465a;background:#0d1d29;border-radius:11px;padding:11px 13px;margin-bottom:12px;color:#d5e7ff;font-size:12px}.process-banner strong{color:var(--cyan)}.process-list{display:grid;gap:7px}.process-item{display:grid;grid-template-columns:100px minmax(0,1fr) auto;gap:10px;align-items:center;border:1px solid #293951;border-radius:10px;padding:10px 12px;background:#0b1423}.process-item.done{border-color:#28523f}.process-item.pending{border-style:dashed;color:var(--muted)}.process-time{font:10px ui-monospace,monospace;color:var(--muted)}.process-copy b{display:block;font-size:11px}.process-copy small{display:block;color:var(--muted);font-size:10px;margin-top:2px;overflow-wrap:anywhere}.process-source{font-size:9px;text-transform:uppercase;letter-spacing:.08em;font-weight:800;color:var(--cyan);white-space:nowrap}.process-item.simulated{border-color:#67404b;background:#211922}.process-item.simulated .process-source{color:var(--amber)}.process-item.pending .process-source{color:var(--muted)}
    .process-item.hypothesis{border-color:#66502f;background:#241e15}.process-item.hypothesis .process-source{color:var(--amber)}
    @keyframes flow-pulse{50%{box-shadow:0 0 0 5px #ffc66d22}}
    @media(max-width:1100px){.flowline{grid-template-columns:repeat(4,minmax(0,1fr))}.system-grid{grid-template-columns:repeat(3,minmax(0,1fr))}}
    @media(max-width:650px){.system-grid{grid-template-columns:1fr 1fr}.flowline{grid-template-columns:1fr 1fr}.flowstep:not(:last-child):after{display:none}.process-item{grid-template-columns:1fr;gap:4px}.process-source{white-space:normal}.flow-caption{max-width:100%}}
  </style>
</head>
<body>
  <main class="shell">
    <nav class="topbar">
      <a class="brand" href="/" aria-label="Code Redd home"><span class="brand-mark">CR</span><span><span class="brand-name">CODE REDD</span><br><span class="brand-sub">PLATFORM OBSERVABILITY</span></span></a>
      <div class="top-actions"><span id="feed-status" class="pill live"><i class="dot"></i> LIVE WEBHOOK</span><span class="pill demo">DEMO · HUMAN CONTROL</span></div>
    </nav>
    <section class="hero">
      <div><div class="eyebrow">LIVE DEMO DASHBOARD</div><h1>Watch the incident move</h1><p>See which parts of the demo are healthy, then follow the simulated fault through live telemetry, the alert, the Docker report, and recovery.</p></div>
      <aside class="hero-side"><div class="docker-label">● REPORT ENGINE · DOCKER CONTAINER</div><strong id="runtime-name">code-redd-investigator</strong><small id="runtime-image">Loading image and runtime details…</small></aside>
    </section>
    <section class="panel runtime">
      <div class="section-head"><h2>System health · live checks</h2><small id="platform-updated">Waiting for Kubernetes status…</small></div>
      <div id="runtime-grid" class="runtime-grid system-grid">
        <div class="runtime-card unknown"><span class="k">Investigator</span><strong>Checking…</strong><small>Docker report service</small><span class="health-state">Connecting</span></div>
        <div class="runtime-card unknown"><span class="k">kind cluster</span><strong>Checking…</strong><small>Control plane and workers</small><span class="health-state">Connecting</span></div>
        <div class="runtime-card unknown"><span class="k">Demo app</span><strong>Checking…</strong><small>Frontend, checkout, payment</small><span class="health-state">Connecting</span></div>
        <div class="runtime-card unknown"><span class="k">Telemetry</span><strong>Checking…</strong><small>Collector and metric sources</small><span class="health-state">Connecting</span></div>
        <div class="runtime-card unknown"><span class="k">Prometheus</span><strong>Checking…</strong><small>Alert rules</small><span class="health-state">Connecting</span></div>
        <div class="runtime-card unknown"><span class="k">Alertmanager</span><strong>Checking…</strong><small>Webhook delivery</small><span class="health-state">Connecting</span></div>
        <div class="runtime-card unknown"><span class="k">Chaos Mesh</span><strong>Checking…</strong><small>Fault injection controller</small><span class="health-state">Connecting</span></div>
      </div>
    </section>
    <section class="panel flow">
      <div class="section-head"><h2>Incident path · steps light up as they happen</h2><small id="flow-caption" class="flow-caption">Waiting for a scenario</small></div>
      <div id="flowline" class="flowline">
        <div class="flowstep waiting"><span class="flowicon">01</span><span class="flowtext"><b>Docker + kind</b><small>demo system</small></span></div>
        <div class="flowstep waiting"><span class="flowicon">02</span><span class="flowtext"><b>Chaos Mesh</b><small>fault injected</small></span></div>
        <div class="flowstep waiting"><span class="flowicon">03</span><span class="flowtext"><b>Telemetry</b><small>traces / metrics</small></span></div>
        <div class="flowstep waiting"><span class="flowicon">04</span><span class="flowtext"><b>Prometheus</b><small>rule matched</small></span></div>
        <div class="flowstep waiting"><span class="flowicon">05</span><span class="flowtext"><b>Alertmanager</b><small>webhook sent</small></span></div>
        <div class="flowstep waiting"><span class="flowicon">06</span><span class="flowtext"><b>Investigator</b><small>report built</small></span></div>
        <div class="flowstep waiting"><span class="flowicon">07</span><span class="flowtext"><b>Recovery</b><small>reset complete</small></span></div>
      </div>
    </section>
    <section class="panel process-panel">
      <div class="section-head"><h2>Live process · what each component did</h2><small id="process-updated">Waiting for an injected fault</small></div>
      <div id="process-banner" class="process-banner">The demo is ready. Run <b>python .\scripts\inject.py S14</b> and this timeline will update as the alert travels through the system.</div>
      <div id="process-list" class="process-list"><div class="empty">No incident steps yet. Live Kubernetes health is shown above.</div></div>
    </section>
    <section class="panel guide">
      <div class="section-head"><h2>Presenter guide · follow the next step</h2><small id="guide-progress">Loading demo steps…</small></div>
      <div class="guide-opening"><small>SAY THIS FIRST</small><strong>“This shop and its incident-report service are running in Docker.”</strong></div>
      <div class="guide-layout">
        <div id="guide-steps" class="guide-steps"></div>
        <div class="guide-card"><div id="guide-eyebrow" class="guide-eyebrow">YOUR NEXT STEP</div><h3 id="guide-title">Start with Docker</h3><div class="say-label">SAY</div><blockquote id="guide-say">Our shop and report service are running in Docker.</blockquote><div id="guide-do-wrap"><div class="do-label">DO</div><div class="guide-command"><code id="guide-command">python .\scripts\inject.py S14</code><button id="copy-command">Copy command</button></div></div></div>
      </div>
      <div class="guide-rules"><span class="guide-rule">VERIFIED · alert received from Prometheus</span><span class="guide-rule hypothesis">HYPOTHESIS · possible cause, not proven</span><span class="guide-rule simulated">SIMULATED · buttons do not call Gemini or change Kubernetes</span></div>
    </section>
    <div class="content">
      <aside class="panel feed">
        <div class="section-head"><h2>Incident timeline</h2><span id="incident-count" class="count">0 reports</span></div>
        <div id="incident-list" class="incident-list"><div class="empty">Waiting for Alertmanager. Inject S14 to create the live recording incident.</div></div>
        <div class="actions">
          <div class="section-head"><h3>Demo interactions <span class="sim-tag">SIMULATED</span></h3></div>
          <p>Unlock after the live alert appears. Each button is a presentation example only.</p>
          <div class="button-grid">
            <button class="btn" data-event="blindspot" disabled>01 · Blind-spot escalation</button>
            <button class="btn warn" data-event="429" disabled>02 · Handled 429 retry</button>
            <button class="btn danger" data-event="block" disabled>03 · Block unsafe action</button>
            <button class="btn secondary" data-event="approve" disabled>04 · Approve demo action</button>
          </div>
        </div>
      </aside>
      <section class="panel report" aria-live="polite">
        <div id="report-root"><div class="empty">Select a live incident to open its report. When an alert arrives, the report will include its evidence ID, SHA-256, source labels, timestamps, and verified/correlated claims.</div></div>
        <div class="events"><div class="section-head"><h3>Role 3–4 interaction log</h3><small>demo events stay separate from live alerts</small></div><div id="event-list" class="event-list"><span class="loading">No demo interactions yet.</span></div></div>
        <p class="footnote">Verified means the alert arrived in the webhook payload. Correlated is a deterministic hint, not a proven cause. The UI never reports a simulated action as a live cluster change.</p>
      </section>
    </div>
  </main>
  <div id="toast" class="toast" role="status"></div>
  <script>
    let currentData={incidents:[],events:[]}, selectedId=null, platform=null, refreshBusy=false;
    const $=id=>document.getElementById(id);
    const esc=value=>String(value??'').replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
    const fmt=value=>{if(!value)return 'Not included in alert';const date=new Date(value);return Number.isNaN(date.getTime())?String(value):date.toLocaleString()};
    const val=(value,fallback='Not included in alert')=>value===undefined||value===null||value===''?fallback:value;
    function toast(text){const t=$('toast');t.textContent=text;t.classList.add('show');setTimeout(()=>t.classList.remove('show'),2600)}
    async function loadPlatform(){try{const r=await fetch('/platform',{cache:'no-store'});if(!r.ok)throw Error('platform unavailable');platform=await r.json();renderPlatform();renderFlow();renderGuide()}catch(e){$('platform-updated').textContent='Platform details unavailable'} }
    function renderPlatform(){if(!platform)return;const p=platform,s=p.system||{},components=s.components||{};$('runtime-name').textContent=p.runtime.container_name||'code-redd-investigator';$('runtime-image').textContent=`${p.runtime.image} · container ${p.runtime.hostname}`;$('platform-updated').textContent=s.checked_at?`Kubernetes checked ${new Date(s.checked_at).toLocaleTimeString()} · every 5 sec`:s.error?`Kubernetes check unavailable · ${esc(s.error)}`:'Waiting for the live Kubernetes checker…';
      const stateNames={healthy:'RUNNING',degraded:'DEGRADED',starting:'STARTING',missing:'NOT FOUND',unknown:'CHECKING'};
      const card=(label,value,detail,state)=>`<article class="runtime-card ${esc(state)}"><span class="k">${esc(label)}</span><strong>${esc(value)}</strong><small>${esc(detail)}</small><span class="health-state">${stateNames[state]||'CHECKING'}</span></article>`;
      const group=(key,label,defaultDetail)=>{const c=components[key]||{};return card(label,c.total?`${c.ready}/${c.total} ready`:c.state==='missing'?'Not found':'Checking…',c.detail||defaultDetail,c.state||'unknown')};
      const cluster=s.cluster||{},nodes=Array.isArray(cluster.nodes)?cluster.nodes:[],nodeNames=nodes.map(n=>`${n.name}: ${n.ready?'Ready':'Not Ready'}`).join(' · '),clusterState=cluster.total?(cluster.ready===cluster.total?'healthy':cluster.ready?'degraded':'starting'):'unknown';
      const workloads=s.workloads||{},workloadState=workloads.total?(workloads.ready===workloads.total?'healthy':workloads.ready?'degraded':'starting'):'unknown';
      $('runtime-grid').innerHTML=card('Docker · investigator',p.runtime.container_name,`${p.runtime.engine} · ${p.runtime.image} · cap ${p.runtime.resource_cap}`,'healthy')+card('kind cluster',`${cluster.ready||0}/${cluster.total||0} nodes Ready`,nodeNames||'Waiting for kubectl status snapshot',clusterState)+card('Demo app',`${workloads.ready||0}/${workloads.total||0} pods Ready`,'All pods in the default namespace',workloadState)+group('storefront','Storefront + checkout + payment','Frontend and critical service pods')+group('telemetry','Telemetry sources','Collector agents and kube-state-metrics')+group('prometheus','Prometheus','Alert rules and telemetry queries')+group('alertmanager','Alertmanager','Alert grouping and webhook delivery')+group('chaos_mesh','Chaos Mesh','Fault injection controllers and agents');
    }
    function renderList(){const root=$('incident-list'),items=[...currentData.incidents].sort((a,b)=>(b.created_at||'').localeCompare(a.created_at||''));$('incident-count').textContent=`${items.length} report${items.length===1?'':'s'}`;if(!items.length){root.innerHTML='<div class="empty">No live reports yet.<br><br>Run <b>python .\\scripts\\inject.py S14</b> in the repo to inject the demo fault. The page refreshes automatically when Alertmanager posts the alert.</div>';return}
      root.innerHTML=items.map(i=>`<button class="incident-row ${i.id===selectedId?'selected':''}" data-id="${esc(i.id)}"><span class="incident-row-top"><strong>${esc(i.id)} · ${esc(i.evidence_id)}</strong><span class="state ${i.status==='resolved'?'resolved':''}">${esc(i.status||'unknown')}</span></span><p>${esc(i.title||i.alertname)}</p><small>${esc(i.service||i.container||i.resource?.deployment||'demo cluster')} · ${esc(fmt(i.created_at))}</small></button>`).join('');root.querySelectorAll('[data-id]').forEach(b=>b.addEventListener('click',()=>{selectedId=b.dataset.id;renderList();renderReport()}));
    }
    function renderReport(){if(currentData.scenario&&!currentScenarioReport()){$('report-root').innerHTML='<div class="empty">Waiting for this fault’s real alert. The demo interaction buttons stay locked until it arrives.</div>';return}const i=currentScenarioReport()||currentData.incidents.find(x=>x.id===selectedId)||currentData.incidents[0];if(!i){$('report-root').innerHTML='<div class="empty">The report appears here as soon as a real webhook alert arrives.</div>';return}selectedId=i.id;const r=i.resource||{},raw=i.raw_evidence||{},signal=i.signal_source||'Prometheus alert',s=i.scenario_context;
      const scenarioHtml=s?`<div class="detail-card scenario-box"><h3>Fault context · Chaos Mesh injection</h3><p><b>${esc(s.id)} · ${esc(s.title)}</b> <span class="state ${s.status==='recovered'?'resolved':'pending'}">${esc(s.status)}</span></p><p style="margin-top:8px">${esc(s.fault_type)} · namespace <b>${esc(s.namespace)}</b> · target <b>${esc(s.target)}</b></p><p style="margin-top:6px;color:var(--muted)">Target pod(s): ${esc((s.target_pods||[]).join(', ')||'No target pod name was returned by kubectl')}</p><p style="margin-top:6px;color:var(--muted)">Injected ${esc(fmt(s.injected_at))}${s.recovered_at?` · recovered ${esc(fmt(s.recovered_at))}`:''} · expected signal ${esc(s.expected_alert||'not specified')}</p></div>`:'<div class="empty">No Chaos Mesh scenario metadata was attached. This report came from a direct alert without a recorded inject.py action.</div>';
      $('report-root').innerHTML=`<div class="report-head"><div><span class="report-id">REPORT ${esc(i.id)} · EVIDENCE ${esc(i.evidence_id)}</span><h2>${esc(i.title||i.alertname||'Incident report')}</h2><p>${esc(i.alertname)} · ${esc(i.status)} · first received ${esc(fmt(i.created_at))}</p></div><div class="report-tools"><button id="download-report" class="download">↓ Download report JSON</button></div></div>
      <div class="report-stats"><div class="stat"><small>Alert severity</small><strong>${esc(val(i.severity,'Unspecified'))}</strong></div><div class="stat"><small>Telemetry source</small><strong>${esc(signal)}</strong></div><div class="stat"><small>Alert started</small><strong>${esc(fmt(i.starts_at))}</strong></div><div class="stat"><small>Last webhook update</small><strong>${esc(fmt(i.last_seen_at))}</strong></div></div>
      <div class="section-head"><h3>Fault context &amp; target</h3><small>Recorded by inject.py and attached to this report.</small></div>${scenarioHtml}
      <div class="details-grid"><article class="detail-card verified"><h3>✓ Verified signal · received from Alertmanager</h3><p>${esc(i.verified||'The alert was received from Prometheus through Alertmanager.')}</p><p style="margin-top:8px;color:var(--muted)">${esc(val(i.description,'No alert description was included.'))}</p></article><article class="detail-card hypothesis"><h3>◇ Correlated hint · not yet proven</h3><p>${esc(i.correlated||'No rule-based hint is available for this alert.')}</p><p style="margin-top:8px;color:var(--muted)">Confidence is not scored in this simplified demo.</p></article></div>
      <div class="section-head"><h3>Resource &amp; runtime details</h3><small>Values below come from alert labels; absent labels stay explicit.</small></div>
      <div class="resource-grid"><div class="resource"><small>Namespace</small><b>${esc(val(r.namespace))}</b></div><div class="resource"><small>Service / workload</small><b>${esc(val(r.service||i.service))}</b></div><div class="resource"><small>Deployment</small><b>${esc(val(r.deployment))}</b></div><div class="resource"><small>Pod</small><b>${esc(val(r.pod))}</b></div><div class="resource"><small>Container</small><b>${esc(val(r.container||i.container))}</b></div><div class="resource"><small>Node</small><b>${esc(val(r.node))}</b></div></div>
      <div class="hashbox"><small>SHA-256 · verified webhook evidence</small><code>${esc(i.evidence_sha256)}</code></div>
      <div class="provenance"><div><strong>Report created inside Docker</strong><small>Alertmanager POST /alerts → ${esc(platform?.runtime.container_name||'code-redd-investigator')} → report ${esc(i.id)}. The report is built from this received payload.</small></div><span class="pill">${esc(platform?.runtime.image||'Docker image')}</span></div>
      <details class="raw"><summary>Open exact alert payload and evidence labels</summary><pre>${esc(JSON.stringify(raw,null,2))}</pre></details>`;
      $('download-report').addEventListener('click',downloadReport);
    }
    function renderEvents(){const root=$('event-list'),items=[...currentData.events].sort((a,b)=>(b.created_at||'').localeCompare(a.created_at||''));if(!items.length){root.innerHTML='<span class="loading">No demo interactions yet.</span>';return}root.innerHTML=items.map(e=>`<div class="event-row"><span class="event-icon">●</span><span><b>${esc(e.title)}</b><small>${esc(e.detail)} · ${esc(fmt(e.created_at))}</small></span></div>`).join('')}
    function currentScenarioReport(){const s=currentData.scenario;if(!s)return null;return currentData.incidents.find(i=>{const start=new Date(i.starts_at).getTime(),injected=new Date(s.injected_at).getTime();return i.scenario_id===s.id&&i.alertname===s.expected_alert&&(!s.injected_at||start>=injected-30000)})||null}
    function renderGuide(){const s=currentData.scenario,report=currentScenarioReport(),events=currentData.events.filter(e=>!s||e.scenario_id===s.id),shown=new Set(events.map(e=>e.kind));const required=['blindspot','429','block','approve'];const done=[Boolean(platform?.reporting?.created_inside_docker),Boolean(s),Boolean(report),required.every(kind=>shown.has(kind)),s?.status==='recovered'];let index=done.findIndex(value=>!value),complete=index===-1;if(complete)index=4;
      const names=['Show Docker is running','Inject the payment fault','Wait for the real alert','Explain the report and examples','Reset and finish'];
      const cues=[
        ['Start with the storefront','Our shop and report service are running in Docker. The boxes above show the cluster and report container.',''],
        ['Inject the payment fault','I’m going to simulate a failure in the payment pod.','python .\\scripts\\inject.py S14'],
        ['Wait for the real alert','I’ve applied the payment fault. Now I’m waiting for Prometheus to detect checkout errors and send an alert.',''],
        ['Explain fact versus clue','The alert is a measured fact. The suggested cause is only a clue. The four buttons below are examples; they do not call Gemini or change Kubernetes.',''],
        ['Reset and finish',s?.status==='recovered'?'The demo fault is reset. The report shows which payment pod was affected and that recovery completed.':'I’m restoring the demo workloads. The report will mark the fault recovered.','powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\reset.ps1']
      ];
      $('guide-progress').textContent=complete?'Demo complete':`Step ${index+1} of 5 · ${done.filter(Boolean).length} complete`;
      $('guide-steps').innerHTML=names.map((name,step)=>`<div class="guide-step ${done[step]?'done':''} ${step===index&&!complete?'active':''}"><span class="step-num">${done[step]?'✓':String(step+1).padStart(2,'0')}</span><span>${esc(name)}</span></div>`).join('');
      $('guide-eyebrow').textContent=complete?'ALL STEPS COMPLETE':'YOUR NEXT STEP';$('guide-title').textContent=complete?'Demo complete':cues[index][0];$('guide-say').textContent=cues[index][1];$('guide-command-wrap').hidden=!cues[index][2];$('guide-command').textContent=cues[index][2];$('copy-command').hidden=!cues[index][2];
      document.querySelectorAll('button[data-event]').forEach(button=>{const hasReport=Boolean(report),alreadyShown=shown.has(button.dataset.event),labels={blindspot:'Blind-spot escalation',429:'Handled 429 retry',block:'Block unsafe action',approve:'Approve demo action'};button.disabled=!hasReport||alreadyShown;button.textContent=alreadyShown?`✓ ${labels[button.dataset.event]} · shown`:`${button.dataset.event==='blindspot'?'01':button.dataset.event==='429'?'02':button.dataset.event==='block'?'03':'04'} · ${labels[button.dataset.event]}`});
    }
    function renderFlow(){const s=currentData.scenario,i=currentScenarioReport(),sys=platform?.system||{},cluster=sys.cluster||{},workloads=sys.workloads||{},systemReady=Boolean(platform&&cluster.total&&cluster.ready===cluster.total),injected=Boolean(s),detected=Boolean(i),recovered=s?.status==='recovered';const done=[systemReady,injected,detected,detected,Boolean(i?.first_webhook_received_at||i?.created_at),Boolean(i?.report_created_at||i?.created_at),recovered];const firstPending=done.findIndex(value=>!value);const titles=[['Docker + kind',systemReady?`${cluster.ready}/${cluster.total} nodes ready`:'checking cluster'],['Chaos Mesh',injected?`${s.id} · ${(s.target_pods||[]).join(', ')||s.target}`:'ready for S14'],['Telemetry',detected?i.signal_source||i.signal:'watching for signal'],['Prometheus',detected?i.alertname:`waiting for ${s?.expected_alert||'a rule match'}`],['Alertmanager',detected?'POST /alerts received':'waiting for webhook'],['Investigator',detected?`${i.id} · report in Docker`:'waiting to build report'],['Recovery',recovered?'reset confirmed':injected?'waiting for reset':'after the demo']];$('flowline').innerHTML=titles.map((entry,index)=>{const state=done[index]?'done':index===firstPending?'active':'waiting';return `<div class="flowstep ${state}"><span class="flowicon">${done[index]?'✓':String(index+1).padStart(2,'0')}</span><span class="flowtext"><b>${entry[0]}</b><small>${esc(entry[1])}</small></span></div>`}).join('');$('flow-caption').textContent=recovered?`${s.id} complete · all demo steps recorded`:detected?`${s?.id||'Alert'} · ${i.alertname} reached report ${i.id}`:injected?`${s.id} injected · live alert detection in progress`:systemReady?`${workloads.ready||0}/${workloads.total||0} demo pods ready · waiting for S14`:'Waiting for the system health check';
      const timeline=[];const add=(at,title,detail,source,kind='done')=>timeline.push({at,title,detail,source,kind});
      if(s){add(s.injected_at,'Fault injected by Chaos Mesh',`${s.id} · ${s.fault_type} · target ${s.target_pods?.join(', ')||s.target||'pod not reported'}`,'CHAOS MESH')}
      if(i){add(i.report_created_at||i.created_at,'Investigator suggested a possible cause',`${i.correlated||'No rule-based hint is available.'} This is a hypothesis, not a proven root cause.`,'HYPOTHESIS','hypothesis')}
      if(i){add(i.starts_at,`Prometheus rule fired · ${i.alertname}`,`${i.signal_source||i.signal} detected ${i.service||i.container||'a demo signal'} · ${i.description||'Alert condition matched.'}`,'PROMETHEUS');add(i.first_webhook_received_at||i.created_at,'Alertmanager delivered the alert','Webhook POST /alerts reached the investigator service.','ALERTMANAGER');add(i.report_created_at||i.created_at,`Investigator built report ${i.id}`,`Evidence ${i.evidence_id} · SHA-256 ${String(i.evidence_sha256||'').slice(0,16)}… · report created inside Docker.`,'DOCKER INVESTIGATOR')}
      for(const event of currentData.events.filter(event=>!s||event.scenario_id===s.id)){add(event.created_at,event.title,event.detail,'SIMULATED','simulated')}
      if(recovered){add(s.recovered_at,'Demo workloads recovered','Reset script removed the Chaos Mesh fault and recorded recovery.','RESET SCRIPT')}
      if(s&&!i){add(null,`Waiting for ${s.expected_alert}`,`Prometheus is watching the live telemetry. The report and simulated examples unlock when the webhook arrives.`,'WAITING','pending')}
      timeline.sort((a,b)=>(a.at?Date.parse(a.at):Number.MAX_SAFE_INTEGER)-(b.at?Date.parse(b.at):Number.MAX_SAFE_INTEGER));
      const systemState=sys.state||'checking';$('process-updated').textContent=s?`${s.id} · ${recovered?'run complete':i?'alert received':'fault active'}`:`${systemState==='healthy'?'System ready':'Checking system'} · refreshes live`;
      $('process-banner').innerHTML=!s?(systemReady?`<strong>System ready.</strong> Run <b>python .\\scripts\\inject.py S14</b> to start the demo and watch each real component report its step.`:`<strong>System checks are ${esc(systemState)}.</strong> The cards above show the latest node and workload health.`):recovered?`<strong>${esc(s.id)} finished.</strong> The reset script restored the workloads; the report preserves the pod, live alert, and recovery time.`:i?`<strong>Alert received.</strong> Prometheus matched <b>${esc(i.alertname)}</b>, Alertmanager delivered it, and the Docker investigator created <b>${esc(i.id)}</b>. The diagnosis is a clue; the buttons below are simulated examples.`:`<strong>${esc(s.id)} is active.</strong> Chaos Mesh targeted <b>${esc((s.target_pods||[]).join(', ')||s.target)}</b>. Waiting for the real <b>${esc(s.expected_alert)}</b> alert from Prometheus.`;
      $('process-list').innerHTML=timeline.length?timeline.map(item=>`<article class="process-item ${item.kind}"><span class="process-time">${item.at?esc(new Date(item.at).toLocaleTimeString()):'WAITING'}</span><span class="process-copy"><b>${esc(item.title)}</b><small>${esc(item.detail)}</small></span><span class="process-source">${esc(item.source)}</span></article>`).join(''):'<div class="empty">The component-by-component timeline appears here after you inject a fault.</div>';
    }
    async function refresh(){if(refreshBusy)return;refreshBusy=true;try{const r=await fetch('/incidents',{cache:'no-store'});if(!r.ok)throw Error('webhook feed unavailable');currentData=await r.json();const preferred=currentScenarioReport(),selected=currentData.incidents.find(i=>i.id===selectedId),staleForScenario=selected&&currentData.scenario&&selected.scenario_id===currentData.scenario.id&&new Date(selected.starts_at).getTime()<new Date(currentData.scenario.injected_at).getTime()-30000;if(!selected||staleForScenario||(!currentData.scenario&&selected.scenario_id))selectedId=preferred?.id||(currentData.scenario?null:currentData.incidents[0]?.id)||null;$('feed-status').innerHTML='<i class="dot"></i> LIVE WEBHOOK';$('feed-status').classList.add('live');$('feed-status').classList.remove('pending');renderList();renderReport();renderEvents();renderFlow();renderGuide()}catch(e){$('feed-status').textContent='WEBHOOK FEED OFFLINE';$('feed-status').classList.remove('live');$('feed-status').classList.add('pending')}finally{refreshBusy=false}}
    async function downloadReport(){const i=currentData.incidents.find(x=>x.id===selectedId);if(!i)return;try{const r=await fetch(`/report/${encodeURIComponent(i.id)}`);if(!r.ok)throw Error('report download failed');const blob=await r.blob(),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=`${i.id}-report.json`;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1500);toast('Report downloaded with Docker provenance and alert evidence.')}catch(e){toast(e.message)}}
    document.querySelectorAll('button[data-event]').forEach(button=>button.addEventListener('click',async()=>{button.classList.add('disabled');try{const r=await fetch('/demo-event',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({kind:button.dataset.event})});const d=await r.json();if(!r.ok)throw Error(d.message||'Could not record demo action');toast(`${d.message} · simulated`);await refresh()}catch(e){toast(e.message)}finally{button.classList.remove('disabled')}}));
    $('copy-command').addEventListener('click',async()=>{try{await navigator.clipboard.writeText($('guide-command').textContent);toast('Command copied. Paste it into PowerShell.')}catch(e){toast('Select and copy the command shown in this box.')}});
    loadPlatform();refresh();setInterval(refresh,2500);setInterval(loadPlatform,5000);
  </script>
</body>
</html>"""


INCIDENTS: deque[dict[str, object]] = deque(maxlen=30)
DEMO_EVENTS: deque[dict[str, object]] = deque(maxlen=30)
SCENARIO_CONTEXT: dict[str, object] | None = None
STATE_LOCK = Lock()
RESET_AT = datetime.min.replace(tzinfo=timezone.utc)
SYSTEM_SNAPSHOT: dict[str, object] = {
    "state": "checking",
    "checked_at": None,
    "cluster": {"ready": 0, "total": 0, "nodes": []},
    "components": {},
}


def platform_details() -> dict[str, object]:
    """Describe the known demo runtime without claiming missing cluster data."""
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "runtime": {
            "engine": os.environ.get("CODE_REDD_DOCKER_ENGINE", "Docker Desktop"),
            "container_name": os.environ.get("CODE_REDD_CONTAINER_NAME", "code-redd-investigator"),
            "image": os.environ.get("CODE_REDD_IMAGE", "code-redd/investigator:demo"),
            "hostname": socket.gethostname(),
            "kind": os.environ.get("CODE_REDD_RUNTIME", "host process"),
            "port": int(os.environ.get("PORT", "9000")),
            "resource_cap": os.environ.get("CODE_REDD_RESOURCE_CAP", "10 GB RAM · 6 CPU"),
        },
        "cluster": {
            "name": os.environ.get("CODE_REDD_CLUSTER", "code-redd"),
            "distribution": "kind",
            "nodes": [
                {"name": "code-redd-control-plane", "role": "control plane"},
                {"name": "code-redd-worker", "role": "worker"},
                {"name": "code-redd-worker2", "role": "worker"},
            ],
        },
        "otel": {
            "chart_version": os.environ.get("CODE_REDD_OTEL_CHART_VERSION", "0.42.6"),
            "collector": "OpenTelemetry Collector with spanmetrics",
            "metrics": ["Prometheus", "kube-state-metrics", "cAdvisor"],
            "alert_delivery": "Alertmanager POST /alerts",
        },
        "reporting": {
            "created_by": "code-redd-investigator",
            "created_inside_docker": os.environ.get("CODE_REDD_RUNTIME", "host process") == "docker",
            "evidence_source": "Received Alertmanager webhook payload",
            "report_format": "JSON",
        },
        "system": json.loads(json.dumps(SYSTEM_SNAPSHOT)),
    }


def is_current_scenario_alert(alertname: str, starts_at: object, scenario: dict[str, object]) -> bool:
    if alertname != scenario.get("expected_alert") or not isinstance(starts_at, str):
        return False
    try:
        alert_started = datetime.fromisoformat(starts_at.replace("Z", "+00:00"))
        scenario_started = datetime.fromisoformat(str(scenario["injected_at"]).replace("Z", "+00:00"))
    except (KeyError, ValueError):
        return False
    return alert_started >= scenario_started - timedelta(seconds=30)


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
            runtime = platform_details()
            self._send_json(200, {
                "ok": True,
                "service": "code-redd-demo-investigator",
                "runtime": runtime["runtime"],
            })
            return
        if self.path == "/incidents":
            with STATE_LOCK:
                value = {
                    "incidents": list(INCIDENTS),
                    "events": list(DEMO_EVENTS),
                    "scenario": SCENARIO_CONTEXT.copy() if SCENARIO_CONTEXT else None,
                }
            self._send_json(200, value)
            return
        if self.path == "/platform":
            self._send_json(200, platform_details())
            return
        if self.path.startswith("/report/"):
            report_id = unquote(self.path.removeprefix("/report/").split("?", 1)[0])
            with STATE_LOCK:
                incident = next((item.copy() for item in INCIDENTS if item.get("id") == report_id), None)
            if incident is None:
                self.send_error(404, "Incident report not found")
                return
            self._send_json(200, {
                "report_id": report_id,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "provenance": platform_details(),
                "scenario": incident.get("scenario_context"),
                "source_chain": [
                    "Docker Desktop runs the kind cluster node containers.",
                    "OpenTelemetry and Prometheus evaluate the live telemetry signal.",
                    "Alertmanager sends this report's source payload to POST /alerts.",
                    "The code-redd-investigator container builds and serves this JSON report.",
                ],
                "incident": incident,
            })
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
            global RESET_AT, SCENARIO_CONTEXT
            with STATE_LOCK:
                INCIDENTS.clear()
                DEMO_EVENTS.clear()
                SCENARIO_CONTEXT = None
                RESET_AT = datetime.now(timezone.utc)
            self._send_json(200, {"status": "cleared"})
            return
        if self.path == "/demo/recovered":
            with STATE_LOCK:
                if SCENARIO_CONTEXT:
                    SCENARIO_CONTEXT["status"] = "recovered"
                    SCENARIO_CONTEXT["recovered_at"] = datetime.now(timezone.utc).isoformat()
                    for incident in INCIDENTS:
                        if incident.get("scenario_id") == SCENARIO_CONTEXT.get("id"):
                            incident["scenario_context"] = SCENARIO_CONTEXT.copy()
            self._send_json(200, {"status": "recovered" if SCENARIO_CONTEXT else "no_scenario"})
            return
        if self.path not in {"/alerts", "/demo-event", "/demo/scenario", "/system/status"}:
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
        if self.path == "/demo/scenario":
            self._demo_scenario(payload)
            return
        if self.path == "/system/status":
            self._system_status(payload)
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
        evidence = {
            "labels": labels,
            "annotations": annotations,
            "status": alert.get("status"),
            "startsAt": alert.get("startsAt"),
            "endsAt": alert.get("endsAt"),
            "generatorURL": alert.get("generatorURL"),
            "fingerprint": alert.get("fingerprint"),
        }
        evidence_hash = sha256(json.dumps(evidence, sort_keys=True).encode("utf-8")).hexdigest()
        fingerprint = str(alert.get("fingerprint") or evidence_hash[:16])
        alertname = str(labels.get("alertname", ""))
        service = str(labels.get("service_name", ""))
        container = str(labels.get("container", ""))
        created_at = datetime.now(timezone.utc).isoformat()
        signal = str(labels.get("signal", "unknown"))
        signal_sources = {
            "traces": "OpenTelemetry spanmetrics",
            "cadvisor": "cAdvisor container metrics",
            "kubernetes": "kube-state-metrics",
        }
        resource = {
            "namespace": labels.get("namespace") or labels.get("k8s.namespace.name"),
            "service": service or None,
            "deployment": labels.get("deployment") or labels.get("k8s.deployment.name"),
            "pod": labels.get("pod") or labels.get("k8s.pod.name"),
            "container": container or None,
            "node": labels.get("node") or labels.get("k8s.node.name"),
        }
        with STATE_LOCK:
            scenario_context = SCENARIO_CONTEXT.copy() if SCENARIO_CONTEXT else None
            if scenario_context and not is_current_scenario_alert(alertname, alert.get("startsAt"), scenario_context):
                scenario_context = None
            existing = next((item for item in INCIDENTS if item.get("fingerprint") == fingerprint), None)
            if existing is None:
                existing = {
                    "id": f"INC-{len(INCIDENTS) + 1:04d}",
                    "evidence_id": f"E-{len(INCIDENTS) + 1:04d}",
                    "fingerprint": fingerprint,
                    "created_at": created_at,
                    "report_created_at": created_at,
                    "first_webhook_received_at": created_at,
                }
                INCIDENTS.appendleft(existing)
            existing.update({
                "title": str(annotations.get("summary") or alertname or "Alert received"),
                "status": str(alert.get("status", "unknown")),
                "alertname": alertname,
                "severity": labels.get("severity"),
                "signal": signal,
                "signal_source": signal_sources.get(signal, "Prometheus alert rule"),
                "service": service,
                "container": container,
                "resource": resource,
                "description": str(annotations.get("description", "")),
                "starts_at": alert.get("startsAt"),
                "ends_at": alert.get("endsAt"),
                "generator_url": alert.get("generatorURL"),
                "source": "Prometheus → Alertmanager webhook POST /alerts",
                "verified": f"Prometheus reported {alertname} for {service or container or 'the demo cluster'}.",
                "correlated": diagnosis(alertname, service, container),
                "coverage": f"Partial · one direct signal ({signal})",
                "evidence_sha256": evidence_hash,
                "raw_evidence": evidence,
                "last_seen_at": created_at,
                "last_webhook_received_at": created_at,
                "scenario_id": scenario_context.get("id") if scenario_context else None,
                "scenario_context": scenario_context,
            })

    def _demo_scenario(self, payload: object) -> None:
        global SCENARIO_CONTEXT
        if not isinstance(payload, dict) or payload.get("id") not in {"S06", "S07", "S14", "B03"}:
            self.send_error(400, "Unknown demo scenario")
            return
        context = {
            "id": str(payload.get("id")),
            "title": str(payload.get("title", "")),
            "fault_type": str(payload.get("fault_type", "")),
            "namespace": str(payload.get("namespace", "default")),
            "target": str(payload.get("target", "")),
            "target_pods": [str(pod) for pod in payload.get("target_pods", []) if isinstance(pod, str)],
            "expected_alert": str(payload.get("expected_alert", "")),
            "provisional": True,
            "status": "injected",
            "injected_at": str(payload.get("injected_at") or datetime.now(timezone.utc).isoformat()),
        }
        with STATE_LOCK:
            DEMO_EVENTS.clear()
            SCENARIO_CONTEXT = context
        self._send_json(200, {"status": "recorded", "scenario": context})

    def _system_status(self, payload: object) -> None:
        global SYSTEM_SNAPSHOT
        if not isinstance(payload, dict) or not isinstance(payload.get("components"), dict):
            self.send_error(400, "Expected a system snapshot with components")
            return
        snapshot = {
            "state": str(payload.get("state", "unknown")),
            "checked_at": str(payload.get("checked_at") or datetime.now(timezone.utc).isoformat()),
            "cluster": payload.get("cluster") if isinstance(payload.get("cluster"), dict) else {},
            "workloads": payload.get("workloads") if isinstance(payload.get("workloads"), dict) else {},
            "components": payload["components"],
            "error": str(payload.get("error", "")),
        }
        with STATE_LOCK:
            SYSTEM_SNAPSHOT = snapshot
        self._send_json(200, {"status": "recorded", "checked_at": snapshot["checked_at"]})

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
        error = None
        with STATE_LOCK:
            scenario = SCENARIO_CONTEXT.copy() if SCENARIO_CONTEXT else None
            if not scenario:
                error = "Inject a scenario first; demo interactions unlock after its real alert arrives."
            elif scenario.get("status") != "injected":
                error = "This fault is already recovered. Inject it again before showing demo interactions."
            elif not any(
                item.get("scenario_id") == scenario.get("id")
                and is_current_scenario_alert(str(item.get("alertname", "")), item.get("starts_at"), scenario)
                for item in INCIDENTS
            ):
                error = "Wait for the real Prometheus alert before showing a demo interaction."
            elif any(item.get("kind") == kind and item.get("scenario_id") == scenario.get("id") for item in DEMO_EVENTS):
                error = "This demo interaction has already been shown for this scenario."
            else:
                event = {
                    "kind": str(kind),
                    "scenario_id": scenario.get("id"),
                    "title": title,
                    "detail": detail,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "demo_only": True,
                }
                DEMO_EVENTS.appendleft(event)
        if error:
            self._send_json(409, {"status": "blocked", "message": error})
            return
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

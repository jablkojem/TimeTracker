#!/usr/bin/env python3
"""
Time Tracker – YouTrack Edition
================================
Double-click this file (or run: python3 timetracker.py) to launch.
No installs required. Opens in your browser automatically.

Requires Python 3.6+ (ships with macOS).
"""

import http.server, ssl, json, re, os, sys, threading, webbrowser, time
import urllib.request, urllib.error
from datetime import date, datetime, timezone
from pathlib import Path

PORT      = 3131
YT_BASE   = "https://a3soft.youtrack.cloud"
DATA_FILE = Path.home() / ".timetracker_data.json"

# ── HTML / CSS / JS app (embedded) ──────────────────────────────────────────
HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Time Tracker</title>
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;500;600;700&family=Syne:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

  :root {
    --bg:#0d0f14; --surface:#13161e; --surface2:#1a1e28;
    --border:#252a38; --border-light:#2e3547;
    --accent:#4ade80; --accent-dim:rgba(74,222,128,.12);
    --warn:#f59e0b; --danger:#f87171; --danger-dim:rgba(248,113,113,.10);
    --posted:#818cf8; --posted-dim:rgba(129,140,248,.10);
    --text:#e2e8f0; --text-muted:#64748b; --text-dim:#94a3b8; --link:#60a5fa;
    --logo-color:#fff; --focus-bg:rgba(255,255,255,.04);
    --bg-g1:rgba(74,222,128,.05); --bg-g2:rgba(96,165,250,.04);
  }
  :root.light {
    --bg:#f4f6f9; --surface:#fff; --surface2:#eef1f6;
    --border:#dde2ec; --border-light:#c8d0df;
    --accent:#16a34a; --accent-dim:rgba(22,163,74,.10);
    --warn:#d97706; --danger:#dc2626; --danger-dim:rgba(220,38,38,.08);
    --posted:#6366f1; --posted-dim:rgba(99,102,241,.08);
    --text:#1e2533; --text-muted:#8492a6; --text-dim:#5a6a80; --link:#2563eb;
    --logo-color:#1e2533; --focus-bg:rgba(0,0,0,.04);
    --bg-g1:rgba(22,163,74,.04); --bg-g2:rgba(37,99,235,.03);
  }

  body {
    background:var(--bg); color:var(--text);
    font-family:'JetBrains Mono',monospace;
    min-height:100vh; padding:36px 24px;
    transition:background .3s,color .3s;
    background-image:
      radial-gradient(ellipse 60% 40% at 70% -10%,var(--bg-g1) 0%,transparent 60%),
      radial-gradient(ellipse 50% 40% at -10% 80%,var(--bg-g2) 0%,transparent 60%);
  }
  .app { max-width:1020px; margin:0 auto; }

  /* Header */
  header { margin-bottom:24px; display:flex; align-items:flex-end; justify-content:space-between; gap:16px; flex-wrap:wrap; }
  .logo-title { font-family:'Syne',sans-serif; font-size:26px; font-weight:800; color:var(--logo-color); line-height:1; }
  .logo-title span { color:var(--accent); }
  .logo-sub { font-size:11px; color:var(--text-muted); letter-spacing:.08em; text-transform:uppercase; margin-top:3px; }
  .header-right { display:flex; align-items:center; gap:10px; }
  .date-display { font-size:12px; color:var(--text-muted); }
  .icon-btn { background:var(--surface); border:1px solid var(--border); color:var(--text-muted); cursor:pointer; width:34px; height:34px; border-radius:8px; display:flex; align-items:center; justify-content:center; transition:border-color .2s,color .2s; }
  .icon-btn:hover { border-color:var(--accent); color:var(--accent); }

  /* YT bar */
  .yt-bar { background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:12px 18px; margin-bottom:16px; display:flex; align-items:center; gap:12px; flex-wrap:wrap; }
  .yt-bar-label { font-size:10px; text-transform:uppercase; letter-spacing:.1em; color:var(--text-muted); white-space:nowrap; flex-shrink:0; }
  .yt-token-wrap { flex:1; min-width:200px; position:relative; }
  .yt-token-input { width:100%; background:var(--surface2); border:1px solid var(--border); color:var(--text); font-family:'JetBrains Mono',monospace; font-size:12px; padding:7px 34px 7px 10px; border-radius:7px; outline:none; transition:border-color .2s; }
  .yt-token-input:focus { border-color:var(--accent); }
  .yt-token-input::placeholder { color:var(--text-muted); opacity:.6; }
  .yt-eye { position:absolute; right:8px; top:50%; transform:translateY(-50%); background:none; border:none; cursor:pointer; color:var(--text-muted); display:flex; align-items:center; }
  .yt-eye:hover { color:var(--text); }
  .yt-date-wrap { display:flex; align-items:center; gap:8px; flex-shrink:0; }
  .yt-date-label { font-size:11px; color:var(--text-muted); white-space:nowrap; }
  .yt-date-input { background:var(--surface2); border:1px solid var(--border); color:var(--text); font-family:'JetBrains Mono',monospace; font-size:12px; padding:7px 10px; border-radius:7px; outline:none; width:148px; }
  .yt-date-input:focus { border-color:var(--accent); }
  .yt-status { font-size:11px; padding:4px 10px; border-radius:6px; white-space:nowrap; flex-shrink:0; color:var(--text-muted); }
  .yt-status.ok  { background:var(--accent-dim); color:var(--accent); }
  .yt-status.err { background:var(--danger-dim); color:var(--danger); }

  /* Summary */
  .summary-bar { background:var(--surface); border:1px solid var(--border); border-radius:14px; padding:18px 24px; margin-bottom:16px; display:flex; align-items:center; gap:32px; flex-wrap:wrap; position:relative; overflow:hidden; }
  .summary-bar::before { content:''; position:absolute; top:0; left:0; right:0; height:2px; background:linear-gradient(90deg,var(--accent),transparent); opacity:0; transition:opacity .4s; }
  .summary-bar.full::before { opacity:1; }
  .summary-item { display:flex; flex-direction:column; gap:3px; }
  .summary-label { font-size:10px; text-transform:uppercase; letter-spacing:.1em; color:var(--text-muted); }
  .summary-value { font-family:'Syne',sans-serif; font-size:24px; font-weight:700; color:var(--accent); line-height:1; transition:color .3s; }
  .summary-value.warn   { color:var(--warn); }
  .summary-value.danger { color:var(--danger); }
  .progress-wrap { flex:1; min-width:160px; }
  .progress-track { height:6px; background:var(--surface2); border-radius:99px; overflow:hidden; }
  .progress-fill { height:100%; border-radius:99px; background:var(--accent); transition:width .5s cubic-bezier(.4,0,.2,1),background .3s; max-width:100%; }
  .progress-fill.warn   { background:var(--warn); }
  .progress-fill.danger { background:var(--danger); }
  .progress-label { font-size:11px; color:var(--text-muted); margin-top:5px; }

  /* Post bar */
  .post-bar { display:flex; align-items:center; justify-content:flex-end; gap:10px; margin-bottom:12px; flex-wrap:wrap; }
  .post-all-btn { display:flex; align-items:center; gap:8px; background:var(--accent); border:none; cursor:pointer; color:#0d1a10; font-family:'JetBrains Mono',monospace; font-size:12px; font-weight:600; padding:9px 18px; border-radius:9px; transition:opacity .2s,transform .15s; }
  .post-all-btn:hover:not(:disabled) { opacity:.88; transform:translateY(-1px); }
  .post-all-btn:disabled { opacity:.35; cursor:not-allowed; transform:none; }
  :root.light .post-all-btn { color:#fff; }
  .post-summary-text { font-size:11px; color:var(--text-muted); }

  /* Table */
  .table-wrap { background:var(--surface); border:1px solid var(--border); border-radius:14px; overflow:hidden; }
  .col-headers { display:grid; grid-template-columns:120px 100px 1fr 130px 100px 60px; border-bottom:1px solid var(--border); padding:0 8px; }
  .col-header { padding:10px 8px; font-size:10px; text-transform:uppercase; letter-spacing:.12em; color:var(--text-muted); font-weight:500; }
  .rows { display:flex; flex-direction:column; }
  .row { display:grid; grid-template-columns:120px 100px 1fr 130px 100px 60px; border-bottom:1px solid var(--border); align-items:center; padding:0 8px; transition:background .15s; }
  .row:last-child { border-bottom:none; }
  .row:hover { background:var(--surface2); }
  .row.error-time { background:var(--danger-dim); }
  .row.posted { background:var(--posted-dim); }
  .cell { padding:4px 6px; }

  input[type=text], input[type=date] { width:100%; background:transparent; border:none; color:var(--text); font-family:'JetBrains Mono',monospace; font-size:13px; outline:none; padding:6px 6px; border-radius:6px; transition:background .15s; }
  input[type=text]:focus, input[type=date]:focus { background:var(--focus-bg); }
  input[type=text]::placeholder { color:var(--text-muted); opacity:.5; }
  input[type=text]:disabled { opacity:.45; cursor:not-allowed; }
  select { width:100%; background:transparent; border:none; color:var(--text-dim); font-family:'JetBrains Mono',monospace; font-size:11px; outline:none; cursor:pointer; padding:6px 4px; border-radius:6px; transition:background .15s,color .15s; -webkit-appearance:none; appearance:none; }
  select:focus, select:hover { background:var(--focus-bg); color:var(--text); }
  select option { background:var(--surface2); color:var(--text); }
  select:disabled { opacity:.45; cursor:not-allowed; }

  .time-hint-wrap { position:relative; display:flex; align-items:center; gap:0; width:100%; }
  .time-hint-wrap input { flex:1; min-width:0; }
  .time-hint { font-size:9.5px; color:var(--accent); opacity:0.35; pointer-events:none; white-space:nowrap; font-family:'JetBrains Mono',monospace; padding-left:4px; flex-shrink:0; transition:opacity .2s; }
  .time-hint.has-value { opacity:0; width:0; overflow:hidden; padding:0; }
  .time-input { color:var(--accent); }
  .time-input.invalid { color:var(--danger); }
  .row.posted .time-input { color:var(--posted); }
  .time-hint-wrap { position:relative; display:flex; flex-direction:column; }
  .time-hint { font-size:10px; color:var(--accent); opacity:0.45; letter-spacing:.02em; padding:0 6px; line-height:1.3; white-space:nowrap; min-height:14px; transition:opacity .3s; }
  .time-hint .hint-since { color:var(--text-muted); }
  .time-hint .hint-elapsed { color:var(--accent); font-weight:600; }

  .task-cell { display:flex; align-items:center; gap:4px; }
  .task-prefix { font-size:11px; color:var(--text-muted); white-space:nowrap; flex-shrink:0; }
  .task-input { flex:1; min-width:0; }
  .task-link { color:var(--link); font-size:11px; text-decoration:none; opacity:0; transition:opacity .2s; white-space:nowrap; flex-shrink:0; }
  .row:hover .task-link { opacity:1; }
  .task-link:hover { text-decoration:underline; }

  .row-actions { display:flex; align-items:center; gap:4px; justify-content:center; }
  .post-btn { background:none; border:1px solid var(--border); color:var(--text-muted); cursor:pointer; width:26px; height:26px; border-radius:6px; display:flex; align-items:center; justify-content:center; opacity:0; transition:opacity .15s,background .15s,color .15s,border-color .15s; }
  .row:hover .post-btn { opacity:1; }
  .post-btn:hover:not(:disabled) { background:var(--accent-dim); border-color:var(--accent); color:var(--accent); }
  .post-btn:disabled { opacity:.2 !important; cursor:not-allowed; }
  .delete-btn { background:none; border:none; color:var(--text-muted); cursor:pointer; width:26px; height:26px; border-radius:6px; display:flex; align-items:center; justify-content:center; opacity:0; transition:opacity .15s,background .15s,color .15s; }
  .row:hover .delete-btn { opacity:1; }
  .delete-btn:hover { background:var(--danger-dim); color:var(--danger); }

  .posted-badge { display:inline-flex; align-items:center; gap:4px; font-size:10px; color:var(--posted); padding:2px 7px; border-radius:99px; background:var(--posted-dim); white-space:nowrap; }
  .error-badge { font-size:10px; color:var(--danger); cursor:help; display:inline-block; max-width:90px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }

  .add-row-btn { display:flex; align-items:center; gap:8px; padding:13px 20px; background:none; border:none; cursor:pointer; color:var(--text-muted); font-family:'JetBrains Mono',monospace; font-size:12px; width:100%; border-top:1px solid var(--border); transition:color .15s,background .15s; }
  .add-row-btn:hover { color:var(--accent); background:var(--accent-dim); }

  footer { margin-top:18px; display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:12px; }
  .footer-hint { font-size:11px; color:var(--text-muted); }
  .footer-hint kbd { background:var(--surface2); border:1px solid var(--border-light); border-radius:4px; padding:1px 5px; font-family:'JetBrains Mono',monospace; font-size:10px; }
  .footer-btns { display:flex; gap:8px; }
  .outline-btn { background:none; border:1px solid var(--border); color:var(--text-muted); font-family:'JetBrains Mono',monospace; font-size:11px; padding:6px 14px; border-radius:8px; cursor:pointer; transition:border-color .15s,color .15s; }
  .outline-btn:hover { border-color:var(--danger); color:var(--danger); }
  .outline-btn.green { color:var(--accent); border-color:var(--accent); }
  .outline-btn.green:hover { background:var(--accent-dim); }

  .toast { position:fixed; bottom:24px; right:24px; background:var(--surface2); border:1px solid var(--border-light); border-radius:10px; padding:12px 18px; font-size:12px; color:var(--text-dim); pointer-events:none; transform:translateY(12px); opacity:0; transition:transform .3s,opacity .3s; z-index:999; }
  .toast.show { transform:translateY(0); opacity:1; }
  .toast.err { color:var(--danger); border-color:var(--danger); }
  .toast.ok  { color:var(--accent);  border-color:var(--accent); }
  .empty-state { padding:44px 20px; text-align:center; color:var(--text-muted); font-size:13px; }
  @keyframes spin { to { transform:rotate(360deg); } }
  .spin { display:inline-block; animation:spin .7s linear infinite; }
  @media(max-width:700px) { .col-headers,.row { grid-template-columns:100px 80px 1fr 110px 80px 50px; } }
</style>
</head>
<body>
<div class="app">
  <header>
    <div class="logo">
      <div class="logo-title">time<span>.</span>track</div>
      <div class="logo-sub">YouTrack Edition</div>
    </div>
    <div class="header-right">
      <div class="date-display" id="dateDisplay"></div>
      <button class="icon-btn" id="themeToggle" onclick="toggleTheme()" title="Toggle theme">
        <svg id="themeIcon" width="16" height="16" viewBox="0 0 16 16" fill="none">
          <path d="M13.5 10.5A6 6 0 0 1 5.5 2.5a6 6 0 1 0 8 8z" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
        </svg>
      </button>
    </div>
  </header>

  <div class="yt-bar">
    <span class="yt-bar-label">YouTrack</span>
    <div class="yt-token-wrap">
      <input class="yt-token-input" id="ytToken" type="text" placeholder="Personal access token (perm:xxxxx…)" oninput="onTokenChange()" autocomplete="new-password" spellcheck="false" style="font-family:'JetBrains Mono',monospace;-webkit-text-security:disc;">
      <button class="yt-eye" onclick="toggleTokenVis()" title="Show/hide">
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none"><circle cx="7" cy="7" r="2.5" stroke="currentColor" stroke-width="1.3"/><path d="M1 7C2.5 3.5 5 2 7 2s4.5 1.5 6 5c-1.5 3.5-4 5-6 5S2.5 10.5 1 7z" stroke="currentColor" stroke-width="1.3"/></svg>
      </button>
    </div>
    <div class="yt-date-wrap">
      <span class="yt-date-label">Work date</span>
      <input class="yt-date-input" type="date" id="ytDate">
    </div>
    <span class="yt-status" id="ytStatus">not configured</span>
  </div>

  <div class="summary-bar" id="summaryBar">
    <div class="summary-item"><div class="summary-label">Total Logged</div><div class="summary-value" id="totalTime">0h 0m</div></div>
    <div class="summary-item"><div class="summary-label">Remaining</div><div class="summary-value" id="remainingTime">8h 0m</div></div>
    <div class="summary-item"><div class="summary-label">Entries</div><div class="summary-value" id="entryCount" style="color:var(--text-dim);font-size:20px;">0</div></div>
    <div class="progress-wrap">
      <div class="progress-track"><div class="progress-fill" id="progressFill" style="width:0%"></div></div>
      <div class="progress-label" id="progressLabel">0% of 8h workday</div>
    </div>
  </div>

  <div class="post-bar">
    <span class="post-summary-text" id="postSummaryText"></span>
    <button class="post-all-btn" id="postAllBtn" onclick="postAll()" disabled>
      <svg width="14" height="14" viewBox="0 0 14 14" fill="none"><path d="M2 7h10M8 3l4 4-4 4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
      Post all to YouTrack
    </button>
  </div>

  <div class="table-wrap">
    <div class="col-headers">
      <div class="col-header">Task #</div>
      <div class="col-header">Time</div>
      <div class="col-header">Description</div>
      <div class="col-header">Type</div>
      <div class="col-header">Status</div>
      <div class="col-header"></div>
    </div>
    <div class="rows" id="rowsContainer"></div>
    <button class="add-row-btn" onclick="addRow()">
      <svg width="14" height="14" viewBox="0 0 14 14" fill="none"><path d="M7 1v12M1 7h12" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
      Add entry
    </button>
  </div>

  <footer>
    <div class="footer-hint"><kbd>Tab</kbd> between fields &nbsp;·&nbsp; <kbd>Enter</kbd> adds new row &nbsp;·&nbsp; Format: <kbd>1h30m</kbd> <kbd>45m</kbd> <kbd>2h</kbd></div>
    <div class="footer-btns">
      <button class="outline-btn green" onclick="newDay()">New day ↺</button>
      <button class="outline-btn" onclick="clearAll()">Clear all</button>
    </div>
  </footer>
</div>
<div class="toast" id="toast"></div>

<script>
// Work types – loaded from YouTrack as [{id, name}], fallback list used until token set
let WORK_TYPES = [
  {id:'Development',   name:'Development'},
  {id:'Investigation', name:'Investigation'},
  {id:'Administration',name:'Administration'},
  {id:'Code Review',   name:'Code Review'},
];
let workTypesLoaded = false;

function wtName(wt) { return wt ? wt.name : ''; }
function wtId(wt)   { return wt ? wt.id   : ''; }

// Find a work type object by id or name (for compatibility with saved data)
function findWorkType(val) {
  if (!val) return WORK_TYPES[0];
  return WORK_TYPES.find(w => w.id === val || w.name === val) || WORK_TYPES[0];
}

async function fetchWorkTypes(token) {
  if (!token) return;
  try {
    const res = await fetch('/api/work-types?token=' + encodeURIComponent(token));
    const data = await res.json();
    if (data.types && data.types.length > 0) {
      WORK_TYPES = data.types; // [{id, name}, …]
      workTypesLoaded = true;
      // Re-map existing rows to valid type ids
      rows.forEach(r => { r.workType = findWorkType(r.workType).id; });
      renderRows();
      console.log('Work types loaded from YouTrack:', WORK_TYPES);
    }
  } catch(e) {
    console.warn('Could not load work types, using defaults:', e);
  }
}
const TARGET_MIN = 8 * 60;
const YT_BASE    = 'https://a3soft.youtrack.cloud';

// ── Theme ──────────────────────────────────────────────────────────────────
const MOON = `<path d="M13.5 10.5A6 6 0 0 1 5.5 2.5a6 6 0 1 0 8 8z" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>`;
const SUN  = `<circle cx="8" cy="8" r="3" stroke="currentColor" stroke-width="1.4"/><path d="M8 1v2M8 13v2M1 8h2M13 8h2M3.22 3.22l1.42 1.42M11.36 11.36l1.42 1.42M11.36 4.64l1.42-1.42M3.22 12.78l1.42-1.42" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>`;
function applyTheme(light) {
  document.documentElement.classList.toggle('light', light);
  document.getElementById('themeIcon').innerHTML = light ? MOON : SUN;
}
function toggleTheme() {
  const light = !document.documentElement.classList.contains('light');
  applyTheme(light);
  try { localStorage.setItem('tt_theme', light ? 'light' : 'dark'); } catch(e) {}
}
(function(){
  let light = false;
  try { const s = localStorage.getItem('tt_theme'); light = s ? s==='light' : window.matchMedia('(prefers-color-scheme: light)').matches; } catch(e) {}
  applyTheme(light);
  window.matchMedia('(prefers-color-scheme: light)').addEventListener('change', e => {
    try { if (!localStorage.getItem('tt_theme')) applyTheme(e.matches); } catch(_) {}
  });
})();

// ── Date ───────────────────────────────────────────────────────────────────
document.getElementById('dateDisplay').textContent =
  new Date().toLocaleDateString('en-GB', {weekday:'long',year:'numeric',month:'long',day:'numeric'});
(function(){
  const el = document.getElementById('ytDate');
  const today = new Date().toISOString().slice(0,10);
  try { el.value = localStorage.getItem('tt_yt_date') || today; } catch(e) { el.value = today; }
  el.addEventListener('change', () => { try { localStorage.setItem('tt_yt_date', el.value); } catch(e){} });
})();

// ── Token ──────────────────────────────────────────────────────────────────
let ytToken = '';
function onTokenChange() {
  ytToken = document.getElementById('ytToken').value.trim();
  try { localStorage.setItem('tt_yt_token', ytToken); } catch(e) {}
  if (ytToken) {
    setYtStatus('', 'loading types…');
    fetchWorkTypes(ytToken).then(() => {
      setYtStatus('ok', 'token saved');
    });
  } else {
    setYtStatus('', 'not configured');
  }
  updatePostAllBtn();
  rows.forEach(r => updateRowPostBtn(r.id));
}
function toggleTokenVis() {
  const i = document.getElementById('ytToken');
  i.style.webkitTextSecurity = i.style.webkitTextSecurity === 'none' ? 'disc' : 'none';
}
function setYtStatus(cls, msg) {
  const el = document.getElementById('ytStatus');
  el.className = 'yt-status' + (cls ? ' '+cls : '');
  el.textContent = msg;
}

// ── State ──────────────────────────────────────────────────────────────────
let rows = [], nextId = 1;

function parseTime(s) {
  if (!s || !s.trim()) return null;
  s = s.trim().toLowerCase();
  let m = s.match(/^(\d+)h(\d+)m$/); if (m) return +m[1]*60 + +m[2];
  m = s.match(/^(\d+)h$/); if (m) return +m[1]*60;
  m = s.match(/^(\d+)m$/); if (m) return +m[1];
  return null;
}
function fmtMins(m) { m=Math.max(0,m); return `${Math.floor(m/60)}h ${m%60}m`; }
function esc(s) { return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }

// ── Render rows ────────────────────────────────────────────────────────────
function addRow(focusTime=true) {
  const id = nextId++;
  rows.push({id, time:'', task:'', desc:'', workType:WORK_TYPES[0].id, posted:false, postError:null});
  renderRows();
  if (focusTime) setTimeout(() => document.getElementById('time-'+id)?.focus(), 30);
}
function removeRow(id) { rows = rows.filter(r=>r.id!==id); renderRows(); updateSummary(); save(); }

function renderRows() {
  const c = document.getElementById('rowsContainer');
  if (!rows.length) { c.innerHTML='<div class="empty-state">No entries yet — click "Add entry" to start</div>'; updateSummary(); updatePostAllBtn(); return; }
  c.innerHTML='';
  rows.forEach(row => {
    const parsed = parseTime(row.time), invalid = row.time.trim()!=='' && parsed===null;
    const taskNum = row.task.trim().replace(/\D/g,''), hasLink = taskNum.length>0;
    const canPost = !invalid && parsed!==null && taskNum.length>0 && !!ytToken && !row.posted;
    let cls = 'row'; if (invalid) cls+=' error-time'; else if (row.posted) cls+=' posted';
    let statusHtml = '';
    if (row.posted) statusHtml=`<span class="posted-badge"><svg width="10" height="10" viewBox="0 0 10 10" fill="none"><path d="M2 5l2 2 4-4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>posted</span>`;
    else if (row.postError) statusHtml=`<span class="error-badge" title="${esc(row.postError)}">⚠ ${esc(row.postError)}</span>`;
    const typeOpts = WORK_TYPES.map(t=>`<option value="${esc(t.id)}" ${row.workType===t.id?'selected':''}>${esc(t.name)}</option>`).join('');
    const div=document.createElement('div'); div.className=cls; div.id='row-'+row.id;
    div.innerHTML=`
      <div class="cell"><div class="task-cell"><span class="task-prefix">FPA-</span><input id="task-${row.id}" type="text" class="task-input" placeholder="0000" value="${esc(row.task)}" data-id="${row.id}" data-field="task" inputmode="numeric" autocomplete="off" ${row.posted?'disabled':''}>${hasLink?`<a class="task-link" href="${YT_BASE}/issue/FPA-${taskNum}" target="_blank" rel="noopener">↗</a>`:''}</div></div>
      <div class="cell"><div class="time-hint-wrap"><input id="time-${row.id}" type="text" class="time-input${invalid?' invalid':''}" placeholder="e.g. 1h30m" value="${esc(row.time)}" data-id="${row.id}" data-field="time" autocomplete="off" ${row.posted?'disabled':''}><span class="time-hint" id="hint-${row.id}"></span></div></div>
      <div class="cell"><input id="desc-${row.id}" type="text" placeholder="What did you work on?" value="${esc(row.desc)}" data-id="${row.id}" data-field="desc" ${row.posted?'disabled':''}></div>
      <div class="cell"><select id="type-${row.id}" data-id="${row.id}" ${row.posted?'disabled':''}>${typeOpts}</select></div>
      <div class="cell" style="padding:4px 8px;">${statusHtml}</div>
      <div class="cell row-actions">
        ${!row.posted?`<button class="post-btn" id="postbtn-${row.id}" data-id="${row.id}" title="${ytToken?(canPost?'Post to YouTrack':'Fill time & task first'):'Set token first'}" ${canPost?'':'disabled'}><svg width="11" height="11" viewBox="0 0 11 11" fill="none"><path d="M1 5.5h9M6.5 2l3.5 3.5L6.5 9" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg></button>`:''}
        <button class="delete-btn" data-id="${row.id}" title="Remove"><svg width="11" height="11" viewBox="0 0 11 11" fill="none"><path d="M2 2l7 7M9 2L2 9" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg></button>
      </div>`;
    c.appendChild(div);
  });

  // Input events — no re-render on typing
  c.querySelectorAll('input[data-field]').forEach(inp => {
    inp.addEventListener('input', e => {
      const id=+e.target.dataset.id, field=e.target.dataset.field, val=e.target.value;
      const row=rows.find(r=>r.id===id); if (!row) return;
      row[field]=val;
      if (row.posted){row.posted=false;row.postError=null;}
      if (field==='time') {
        const parsed=parseTime(val), invalid=val.trim()!==''&&parsed===null;
        e.target.classList.toggle('invalid',invalid);
        document.getElementById('row-'+id)?.classList.toggle('error-time',invalid);
        // Clear timer hint when user types in the time field
        const hintEl=document.getElementById('hint-'+id);
        if (hintEl) hintEl.innerHTML = val.trim() ? '' : '';
        updateSummary();
      }
      if (field==='task') {
        const taskNum=val.trim().replace(/\D/g,'');
        const rowEl=document.getElementById('row-'+id);
        if (rowEl) {
          let link=rowEl.querySelector('.task-link');
          if (taskNum.length>0){ if(!link){link=document.createElement('a');link.className='task-link';link.target='_blank';link.rel='noopener';link.textContent='↗';rowEl.querySelector('.task-cell').appendChild(link);} link.href=YT_BASE+'/issue/FPA-'+taskNum; } else if(link) link.remove();
        }
        // Start timer when task number is first entered
        if (taskNum.length>0 && !row.startedAt && !row.time) {
          row.startedAt = Date.now();
          save();
        } else if (taskNum.length===0) {
          row.startedAt = null;
          const hintEl=document.getElementById('hint-'+id);
          if (hintEl) hintEl.innerHTML='';
          save();
        } else {
          // Task already has number, update hint immediately
          updateTimerHints();
        }
      }
      updateRowPostBtn(id);
      updatePostAllBtn();
      save();
    });
    inp.addEventListener('keydown', e => {
      const id=+e.target.dataset.id, field=e.target.dataset.field;
      // Tab order: task → desc → time → next row task
      if (e.key==='Tab' && !e.shiftKey) {
        if (field==='task') { e.preventDefault(); document.getElementById('desc-'+id)?.focus(); return; }
        if (field==='desc') { e.preventDefault(); document.getElementById('time-'+id)?.focus(); return; }
        if (field==='time') {
          e.preventDefault();
          const idx=rows.findIndex(r=>r.id===id);
          const nextRow=rows[idx+1];
          if (nextRow) document.getElementById('task-'+nextRow.id)?.focus();
          else addRow();
          return;
        }
      }
      if (e.key==='Tab' && e.shiftKey) {
        if (field==='desc') { e.preventDefault(); document.getElementById('task-'+id)?.focus(); return; }
        if (field==='time') { e.preventDefault(); document.getElementById('desc-'+id)?.focus(); return; }
      }
      if (e.key==='Enter') {
        e.preventDefault();
        const idx=rows.findIndex(r=>r.id===id);
        const nextRow=rows[idx+1];
        if (field==='task') { document.getElementById('desc-'+id)?.focus(); return; }
        if (nextRow) document.getElementById('task-'+nextRow.id)?.focus(); else addRow();
      }
    });
  });
  c.querySelectorAll('select[data-id]').forEach(sel => sel.addEventListener('change', e => {
    const row=rows.find(r=>r.id===+e.target.dataset.id); if(row){row.workType=e.target.value;save();}
  }));
  c.querySelectorAll('.post-btn').forEach(btn => btn.addEventListener('click', ()=>postRow(+btn.dataset.id)));
  c.querySelectorAll('.delete-btn').forEach(btn => btn.addEventListener('click', ()=>removeRow(+btn.dataset.id)));
  updateSummary(); updatePostAllBtn();
}

// ── Timer hint helpers ────────────────────────────────────────────────────
function fmtElapsed(ms) {
  const totalSec = Math.floor(ms / 1000);
  const h = Math.floor(totalSec / 3600);
  const m = Math.floor((totalSec % 3600) / 60);
  const s = totalSec % 60;
  if (h > 0) return h + 'h ' + String(m).padStart(2,'0') + 'm';
  if (m > 0) return m + 'm ' + String(s).padStart(2,'0') + 's';
  return s + 's';
}
function fmtStartTime(ts) {
  const d = new Date(ts);
  return d.toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'});
}
function updateTimerHints() {
  rows.forEach(r => {
    if (!r.startedAt || r.time || r.posted) return;
    const el = document.getElementById('hint-' + r.id);
    if (!el) return;
    const elapsed = Date.now() - r.startedAt;
    el.innerHTML = '<span class="hint-since">since ' + fmtStartTime(r.startedAt) + ' · </span><span class="hint-elapsed">' + fmtElapsed(elapsed) + '</span>';
  });
}
// Tick every second
setInterval(updateTimerHints, 1000);

function updateRowPostBtn(id) {
  const btn=document.getElementById('postbtn-'+id); if(!btn) return;
  const row=rows.find(r=>r.id===id); if(!row) return;
  const parsed=parseTime(row.time), taskNum=row.task.trim().replace(/\D/g,'');
  const canPost=parsed!==null&&taskNum.length>0&&!!ytToken&&!row.posted;
  btn.disabled=!canPost;
  btn.title=ytToken?(canPost?'Post to YouTrack':'Fill time & task first'):'Set token first';
}

// ── Summary ────────────────────────────────────────────────────────────────
function updateSummary() {
  let total=0; rows.forEach(r=>{const m=parseTime(r.time);if(m)total+=m;});
  const rem=TARGET_MIN-total, pct=Math.min(100,Math.round(total/TARGET_MIN*100));
  document.getElementById('totalTime').textContent=fmtMins(total);
  document.getElementById('remainingTime').textContent=rem>=0?fmtMins(rem):'−'+fmtMins(-rem);
  document.getElementById('entryCount').textContent=rows.length;
  const over=total>TARGET_MIN, close=pct>=85&&!over;
  document.getElementById('totalTime').className='summary-value'+(over?' danger':'');
  document.getElementById('remainingTime').className='summary-value'+(over?' danger':close?' warn':'');
  const fill=document.getElementById('progressFill');
  fill.className='progress-fill'+(over?' danger':close?' warn':'');
  fill.style.width=pct+'%';
  document.getElementById('progressLabel').textContent=pct+'% of 8h workday'+(over?' (overtime!)':'');
  document.getElementById('summaryBar').classList.toggle('full',pct>=100);
}

function updatePostAllBtn() {
  const unposted=rows.filter(r=>!r.posted&&parseTime(r.time)&&r.task.trim().replace(/\D/g,'').length);
  const postedN=rows.filter(r=>r.posted).length;
  document.getElementById('postAllBtn').disabled=!ytToken||!unposted.length;
  document.getElementById('postSummaryText').textContent=postedN>0?`${postedN} of ${rows.length} posted`:'';
}

// ── API (via local Python proxy) ───────────────────────────────────────────
async function postSpentTime(taskNum, minutes, description, workType) {
  const body={duration:{minutes},date:getWorkDateMs()};
  if (description&&description.trim()) body.text=description.trim();
  if (workType) body.type={id:workType};
  const res=await fetch('/api/post-work-item', {
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({token:ytToken, taskNum, body})
  });
  if (!res.ok) { let j={}; try{j=await res.json();}catch(e){} throw new Error(j.error||'HTTP '+res.status); }
  return true;
}

function getWorkDateMs() {
  return new Date(document.getElementById('ytDate').value+'T12:00:00Z').getTime();
}

async function postRow(id) {
  const row=rows.find(r=>r.id===id); if(!row) return;
  const mins=parseTime(row.time), taskNum=row.task.trim().replace(/\D/g,'');
  if (!mins||!taskNum||!ytToken) return;
  document.getElementById('row-'+id)?.classList.add('posting');
  setYtStatus('','posting…');
  try {
    await postSpentTime(taskNum,mins,row.desc,row.workType);
    row.posted=true; row.postError=null;
    setYtStatus('ok','posted ✓'); showToast('FPA-'+taskNum+' — time logged ✓','ok');
  } catch(e) { row.postError=e.message; setYtStatus('err',e.message.slice(0,50)); showToast('Error: '+e.message,'err'); }
  save(); renderRows();
}

async function postAll() {
  const unposted=rows.filter(r=>!r.posted&&parseTime(r.time)&&r.task.trim().replace(/\D/g,'').length);
  if (!unposted.length||!ytToken) return;
  const btn=document.getElementById('postAllBtn');
  btn.disabled=true; btn.innerHTML='<span class="spin">⟳</span>&nbsp;Posting '+unposted.length+'…';
  let ok=0,fail=0;
  for (const row of unposted) {
    try { await postSpentTime(row.task.trim().replace(/\D/g,''),parseTime(row.time),row.desc,row.workType); row.posted=true; row.postError=null; ok++; }
    catch(e) { row.postError=e.message; fail++; }
    save(); renderRows();
  }
  btn.innerHTML='<svg width="14" height="14" viewBox="0 0 14 14" fill="none"><path d="M2 7h10M8 3l4 4-4 4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg> Post all to YouTrack';
  if (fail===0){setYtStatus('ok','all '+ok+' posted ✓');showToast(ok+' entr'+(ok===1?'y':'ies')+' posted ✓','ok');}
  else {setYtStatus('err',ok+' ok, '+fail+' failed');showToast(ok+' posted, '+fail+' failed','err');}
}

// ── Persist ────────────────────────────────────────────────────────────────
function save() {
  try { localStorage.setItem('tt_rows',JSON.stringify(rows)); localStorage.setItem('tt_nextId',nextId); } catch(e) {}
  // also persist to server so data survives browser clears
  fetch('/api/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({rows,nextId})}).catch(()=>{});
}
function load() {
  // prefer server data (authoritative), fall back to localStorage
  fetch('/api/load').then(r=>r.json()).then(data=>{
    if (data.rows&&data.rows.length) {
      rows=data.rows; nextId=data.nextId||rows.length+1;
      rows.forEach(r=>{r.posted??=false;r.postError??=null;r.workType=findWorkType(r.workType).id;r.startedAt??=null;});
    } else {
      try{const s=localStorage.getItem('tt_rows');if(s){rows=JSON.parse(s);nextId=+(localStorage.getItem('tt_nextId')||rows.length+1);rows.forEach(r=>{r.posted??=false;r.postError??=null;r.workType=findWorkType(r.workType).id;r.startedAt??=null;});}}catch(e){}
    }
    if (!rows.length) addRow(false); else {renderRows();updateSummary();}
    const tok=localStorage.getItem('tt_yt_token')||'';
    if (tok){document.getElementById('ytToken').value=tok;ytToken=tok;setYtStatus('','loading types…');fetchWorkTypes(tok).then(()=>setYtStatus('ok','token saved'));}
  }).catch(()=>{
    try{const s=localStorage.getItem('tt_rows');if(s){rows=JSON.parse(s);nextId=+(localStorage.getItem('tt_nextId')||rows.length+1);rows.forEach(r=>{r.posted??=false;r.postError??=null;r.workType=findWorkType(r.workType).id;r.startedAt??=null;});}}catch(e){}
    if (!rows.length) addRow(false); else {renderRows();updateSummary();}
  });
}

// ── Clear / New day ────────────────────────────────────────────────────────
function newDay() {
  const hasUnposted=rows.some(r=>!r.posted&&(r.time||r.task||r.desc));
  const msg=hasUnposted?'Start a new day?\nUnposted entries will be lost.':'Start a new day?\nAll entries will be cleared.';
  if (!confirm(msg)) return;
  rows=[];nextId=1;
  const today=new Date().toISOString().slice(0,10);
  document.getElementById('ytDate').value=today;
  try{localStorage.setItem('tt_yt_date',today);}catch(e){}
  renderRows();save();showToast('Ready for a new day!','ok');
}
function clearAll() {
  if (!rows.length) return;
  if (!confirm('Clear all entries?')) return;
  rows=[];nextId=1;renderRows();save();showToast('All entries cleared');
}

// ── Toast ──────────────────────────────────────────────────────────────────
function showToast(msg,type=''){
  const t=document.getElementById('toast');t.textContent=msg;
  t.className='toast show'+(type?' '+type:'');
  clearTimeout(t._t);t._t=setTimeout(()=>{t.className='toast';},2800);
}

// ── Beforeunload ───────────────────────────────────────────────────────────
window.addEventListener('beforeunload',e=>{
  if (rows.some(r=>r.time||r.task||r.desc)){e.preventDefault();e.returnValue='';}
});

load();
</script>
</body>
</html>"""

# ── HTTP handler ──────────────────────────────────────────────────────────────
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args): pass  # silence request logs

    def _body(self):
        n = int(self.headers.get('Content-Length', 0))
        return self.rfile.read(n) if n else b''

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', len(body))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ('/', '/index.html'):
            body = HTML.encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', len(body))
            self.end_headers()
            self.wfile.write(body)
        elif self.path.startswith('/api/work-types'):
            # Fetch work item types from YouTrack for the FPA project
            import urllib.parse
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            token = qs.get('token', [''])[0]
            if not token:
                self._json(400, {'error': 'token required'}); return
            url = f"{YT_BASE}/api/admin/projects/FPA/timeTrackingSettings/workItemTypes?fields=name,id&$top=50"
            req = urllib.request.Request(url, headers={
                'Accept': 'application/json',
                'Authorization': f'Bearer {token}',
            })
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    types = json.loads(r.read())
                items = [{'id': t['id'], 'name': t['name']} for t in types if t.get('name') and t.get('id')]
                self._json(200, {'types': items})
            except urllib.error.HTTPError as e:
                try:    msg = json.loads(e.read()).get('error_description') or str(e)
                except: msg = str(e)
                self._json(e.code, {'error': msg})
            except Exception as e:
                self._json(502, {'error': str(e)})

        elif self.path == '/api/load':
            try:
                data = json.loads(DATA_FILE.read_text()) if DATA_FILE.exists() else {}
            except Exception:
                data = {}
            self._json(200, data)
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        data = json.loads(self._body() or b'{}')

        if self.path == '/api/save':
            try:
                DATA_FILE.write_text(json.dumps(data, indent=2))
                self._json(200, {'ok': True})
            except Exception as e:
                self._json(500, {'error': str(e)})

        elif self.path == '/api/post-work-item':
            token    = data.get('token', '')
            task_num = data.get('taskNum', '')
            body     = data.get('body', {})
            url = f"{YT_BASE}/api/issues/FPA-{task_num}/timeTracking/workItems?fields=id"
            req = urllib.request.Request(
                url, data=json.dumps(body).encode(), method='POST',
                headers={
                    'Content-Type':  'application/json',
                    'Accept':        'application/json',
                    'Authorization': f'Bearer {token}',
                })
            try:
                with urllib.request.urlopen(req, timeout=15) as r:
                    r.read()
                self._json(200, {'ok': True})
            except urllib.error.HTTPError as e:
                try:    msg = json.loads(e.read()).get('error_description') or str(e)
                except: msg = str(e)
                self._json(e.code, {'error': msg})
            except Exception as e:
                self._json(502, {'error': str(e)})
        else:
            self.send_response(404); self.end_headers()


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == '__main__':
    server = http.server.HTTPServer(('127.0.0.1', PORT), Handler)
    print(f"\n✅  Time Tracker is running!")
    print(f"   Opening http://localhost:{PORT} in your browser…\n")
    print(f"   Press Ctrl+C to stop.\n")

    # open browser after tiny delay so server is ready
    def _open():
        time.sleep(0.4)
        webbrowser.open(f'http://localhost:{PORT}')
    threading.Thread(target=_open, daemon=True).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n👋  Stopped.")

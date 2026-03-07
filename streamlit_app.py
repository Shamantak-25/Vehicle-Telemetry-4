"""
streamlit_app.py — FleetSentinel Dashboard v5 🚀
=================================================
Rounds 1-4: Live Feed · Lookup · Fleet · Charts · Map · Alerts
           Tickets · My Work · Audit · Schedule · Admin
"""
import streamlit as st
import requests
import pandas as pd
import folium
import time
from streamlit_folium import st_folium
from datetime import datetime, timezone, timedelta

st.set_page_config(
    page_title="FleetSentinel",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

API_BASE = "http://localhost:8000"

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=Outfit:wght@300;400;500;600;700;800;900&family=IBM+Plex+Mono:wght@300;400;500&display=swap');

:root {
  --bg-base:     #07080f;
  --bg-surface:  #0d0f1a;
  --bg-raised:   #12152a;
  --bg-hover:    #181c35;
  --border:      rgba(99,102,241,0.15);
  --border-hi:   rgba(99,102,241,0.38);
  --accent:      #6366f1;
  --accent-glow: rgba(99,102,241,0.25);
  --accent2:     #06b6d4;
  --red:         #f43f5e;
  --amber:       #f59e0b;
  --green:       #10b981;
  --text1:       #e8eaf6;
  --text2:       #8b92b8;
  --text3:       #4b5280;
  --font-d:      'Outfit', sans-serif;
  --font-b:      'Space Grotesk', sans-serif;
  --font-m:      'IBM Plex Mono', monospace;
  --r:           12px;
  --r-sm:        8px;
}

/* ── Base ── */
.stApp {
  background: var(--bg-base) !important;
  background-image:
    radial-gradient(ellipse 80% 50% at 20% 0%,  rgba(99,102,241,0.08) 0%, transparent 60%),
    radial-gradient(ellipse 60% 40% at 80% 100%, rgba(6,182,212,0.05)  0%, transparent 60%);
  color: var(--text1);
  font-family: var(--font-b);
}
.main .block-container { padding-top: 20px !important; max-width: 1400px !important; }

/* ── Sidebar ── */
[data-testid="stSidebar"] {
  background: var(--bg-surface) !important;
  border-right: 1px solid var(--border) !important;
}

/* ── Metrics ── */
[data-testid="stMetric"] {
  background: var(--bg-raised) !important;
  border: 1px solid var(--border) !important;
  border-radius: var(--r) !important;
  padding: 16px !important;
  position: relative; overflow: hidden;
  transition: border-color .2s, transform .2s, box-shadow .2s;
}
[data-testid="stMetric"]:hover {
  border-color: var(--border-hi) !important;
  transform: translateY(-3px);
  box-shadow: 0 12px 32px rgba(99,102,241,0.15) !important;
}
[data-testid="stMetric"]::before {
  content: '';
  position: absolute; top: 0; left: 0; right: 0; height: 2px;
  background: linear-gradient(90deg, var(--accent), var(--accent2));
}
[data-testid="stMetricValue"] {
  color: var(--text1) !important; font-family: var(--font-d) !important;
  font-size: 22px !important; font-weight: 700 !important; letter-spacing: -0.5px !important;
}
[data-testid="stMetricLabel"] {
  color: var(--text3) !important; font-family: var(--font-m) !important;
  font-size: 10px !important; letter-spacing: 1.5px !important; text-transform: uppercase !important;
}

/* ── Buttons ── */
.stButton > button {
  background: linear-gradient(135deg, var(--accent), #4f46e5) !important;
  color: white !important; border: none !important;
  border-radius: var(--r-sm) !important; height: 2.6em !important; width: 100% !important;
  font-family: var(--font-b) !important; font-weight: 600 !important; font-size: 13px !important;
  transition: all .2s ease !important; position: relative !important; overflow: hidden !important;
}
.stButton > button:hover {
  background: linear-gradient(135deg, #818cf8, var(--accent)) !important;
  transform: translateY(-2px) !important;
  box-shadow: 0 8px 24px rgba(99,102,241,0.4) !important;
}
.stButton > button:active { transform: translateY(0) !important; }

/* ── Inputs ── */
.stTextInput > div > div > input,
.stTextArea > div > div > textarea,
.stNumberInput > div > div > input {
  background: var(--bg-raised) !important; color: var(--text1) !important;
  border: 1px solid var(--border) !important; border-radius: var(--r-sm) !important;
  font-family: var(--font-m) !important; font-size: 13px !important; transition: border-color .2s !important;
}
.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus {
  border-color: var(--accent) !important;
  box-shadow: 0 0 0 3px rgba(99,102,241,0.2) !important;
}
.stSelectbox > div > div, .stMultiSelect > div > div {
  background: var(--bg-raised) !important; color: var(--text1) !important;
  border: 1px solid var(--border) !important; border-radius: var(--r-sm) !important;
  font-family: var(--font-b) !important;
}

/* ── Tabs ── */
.stTabs [data-baseweb="tab-list"] {
  background: var(--bg-surface) !important; border-radius: var(--r) !important;
  padding: 5px !important; gap: 2px !important; border: 1px solid var(--border) !important;
}
.stTabs [data-baseweb="tab"] {
  color: var(--text3) !important; font-family: var(--font-b) !important;
  font-weight: 500 !important; font-size: 13px !important;
  border-radius: var(--r-sm) !important; padding: 8px 18px !important; transition: all .15s !important;
}
.stTabs [data-baseweb="tab"]:hover { color: var(--text2) !important; }
.stTabs [aria-selected="true"] {
  background: linear-gradient(135deg, var(--accent), #4f46e5) !important;
  color: white !important; font-weight: 600 !important;
  box-shadow: 0 4px 12px rgba(99,102,241,0.35) !important;
}

/* ── Misc ── */
.stSlider > div > div > div { background: var(--accent) !important; }
.stCheckbox > label { color: var(--text2) !important; font-family: var(--font-b) !important; }
[data-testid="stDataFrame"] { border: 1px solid var(--border) !important; border-radius: var(--r) !important; overflow: hidden !important; }
[data-testid="stExpander"] { background: var(--bg-raised) !important; border: 1px solid var(--border) !important; border-radius: var(--r) !important; }
[data-testid="stAlert"] { border-radius: var(--r) !important; }
[data-testid="stCaptionContainer"] p { color: var(--text3) !important; font-family: var(--font-m) !important; font-size: 10px !important; }
[data-testid="stToggle"] label { font-family: var(--font-b) !important; }
[data-testid="stDateInput"] input, [data-testid="stTimeInput"] input {
  background: var(--bg-raised) !important; border: 1px solid var(--border) !important;
  border-radius: var(--r-sm) !important; color: var(--text1) !important; font-family: var(--font-m) !important;
}
hr { border-color: var(--border) !important; margin: 20px 0 !important; }
::-webkit-scrollbar { width: 5px; height: 5px; }
::-webkit-scrollbar-track { background: var(--bg-surface); }
::-webkit-scrollbar-thumb { background: var(--border-hi); border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: var(--accent); }

/* ══════════════════════════════════
   ANIMATIONS
══════════════════════════════════ */
@keyframes fadeIn   { from{opacity:0;transform:translateY(-5px)} to{opacity:1;transform:none} }
@keyframes pulse    { 0%,100%{opacity:1;transform:scale(1)} 50%{opacity:.4;transform:scale(.85)} }
@keyframes spinSlow { from{transform:rotate(0)} to{transform:rotate(360deg)} }
@keyframes ticker   { 0%{transform:translateX(0)} 100%{transform:translateX(-50%)} }
@keyframes floatUp  { 0%,100%{transform:translateY(0)} 50%{transform:translateY(-4px)} }
@keyframes glowBrd  {
  0%,100%{border-color:rgba(99,102,241,0.2);}
  50%    {border-color:rgba(6,182,212,0.45);}
}

/* ── Ticker / Marquee ── */
.ticker-outer {
  width:100%; overflow:hidden;
  background: linear-gradient(90deg, var(--bg-surface), rgba(99,102,241,0.05), var(--bg-surface));
  border-top: 1px solid var(--border); border-bottom: 1px solid var(--border);
  padding: 7px 0; margin: 0 0 20px;
}
.ticker-track {
  display:inline-flex; white-space:nowrap;
  animation: ticker 30s linear infinite;
}
.ticker-track:hover { animation-play-state: paused; }
.t-item { display:inline-block; padding: 0 36px; font-family:var(--font-m); font-size:11px; color:var(--text2); }
.t-item .hi  { color:var(--accent2); font-weight:600; }
.t-item .ok  { color:var(--green);   font-weight:600; }
.t-item .bad { color:var(--red);     font-weight:600; }
.t-item .sep { color:var(--accent); margin:0 6px; }

/* ── Header ── */
.dash-title {
  font-family:var(--font-d); font-size:34px; font-weight:900; letter-spacing:-1.2px; line-height:1;
  background: linear-gradient(135deg, #e8eaf6 30%, #818cf8 65%, var(--accent2) 100%);
  -webkit-background-clip:text; -webkit-text-fill-color:transparent;
}
.dash-sub { font-family:var(--font-m); color:var(--text3); font-size:10px; letter-spacing:2.5px; text-transform:uppercase; margin-top:5px; }

/* ── Live badge ── */
.live-badge {
  display:inline-flex; align-items:center; gap:7px;
  background:rgba(16,185,129,0.08); border:1px solid rgba(16,185,129,0.25);
  border-radius:20px; padding:5px 14px;
  font-family:var(--font-m); font-size:10px; color:var(--green); letter-spacing:2px; text-transform:uppercase;
}
.live-dot { width:7px;height:7px;border-radius:50%;background:var(--green);box-shadow:0 0 8px var(--green);animation:pulse 1.8s infinite; }

/* ── Alert cards ── */
.ac-crit {
  background:linear-gradient(135deg,rgba(244,63,94,.07),rgba(244,63,94,.02));
  border:1px solid rgba(244,63,94,.22); border-left:3px solid var(--red);
  border-radius:var(--r); padding:14px 16px; margin-bottom:8px;
  animation:fadeIn .2s ease; position:relative; overflow:hidden;
}
.ac-warn {
  background:linear-gradient(135deg,rgba(245,158,11,.06),rgba(245,158,11,.02));
  border:1px solid rgba(245,158,11,.2); border-left:3px solid var(--amber);
  border-radius:var(--r); padding:14px 16px; margin-bottom:8px; animation:fadeIn .2s ease;
}
.ac-log {
  background:var(--bg-raised); border:1px solid var(--border); border-left:3px solid var(--accent2);
  border-radius:var(--r); padding:14px 16px; margin-bottom:8px;
}
.ac-title { font-family:var(--font-d); font-weight:700; font-size:14px; color:var(--text1); letter-spacing:-.2px; }
.ac-meta  { font-family:var(--font-m); font-size:10px; color:var(--text3); margin-top:5px; }
.ac-msg   { font-size:12.5px; color:var(--text2); margin-top:5px; line-height:1.6; }
.sev-crit { background:rgba(244,63,94,.12);color:var(--red);padding:3px 10px;border-radius:20px;font-family:var(--font-m);font-size:9px;font-weight:600;letter-spacing:1.5px;border:1px solid rgba(244,63,94,.25); }
.sev-warn { background:rgba(245,158,11,.12);color:var(--amber);padding:3px 10px;border-radius:20px;font-family:var(--font-m);font-size:9px;font-weight:600;letter-spacing:1.5px;border:1px solid rgba(245,158,11,.25); }
.sev-log  { background:rgba(6,182,212,.1);color:var(--accent2);padding:3px 10px;border-radius:20px;font-family:var(--font-m);font-size:9px;font-weight:600;letter-spacing:1.5px;border:1px solid rgba(6,182,212,.2); }

/* ── Ticket cards ── */
.tk-ground { background:linear-gradient(135deg,rgba(244,63,94,.07),rgba(244,63,94,.02)); border:1px solid rgba(244,63,94,.2); border-left:4px solid var(--red);   border-radius:var(--r); padding:14px 16px; margin-bottom:8px; }
.tk-pend   { background:var(--bg-raised); border:1px solid var(--border); border-left:4px solid var(--text3); border-radius:var(--r); padding:14px 16px; margin-bottom:8px; }
.tk-appr   { background:linear-gradient(135deg,rgba(16,185,129,.06),rgba(16,185,129,.01)); border:1px solid rgba(16,185,129,.2); border-left:4px solid var(--green); border-radius:var(--r); padding:14px 16px; margin-bottom:8px; }
.tk-prog   { background:linear-gradient(135deg,rgba(245,158,11,.06),rgba(245,158,11,.01)); border:1px solid rgba(245,158,11,.2); border-left:4px solid var(--amber); border-radius:var(--r); padding:14px 16px; margin-bottom:8px; }
.tk-title  { font-family:var(--font-d); font-weight:700; font-size:14px; color:var(--text1); letter-spacing:-.2px; }
.tk-meta   { font-family:var(--font-m); font-size:10px; color:var(--text3); margin-top:4px; }
.pri-p0 { background:var(--red);   color:#fff; padding:3px 10px; border-radius:20px; font-size:10px; font-weight:800; font-family:var(--font-m); letter-spacing:1px; }
.pri-p1 { background:var(--amber); color:#000; padding:3px 10px; border-radius:20px; font-size:10px; font-weight:800; font-family:var(--font-m); letter-spacing:1px; }
.pri-p2 { background:var(--accent2);color:#000;padding:3px 10px; border-radius:20px; font-size:10px; font-weight:800; font-family:var(--font-m); letter-spacing:1px; }

/* ── Module pills ── */
.mod-pill      { display:inline-block; background:var(--bg-raised); border:1px solid var(--border); border-radius:20px; padding:3px 11px; font-family:var(--font-m); font-size:10px; color:var(--text2); margin:2px; transition:all .15s; }
.mod-pill.hot  { border-color:rgba(244,63,94,.4); color:var(--red);   background:rgba(244,63,94,.07); }
.mod-pill.warm { border-color:rgba(245,158,11,.4); color:var(--amber); background:rgba(245,158,11,.07); }
.status-on     { background:rgba(16,185,129,.1); color:var(--green); padding:4px 12px; border-radius:20px; font-size:11px; font-weight:600; border:1px solid rgba(16,185,129,.3); font-family:var(--font-m); }
.status-off    { background:rgba(244,63,94,.1);  color:var(--red);   padding:4px 12px; border-radius:20px; font-size:11px; font-weight:600; border:1px solid rgba(244,63,94,.3);  font-family:var(--font-m); }

/* ── Route Timeline ── */
.route-card {
  background:var(--bg-raised); border:1px solid var(--border); border-radius:var(--r);
  padding:20px 22px; margin-bottom:12px;
  position:relative; overflow:hidden;
  animation:glowBrd 4s ease-in-out infinite;
}
.route-card::before {
  content:''; position:absolute; top:0; left:0; width:3px; height:100%;
  background:linear-gradient(180deg, var(--accent), var(--accent2));
}
.route-row  { display:flex; align-items:flex-start; gap:14px; position:relative; }
.route-row + .route-row { margin-top:18px; }
.r-dot { width:13px; height:13px; border-radius:50%; flex-shrink:0; margin-top:2px; }
.r-dot-dep { background:var(--green); box-shadow:0 0 10px rgba(16,185,129,.6); }
.r-dot-arr { background:var(--accent); box-shadow:0 0 10px rgba(99,102,241,.6); }
.r-connector {
  position:absolute; left:6px; top:20px;
  width:2px; height:26px;
  background:linear-gradient(180deg,var(--green),var(--accent)); opacity:.4;
  animation:floatUp 3s ease-in-out infinite;
}
.r-label { font-family:var(--font-m); font-size:9px; color:var(--text3); letter-spacing:2px; text-transform:uppercase; margin-bottom:3px; }
.r-place { font-family:var(--font-d); font-size:15px; font-weight:700; color:var(--text1); }
.r-time  { font-family:var(--font-m); font-size:13px; font-weight:600; color:var(--accent2); margin-top:3px; display:flex; align-items:center; gap:6px; }
.r-badge {
  display:inline-flex; align-items:center; gap:6px;
  background:rgba(99,102,241,.1); border:1px solid rgba(99,102,241,.2);
  border-radius:20px; padding:5px 14px;
  font-family:var(--font-m); font-size:10px; color:var(--accent);
  margin-top:12px; animation:floatUp 3s ease-in-out infinite;
}
.sched-card {
  background:var(--bg-raised); border:1px solid var(--border); border-radius:var(--r);
  padding:16px 18px; margin-bottom:10px;
  border-left:4px solid var(--accent);
  transition:transform .15s, box-shadow .15s;
}
.sched-card:hover { transform:translateX(3px); box-shadow:0 4px 20px rgba(99,102,241,.15); }

/* ── Misc util ── */
.mono { font-family:var(--font-m); }
h4,h5 { font-family:var(--font-d) !important; color:var(--text1) !important; }
h4    { font-size:18px !important; font-weight:700 !important; margin-bottom:12px !important; }
h5    { font-size:14px !important; font-weight:600 !important; }
</style>""", unsafe_allow_html=True)

# ── Session State ───────────────────────────────────────────────────────────
DEFAULTS = {
    "logged_in": False, "token": None, "role": None,
    "full_name": "", "org_id": None, "show_past": False,
    "live_running": False, "map_vehicles": None,
    "last_completed_schedule": None,
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ── API Helpers ─────────────────────────────────────────────────────────────
def auth_headers():
    return {"Authorization": f"Bearer {st.session_state.token}"} if st.session_state.token else {}

def api_get(path, params=None):
    try:
        r = requests.get(f"{API_BASE}{path}", params=params, headers=auth_headers(), timeout=8)
        return r.json() if r.status_code == 200 else None
    except: return None

def api_post(path, data=None, json=None):
    try:
        r = requests.post(f"{API_BASE}{path}", data=data, json=json, headers=auth_headers(), timeout=8)
        return r.json(), r.status_code
    except Exception as e: return {"error": str(e)}, 500

def api_patch(path, json=None):
    try:
        r = requests.patch(f"{API_BASE}{path}", json=json, headers=auth_headers(), timeout=8)
        return r.json(), r.status_code
    except Exception as e: return {"error": str(e)}, 500

# ── Login Page ──────────────────────────────────────────────────────────────
if not st.session_state.logged_in:
    st.markdown("<br><br>", unsafe_allow_html=True)
    _, c, _ = st.columns([1, 1.3, 1])
    with c:
        st.markdown("""
        <div style='background:var(--bg-raised);border:1px solid var(--border);
                    border-radius:24px;padding:36px 32px;
                    box-shadow:0 32px 80px rgba(0,0,0,0.5),0 0 0 1px rgba(99,102,241,0.08) inset'>
          <div style='text-align:center;margin-bottom:32px'>
            <div style='font-size:48px;line-height:1;margin-bottom:12px;animation:floatUp 3s ease-in-out infinite'>⚡</div>
            <div style='font-family:var(--font-d);font-size:36px;font-weight:900;
                        background:linear-gradient(135deg,#e8eaf6 20%,#818cf8 55%,#06b6d4 100%);
                        -webkit-background-clip:text;-webkit-text-fill-color:transparent;
                        letter-spacing:-1.5px;line-height:1.05'>FleetSentinel</div>
            <div style='font-family:var(--font-m);color:var(--text3);font-size:10px;
                        letter-spacing:3px;text-transform:uppercase;margin-top:10px'>
              🚛 Real-Time Fleet Intelligence · Chennai 🌆</div>
          </div>
          <div style='font-family:var(--font-m);font-size:10px;color:var(--text3);
                      letter-spacing:2px;text-transform:uppercase;margin-bottom:6px'>👤 Username</div>
        </div>""", unsafe_allow_html=True)
        username = st.text_input("u", label_visibility="collapsed", placeholder="Enter username")
        st.markdown("""<div style='font-family:var(--font-m);font-size:10px;color:var(--text3);
                    letter-spacing:2px;text-transform:uppercase;margin-top:14px;margin-bottom:6px'>
                    🔑 Password</div>""", unsafe_allow_html=True)
        password = st.text_input("p", type="password", label_visibility="collapsed", placeholder="Enter password")
        st.markdown("""<div style='font-family:var(--font-m);color:var(--text3);
            font-size:10px;margin:18px 0 20px;line-height:2.4;
            background:rgba(99,102,241,0.05);border:1px solid rgba(99,102,241,0.12);
            border-radius:10px;padding:12px 14px'>
            <span style='color:#818cf8'>👑 admin</span> / admin123 &nbsp;·&nbsp;
            <span style='color:#22d3ee'>🏢 owner1</span> / owner123<br>
            <span style='color:#34d399'>🔧 mechanic1</span> / mech123 &nbsp;·&nbsp;
            <span style='color:#f59e0b'>🛡️ insurance1</span> / ins123
        </div>""", unsafe_allow_html=True)
        if st.button("🚀 Sign In →"):
            resp, code = api_post("/auth/login", data={"username": username, "password": password})
            if code == 200:
                st.session_state.logged_in = True
                st.session_state.token     = resp["access_token"]
                st.session_state.role      = resp["role"]
                st.session_state.full_name = resp.get("full_name", username)
                st.session_state.org_id    = resp.get("org_id")
                st.rerun()
            else:
                st.error(f"❌ {resp.get('detail', 'Invalid credentials')}")
    st.stop()

role      = st.session_state.role
full_name = st.session_state.full_name

# ── Utilities ───────────────────────────────────────────────────────────────
def fmt_hours(val):
    try:
        val = float(val); m = int(val * 60); h, mn = divmod(m, 60)
        return f"{h}h {mn}m" if h > 0 else f"{mn} min"
    except: return str(val)

def sev_css(sev):
    s = str(sev).lower()
    if "critical" in s: return "ac-crit", "sev-crit"
    if "warning"  in s: return "ac-warn",  "sev-warn"
    return "ac-log", "sev-log"

def alert_card(a):
    sev = str(a.get("severity", a.get("level", "LOG")))
    card_css, badge_css = sev_css(sev)
    icon  = "🚨" if "critical" in sev.lower() else ("⚠️" if "warning" in sev.lower() else "ℹ️")
    atype = str(a.get("alert_type", a.get("module", ""))).replace("_", " ")
    vid   = a.get("vehicle_id", ""); vtype = a.get("vehicle_type", "")
    msg   = a.get("message", ""); ts = str(a.get("timestamp", ""))[:19]
    src   = a.get("source", "")
    st.markdown(f"""
    <div class='{card_css}'>
        <div style='display:flex;align-items:center;gap:8px;flex-wrap:wrap'>
            <span class='ac-title'>{icon} {atype}</span>
            <span class='{badge_css}'>{sev.upper()}</span>
            {"<span class='sev-log'>"+src+"</span>" if src else ""}
        </div>
        <div class='ac-meta'>🚗 {vid} &nbsp;·&nbsp; {vtype} &nbsp;·&nbsp; 🕐 {ts}</div>
        <div class='ac-msg'>{msg}</div>
    </div>""", unsafe_allow_html=True)

def ticket_card(t, show_actions=False, mechanics=None):
    status  = t.get("status", "pending")
    css_map = {"grounded":"tk-ground","pending":"tk-pend","approved":"tk-appr","in_progress":"tk-prog"}
    css     = css_map.get(status, "tk-pend")
    pri     = t.get("priority", "P1")
    pri_css = {"P0":"pri-p0","P1":"pri-p1","P2":"pri-p2"}.get(pri, "pri-p1")
    tid     = t.get("ticket_id","")
    st.markdown(f"""
    <div class='{css}'>
        <div class='tk-title'>{t.get('vehicle_id','')} — {t.get('service_type','').replace('_',' ')}
            &nbsp;<span class='{pri_css}'>{pri}</span>&nbsp;
            <span class='mono' style='font-size:11px;color:#4a5a72'>{status.upper()}</span>
        </div>
        <div class='tk-meta'>🎫 {tid} &nbsp;·&nbsp; 📅 Due: {str(t.get('due_by',''))[:16]}</div>
        <div class='ac-msg' style='margin-top:5px'>{str(t.get('trigger_reason',''))[:140]}</div>
    </div>""", unsafe_allow_html=True)
    if show_actions and role in ("owner", "super_admin"):
        cols = st.columns(4)
        if status == "pending":
            if cols[0].button("✅ Approve", key=f"appr_{tid}"):
                res, code = api_patch(f"/api/tickets/{tid}/approve", json={"notes":""})
                st.success(res.get("message","Approved")) if code==200 else st.error(str(res))
                st.rerun()
            if pri != "P0":
                if cols[1].button("⏰ Delay", key=f"delay_{tid}"):
                    reason = st.text_input("Delay reason", key=f"dr_{tid}")
                    if reason:
                        res, code = api_patch(f"/api/tickets/{tid}/delay", json={"delay_reason":reason})
                        st.info(res.get("message","")) if code==200 else st.error(str(res))
                        st.rerun()
        if status == "approved" and mechanics:
            mmap   = {m["full_name"]: m["user_id"] for m in mechanics}
            chosen = cols[0].selectbox("Mechanic", list(mmap.keys()), key=f"sel_{tid}")
            if cols[1].button("🔧 Assign", key=f"asgn_{tid}"):
                res, code = api_patch(f"/api/tickets/{tid}/assign", json={"mechanic_id":mmap[chosen]})
                st.success(res.get("message","Assigned")) if code==200 else st.error(str(res))
                st.rerun()

def display_metrics(rec):
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("🚀 Speed",       f"{rec.get('speed','N/A')} km/h")
    c2.metric("⚙️ RPM",         f"{int(rec.get('rpm',0))}" if isinstance(rec.get('rpm'),(int,float)) else "N/A")
    c3.metric("🌡️ Engine Temp", f"{rec.get('engine_temp','N/A')} °C")
    c4.metric("💧 Coolant",     f"{rec.get('coolant_temp','N/A')} °C")
    c5,c6,c7,c8 = st.columns(4)
    c5.metric("⛽ Fuel",         f"{rec.get('fuel_level','N/A')} %")
    c6.metric("🔋 Battery",      f"{rec.get('battery_level','N/A')} %")
    c7.metric("🛢️ Oil Pressure", f"{rec.get('oil_pressure','N/A')} PSI")
    c8.metric("⏱️ Run Time",     fmt_hours(rec.get('running_hours',0)))
    c9,c10,c11,c12 = st.columns(4)
    c9.metric("📳 Vibration",   f"{rec.get('engine_vibration','N/A')}")
    c10.metric("💨 Turbo",      f"{rec.get('turbo_boost',0)} PSI")
    c11.metric("⚡ Alternator", f"{rec.get('alternator_voltage','N/A')} V")
    c12.metric("📍 Odometer",   f"{rec.get('odometer',0):.0f} km")
    t1,t2,t3,t4 = st.columns(4)
    t1.metric("🔵 Tyre FL", f"{rec.get('tyre_pressure_fl','N/A')} PSI")
    t2.metric("🔵 Tyre FR", f"{rec.get('tyre_pressure_fr','N/A')} PSI")
    t3.metric("🔵 Tyre RL", f"{rec.get('tyre_pressure_rl','N/A')} PSI")
    t4.metric("🔵 Tyre RR", f"{rec.get('tyre_pressure_rr','N/A')} PSI")
    s1,s2,s3,s4 = st.columns(4)
    s1.metric("🏥 Health",      f"{rec.get('health_score',100)}")
    s2.metric("🏆 Safety",      f"{rec.get('driver_safety_score',100)}")
    s3.metric("🔧 Maintenance", "⚠️ Required" if rec.get("maintenance_required") else "✅ OK")
    s4.metric("📦 Load",        f"{rec.get('load_weight_pct',0)} %")
    if rec.get("active_fault"):
        st.error(f"🚨 Active Fault: **{rec['active_fault']}** — {rec.get('fault_severity','')}")
    if rec.get("harsh_braking") or rec.get("harsh_acceleration"):
        st.warning("⚠️ Harsh Event Detected — Check Driver Behaviour")

def route_timeline_html(pickup, dropoff, dep_time, arr_time, duration_mins, vehicle_id=""):
    """Render a visual route timeline with departure/arrival times."""
    return f"""
    <div class='route-card' style='padding-left:24px'>
        <div style='font-family:var(--font-m);font-size:9px;color:var(--text3);
                    letter-spacing:2px;text-transform:uppercase;margin-bottom:16px'>
            🗺️ Route Plan {"· 🚛 "+vehicle_id if vehicle_id else ""}
        </div>
        <div class='route-row'>
            <div class='r-dot r-dot-dep'></div>
            <div>
                <div class='r-label'>📍 Departure</div>
                <div class='r-place'>{pickup or "Source"}</div>
                <div class='r-time'>🟢 {dep_time}</div>
            </div>
        </div>
        <div class='r-connector'></div>
        <div class='route-row' style='margin-top:24px'>
            <div class='r-dot r-dot-arr'></div>
            <div>
                <div class='r-label'>🏁 Arrival</div>
                <div class='r-place'>{dropoff or "Destination"}</div>
                <div class='r-time'>🔵 {arr_time}</div>
            </div>
        </div>
        <div class='r-badge'>⏱️ Estimated Journey: <b>{duration_mins} min</b></div>
    </div>"""

# ── Header ──────────────────────────────────────────────────────────────────
try:
    counts = requests.get(f"{API_BASE}/api/alerts/count", timeout=3).json()
except:
    counts = {"critical": 0, "warning": 0, "total": 0}

role_icons = {"super_admin":"👑","owner":"🏢","mechanic":"🔧","insurance":"🛡️"}
role_colors = {"super_admin":"#6366f1","owner":"#06b6d4","mechanic":"#10b981","insurance":"#f59e0b"}
rc = role_colors.get(role, "#8b92b8")
ri = role_icons.get(role, "👤")

hdr, bell = st.columns([10, 1])
with hdr:
    st.markdown(f"""
    <div style='padding:4px 0 8px'>
        <div class='dash-title'>⚡ FleetSentinel</div>
        <div class='dash-sub'>🚛 Chennai Fleet · 100 Vehicles · 
            <span style='color:{rc};font-weight:600'>{ri} {role.upper()}</span> · {full_name}
        </div>
    </div>""", unsafe_allow_html=True)
with bell:
    st.markdown("<br>", unsafe_allow_html=True)
    if counts.get("total", 0) > 0:
        st.markdown(f"""<div style='text-align:center;background:rgba(244,63,94,0.08);
            border:1px solid rgba(244,63,94,0.2);border-radius:12px;padding:10px 6px'>
            <div style='font-size:22px'>🔔</div>
            <div style='font-family:var(--font-m);font-size:11px;color:var(--red);font-weight:700'>{counts.get('critical',0)} crit</div>
            <div style='font-family:var(--font-m);font-size:10px;color:var(--amber)'>{counts.get('warning',0)} warn</div>
        </div>""", unsafe_allow_html=True)
    else:
        st.markdown("""<div style='text-align:center;background:rgba(16,185,129,0.06);
            border:1px solid rgba(16,185,129,0.2);border-radius:12px;padding:10px 6px'>
            <div style='font-size:22px'>🔕</div>
            <div style='font-family:var(--font-m);font-size:10px;color:var(--green)'>all clear</div>
        </div>""", unsafe_allow_html=True)

# ── Marquee Ticker ──────────────────────────────────────────────────────────
crit_n = counts.get("critical", 0)
warn_n = counts.get("warning",  0)
status_blurb = (f'<span class="bad">🔴 {crit_n} CRITICAL</span>' if crit_n > 0 else '<span class="ok">✅ ALL CLEAR</span>')
items_html = (
    f'<span class="t-item">⚡ FleetSentinel <span class="sep">|</span> Chennai Fleet Command</span>'
    f'<span class="t-item">🚛 100 Vehicles Active <span class="sep">|</span> {status_blurb}</span>'
    f'<span class="t-item">🌡️ Live Telemetry <span class="sep">|</span> <span class="hi">Round 4 Online</span></span>'
    f'<span class="t-item">📡 Real-Time Fault Detection <span class="sep">|</span> 14 AI Modules</span>'
    f'<span class="t-item">🔵 {warn_n} Warnings Active <span class="sep">|</span> 🗺️ Chennai Metro Area</span>'
    f'<span class="t-item">⚙️ Priority Scheduling <span class="sep">|</span> Smart Dispatch Enabled</span>'
    f'<span class="t-item">🛡️ Insurance Audit <span class="sep">|</span> 🔧 Mechanic Work Queue</span>'
)
# Double items so seamless loop
st.markdown(f"""
<div class='ticker-outer'>
  <div class='ticker-track'>{items_html}{items_html}</div>
</div>""", unsafe_allow_html=True)

# ── Tab List ─────────────────────────────────────────────────────────────────
base_tabs = ["⚡ Live Feed", "🔍 Lookup", "🚘 Fleet", "📈 Charts", "🗺️ Map", "🚨 Alerts"]
extra_tabs = []
if role in ("owner", "super_admin"):     extra_tabs.append("🎫 Tickets")
if role in ("mechanic", "super_admin"):  extra_tabs.append("🔧 My Work")
if role in ("insurance", "super_admin"): extra_tabs.append("🔎 Audit")
if role in ("owner", "super_admin"):     extra_tabs.append("📅 Schedule")
if role == "super_admin":                extra_tabs.append("⚙️ Admin")

all_tabs = base_tabs + extra_tabs
tabs     = st.tabs(all_tabs)

# ── TAB 0 — ⚡ LIVE FEED ────────────────────────────────────────────────────
with tabs[0]:
    ctrl1, ctrl2, ctrl3, ctrl4 = st.columns([2,1,1,2])
    with ctrl1:
        auto = st.toggle("🔄 Auto-Refresh (5s)", value=st.session_state.live_running)
        st.session_state.live_running = auto
    with ctrl2: limit = st.selectbox("Show", [25,50,100,200], index=1, label_visibility="collapsed")
    with ctrl3: sev_filter = st.selectbox("Sev", ["All","CRITICAL","WARNING"], label_visibility="collapsed")
    with ctrl4: vtype_filter = st.selectbox("Type", ["All","SCOOTY","BIKE","CAR","PICKUP","VAN","TRUCK","BUS"], label_visibility="collapsed")

    stat_ph = st.empty(); mod_ph = st.empty()
    st.divider()
    feed_ph = st.empty()

    def fetch_live():
        params = {"limit": limit, "unresolved_only": False}
        if sev_filter   != "All": params["severity"]     = sev_filter.lower()
        if vtype_filter != "All": params["vehicle_type"] = vtype_filter
        return api_get("/api/alerts", params=params)

    def render_live(result):
        if not result:
            feed_ph.error("⚠️ Cannot connect to API — is unified_server.py running on port 8000?")
            return
        alerts = result.get("alerts", [])
        crits  = [a for a in alerts if "critical" in str(a.get("severity","")).lower()]
        warns  = [a for a in alerts if "warning"  in str(a.get("severity","")).lower()]
        with stat_ph.container():
            s1,s2,s3,s4,s5 = st.columns(5)
            s1.metric("🔴 Critical",  len(crits))
            s2.metric("🟡 Warning",   len(warns))
            s3.metric("📋 Total",     len(alerts))
            s4.metric("🚗 Vehicles",  len({a.get("vehicle_id") for a in alerts}))
            s5.metric("🕐 Updated",   datetime.now().strftime("%H:%M:%S"))
        modules = {}
        for a in alerts:
            mod = a.get("source", a.get("module",""))
            if mod:
                sev = str(a.get("severity","")).lower()
                if mod not in modules or "critical" in sev: modules[mod] = sev
        if modules:
            pills = "".join(
                f"<span class='mod-pill {'hot' if 'critical' in s else ('warm' if 'warning' in s else '')}'>"
                f"{m.replace('Detector','').replace('_',' ')}</span>"
                for m, s in sorted(modules.items()))
            with mod_ph.container():
                st.markdown(f"<div style='margin-bottom:4px'><span class='mono' style='font-size:10px;color:#4a5a72;letter-spacing:2px'>🤖 ACTIVE AI MODULES</span></div>{pills}", unsafe_allow_html=True)
        if not alerts:
            feed_ph.success("✅ No active alerts — all 100 vehicles operating normally!")
            return
        with feed_ph.container():
            for a in alerts: alert_card(a)

    render_live(fetch_live())
    if st.session_state.live_running:
        st.markdown("<div class='live-badge'><div class='live-dot'></div>LIVE · refreshes every 5s</div>", unsafe_allow_html=True)
        time.sleep(5); st.rerun()
    else:
        if st.button("↺ Refresh Now", key="manual_rf"): st.rerun()

# ── TAB 1 — 🔍 LOOKUP ───────────────────────────────────────────────────────
with tabs[1]:
    st.markdown("#### 🔍 Vehicle Lookup")
    c1,c2 = st.columns(2)
    with c1: vid_input = st.text_input("🚗 Vehicle ID", placeholder="e.g. TRUCK-001, CAR-005")
    with c2: st.selectbox("🏷️ Filter by Type", ["All","SCOOTY","BIKE","CAR","PICKUP","VAN","TRUCK","BUS"])
    bc1,bc2 = st.columns(2)
    with bc1:
        if st.button("📅 Toggle Past Data"): st.session_state.show_past = not st.session_state.show_past
    with bc2: fetch_now = st.button("⚡ Get Latest Reading")

    if st.session_state.show_past:
        st.markdown("##### 🕐 Select Date & Time")
        dc1,dc2 = st.columns(2)
        with dc1: sel_date = st.date_input("📆 Date")
        with dc2: sel_time = st.time_input("⏰ Time")
        sel_dt = datetime.combine(sel_date, sel_time).replace(tzinfo=timezone.utc)
        diff   = datetime.now(timezone.utc) - sel_dt
        layer  = ("🔥 HOT — raw per-second" if diff<=timedelta(hours=1) else
                  "🌡️ WARM — per-minute"   if diff<=timedelta(days=1)  else
                  "❄️ COLD — hourly"        if diff<=timedelta(days=3)  else
                  "🧊 ARCHIVE — daily"      if diff<=timedelta(days=365) else "📦 PERMANENT — yearly")
        st.info(f"**Storage Layer:** {layer}")
        if st.button("🔍 Search Past Records"):
            if not vid_input.strip(): st.warning("⚠️ Enter a Vehicle ID first")
            else:
                with st.spinner("⏳ Querying smart storage..."):
                    res = api_get(f"/api/telemetry/{vid_input.strip().upper()}/smart",
                                  params={"selected_datetime": sel_dt.isoformat()})
                    if res:
                        st.success(f"✅ {res.get('total_records',0)} records · Layer: {res.get('storage_layer','')}")
                        if res.get("data"): display_metrics(res["data"][0])
                        if res.get("data") and len(res["data"])>1:
                            st.dataframe(pd.DataFrame(res["data"]).drop(columns=["_id"],errors="ignore"), use_container_width=True)
                    else: st.error(f"❌ No data found for {vid_input.strip().upper()}")
    if fetch_now:
        if not vid_input.strip(): st.warning("⚠️ Enter a Vehicle ID first")
        else:
            with st.spinner("⚡ Fetching live telemetry..."):
                rec = api_get(f"/api/telemetry/{vid_input.strip().upper()}/latest")
                if rec:
                    st.success(f"⚡ Live reading — **{vid_input.strip().upper()}**")
                    display_metrics(rec)
                else: st.error(f"❌ No telemetry found for {vid_input.strip().upper()}")

# ── TAB 2 — 🚘 FLEET SUMMARY ────────────────────────────────────────────────
with tabs[2]:
    st.markdown("#### 🚘 Fleet Health Matrix")
    if st.button("🔄 Load All 100 Vehicles"):
        with st.spinner("🌐 Loading fleet data..."):
            result = api_get("/api/vehicles/summary")
            if result:
                vehicles = result["vehicles"]
                df = pd.DataFrame(vehicles)
                ka,kb,kc,kd,ke,kf = st.columns(6)
                ka.metric("🚗 Vehicles",   result['total_vehicles'])
                kb.metric("🚀 Avg Speed",  f"{df['speed'].mean():.1f} km/h" if len(df) else "N/A")
                kc.metric("🌡️ Avg Temp",   f"{df['engine_temp'].mean():.1f} °C" if len(df) else "N/A")
                kd.metric("⛽ Avg Fuel",   f"{df['fuel_level'].mean():.1f} %" if len(df) else "N/A")
                ke.metric("🏥 Avg Health", f"{df['health_score'].mean():.1f}" if len(df) else "N/A")
                kf.metric("🔧 Need Maint", int(df['maintenance_required'].sum()) if len(df) else 0)
                st.divider()
                st.caption("🟢 Healthy (≥70)  🟡 Fair (40–69)  🔴 Poor (<40)  🔧 Maintenance Required")
                cols6 = st.columns(6)
                for i, v in enumerate(vehicles):
                    hs = v.get("health_score", 100)
                    color = "#10b981" if hs>=70 else "#f59e0b" if hs>=40 else "#f43f5e"
                    bg    = "rgba(16,185,129,.06)" if hs>=70 else "rgba(245,158,11,.06)" if hs>=40 else "rgba(244,63,94,.06)"
                    maint = " 🔧" if v.get("maintenance_required") else ""
                    cols6[i%6].markdown(
                        f"<div style='background:{bg};border:1px solid {color}33;border-top:2px solid {color};"
                        f"border-radius:8px;padding:8px 4px;text-align:center;margin:2px;"
                        f"transition:transform .15s' "
                        f"onmouseover=\"this.style.transform='scale(1.07)'\" "
                        f"onmouseout=\"this.style.transform='scale(1)'\">"
                        f"<div style='font-family:var(--font-m);font-size:9px;color:#8b92b8'>{v['vehicle_id']}</div>"
                        f"<div style='font-family:var(--font-d);font-size:15px;font-weight:800;color:{color}'>{hs:.0f}</div>"
                        f"<div style='font-size:9px'>{maint}</div></div>",
                        unsafe_allow_html=True)
                st.divider()
                show_cols = ["vehicle_id","vehicle_type","speed","engine_temp","rpm","fuel_level",
                             "battery_level","health_score","driver_safety_score","maintenance_required","driving_mode"]
                st.dataframe(df[[c for c in show_cols if c in df.columns]], use_container_width=True)
            else: st.error("❌ Failed to load fleet data")

# ── TAB 3 — 📈 CHARTS ───────────────────────────────────────────────────────
with tabs[3]:
    st.markdown("#### 📈 Telemetry Charts")
    cc1,cc2 = st.columns(2)
    with cc1: chart_vid  = st.text_input("🚗 Vehicle ID", placeholder="e.g. TRUCK-001", key="chart_vid")
    with cc2: chart_mins = st.slider("⏱️ Minutes back", 1, 60, 10)
    chart_group = st.selectbox("📊 Chart Group", [
        "🚀 Core (Speed, RPM, Temp)", "🏎️ Driver Behaviour",
        "⚙️ Engine Health", "🔵 Tyre Pressures",
        "⛽ Resources (Fuel, Battery)", "🏥 Scores (Health, Safety)"])
    if st.button("📈 Generate Charts"):
        if not chart_vid.strip(): st.warning("⚠️ Enter a Vehicle ID")
        else:
            vid = chart_vid.strip().upper()
            with st.spinner("⏳ Loading chart data..."):
                result = api_get(f"/api/telemetry/{vid}", params={"minutes":chart_mins})
                if result and result.get("data"):
                    df = pd.DataFrame(result["data"])
                    df["timestamp"] = pd.to_datetime(df["timestamp"])
                    df = df.sort_values("timestamp")
                    st.success(f"✅ {result['total_records']} data points for **{vid}** · last {chart_mins} min")
                    if   "Core"      in chart_group:
                        st.markdown("**🚀 Speed (km/h)**"); st.line_chart(df.set_index("timestamp")[["speed"]])
                        st.markdown("**⚙️ RPM**");           st.line_chart(df.set_index("timestamp")[["rpm"]])
                        st.markdown("**🌡️ Temperatures**");  st.line_chart(df.set_index("timestamp")[["engine_temp","coolant_temp"]])
                    elif "Driver"    in chart_group:
                        st.markdown("**🦶 Brake & Accelerator**"); st.line_chart(df.set_index("timestamp")[["brake_pressure","accelerator_pct"]])
                        st.markdown("**🔄 Steering Angle**");       st.line_chart(df.set_index("timestamp")[["steering_angle"]])
                    elif "Engine"    in chart_group:
                        st.markdown("**🛢️ Oil Pressure (PSI)**");   st.line_chart(df.set_index("timestamp")[["oil_pressure"]])
                        st.markdown("**📳 Vibration**");            st.line_chart(df.set_index("timestamp")[["engine_vibration"]])
                        if "turbo_boost" in df.columns:
                            st.markdown("**💨 Turbo Boost**");     st.line_chart(df.set_index("timestamp")[["turbo_boost"]])
                        st.markdown("**⚡ Alternator (V)**");      st.line_chart(df.set_index("timestamp")[["alternator_voltage"]])
                    elif "Tyre"      in chart_group:
                        st.markdown("**🔵 All 4 Tyre Pressures (PSI)**")
                        st.line_chart(df.set_index("timestamp")[["tyre_pressure_fl","tyre_pressure_fr","tyre_pressure_rl","tyre_pressure_rr"]])
                    elif "Resources" in chart_group:
                        st.markdown("**⛽ Fuel & 🔋 Battery (%)**")
                        st.line_chart(df.set_index("timestamp")[["fuel_level","battery_level"]])
                    elif "Scores"    in chart_group:
                        st.markdown("**🏥 Health & 🏆 Safety Scores**")
                        st.line_chart(df.set_index("timestamp")[["health_score","driver_safety_score"]])
                else: st.error(f"❌ No data for {vid} in last {chart_mins} mins")

# ── TAB 4 — 🗺️ MAP ──────────────────────────────────────────────────────────
with tabs[4]:
    st.markdown("#### 🗺️ Live Fleet Map — Chennai")
    mc1,mc2,mc3 = st.columns([3,1,1])
    with mc1: st.caption("🟢 Healthy (≥70)  🟡 Fair (40–69)  🔴 Critical (<40)  · Click any vehicle for telemetry")
    with mc2: map_vtype = st.selectbox("🏷️ Filter", ["All","SCOOTY","BIKE","CAR","PICKUP","VAN","TRUCK","BUS"], key="map_vt")
    with mc3: load_btn = st.button("🗺️ Load / Refresh")
    if load_btn:
        with st.spinner("📡 Fetching positions..."):
            result = api_get("/api/vehicles/locations")
            if result: st.session_state.map_vehicles = result["vehicles"]
            else: st.error("❌ Could not load vehicle locations")
    if st.session_state.map_vehicles is not None:
        vehicles = st.session_state.map_vehicles
        if map_vtype != "All": vehicles = [v for v in vehicles if v.get("vehicle_type")==map_vtype]
        m = folium.Map(location=[13.05,80.20], zoom_start=11, tiles="CartoDB dark_matter")
        plotted = 0
        for v in vehicles:
            lat=v.get("latitude",0); lon=v.get("longitude",0)
            if lat==0 and lon==0: continue
            hs    = v.get("health_score",100)
            color = "green" if hs>=70 else ("orange" if hs>=40 else "red")
            popup = f"""<div style='font-family:monospace;min-width:200px;background:#111;color:#cde;padding:10px;border-radius:6px'>
                <b style='color:#6366f1;font-size:14px'>{v['vehicle_id']}</b> <span style='color:#4a5a72'>({v.get('vehicle_type','')})</span><br><br>
                🚀 {v.get('speed',0):.1f} km/h &nbsp;|&nbsp; 🏥 {hs}<br>
                🌡️ {v.get('engine_temp',0):.1f}°C &nbsp;|&nbsp; ⛽ {v.get('fuel_level',0):.1f}%<br>
                {'<span style="color:#f43f5e">⚠️ MAINTENANCE REQUIRED</span>' if v.get('maintenance_required') else '<span style="color:#10b981">✅ OK</span>'}
            </div>"""
            folium.CircleMarker(location=[lat,lon], radius=7, color=color,
                fill=True, fill_color=color, fill_opacity=0.85,
                popup=folium.Popup(popup, max_width=220),
                tooltip=f"{v['vehicle_id']} | HS:{hs}").add_to(m)
            plotted += 1
        st_folium(m, width=None, height=540, returned_objects=[])
        st.success(f"✅ {plotted} vehicles plotted · last loaded {datetime.now().strftime('%H:%M:%S')}")
    else:
        st.info("👆 Click **🗺️ Load / Refresh** to fetch positions")

# ── TAB 5 — 🚨 ALERTS ───────────────────────────────────────────────────────
with tabs[5]:
    st.markdown("#### 🚨 Alert History")
    fa1,fa2,fa3,fa4 = st.columns(4)
    with fa1: fvid   = st.text_input("🚗 Vehicle ID", placeholder="optional")
    with fa2: fsev   = st.selectbox("⚠️ Severity", ["All","critical","warning"])
    with fa3: funres = st.checkbox("🔴 Unresolved only", value=True)
    with fa4: flimit = st.number_input("📋 Limit", 10, 500, 100, 10)
    if st.button("🔄 Load Alert History"):
        with st.spinner("⏳ Loading..."):
            params = {"limit":int(flimit),"unresolved_only":funres}
            if fvid.strip():  params["vehicle_id"] = fvid.strip().upper()
            if fsev != "All": params["severity"]   = fsev
            result = api_get("/api/alerts", params=params)
            if result:
                alerts = result["alerts"]
                crits  = [a for a in alerts if "critical" in str(a.get("severity","")).lower()]
                warns  = [a for a in alerts if "warning"  in str(a.get("severity","")).lower()]
                ac1,ac2,ac3 = st.columns(3)
                ac1.metric("🔴 Critical", len(crits))
                ac2.metric("🟡 Warning",  len(warns))
                ac3.metric("📋 Total",    len(alerts))
                st.divider()
                if not alerts: st.success("✅ No alerts — fleet operating normally!")
                else:
                    for a in alerts: alert_card(a)
            else: st.error("❌ Failed to load alerts")

# ── TAB — 🎫 TICKETS ─────────────────────────────────────────────────────────
if "🎫 Tickets" in all_tabs:
    with tabs[all_tabs.index("🎫 Tickets")]:
        st.markdown("#### 🎫 Maintenance Tickets")
        mechanics_data = api_get("/api/mechanics")
        mechanics      = mechanics_data.get("mechanics",[]) if mechanics_data else []
        sub1,sub2 = st.tabs(["📋 All Tickets","➕ Create Ticket"])
        with sub1:
            tf1,tf2,tf3 = st.columns(3)
            with tf1: f_status   = st.selectbox("Status",   ["All","grounded","pending","approved","in_progress","completed"])
            with tf2: f_priority = st.selectbox("Priority", ["All","P0","P1","P2"])
            with tf3: f_source   = st.selectbox("Source",   ["All","auto","manual"])
            if st.button("🔄 Load Tickets"):
                params = {}
                if f_status   != "All": params["status"]   = f_status
                if f_priority != "All": params["priority"]  = f_priority
                if f_source   != "All": params["source"]    = f_source
                result = api_get("/api/tickets", params=params)
                if result:
                    cts = result.get("counts",{})
                    c1,c2,c3,c4,c5 = st.columns(5)
                    c1.metric("🔴 Grounded",    cts.get("grounded",0))
                    c2.metric("⏳ Pending",      cts.get("pending",0))
                    c3.metric("✅ Approved",     cts.get("approved",0))
                    c4.metric("🔧 In Progress",  cts.get("in_progress",0))
                    c5.metric("✔️ Completed",    cts.get("completed",0))
                    st.divider()
                    for t in result.get("tickets",[]): ticket_card(t, show_actions=True, mechanics=mechanics)
                else: st.error("❌ Failed to load tickets")
        with sub2:
            st.markdown("##### ➕ Create Manual Ticket")
            mv1,mv2 = st.columns(2)
            with mv1: new_vid  = st.text_input("🚗 Vehicle ID", placeholder="TRUCK-001")
            with mv2: new_svc  = st.text_input("🔧 Service Type", placeholder="OIL_SYSTEM_SERVICE")
            mp1,mp2 = st.columns(2)
            with mp1: new_priority = st.selectbox("⚠️ Priority",["P1","P0","P2"])
            with mp2: new_due      = st.date_input("📅 Due By")
            new_reason = st.text_area("📝 Trigger Reason", placeholder="Why is this service needed?")
            if st.button("➕ Create Ticket"):
                if not new_vid.strip() or not new_svc.strip() or not new_reason.strip():
                    st.warning("⚠️ Fill in Vehicle ID, Service Type and Reason")
                else:
                    body = {"vehicle_id":new_vid.strip().upper(),"service_type":new_svc.strip().upper(),
                            "priority":new_priority,"trigger_reason":new_reason,
                            "due_by":datetime.combine(new_due,datetime.min.time()).isoformat()}
                    res,code = api_post("/api/tickets",json=body)
                    st.success(f"✅ Ticket created: {res.get('ticket_id','')}") if code==200 else st.error(str(res))

# ── TAB — 🔧 MY WORK ─────────────────────────────────────────────────────────
if "🔧 My Work" in all_tabs:
    with tabs[all_tabs.index("🔧 My Work")]:
        st.markdown(f"#### 🔧 My Work Queue — {full_name}")
        if st.button("🔄 Load My Work"):
            result = api_get("/api/stats/mechanic")
            if result:
                c1,c2,c3 = st.columns(3)
                c1.metric("📋 My Tickets",  result["counts"]["assigned"])
                c2.metric("📥 Unassigned",  result["counts"]["unassigned"])
                c3.metric("📅 Due Today",   result["counts"].get("due_today",0))
                st.divider()
                if result["my_tickets"]:
                    st.markdown("##### 🔧 My Assigned Work")
                    for t in result["my_tickets"]:
                        ticket_card(t)
                        tid = t.get("ticket_id","")
                        if t["status"] == "in_progress":
                            with st.expander(f"✔️ Complete Ticket {tid}"):
                                odo   = st.number_input("📍 Odometer (km)", min_value=0.0, key=f"odo_{tid}")
                                notes = st.text_area("📝 Notes", key=f"notes_{tid}")
                                parts = st.text_input("🔩 Parts replaced (comma-separated)", key=f"parts_{tid}")
                                cost  = st.number_input("💰 Cost (INR)", min_value=0.0, key=f"cost_{tid}")
                                if st.button("✔️ Mark Complete", key=f"comp_{tid}"):
                                    body = {"checklist":[],"notes":notes,"odometer":odo,
                                            "parts_replaced":[p.strip() for p in parts.split(",") if p.strip()],
                                            "cost_estimate": cost if cost>0 else None}
                                    res,code = api_patch(f"/api/tickets/{tid}/complete",json=body)
                                    st.success(res.get("message","Completed")) if code==200 else st.error(str(res))
                                    st.rerun()
                st.divider()
                if result["unassigned"]:
                    st.markdown("##### 📥 Available (Unassigned) Tickets")
                    for t in result["unassigned"]: ticket_card(t)
            else: st.error("❌ Failed to load work queue")

# ── TAB — 🔎 AUDIT ───────────────────────────────────────────────────────────
if "🔎 Audit" in all_tabs:
    with tabs[all_tabs.index("🔎 Audit")]:
        st.markdown("#### 🔎 Vehicle Audit Trail — Insurance View")
        audit_vid = st.text_input("🚗 Vehicle ID to Audit", placeholder="e.g. TRUCK-007")
        if st.button("🔍 Run Audit Report"):
            if not audit_vid.strip(): st.warning("⚠️ Enter a Vehicle ID")
            else:
                with st.spinner("🔍 Running audit..."):
                    result = api_get(f"/api/audit/{audit_vid.strip().upper()}")
                    if result:
                        lvl = result["negligence_level"]
                        lc  = {"HIGH":"#f43f5e","MEDIUM":"#f59e0b","CLEAR":"#10b981"}.get(lvl,"#8b92b8")
                        st.markdown(f"""<div style='background:linear-gradient(135deg,{lc}18,{lc}05);
                            border:1px solid {lc}44;border-left:4px solid {lc};border-radius:12px;
                            padding:20px 22px;margin-bottom:16px'>
                            <div style='font-family:var(--font-d);font-size:22px;font-weight:800;color:{lc}'>
                                🛡️ Negligence Level: {lvl}</div>
                        </div>""", unsafe_allow_html=True)
                        c1,c2,c3 = st.columns(3)
                        c1.metric("🚨 Negligence Flags",  len(result["negligence_flags"]))
                        c2.metric("📋 Total Alerts",       result["alerts_total"])
                        c3.metric("🔧 Services Performed", result["total_services"])
                        if result["negligence_flags"]:
                            st.markdown("##### ⚠️ Flags")
                            for f in result["negligence_flags"]:
                                css = "ac-crit" if f["severity"]=="HIGH" else "ac-warn"
                                st.markdown(f"<div class='{css}'><strong>{f['type']}</strong><br>{f['description']}</div>", unsafe_allow_html=True)
                        if result["service_history"]:
                            st.markdown("##### 🔧 Service History")
                            df = pd.DataFrame(result["service_history"]).drop(columns=["_id"],errors="ignore")
                            st.dataframe(df, use_container_width=True)
                        for a in result["alerts"][:20]: alert_card(a)
                    else: st.error(f"❌ Could not audit {audit_vid.strip().upper()}")

# ── TAB — 📅 SCHEDULE ────────────────────────────────────────────────────────
if "📅 Schedule" in all_tabs:
    with tabs[all_tabs.index("📅 Schedule")]:
        st.markdown("#### 📅 Fleet Governance & Priority Scheduling")

        sched_sub = st.tabs(["➕ Create Task","📋 All Tasks","🗓️ Schedules","🚦 Availability","🏆 Score Preview"])

        # ── Create Task ──────────────────────────────────────────
        with sched_sub[0]:
            st.markdown("##### ➕ Create New Task")
            tc1, tc2 = st.columns(2)
            with tc1:
                t_title    = st.text_input("📌 Task Title", placeholder="Chennai Port → Ambattur Delivery")
                t_desc     = st.text_area("📝 Description", placeholder="Fragile cargo, urgent", height=80)
                t_priority = st.slider("🔥 Priority (1=low, 10=urgent)", 1, 10, 5)
                t_duration = st.number_input("⏱️ Estimated Duration (mins)", 15, 480, 60)
            with tc2:
                t_vtypes   = st.multiselect("🚛 Required Vehicle Types (empty=any)",
                                             ["SCOOTY","BIKE","CAR","PICKUP","VAN","TRUCK","BUS"])
                t_deadline = st.date_input("📅 Deadline Date")
                t_pickup   = st.text_input("📍 Pickup Address", placeholder="Chennai Port, Royapuram")
                t_dropoff  = st.text_input("🏁 Dropoff Address", placeholder="Ambattur Industrial Estate")

            # ── Departure & Arrival time inputs ──
            st.markdown("---")
            st.markdown("##### 🕐 Journey Schedule")
            st.caption("Set the planned departure time — arrival is auto-calculated from duration")
            jc1, jc2, jc3 = st.columns(3)
            with jc1: dep_date = st.date_input("📆 Departure Date", value=datetime.now().date(), key="dep_d")
            with jc2: dep_time = st.time_input("🟢 Departure Time", value=datetime.now().replace(second=0,microsecond=0).time(), key="dep_t")
            with jc3:
                dep_dt  = datetime.combine(dep_date, dep_time)
                arr_dt  = dep_dt + timedelta(minutes=int(t_duration))
                st.markdown("<br>", unsafe_allow_html=True)
                st.markdown(f"""<div style='background:var(--bg-raised);border:1px solid var(--border);
                    border-radius:8px;padding:12px 14px;font-family:var(--font-m);font-size:11px'>
                    <div style='color:var(--text3);font-size:9px;letter-spacing:2px;text-transform:uppercase;margin-bottom:4px'>🏁 Est. Arrival</div>
                    <div style='color:var(--accent2);font-size:15px;font-weight:700'>{arr_dt.strftime("%d %b · %H:%M")}</div>
                </div>""", unsafe_allow_html=True)

            # Preview timeline
            st.markdown(route_timeline_html(
                t_pickup or "Source (enter above)",
                t_dropoff or "Destination (enter above)",
                dep_dt.strftime("%d %b %Y · %H:%M"),
                arr_dt.strftime("%d %b %Y · %H:%M"),
                int(t_duration)
            ), unsafe_allow_html=True)

            st.markdown("---")
            st.markdown("**📡 GPS Coordinates** (optional — improves vehicle scoring)")
            gps1, gps2, gps3, gps4 = st.columns(4)
            with gps1: t_plat = st.number_input("📍 Pickup Lat", value=13.08, format="%.4f")
            with gps2: t_plng = st.number_input("📍 Pickup Lng", value=80.28, format="%.4f")
            with gps3: t_dlat = st.number_input("🏁 Dropoff Lat", value=13.11, format="%.4f")
            with gps4: t_dlng = st.number_input("🏁 Dropoff Lng", value=80.16, format="%.4f")

            org_for_task = st.session_state.org_id or "ORG-001"
            if role == "super_admin":
                org_for_task = st.text_input("🏢 Org ID", value="ORG-001")

            if st.button("💾 Create Task"):
                if not t_title.strip():
                    st.warning("⚠️ Enter a task title")
                else:
                    body = {
                        "title": t_title, "description": t_desc,
                        "org_id": org_for_task, "priority": t_priority,
                        "required_vehicle_types": t_vtypes,
                        "pickup_lat": t_plat, "pickup_lng": t_plng,
                        "dropoff_lat": t_dlat, "dropoff_lng": t_dlng,
                        "pickup_address": t_pickup, "dropoff_address": t_dropoff,
                        "estimated_duration_mins": t_duration,
                        "departure_time": dep_dt.isoformat(),
                        "arrival_time":   arr_dt.isoformat(),
                        "deadline": datetime.combine(t_deadline, datetime.min.time()).isoformat(),
                    }
                    res, code = api_post("/api/tasks", json=body)
                    if code == 201:
                        st.success(f"✅ Task created: **{res.get('task_id')}**")
                        st.info("🤖 Go to 📋 All Tasks to auto-assign the best vehicle.")
                    else:
                        st.error(f"❌ Failed: {res.get('detail', str(res))}")

        # ── All Tasks ────────────────────────────────────────────
        with sched_sub[1]:
            st.markdown("##### 📋 All Tasks")
            tf1, tf2 = st.columns(2)
            with tf1: f_tstatus = st.selectbox("Status", ["All","open","assigned","in_progress","completed","cancelled"])
            with tf2: st.markdown("<br>", unsafe_allow_html=True)
            if st.button("🔄 Load Tasks"):
                params = {}
                if f_tstatus != "All": params["status"] = f_tstatus
                result = api_get("/api/tasks", params=params)
                if result:
                    tasks_list = result.get("tasks", [])
                    st.success(f"✅ {len(tasks_list)} tasks found")
                    for t in tasks_list:
                        status  = t.get("status", "open")
                        pri     = t.get("priority", 5)
                        css_map = {"open":"tk-pend","assigned":"tk-appr","in_progress":"tk-prog",
                                   "completed":"tk-appr","cancelled":"tk-pend"}
                        css     = css_map.get(status, "tk-pend")
                        pri_bar = "🔴"*min(pri//3+1,3) if pri>=8 else "🟡"*2 if pri>=5 else "🟢"
                        dep_str = str(t.get("departure_time",""))[:16] or "—"
                        arr_str = str(t.get("arrival_time",""))[:16]   or "—"

                        st.markdown(f"""
                        <div class='{css}'>
                            <div class='tk-title'>{t.get('title','')} &nbsp;
                                <span class='mono' style='font-size:11px;color:#4a5a72'>{status.upper()}</span>
                                &nbsp;{pri_bar} P{pri}
                            </div>
                            <div class='tk-meta'>
                                📍 {t.get('pickup_address','') or 'GPS only'} → {t.get('dropoff_address','') or 'GPS only'}
                                &nbsp;·&nbsp; ⏱️ {t.get('estimated_duration_mins',60)} min
                                &nbsp;·&nbsp; 📅 Due: {str(t.get('deadline',''))[:10]}
                            </div>
                            <div class='tk-meta' style='margin-top:5px'>
                                🟢 Departs: <span style='color:var(--accent2)'>{dep_str}</span>
                                &nbsp;·&nbsp;
                                🔵 Arrives: <span style='color:var(--accent)'>{arr_str}</span>
                            </div>
                            <div class='ac-msg'>{t.get('description','')[:120]}</div>
                            {'<div class="ac-msg">🚛 Assigned Vehicle: <b>'+t["assigned_vehicle_id"]+'</b></div>' if t.get("assigned_vehicle_id") else ''}
                        </div>""", unsafe_allow_html=True)

                        tid = t.get("task_id", "")
                        if status == "open":
                            col_a, col_b = st.columns(2)
                            with col_a:
                                if st.button(f"🤖 Auto-Assign", key=f"auto_{tid}"):
                                    res, code = api_post(f"/api/tasks/{tid}/auto-assign")
                                    if code == 200:
                                        st.success(f"✅ {res.get('message')} — Score: {res.get('score')}")
                                        top = res.get("top_candidates", [])
                                        if top:
                                            df_top = pd.DataFrame(top)
                                            df_top["Dispatch Ready"] = df_top.apply(
                                                lambda r: "✅ Ready" if (r.get("health",0) or 0)>=70 else
                                                          "⚠️ Caution" if (r.get("health",0) or 0)>=40 else
                                                          "🚫 Not Ready", axis=1)
                                            st.dataframe(df_top, use_container_width=True)
                                        st.rerun()
                                    else:
                                        st.error(f"❌ {res.get('detail', str(res))}")
                            with col_b:
                                manual_vid = st.text_input("🚗 Manual Vehicle ID", key=f"mvid_{tid}", placeholder="TRUCK-001")
                                if st.button(f"🔧 Manual Assign", key=f"man_{tid}"):
                                    if manual_vid.strip():
                                        res, code = api_post(f"/api/tasks/{tid}/assign",
                                                             json={"vehicle_id": manual_vid.strip().upper()})
                                        st.success(res.get("message","Assigned")) if code==200 else st.error(str(res))
                                        st.rerun()
                else:
                    st.error("❌ Failed to load tasks")

        # ── Schedules ────────────────────────────────────────────
        with sched_sub[2]:
            st.markdown("##### 🗓️ Schedule View")

            if st.session_state.last_completed_schedule:
                c = st.session_state.last_completed_schedule
                st.markdown(f"""
                <div style='background:linear-gradient(135deg,rgba(16,185,129,.12),rgba(16,185,129,.03));
                            border:1px solid rgba(16,185,129,.35);border-left:4px solid #10b981;
                            border-radius:14px;padding:20px 22px;margin-bottom:18px'>
                    <div style='display:flex;align-items:center;gap:10px;margin-bottom:12px'>
                        <span style='font-size:28px'>✅</span>
                        <div>
                            <div style='font-family:var(--font-d);font-size:18px;font-weight:800;color:#10b981'>
                                🎉 Task Completed Successfully!</div>
                            <div style='font-family:var(--font-m);font-size:10px;color:#4a5a72;margin-top:3px'>
                                {datetime.now().strftime("%d %b %Y · %H:%M:%S")}
                            </div>
                        </div>
                    </div>
                    <div style='display:grid;grid-template-columns:1fr 1fr;gap:10px'>
                        <div style='background:rgba(0,0,0,.2);border-radius:8px;padding:10px 14px'>
                            <div style='font-family:var(--font-m);font-size:9px;color:#4a5a72;letter-spacing:2px;text-transform:uppercase;margin-bottom:4px'>🚛 Vehicle</div>
                            <div style='font-family:var(--font-d);font-size:16px;font-weight:700;color:#e8eaf6'>{c.get("vehicle","—")}</div>
                        </div>
                        <div style='background:rgba(0,0,0,.2);border-radius:8px;padding:10px 14px'>
                            <div style='font-family:var(--font-m);font-size:9px;color:#4a5a72;letter-spacing:2px;text-transform:uppercase;margin-bottom:4px'>📌 Task</div>
                            <div style='font-family:var(--font-m);font-size:12px;color:#e8eaf6'>{c.get("task","—")}</div>
                        </div>
                        <div style='background:rgba(0,0,0,.2);border-radius:8px;padding:10px 14px'>
                            <div style='font-family:var(--font-m);font-size:9px;color:#4a5a72;letter-spacing:2px;text-transform:uppercase;margin-bottom:4px'>🗓️ Schedule ID</div>
                            <div style='font-family:var(--font-m);font-size:11px;color:#6366f1'>{c.get("schedule_id","—")}</div>
                        </div>
                        <div style='background:rgba(0,0,0,.2);border-radius:8px;padding:10px 14px'>
                            <div style='font-family:var(--font-m);font-size:9px;color:#4a5a72;letter-spacing:2px;text-transform:uppercase;margin-bottom:4px'>📝 Notes</div>
                            <div style='font-family:var(--font-m);font-size:11px;color:#e8eaf6'>{c.get("notes","—") or "—"}</div>
                        </div>
                        <div style='background:rgba(0,0,0,.2);border-radius:8px;padding:10px 14px'>
                            <div style='font-family:var(--font-m);font-size:9px;color:#4a5a72;letter-spacing:2px;text-transform:uppercase;margin-bottom:4px'>🟢 Departed</div>
                            <div style='font-family:var(--font-m);font-size:12px;color:#06b6d4'>{c.get("departed","—")}</div>
                        </div>
                        <div style='background:rgba(0,0,0,.2);border-radius:8px;padding:10px 14px'>
                            <div style='font-family:var(--font-m);font-size:9px;color:#4a5a72;letter-spacing:2px;text-transform:uppercase;margin-bottom:4px'>🔵 Arrived</div>
                            <div style='font-family:var(--font-m);font-size:12px;color:#6366f1'>{c.get("arrived","—")}</div>
                        </div>
                    </div>
                </div>""", unsafe_allow_html=True)
                if st.button("✕ Dismiss", key="dismiss_complete"):
                    st.session_state.last_completed_schedule = None
                    st.rerun()
                st.markdown("<hr>", unsafe_allow_html=True)

            sf1, sf2 = st.columns(2)
            with sf1: s_vid    = st.text_input("🚗 Filter Vehicle ID", placeholder="optional")
            with sf2: s_status = st.selectbox("Status", ["All","scheduled","in_progress","completed","cancelled"])

            if st.button("🔄 Load Schedules"):
                params = {}
                if s_vid.strip():     params["vehicle_id"] = s_vid.strip().upper()
                if s_status != "All": params["status"]     = s_status
                result = api_get("/api/schedules", params=params)
                if result:
                    scheds = result.get("schedules", [])
                    st.success(f"✅ {len(scheds)} schedules found")

                    if scheds:
                        # Rich schedule cards with departure/arrival
                        for s in scheds:
                            s_stat = s.get("status","")
                            stat_icon = {"scheduled":"🗓️","in_progress":"⚙️","completed":"✅","cancelled":"❌"}.get(s_stat,"•")
                            border_c  = {"scheduled":"var(--accent)","in_progress":"var(--amber)","completed":"var(--green)","cancelled":"var(--red)"}.get(s_stat,"var(--border)")
                            dep_t = str(s.get("start_time",""))[:16] or "—"
                            arr_t = str(s.get("end_time",""))[:16]   or "—"
                            # calc duration
                            dur_str = "—"
                            try:
                                d1 = datetime.fromisoformat(str(s.get("start_time","")).replace("Z",""))
                                d2 = datetime.fromisoformat(str(s.get("end_time","")).replace("Z",""))
                                dur_m = int((d2-d1).total_seconds()//60)
                                dur_str = f"{dur_m} min"
                            except: pass

                            st.markdown(f"""
                            <div class='sched-card' style='border-left-color:{border_c}'>
                                <div style='display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:8px'>
                                    <div>
                                        <div class='tk-title'>{stat_icon} {s.get("vehicle_id","—")}
                                            <span class='mono' style='font-size:11px;color:#4a5a72'>· {s_stat.upper()}</span>
                                        </div>
                                        <div class='tk-meta'>🎯 Task: {s.get("task_id","—")} &nbsp;·&nbsp;
                                            {"🤖 Auto" if s.get("auto_assigned") else "👤 Manual"}
                                            &nbsp;·&nbsp; Score: {s.get("score_at_assignment","—")}
                                        </div>
                                    </div>
                                    <div style='text-align:right'>
                                        <div style='font-family:var(--font-m);font-size:9px;color:var(--text3);letter-spacing:2px;text-transform:uppercase'>Journey</div>
                                        <div style='font-family:var(--font-m);font-size:11px;color:var(--accent2);margin-top:3px'>⏱️ {dur_str}</div>
                                    </div>
                                </div>
                                <div style='display:flex;gap:24px;margin-top:12px;padding-top:12px;border-top:1px solid var(--border);flex-wrap:wrap'>
                                    <div>
                                        <div style='font-family:var(--font-m);font-size:9px;color:var(--text3);letter-spacing:2px;text-transform:uppercase'>🟢 Departure</div>
                                        <div style='font-family:var(--font-m);font-size:13px;font-weight:600;color:var(--green);margin-top:3px'>{dep_t}</div>
                                    </div>
                                    <div style='font-family:var(--font-m);font-size:18px;color:var(--text3);align-self:center'>→</div>
                                    <div>
                                        <div style='font-family:var(--font-m);font-size:9px;color:var(--text3);letter-spacing:2px;text-transform:uppercase'>🔵 Arrival</div>
                                        <div style='font-family:var(--font-m);font-size:13px;font-weight:600;color:var(--accent);margin-top:3px'>{arr_t}</div>
                                    </div>
                                </div>
                            </div>""", unsafe_allow_html=True)

                        st.divider()
                        # Compact table too
                        rows = []
                        for s in scheds:
                            si = {"scheduled":"🗓️","in_progress":"⚙️","completed":"✅","cancelled":"❌"}.get(s.get("status",""),"•")
                            rows.append({
                                "ID":       s.get("schedule_id",""),
                                "Vehicle":  s.get("vehicle_id",""),
                                "Task":     s.get("task_id",""),
                                "🟢 Departure": str(s.get("start_time",""))[:16],
                                "🔵 Arrival":   str(s.get("end_time",""))[:16],
                                "Status":   f"{si} {s.get('status','')}",
                                "Assign":   "🤖 Auto" if s.get("auto_assigned") else "👤 Manual",
                                "Score":    s.get("score_at_assignment","—"),
                            })
                        st.dataframe(pd.DataFrame(rows), use_container_width=True)

                        st.markdown("#### ✏️ Update Schedule Status")
                        upd1, upd2, upd3 = st.columns(3)
                        with upd1: upd_sid    = st.text_input("🗓️ Schedule ID")
                        with upd2: upd_status = st.selectbox("New Status", ["in_progress","completed","cancelled"])
                        with upd3: upd_notes  = st.text_input("📝 Notes (optional)")
                        if st.button("✅ Update Status"):
                            if upd_sid.strip():
                                res, code = api_patch(f"/api/schedules/{upd_sid.strip()}/status",
                                                      json={"status": upd_status, "notes": upd_notes})
                                if code == 200:
                                    if upd_status == "completed":
                                        matched = next((s for s in scheds if s.get("schedule_id","") == upd_sid.strip()), {})
                                        st.session_state.last_completed_schedule = {
                                            "schedule_id": upd_sid.strip(),
                                            "vehicle":     matched.get("vehicle_id","—"),
                                            "task":        matched.get("task_id","—"),
                                            "notes":       upd_notes,
                                            "departed":    str(matched.get("start_time",""))[:16] or "—",
                                            "arrived":     str(matched.get("end_time",""))[:16]   or "—",
                                        }
                                    else:
                                        st.success(res.get("message","Status updated"))
                                    st.rerun()
                                else:
                                    st.error(str(res))
                            else:
                                st.warning("⚠️ Enter a Schedule ID to update")
                else:
                    st.error("❌ Failed to load schedules")

        # ── Availability Matrix ──────────────────────────────────
        with sched_sub[3]:
            st.markdown("##### 🚦 Fleet Availability Matrix")
            av_vtype = st.selectbox("🏷️ Filter Type", ["All","SCOOTY","BIKE","CAR","PICKUP","VAN","TRUCK","BUS"], key="av_vt")
            if st.button("🔄 Load Availability"):
                result = api_get("/api/fleet/availability")
                if result:
                    vehicles = result.get("vehicles",[])
                    if av_vtype != "All": vehicles = [v for v in vehicles if v.get("vehicle_type")==av_vtype]
                    summary = result.get("summary",{})
                    ma1,ma2,ma3 = st.columns(3)
                    ma1.metric("🟢 Available",   summary.get("available",0))
                    ma2.metric("🟡 Scheduled",   summary.get("scheduled",0))
                    ma3.metric("🔴 Unavailable", summary.get("unavailable",0))
                    st.divider()
                    def dispatch_status(v):
                        hs=v.get("health_score",100); fl=v.get("fuel_level",100); av=v.get("availability","available")
                        if av=="unavailable": return "🚫 GROUNDED",  "#f43f5e"
                        if av=="scheduled":   return "🟡 ON TASK",   "#f59e0b"
                        if hs>=70 and fl>=20: return "✅ READY",     "#10b981"
                        if hs>=40 and fl>=10: return "⚠️ CAUTION",  "#f59e0b"
                        return "🚫 NOT READY", "#f43f5e"
                    st.caption("✅ Ready (H≥70, F≥20%)  ⚠️ Caution  🚫 Not Ready  🟡 On Task  🚫 Grounded")
                    cols6 = st.columns(6)
                    for i, v in enumerate(vehicles):
                        label, color = dispatch_status(v)
                        hs = v.get("health_score",0); fl = v.get("fuel_level",0)
                        av = v.get("availability","available")
                        bg = {"available":"rgba(16,185,129,.05)","scheduled":"rgba(245,158,11,.05)","unavailable":"rgba(244,63,94,.06)"}.get(av,"var(--bg-raised)")
                        cols6[i%6].markdown(
                            f"<div style='background:{bg};border:1px solid {color}33;border-top:2px solid {color};"
                            f"border-radius:8px;padding:8px 4px;text-align:center;margin:2px'>"
                            f"<div style='font-family:var(--font-m);font-size:9px;color:#8b92b8'>{v['vehicle_id']}</div>"
                            f"<div style='font-family:var(--font-m);font-size:9.5px;color:{color};font-weight:700;margin-top:2px'>{label}</div>"
                            f"<div style='font-family:var(--font-m);font-size:8.5px;color:#4b5280'>H:{hs:.0f} F:{fl:.0f}%</div></div>",
                            unsafe_allow_html=True)
                    st.divider()
                    df_av = pd.DataFrame([{
                        "Vehicle":       v["vehicle_id"], "Type": v.get("vehicle_type",""),
                        "Status":        dispatch_status(v)[0],
                        "Availability":  v.get("availability",""),
                        "Health":        v.get("health_score",0), "Fuel %": v.get("fuel_level",0),
                        "Blocking":      v.get("blocking_reason","—") or "—",
                        "Active Task":   v.get("active_task","—") or "—",
                    } for v in vehicles])
                    st.dataframe(df_av, use_container_width=True)
                else:
                    st.error("❌ Failed to load availability")

        # ── Score Preview ────────────────────────────────────────
        with sched_sub[4]:
            st.markdown("##### 🏆 Vehicle Score Preview")
            st.caption("Preview how vehicles are ranked for a task before assigning")
            sp_task = st.text_input("🎯 Task ID", placeholder="TASK-20260307120000-ABC123")
            if st.button("🔍 Score Vehicles"):
                if not sp_task.strip(): st.warning("⚠️ Enter a Task ID")
                else:
                    result = api_get(f"/api/tasks/{sp_task.strip()}/score-vehicles")
                    if result:
                        st.success(f"✅ {result['eligible_count']} eligible · {result['skipped_count']} skipped")
                        ranked = result.get("ranked",[])
                        if ranked:
                            st.markdown("#### 🏆 Ranked Vehicles")
                            for i, v in enumerate(ranked):
                                medal  = ["🥇","🥈","🥉"][i] if i<3 else f"#{i+1}"
                                hs     = float(v.get("health_score",0) or 0)
                                fl     = float(v.get("fuel_level",0)   or 0)
                                if hs>=70 and fl>=20: d_label,d_color = "✅ DISPATCH READY","#10b981"
                                elif hs>=40 and fl>=10: d_label,d_color = "⚠️ CAUTION","#f59e0b"
                                else: d_label,d_color = "🚫 NOT RECOMMENDED","#f43f5e"
                                st.markdown(f"""
                                <div class='tk-appr' style='margin-bottom:6px'>
                                    <div style='display:flex;justify-content:space-between;align-items:center'>
                                        <div class='tk-title'>{medal} {v['vehicle_id']} ({v.get('vehicle_type','')})
                                            &nbsp;<span style='color:{d_color};font-size:11px;font-weight:700'>{d_label}</span>
                                        </div>
                                        <div style='text-align:right'>
                                            <div style='font-family:var(--font-d);font-size:24px;font-weight:900;color:var(--accent)'>{v['score']}</div>
                                            <div style='font-family:var(--font-m);font-size:9px;color:#4a5a72'>score</div>
                                        </div>
                                    </div>
                                    <div class='tk-meta' style='margin-top:6px'>
                                        🏥 Health: {hs:.0f}/100 &nbsp;·&nbsp; ⛽ Fuel: {fl:.0f}% &nbsp;·&nbsp; 🚀 Speed: {v.get('speed',0):.0f} km/h
                                    </div>
                                </div>""", unsafe_allow_html=True)
                        skipped = result.get("skipped",[])
                        if skipped:
                            with st.expander(f"⛔ {len(skipped)} skipped vehicles"):
                                for s in skipped:
                                    st.markdown(f"- **{s['vehicle_id']}** — {s['reason']}")
                    else:
                        st.error("❌ Failed — check task ID or ensure simulator is running")

# ── TAB — ⚙️ ADMIN ──────────────────────────────────────────────────────────
if "⚙️ Admin" in all_tabs:
    with tabs[all_tabs.index("⚙️ Admin")]:
        st.markdown("#### ⚙️ Admin Panel")
        a1,a2 = st.tabs(["👥 Organizations","📊 Fleet Stats"])
        with a1:
            if st.button("🔄 Load Organizations"):
                result = api_get("/api/orgs")
                if result:
                    for org in result.get("orgs",[]):
                        st.markdown(f"""<div style='background:var(--bg-raised);border:1px solid var(--border);
                            border-radius:12px;padding:14px;margin-bottom:8px'>
                            <div class='tk-title'>🏢 {org.get('name','')}
                                <span class='mono' style='font-size:11px;color:#4a5a72'>{org['org_id']}</span></div>
                            <div class='tk-meta'>🚗 {len(org.get('vehicle_ids',[]))} vehicles · 👤 Owner: {org.get('owner_id','')}</div>
                        </div>""", unsafe_allow_html=True)
                else: st.error("❌ Failed")
        with a2:
            if st.button("📊 Load Stats"):
                r2  = api_get("/api/stats")
                r3o = api_get("/api/stats/owner")
                if r2:
                    c1,c2,c3 = st.columns(3)
                    c1.metric("🚨 Live Critical", r2.get("critical",0))
                    c2.metric("⚠️ Live Warning",  r2.get("warning",0))
                    c3.metric("🚗 Vehicles Seen", r2.get("vehicles_seen",0))
                if r3o:
                    s = r3o.get("summary",{})
                    c1,c2,c3,c4 = st.columns(4)
                    c1.metric("🔴 Grounded",     s.get("grounded_count",0))
                    c2.metric("⏰ Overdue",       s.get("overdue_count",0))
                    c3.metric("📋 Open Tickets",  s.get("total_open",0))
                    c4.metric("💰 Est. Cost",     f"₹{s.get('estimated_cost_inr',0):,.0f}")

# ── SIDEBAR ──────────────────────────────────────────────────────────────────
role_colors = {"super_admin":"#6366f1","owner":"#06b6d4","mechanic":"#10b981","insurance":"#f59e0b"}
rc = role_colors.get(role,"#8b92b8")
ri = role_icons.get(role,"👤")

st.sidebar.markdown(f"""
<div style='padding:8px 0 16px'>
    <div style='font-family:var(--font-d);font-size:22px;font-weight:900;
                background:linear-gradient(135deg,#e8eaf6,#6366f1);
                -webkit-background-clip:text;-webkit-text-fill-color:transparent;
                letter-spacing:-1px'>⚡ FleetSentinel</div>
    <div style='font-family:var(--font-m);color:var(--text3);font-size:9px;
                letter-spacing:2px;text-transform:uppercase;margin-top:2px'>🚛 v4.0 · Chennai</div>
</div>""", unsafe_allow_html=True)
st.sidebar.markdown("---")

try:
    r = requests.get(f"{API_BASE}/", timeout=3); api_ok = r.status_code==200
except: api_ok = False
st.sidebar.markdown(
    f"<span class='{'status-on' if api_ok else 'status-off'}'>{'🟢 API Online' if api_ok else '🔴 API Offline'}</span>",
    unsafe_allow_html=True)
st.sidebar.markdown("---")

st.sidebar.markdown(f"""
<div style='background:var(--bg-raised);border:1px solid var(--border);border-radius:12px;padding:14px;margin-bottom:12px'>
    <div style='font-family:var(--font-d);font-weight:700;font-size:15px;color:var(--text1)'>{ri} {full_name}</div>
    <div style='margin-top:6px'>
        <span style='background:rgba(99,102,241,.1);color:{rc};border:1px solid {rc}44;
                     padding:2px 10px;border-radius:20px;font-family:var(--font-m);font-size:10px;
                     font-weight:600;letter-spacing:1px'>{role.upper()}</span>
    </div>
    {f"<div style='font-family:var(--font-m);color:var(--text3);font-size:10px;margin-top:6px'>🏢 {st.session_state.org_id}</div>" if st.session_state.org_id else ""}
</div>""", unsafe_allow_html=True)

st.sidebar.markdown("**🚨 Alert Summary**")
if counts.get("critical",0) > 0: st.sidebar.error(f"🔴 {counts['critical']} Critical Alerts")
if counts.get("warning",0)  > 0: st.sidebar.warning(f"🟡 {counts['warning']} Warnings")
if counts.get("total",0)   == 0: st.sidebar.success("✅ All clear — no active alerts")
st.sidebar.markdown("---")

st.sidebar.markdown("""<div style='font-family:var(--font-m);font-size:10px;color:var(--text3);line-height:2.2'>
<div style='color:var(--text2);font-size:11px;font-weight:600;margin-bottom:4px'>🚗 Fleet · Chennai</div>
🛵 SCOOTY ×10 &nbsp; 🏍️ BIKE ×10<br>
🚗 CAR ×20 &nbsp; 🛻 PICKUP ×10<br>
🚐 VAN ×15 &nbsp; 🚛 TRUCK ×20 &nbsp; 🚌 BUS ×15
</div>""", unsafe_allow_html=True)
st.sidebar.markdown("---")

st.sidebar.markdown("""<div style='font-family:var(--font-m);font-size:10px;color:var(--text3);line-height:2.2'>
<div style='color:var(--text2);font-size:11px;font-weight:600;margin-bottom:4px'>💾 Storage Layers</div>
🔥 Hot → raw (1hr)<br>
🌡️ Warm → /min (1d)<br>
❄️ Cold → hourly (3d)<br>
🧊 Archive → daily (1yr)<br>
📦 Permanent → yearly
</div>""", unsafe_allow_html=True)
st.sidebar.markdown("---")

if st.sidebar.button("🚪 Logout"):
    for k in list(DEFAULTS.keys()): st.session_state[k] = DEFAULTS[k]
    st.rerun()
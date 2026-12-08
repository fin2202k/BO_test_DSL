# -*- coding: utf-8 -*-
"""DLR-Karrierewelt – Testlauf (Version 3) als Streamlit-App.
Dateien im Repository (Hauptordner):  streamlit_app.py · matching_engine.py · app_data.json · requirements.txt · .streamlit/config.toml
"""
import base64, csv, datetime, io, json, os, random, time, uuid, html as _html
from pathlib import Path
import streamlit as st
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_fehlt = [f for f in ("matching_engine.py", "app_data.json") if not (HERE / f).exists()]
if _fehlt:
    st.error("Im GitHub-Repository fehlen diese Dateien im Hauptordner (neben streamlit_app.py): "
             + ", ".join(_fehlt) + ". Bitte hochladen (Add file → Upload files). "
             "Dateien im Hauptordner: " + ", ".join(sorted(p.name for p in HERE.iterdir())))
    st.stop()
import matching_engine as me

# =====================================================================================
# 1) EINSTELLUNGEN  (hier darfst du ändern)
# =====================================================================================
MAX_SEL = 5                    # höchstens so viele Antworten je Frage
RANDOM_OPTIONS = False         # True = Antwortreihenfolge je Person mischen
FEEDBACK_FILE = "feedback_log.jsonl"   # nur Zwischenspeicher; auf Streamlit Cloud geht die Datei bei einem Neustart verloren

# Reihenfolge = Reihenfolge der Seiten (die Zahl vorne ist nur die Nummer der Frage in app_data.json).
QUESTIONS = [
    (1, "Arbeitsumgebung",     "Wo würdest du später gerne arbeiten?"),
    (2, "Themen",              "Welche Themen und Fachgebiete interessieren dich?"),
    (4, "Anwendungsbereiche",  "Woran würdest du gerne mitarbeiten?"),
    (3, "Aufgaben",            "Welche Art von Aufgaben liegt dir?"),
    (5, "Teamrolle",           "Welche Rolle übernimmst du gern im Team?"),
    (7, "Was dir wichtig ist", "Was ist dir bei deiner späteren Arbeit wichtig?"),
]
TEXT_START = ("Beantworte 6 kurze Fragen. Danach zeigen wir dir <b>5 Fachgebiete</b> aus der Luft- und Raumfahrt-, "
              "Energie- und Verkehrsforschung, die zu dir passen könnten – mit Beispielen für Ausbildungen, duale Studiengänge und Tätigkeiten.")
TEXT_ANON = ("Es gibt keine richtigen oder falschen Antworten. Die Teilnahme ist <b>anonym</b>: "
             "Wir speichern weder Namen noch E-Mail-Adressen, nur deine Antworten und dein Feedback.")
# 3D-Modell: es werden der Reihe nach diese Adressen probiert (die erste, die funktioniert, gewinnt).
# Ersetze DEIN-GITHUB-NAME / DEIN-REPO durch deine Angaben (Branch ggf. main/master anpassen).
GITHUB_USER, GITHUB_REPO, GITHUB_BRANCH = "fin2202k", "bo_test_dsl", "main"
def _glb_urls():
    """Sucht automatisch eine .glb-Datei im Repository (Ordner static oder Hauptordner) – der Dateiname ist egal."""
    from urllib.parse import quote
    base = Path(__file__).parent
    found = sorted(base.glob("static/*.glb")) + sorted(base.glob("*.glb"))
    urls = []
    for p in found[:1]:
        rel = p.relative_to(base).as_posix()
        if rel.startswith("static/"):
            urls.append("/app/static/" + quote(p.name))
        urls.append(f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/{GITHUB_BRANCH}/{quote(rel)}")
        urls.append(f"https://cdn.jsdelivr.net/gh/{GITHUB_USER}/{GITHUB_REPO}@{GITHUB_BRANCH}/{quote(rel)}")
    return urls or ["/app/static/ariane6.glb"]
ROCKET_GLB_URLS = _glb_urls()
# Reserve für das Viewer-Skript (normalerweise wird viewer.js direkt aus dem Repository gelesen und eingebettet)
VIEWER_JS_URLS = ["/app/static/viewer.js",
                  f"https://cdn.jsdelivr.net/gh/{GITHUB_USER}/{GITHUB_REPO}@{GITHUB_BRANCH}/static/viewer.js",
                  f"https://cdn.jsdelivr.net/gh/{GITHUB_USER}/{GITHUB_REPO}@{GITHUB_BRANCH}/viewer.js"]
# three.js-Viewer: wird direkt aus der Datei viewer.js gelesen (static/viewer.js oder viewer.js im Hauptordner)
ROCKET_HEIGHT = 640                          # Höhe des Raketenfensters in Pixeln
FLIGHT_SECONDS = 2.6                         # Dauer des Aufstiegs pro Seite

# Position je Seite: 0 = unten an der Rakete, 1 = Spitze, 2 = im Weltall (Ergebnis/Feedback/Danke).
N = len(QUESTIONS)
PAGE_START, PAGE_RESULT, PAGE_FEEDBACK, PAGE_SENDING, PAGE_THANKS = -1, N, N + 1, N + 2, N + 3
ALTITUDE = {PAGE_START: 0.0, PAGE_RESULT: 2.0, PAGE_FEEDBACK: 2.0, PAGE_SENDING: 2.0, PAGE_THANKS: 2.0}   # 0–1 = an der Rakete, 2 = im All
STAGE_MODE = {PAGE_RESULT: 'space', PAGE_FEEDBACK: 'space', PAGE_SENDING: 'sending', PAGE_THANKS: 'earth'}   # alle anderen: 'ascent'
for i in range(N):
    ALTITUDE[i] = (i + 1) / N

st.set_page_config(page_title="DLR Karrierewelt", page_icon="🚀", layout="wide")

# =====================================================================================
# 2) DESIGN: schlichter dunkler Hintergrund + 3D-Rakete (three.js) links neben den Fragen
# =====================================================================================
CSS = """
<style>
:root { --bg1:#0e1014; --bg2:#1b1e25; --line:rgba(160,185,235,.22); --txt:#e9eefb; --mut:#9fb0d6; --acc:#3b82f6; }
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] { background: linear-gradient(180deg,var(--bg1) 0%,var(--bg2) 100%) fixed !important; }
[data-testid="stHeader"] { background: transparent !important; }
footer, #MainMenu, [data-testid="stToolbar"] { visibility: hidden; }
@keyframes fadein { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
.st-key-resfade { animation: fadein 1.4s ease 0.2s both; }
[data-testid="stMainBlockContainer"] { max-width: 1180px; padding-top: 2.2rem; position: relative; z-index: 1; }
.stApp, .stApp p, .stApp label, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp span, .stApp [data-testid="stMarkdownContainer"] { color: var(--txt); }
.dlr-mut { color: var(--mut) !important; font-size: 14px; }
h1, h2 { letter-spacing: -.01em; }
[data-testid="stVerticalBlock"] { gap: .45rem; }
/* 3D-Rakete: füllt als fester Hintergrund das ganze Fenster, Inhalt liegt davor */
.st-key-rocketcol { position: fixed !important; inset: 0; width: 100vw; height: 100vh; z-index: 0; pointer-events: none; margin: 0; padding: 0; }
.st-key-rocketcol, .st-key-rocketcol > div, .st-key-rocketcol [data-testid="stElementContainer"], .st-key-rocketcol iframe { width: 100% !important; height: 100% !important; border: 0; margin: 0; padding: 0; }
.st-key-rocketcol iframe { display: block; background: transparent; width: 100vw !important; height: 100vh !important; }
@media (max-width: 800px) { .st-key-rocketcol { opacity: .35; } }
div[data-testid="stCheckbox"] { width: 100%; border: 1px solid var(--line); border-radius: 10px; padding: 9px 12px; margin: 5px 0; background: rgba(20,22,28,.72); }
div[data-testid="stCheckbox"] label { width: 100%; }
div[data-testid="stCheckbox"]:has(input:checked) { background: rgba(59,130,246,.20); border-color: #5b9bff; }
div[data-testid="stCheckbox"]:has(input:disabled):not(:has(input:checked)) { opacity: .42; }
button[kind="primary"], button[data-testid="stBaseButton-primary"], button[data-testid="stBaseButton-primaryFormSubmit"] { background: var(--acc) !important; border: 0 !important; color: #fff !important; }
button[kind="secondary"], button[data-testid="stBaseButton-secondary"] { background: transparent !important; border: 1px solid var(--line) !important; color: var(--txt) !important; }
textarea { background: #0d172e !important; color: var(--txt) !important; }
[data-testid="stForm"] { border-color: var(--line) !important; }
.dlr-card { background: rgba(255,255,255,.045); border: 1px solid var(--line); border-radius: 12px; padding: 12px 16px; margin: 12px 0; }
.dlr-card h3 { margin: 2px 0 6px; font-size: 19px; }
.dlr-card a { color: #8fc2ff !important; }
.dlr-tag { display: inline-block; font-size: 11px; padding: 1px 8px; border-radius: 10px; margin-left: 6px; background: #1d2b52; color: #cfdcff; }
.dlr-bar { height: 7px; background: #1d2b52; border-radius: 4px; margin: 6px 0; }
.dlr-bar > div { height: 7px; border-radius: 4px; background: var(--acc); }
.dlr-prow { display: flex; align-items: center; gap: 8px; font-size: 12px; margin: 2px 0; }
.dlr-prow .n { width: 230px; text-align: right; color: var(--mut); }
.dlr-prow .b { height: 10px; border-radius: 3px; }
[data-testid="stMainBlockContainer"]:has(.st-key-thanks) { pointer-events: none; }
.st-key-thanks { pointer-events: auto; }
.dlr-qhead { min-height: 9.6rem; display: flex; flex-direction: column; justify-content: flex-end; gap: .35rem; margin-bottom: .4rem; }
.dlr-qtitle { font-size: 1.85rem; font-weight: 650; line-height: 1.25; letter-spacing: -.01em; }
.dlr-legend { display: flex; flex-wrap: wrap; gap: 8px 26px; align-items: center; border: 1px solid var(--line); border-radius: 10px; padding: 9px 14px; margin-top: 12px; font-size: 13px; color: var(--mut); }
.dlr-legend span.sw { display: inline-block; width: 34px; height: 8px; border-radius: 3px; margin-right: 8px; vertical-align: middle; }
.dlr-hint { color: #6aa9ff !important; font-size: 15px; margin: 8px 0 18px; }
.st-key-again { animation: fadein 1.2s ease 1.6s both; }
.dlr-fadein { animation: fadein 1.2s ease 1.6s both; }
.dlr-overlay { position: fixed; inset: 0; z-index: 20; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px; text-align: center; padding: 0 24px; pointer-events: none; }
.dlr-overlay h2 { margin: 0; }
.dlr-loader { width: 46px; height: 46px; border: 4px solid rgba(160,185,235,.25); border-top-color: #6aa9ff; border-radius: 50%; animation: spin 1s linear infinite; margin: 18px 0; }
@keyframes spin { to { transform: rotate(360deg); } }
.dlr-credit { position: fixed; left: 14px; bottom: 8px; z-index: 5; font-size: 11px; color: #7385ad; }
.dlr-credit a { color: #8fa8d8 !important; }
</style>
"""

ROCKET_HTML = """<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;background:transparent;overflow:hidden;font-family:sans-serif}
#v{position:absolute;inset:0;background:linear-gradient(180deg,#0e1014,#1b1e25);opacity:1}
#fb{position:absolute;inset:0;display:none;align-items:center;justify-content:flex-start;padding-left:14vw}
#fb svg{height:80vh}#dot{transition:cy 1.8s ease}
#msg{position:absolute;left:0;right:0;bottom:6px;text-align:center;color:#7f93bd;font-size:12px}
</style></head><body><div id="v"></div><div id="msg">Rakete lädt …</div>
<div id="fb"><svg viewBox="0 0 120 400"><rect x="58" y="10" width="4" height="380" rx="2" fill="#2a3040"/>
<path d="M60 20 C78 55 80 90 80 130 L80 300 L40 300 L40 130 C40 90 42 55 60 20Z" fill="#e9eefb"/>
<path d="M40 270 L20 330 L40 310Z M80 270 L100 330 L80 310Z" fill="#9fb0d6"/><rect x="50" y="300" width="20" height="14" fill="#3b82f6"/>
<circle id="dot" cx="60" cy="370" r="7" fill="#3b82f6"/></svg></div>
<script>__JS__</script>
<script>
(function(){
  // Die Seite (Python) schreibt die Zielposition in ein verstecktes Element der App; diese Rakete liest es und fliegt dorthin.
  function read(){
    try { var e = window.parent.document.getElementById('dlr-target');
          return e ? {to: parseFloat(e.getAttribute('data-to')), n: e.getAttribute('data-n'), mode: e.getAttribute('data-mode')} : null; } catch(x) { return null; }
  }
  function fallback(why){
    var m=document.getElementById('msg'); m.style.display='block';
    m.textContent='3D nicht verfügbar – ' + (why && why.message ? why.message : (why || 'unbekannt'));
    document.getElementById('v').style.display='none'; document.getElementById('fb').style.display='flex';
    var dot=document.getElementById('dot'), bg=document.body;
    setInterval(function(){ var r=read(); if(r && !isNaN(r.to)) dot.setAttribute('cy', 370-Math.min(1,r.to)*340); }, 300);
  }
  var JSURLS=__JSURLS__;
  function loadViewer(i, cb){
    if (window.RV) return cb(null);
    if (i>=JSURLS.length) return cb('viewer.js nicht gefunden: bitte die Datei viewer.js ins GitHub-Repository hochladen (Ordner static oder Hauptordner)');
    var sc=document.createElement('script'); sc.src=JSURLS[i]; sc.onload=function(){ loadViewer(i+1, cb); }; sc.onerror=function(){ loadViewer(i+1, cb); };
    document.head.appendChild(sc);
  }
  loadViewer(0, function(err){ if (err) return fallback(err); if (window.RV.version !== '__VIEWER_VERSION__') return fallback('viewer.js ist veraltet (gefunden: ' + window.RV.version + ', erwartet: __VIEWER_VERSION__). Bitte die neue Datei viewer.js hochladen und alte Kopien löschen.'); go(); });
  function go(){
    var urls=__URLS__, k=0, log=[];
    function next(msg){ log.push(msg); k++; if(k<urls.length) attempt(); else fallback('Modell nicht ladbar – ' + log.join(' | ')); }
    function attempt(){
      var u=urls[k], short=u.split('/').slice(-2).join('/');
      fetch(u).then(function(r){
        if(!r.ok) throw new Error('HTTP '+r.status);
        return r.arrayBuffer();
      }).then(function(buf){
        var dv=new DataView(buf), magic=buf.byteLength>=12?dv.getUint32(0,true):0, declared=buf.byteLength>=12?dv.getUint32(8,true):0;
        if(magic!==0x46546C67) throw new Error('keine GLB-Datei ('+buf.byteLength+' Byte)');
        if(declared!==buf.byteLength) throw new Error('unvollständig: '+buf.byteLength+' von '+declared+' Byte');
        var el=document.getElementById('v'); el.innerHTML='';
        var blob=URL.createObjectURL(new Blob([buf],{type:'model/gltf-binary'}));
        return RV.start({el:el, url:blob, read:read, earthTex:__EARTH__, cloudTex:__CLOUDS__});
      }).then(function(){document.getElementById('msg').style.display='none';})
        .catch(function(e){ next(short+': '+(e&&e.message?e.message:'Fehler')); });
    }
    attempt();
  }
})();
</script></body></html>"""

@st.cache_resource
def data_uri(name):
    """Textur aus static/ (oder Hauptordner) als eingebettete Adresse; None, wenn die Datei fehlt."""
    for p in (Path(__file__).parent / "static" / name, Path(__file__).parent / name):
        if p.exists():
            return "data:image/jpeg;base64," + base64.b64encode(p.read_bytes()).decode()
    return None

VIEWER_VERSION = "v7"
APP_VERSION = "v7 (Feinschliff)"

def viewer_candidates():
    base = Path(__file__).parent
    return [p for p in (base / "static" / "viewer.js", base / "viewer.js") if p.exists()]

@st.cache_resource
def viewer_js():
    best = None
    for p in viewer_candidates():
        txt = p.read_text(encoding="utf-8")
        if f"version=\"{VIEWER_VERSION}\"" in txt.replace("'", '"').replace(" ", "") or f'"{VIEWER_VERSION}"' in txt:
            best = txt; break
        best = best or txt
    return (best or "/* viewer.js nicht gefunden */").replace("</script", "<\\/script")

def rocket():
    """Rakete als fester Hintergrund. Der HTML-Text ist immer gleich → die Rakete wird nie neu geladen;
    die Zielposition kommt über das versteckte Element #dlr-target."""
    import streamlit.components.v1 as components
    html = (ROCKET_HTML.replace("__JS__", viewer_js()).replace("__URLS__", json.dumps(ROCKET_GLB_URLS))
            .replace("__JSURLS__", json.dumps(VIEWER_JS_URLS)).replace("__VIEWER_VERSION__", VIEWER_VERSION).replace("__EARTH__", json.dumps(data_uri("earth_tex.jpg")))
            .replace("__CLOUDS__", json.dumps(data_uri("clouds_tex.jpg"))))
    if hasattr(st, "iframe"):                # neuere Streamlit-Versionen
        st.iframe(html, height=ROCKET_HEIGHT)
    else:
        components.html(html, height=ROCKET_HEIGHT)
    st.markdown(f"<div id='dlr-target' data-to='{ALTITUDE[ss.page]}' data-mode='{STAGE_MODE.get(ss.page, "ascent")}' data-n='{ss.nav}' style='display:none'></div>", unsafe_allow_html=True)

def style():
    st.markdown(CSS, unsafe_allow_html=True)

# =====================================================================================
# 3) DATEN, ZUSTAND, SPEICHERN
# =====================================================================================
@st.cache_resource
def get_matcher():
    return me.load(str(Path(__file__).parent / "app_data.json"))

M = get_matcher()
BY_ID = {o["id"]: o for o in M.opts}
esc = lambda s: _html.escape(str(s if s is not None else ""))

def kurz(t, n=90):
    """Kurzfassung ohne Auslassungspunkte: bis zum ersten Doppelpunkt/Semikolon, sonst am letzten Komma bzw. Wort vor n Zeichen."""
    t = (t or "").strip()
    if len(t) > n:
        cut = [t.find(c) for c in (":", ";") if 28 <= t.find(c) <= n]
        if cut: t = t[:min(cut)]
        else:
            k = t[:n].rfind(",")
            t = t[:k] if k >= 28 else t[:n].rsplit(" ", 1)[0]
    t = t.strip(" ,;:–-")
    for w in (" und", " mit", " sowie", " von", " im", " in", " für", " der", " die", " das", " zur", " zum"):
        if t.endswith(w): t = t[:-len(w)]
    return t.rstrip(" .,;:–-")

def new_session():
    ss = st.session_state
    ss.sid = uuid.uuid4().hex[:10]; ss.page = PAGE_START; ss.sel = {q: [] for q, _, _ in QUESTIONS}
    ss.order = {}
    for q, _, _ in QUESTIONS:
        ids = [o["id"] for o in M.opts if o["q"] == q]
        if RANDOM_OPTIONS: random.shuffle(ids)
        ss.order[q] = ids
    ss.result = None; ss.t_prev = 0.0; ss.last = None; ss.nav = time.time_ns()

if "sid" not in st.session_state:
    new_session()
ss = st.session_state

def goto(delta):
    """Seitenwechsel: Antworten der aktuellen Frage sichern, Flughöhen für die Animation merken."""
    if 0 <= ss.page < N:
        q = QUESTIONS[ss.page][0]
        ss.sel[q] = [oid for oid in ss.order[q] if ss.get(f"cb_{oid}")]
    ss.t_prev = ALTITUDE[ss.page]
    ss.page += delta; ss.nav = time.time_ns()
    ss.long_arrival = (ss.t_prev < 2 and ss.page == PAGE_RESULT)       # Ergebnisse erscheinen erst nach dem langen Flug ins All

def restart():
    new_session()

def save_record(rec):
    with open(FEEDBACK_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    try:
        url = st.secrets.get("WEBHOOK_URL", "")
    except Exception:
        url = ""
    if url:
        try:
            import requests
            requests.post(url, data=json.dumps(rec), timeout=5)
        except Exception as ex:
            st.warning(f"Hinweis: Senden an die Tabelle fehlgeschlagen ({ex}).")
    # Alternative ohne Apps Script: Google Formular (keine Autorisierung nötig)
    try:
        form_url = st.secrets.get("FORM_URL", "")
        e_daten = st.secrets.get("FORM_ENTRY_DATEN", "")
        e_uebers = st.secrets.get("FORM_ENTRY_UEBERSICHT", "")
    except Exception:
        form_url = e_daten = e_uebers = ""
    if form_url and e_daten:
        try:
            import requests
            uebersicht = (f"Zufriedenheit {rec['zufriedenheit']} | Nutzen {rec['nutzen']} | Top5: " + "; ".join(rec["top5"])
                          + (f" | Notiz: {rec['notiz']}" if rec["notiz"] else ""))
            payload = {e_daten: json.dumps(rec, ensure_ascii=False)}
            if e_uebers:
                payload[e_uebers] = uebersicht
            requests.post(form_url, data=payload, timeout=5)
        except Exception as ex:
            st.warning(f"Hinweis: Senden an das Formular fehlgeschlagen ({ex}).")

# =====================================================================================
# 4) SEITEN
# =====================================================================================
def page_start():
    st.markdown("# Deine Karriere beim DLR")
    st.markdown(f"<p style='font-size:17px'>{TEXT_START}</p><p class='dlr-mut'>{TEXT_ANON}</p>", unsafe_allow_html=True)
    st.button("Los geht's", on_click=goto, args=(1,), type="primary")

def page_question():
    q, title, prompt = QUESTIONS[ss.page]
    st.markdown(f"<div class='dlr-qhead'><div class='dlr-mut'>Frage {ss.page + 1} von {N} · {esc(title)}</div>"
                f"<div class='dlr-qtitle'>{esc(prompt)}</div>"
                f"<div class='dlr-mut'>Wähle 1 bis {MAX_SEL} Antworten, die am besten zu dir passen.</div></div>", unsafe_allow_html=True)
    st.progress(ss.page / N)
    ids = ss.order[q]
    pre = sum(1 for oid in ids if ss.get(f"cb_{oid}", oid in ss.sel[q]))
    chosen = []
    for oid in ids:
        on = ss.get(f"cb_{oid}", oid in ss.sel[q])
        v = st.checkbox(BY_ID[oid]["text"], value=on, key=f"cb_{oid}", disabled=(pre >= MAX_SEL and not on))
        if v: chosen.append(oid)
    c1, c2, _ = st.columns([1, 1.4, 3])
    c1.button("Zurück", on_click=goto, args=(-1,), key="back")
    c2.button("Weiter" if ss.page < N - 1 else "Ergebnis anzeigen", on_click=goto, args=(1,), type="primary", disabled=len(chosen) == 0, key="next")

def page_result():
    chosen = [oid for q, _, _ in QUESTIONS for oid in ss.sel[q]]
    prof, top = M.top(chosen)
    ss.result = dict(chosen=chosen, top=top)
    hi = max(t["rangwert"] for t in top); lo = min(t["rangwert"] for t in top)
    st.markdown("## Diese 5 Fachgebiete passen zu dir")
    for i, t in enumerate(top, 1):
        pct = 100 if hi - lo < 1e-9 else 38 + 62 * (t["rangwert"] - lo) / (hi - lo)     # Darstellung gestreckt: Platz 5 = 38 %, Platz 1 = 100 %
        jobs = "".join(f"<li><b>{esc(j['name'])}</b><span class='dlr-tag'>{esc(j['typ'])} beim DLR</span><br><span class='dlr-mut'>{esc(kurz(j['desc']))}</span></li>" for j in t["jobs_dlr"])
        jobs += "".join(f"<li>{esc(j['name'])}</li>" for j in t["jobs_moeglich"])
        st.markdown(f"<div class='dlr-card'><div class='dlr-mut'>Platz {i} · {esc(t['fg'])}</div><h3>{esc(t['name'])}</h3>"
                    f"<div class='dlr-bar'><div style='width:{pct:.0f}%'></div></div><p>{esc(t['desc'])}</p><ul>{jobs}</ul>"
                    f"<a href='{esc(t['url'])}' target='_blank' rel='noopener'>Mehr auf der DLR-Seite →</a></div>", unsafe_allow_html=True)
    with st.expander("Dein Interessenprofil anzeigen"):
        gc = {"A": "#6aa9ff", "B": "#4fd1c5", "C": "#7bd88f", "D": "#f6c453", "E": "#c792ea"}
        fi = [f["id"] for f in M.fields].index(top[0]["id"]); fp = M.fprof[fi]
        lo = min(prof.min(), fp.min()); hi = max(prof.max(), fp.max()); sc = lambda v: 4 + 96 * (v - lo) / max(hi - lo, 1e-9)    # gestreckte Darstellung
        rows = "".join(f"<div class='dlr-prow'><div class='n'>{esc(d['name'])}</div><div style='flex:1;position:relative;height:14px'>"
                       f"<div style='position:absolute;left:0;top:0;height:14px;width:{sc(fp[k]):.1f}%;background:#4b5160;border-radius:3px'></div>"
                       f"<div style='position:absolute;left:0;top:4px;height:6px;width:{sc(prof[k]):.1f}%;background:{gc[d['code'][0]]};border-radius:3px'></div></div></div>"
                       for k, d in enumerate(M.d["dims"]))
        st.markdown(rows + f"<div class='dlr-legend'><div><span class='sw' style='background:#6aa9ff'></span>Dein Profil</div>"
                    f"<div><span class='sw' style='background:#4b5160'></span>Profil {esc(top[0]['name'])}</div></div>", unsafe_allow_html=True)
    c1, c2, _ = st.columns([1, 2, 2])
    c1.button("Zurück", on_click=goto, args=(-1,), key="back")
    c2.button("Weiter zum Feedback", on_click=goto, args=(1,), type="primary", key="next")

def page_feedback():
    top = ss.result["top"]
    st.markdown("## Dein Feedback")
    st.markdown("<div class='dlr-mut'>Hilf uns, das Tool besser zu machen. Das dauert nur eine Minute.</div>", unsafe_allow_html=True)
    with st.form("feedback"):
        s1 = st.slider("Wie zufrieden bist du mit deinem Ergebnis? (1 = gar nicht, 10 = sehr)", 1, 10, 5)
        s2 = st.slider("Hat dir diese Umfrage etwas gebracht? (1 = nichts, 10 = sehr viel, z. B. neue Ideen)", 1, 10, 5)
        st.markdown("**Passen die einzelnen Vorschläge zu dir?**")
        ratings = {}
        for t in top:
            ratings[t["id"]] = st.radio(t["name"], ["passt", "weiß nicht", "passt nicht"], index=1, horizontal=True, key=f"rate_{t['id']}")
        note = st.text_area("Möchtest du noch etwas sagen? (bitte keine Namen oder persönlichen Daten)", height=90)
        sent = st.form_submit_button("Absenden", type="primary")
    if sent:
        rec = dict(session=ss.sid, zeit=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), version=M.d["version"],
                   antworten=ss.result["chosen"], top5=[t["id"] for t in top], passung=[round(t["passung"], 1) for t in top],
                   zufriedenheit=s1, nutzen=s2, bewertung=ratings, notiz=note.strip())
        ss.pending = rec; ss.armed = False; ss.send_t0 = time.time(); ss.page = PAGE_SENDING; ss.nav = time.time_ns(); st.rerun()
    st.button("Zurück", on_click=goto, args=(-1,), key="back")

@st.fragment(run_every=0.8)
def sending_tick():
    """Läuft getrennt vom Seitenaufbau: so verschwindet die Feedback-Seite sofort, und das Speichern blockiert die Anzeige nicht."""
    if not ss.get("armed"):
        ss.armed = True; return                       # erster Durchlauf: nichts tun, damit der Seitenaufbau sofort fertig ist
    if ss.get("pending") is not None:
        save_record(ss.pending); ss.last = ss.pending; ss.pending = None
    if time.time() - ss.get("send_t0", 0) >= 3.4:      # Hintergrundwechsel in Ruhe zeigen, auch wenn das Speichern schnell ging
        ss.armed = False; ss.page = PAGE_THANKS; ss.nav = time.time_ns(); st.rerun()

def page_sending():
    st.markdown("<div class='dlr-overlay'><div class='dlr-loader'></div><h2>Deine Ergebnisse werden übermittelt …</h2>"
                "<div class='dlr-mut'>Einen Moment bitte, das Fenster nicht schließen.</div></div>", unsafe_allow_html=True)
    sending_tick()

def page_thanks():
    with st.container(key="thanks"):
        st.markdown("<h1 class='dlr-fadein'>Vielen Dank!</h1>", unsafe_allow_html=True)
        st.markdown("<div class='dlr-fadein'><div>Danke, dass du uns hilfst, dieses Programm zu verbessern. Deine Antworten wurden übermittelt.</div>"
                    "<div class='dlr-hint'>Die Erde unten kannst du mit der Maus oder dem Finger drehen.</div></div>", unsafe_allow_html=True)
        st.button("Neuer Durchgang", on_click=restart, key="again")

def page_admin():
    """Testleitung: aufrufen mit  …streamlit.app/?admin=DEIN_SCHLÜSSEL  (Schlüssel unter Secrets als ADMIN_KEY eintragen)."""
    st.markdown("## Auswertung (Testleitung)")
    if not os.path.exists(FEEDBACK_FILE):
        st.info("Noch keine Rückmeldungen in dieser Sitzung des Servers."); return
    rows = [json.loads(l) for l in open(FEEDBACK_FILE, encoding="utf-8")]
    flat = [{"session": r["session"], "zeit": r["zeit"], "zufriedenheit": r["zufriedenheit"], "nutzen": r["nutzen"], "notiz": r["notiz"],
             "top5": " | ".join(r["top5"]), "bewertung": " | ".join(f"{k}:{v}" for k, v in r["bewertung"].items()), "antworten": " ".join(r["antworten"])} for r in rows]
    st.dataframe(flat, use_container_width=True)
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=list(flat[0])); w.writeheader(); w.writerows(flat)
    st.download_button("Als CSV herunterladen", "﻿" + buf.getvalue(), "feedback_export.csv", "text/csv")

# =====================================================================================
# 5) ABLAUF
# =====================================================================================
admin_key = ""
try:
    admin_key = st.secrets.get("ADMIN_KEY", "")
except Exception:
    pass
if st.query_params.get("info") == "1":
    import hashlib, platform
    base = Path(__file__).parent
    st.markdown("## Diagnose")
    st.write(f"App: {APP_VERSION} · Streamlit {st.__version__} · Python {platform.python_version()} · Daten: {M.d['version']}, {len(M.opts)} Antworten, Fragen: {len(QUESTIONS)}")
    rows = []
    for p in sorted(list(base.glob("*")) + list(base.glob("static/*"))):
        if p.is_file() and not p.name.startswith("."):
            rows.append(f"{p.relative_to(base).as_posix()} – {p.stat().st_size:,} Byte – md5 {hashlib.md5(p.read_bytes()).hexdigest()[:8]}")
    st.code("\n".join(rows))
    vj = [c.relative_to(base).as_posix() for c in viewer_candidates()]
    st.write(f"viewer.js gefunden in: {vj or 'nirgends'} · benutzte Version enthält '{VIEWER_VERSION}': {f'\"{VIEWER_VERSION}\"' in viewer_js()}")
    st.write(f"Texturen: Erde {'ja' if data_uri('earth_tex.jpg') else 'NEIN'}, Wolken {'ja' if data_uri('clouds_tex.jpg') else 'NEIN'} · Modell-Adressen: {ROCKET_GLB_URLS}")
    try: wh = bool(st.secrets.get("WEBHOOK_URL", "")); fo = bool(st.secrets.get("FORM_URL", ""))
    except Exception: wh = fo = False
    st.write(f"Webhook gesetzt: {wh} · Formular gesetzt: {fo}")
    st.stop()
if admin_key and st.query_params.get("admin") == admin_key:
    page_admin(); st.stop()

with st.container(key="rocketcol"):
    rocket()
style()

if ss.page == PAGE_START or ss.page < N:
    _, right = st.columns([4, 6], gap="large")
    with right:
        if ss.page == PAGE_START: page_start()
        else: page_question()
else:
    _, mid, _ = st.columns([1, 3, 1])
    with mid:
        if ss.page == PAGE_RESULT:
            st.markdown(f"<style>.st-key-resfade {{ animation-delay: {5.4 if ss.get('long_arrival') else 0.2}s; }}</style>", unsafe_allow_html=True)
            with st.container(key="resfade"): page_result()
        elif ss.page == PAGE_FEEDBACK: page_feedback()
        elif ss.page == PAGE_SENDING: page_sending()
        else: page_thanks()

if ss.page < PAGE_RESULT:
    st.markdown("<div class='dlr-credit'>3D-Modell „ESA Ariane 6 (64)“ von "
                "<a href='https://sketchfab.com/clarence365' target='_blank' rel='noopener'>Clarence365</a> (Sketchfab), Lizenz "
                "<a href='http://creativecommons.org/licenses/by/4.0/' target='_blank' rel='noopener'>CC BY 4.0</a>.</div>", unsafe_allow_html=True)
elif ss.page == PAGE_THANKS:
    st.markdown("<div class='dlr-credit'>Erde: „Earth“ von "
                "<a href='https://sketchfab.com/3d-models/earth-2b691638fa034aca919abb9e4d77c632' target='_blank' rel='noopener'>Danny.Gallegos</a> (Sketchfab), Lizenz "
                "<a href='http://creativecommons.org/licenses/by/4.0/' target='_blank' rel='noopener'>CC BY 4.0</a>.</div>", unsafe_allow_html=True)

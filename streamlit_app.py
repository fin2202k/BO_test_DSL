# -*- coding: utf-8 -*-
"""DLR-Karrierewelt – Testlauf (Version 3) als Streamlit-App.
Dateien im Repository (Hauptordner):  streamlit_app.py · matching_engine.py · app_data.json · requirements.txt · .streamlit/config.toml
"""
import base64, csv, datetime, io, json, os, random, uuid, html as _html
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

# Frage 6 (berufliche Wege) wird bewusst nicht gestellt. Reihenfolge = Reihenfolge der Seiten.
QUESTIONS = [
    (1, "Arbeitsumgebung",     "Wo würdest du später gerne arbeiten?"),
    (2, "Fachinteressen",      "Welche Themen interessieren dich am meisten?"),
    (3, "Arbeitsweise",        "Wie arbeitest du am liebsten?"),
    (4, "Anwendungsbereiche",  "Woran würdest du gerne mitarbeiten?"),
    (5, "Fachrichtungen",      "Welche Fachrichtungen klingen für dich spannend?"),
    (7, "Was dir wichtig ist", "Was ist dir bei deiner späteren Arbeit wichtig?"),
    (8, "Deine Rolle im Team", "Welche Rolle übernimmst du am liebsten, wenn du mit anderen an etwas arbeitest?"),
]
TEXT_START = ("Beantworte 7 kurze Fragen. Danach zeigen wir dir <b>5 Fachgebiete</b> aus der Luft- und Raumfahrt-, "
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

# Position an der Rakete je Seite (0 = unten, 1 = Spitze). Ergebnis/Feedback/Danke: ohne Rakete, Sternenhintergrund.
N = len(QUESTIONS)
PAGE_START, PAGE_RESULT, PAGE_FEEDBACK, PAGE_THANKS = -1, N, N + 1, N + 2
ALTITUDE = {PAGE_START: 0.0, PAGE_RESULT: 1.0, PAGE_FEEDBACK: 1.0, PAGE_THANKS: 1.0}
for i in range(N):
    ALTITUDE[i] = (i + 1) / N

st.set_page_config(page_title="DLR Karrierewelt", page_icon="🚀", layout="wide")

# =====================================================================================
# 2) DESIGN: schlichter dunkler Hintergrund + 3D-Rakete (three.js) links neben den Fragen
# =====================================================================================
STARS = ",".join(f"radial-gradient(1.3px 1.3px at {x}% {y}%,rgba(255,255,255,.75),transparent)" for x, y in
                 [(5,12),(14,70),(22,28),(31,88),(38,8),(47,52),(55,21),(63,77),(71,36),(79,91),(86,14),(93,58),(9,45),(27,60),(44,93),(58,5),(68,62),(82,40),(96,82),(35,35)])

CSS = """
<style>
:root { --bg1:#0a1224; --bg2:#101d3a; --line:rgba(160,185,235,.22); --txt:#e9eefb; --mut:#9fb0d6; --acc:#3b82f6; }
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] { background: linear-gradient(180deg,var(--bg1) 0%,var(--bg2) 100%) fixed !important; }
[data-testid="stHeader"] { background: transparent !important; }
footer, #MainMenu, [data-testid="stToolbar"] { visibility: hidden; }
.dlr-stars { position: fixed; inset: 0; z-index: 0; pointer-events: none; background-image: __STARS__; animation: starin 2.2s ease both; }
@keyframes starin { from { opacity: 0; } to { opacity: 1; } }
[data-testid="stMainBlockContainer"] { max-width: 1180px; padding-top: 2.2rem; position: relative; z-index: 1; }
.stApp, .stApp p, .stApp label, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp span, .stApp [data-testid="stMarkdownContainer"] { color: var(--txt); }
.dlr-mut { color: var(--mut) !important; font-size: 14px; }
h1, h2 { letter-spacing: -.01em; }
[data-testid="stVerticalBlock"] { gap: .45rem; }
/* Raketenspalte bleibt beim Scrollen stehen */
[data-testid="stColumn"]:has(.st-key-rocketcol) { position: sticky; top: 14px; align-self: flex-start; }
.st-key-rocketcol iframe { border: 0; background: transparent; width: 100%; -webkit-mask-image: linear-gradient(180deg,transparent 0,#000 7%,#000 93%,transparent 100%); mask-image: linear-gradient(180deg,transparent 0,#000 7%,#000 93%,transparent 100%); }
@media (max-width: 800px) { [data-testid="stColumn"]:has(.st-key-rocketcol) { position: static; } .st-key-rocketcol iframe { height: 240px !important; } }
div[data-testid="stCheckbox"] { width: 100%; border: 1px solid var(--line); border-radius: 10px; padding: 9px 12px; margin: 5px 0; background: rgba(255,255,255,.04); }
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
.dlr-credit { font-size: 11px; color: #7385ad; margin-top: 28px; }
.dlr-credit a { color: #8fa8d8 !important; }
</style>
"""

ROCKET_HTML = """<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;background:transparent;overflow:hidden;font-family:sans-serif}
#v{position:absolute;inset:0;opacity:0;transition:opacity .6s}#v.ready{opacity:1}
#fb{position:absolute;inset:0;display:none;align-items:center;justify-content:center}
#msg{position:absolute;left:0;right:0;top:46%;text-align:center;color:#7f93bd;font-size:13px}
</style></head><body><div id="v"></div><div id="msg">Rakete lädt …</div>
<div id="fb"><svg viewBox="0 0 120 400" height="92%"><rect x="58" y="10" width="4" height="380" rx="2" fill="#243459"/>
<path d="M60 20 C78 55 80 90 80 130 L80 300 L40 300 L40 130 C40 90 42 55 60 20Z" fill="#e9eefb"/>
<path d="M40 270 L20 330 L40 310Z M80 270 L100 330 L80 310Z" fill="#9fb0d6"/><rect x="50" y="300" width="20" height="14" fill="#3b82f6"/>
<circle id="dot" cx="60" cy="__DOT0__" r="7" fill="#3b82f6"/></svg></div>
<script>__JS__</script>
<script>
(function(){
  var from=__FROM__, to=__TO__, dur=__DUR__;
  function fallback(why){
    var m=document.getElementById('msg'); m.style.display='block'; m.style.top='auto'; m.style.bottom='4px'; m.style.fontSize='10px'; m.style.opacity='.8';
    m.textContent='3D nicht verfügbar – ' + (why && why.message ? why.message : (why || 'unbekannt')); var fb=document.getElementById('fb'); fb.style.display='flex';
    var dot=document.getElementById('dot'), t0=performance.now();
    (function f(){var p=Math.min(1,(performance.now()-t0)/(dur*1000)); var h=from+(to-from)*(p<.5?2*p*p:1-Math.pow(-2*p+2,2)/2);
      dot.setAttribute('cy', 370-h*340); if(p<1) requestAnimationFrame(f);})();
  }
  var JSURLS=__JSURLS__;
  function loadViewer(i, cb){
    if (window.RV) return cb(null);
    if (i>=JSURLS.length) return cb('viewer.js nicht gefunden: bitte die Datei viewer.js ins GitHub-Repository hochladen (Ordner static oder Hauptordner)');
    var sc=document.createElement('script'); sc.src=JSURLS[i]; sc.onload=function(){ loadViewer(i+1, cb); }; sc.onerror=function(){ loadViewer(i+1, cb); };
    document.head.appendChild(sc);
  }
  loadViewer(0, function(err){ if (err) return fallback(err); go(); });
  function go(){
  try {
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
        return RV.start({el:el, url:blob, from:from, to:to, dur:dur});
      }).then(function(){document.getElementById('msg').style.display='none';})
        .catch(function(e){ next(short+': '+(e&&e.message?e.message:'Fehler')); });
    }
    attempt();
  } catch(e) { fallback(e); }
  }
})();
</script></body></html>"""

@st.cache_resource
def viewer_js():
    for p in (Path(__file__).parent / "static" / "viewer.js", Path(__file__).parent / "viewer.js"):
        if p.exists():
            return p.read_text(encoding="utf-8").replace("</script", "<\\/script")
    return "/* viewer.js nicht gefunden */"

def rocket(t_from, t_to):
    import streamlit.components.v1 as components
    html = (ROCKET_HTML.replace("__JS__", viewer_js()).replace("__URLS__", json.dumps(ROCKET_GLB_URLS)).replace("__JSURLS__", json.dumps(VIEWER_JS_URLS)).replace("__FROM__", f"{t_from:.3f}")
            .replace("__TO__", f"{t_to:.3f}").replace("__DUR__", str(FLIGHT_SECONDS)).replace("__DOT0__", f"{370 - t_from * 340:.0f}"))
    if hasattr(st, "iframe"):                # neuere Streamlit-Versionen
        st.iframe(html, height=ROCKET_HEIGHT)
    else:
        components.html(html, height=ROCKET_HEIGHT)

def style(stars):
    st.markdown(CSS.replace("__STARS__", STARS) + ('<div class="dlr-stars"></div>' if stars else ""), unsafe_allow_html=True)

# =====================================================================================
# 3) DATEN, ZUSTAND, SPEICHERN
# =====================================================================================
@st.cache_resource
def get_matcher():
    return me.load(str(Path(__file__).parent / "app_data.json"))

M = get_matcher()
BY_ID = {o["id"]: o for o in M.opts}
esc = lambda s: _html.escape(str(s if s is not None else ""))

def kurz(t, n=150):
    t = t or ""
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + " …"

def new_session():
    ss = st.session_state
    ss.sid = uuid.uuid4().hex[:10]; ss.page = PAGE_START; ss.sel = {q: [] for q, _, _ in QUESTIONS}
    ss.order = {}
    for q, _, _ in QUESTIONS:
        ids = [o["id"] for o in M.opts if o["q"] == q]
        if RANDOM_OPTIONS: random.shuffle(ids)
        ss.order[q] = ids
    ss.result = None; ss.t_prev = 0.0; ss.last = None

if "sid" not in st.session_state:
    new_session()
ss = st.session_state

def goto(delta):
    """Seitenwechsel: Antworten der aktuellen Frage sichern, Flughöhen für die Animation merken."""
    if 0 <= ss.page < N:
        q = QUESTIONS[ss.page][0]
        ss.sel[q] = [oid for oid in ss.order[q] if ss.get(f"cb_{oid}")]
    ss.t_prev = ALTITUDE[ss.page]
    ss.page += delta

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
            requests.post(url, data=json.dumps(rec), timeout=8)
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
            requests.post(form_url, data=payload, timeout=8)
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
    st.markdown(f"<div class='dlr-mut'>Frage {ss.page + 1} von {N} · {esc(title)}</div>", unsafe_allow_html=True)
    st.markdown(f"## {prompt}")
    st.markdown(f"<div class='dlr-mut'>Wähle 1 bis {MAX_SEL} Antworten, die am besten zu dir passen.</div>", unsafe_allow_html=True)
    st.progress(ss.page / N)
    ids = ss.order[q]
    pre = sum(1 for oid in ids if ss.get(f"cb_{oid}", oid in ss.sel[q]))
    chosen = []
    for oid in ids:
        on = ss.get(f"cb_{oid}", oid in ss.sel[q])
        v = st.checkbox(BY_ID[oid]["text"], value=on, key=f"cb_{oid}", disabled=(pre >= MAX_SEL and not on))
        if v: chosen.append(oid)
    st.markdown(f"<div class='dlr-mut'>Gewählt: {len(chosen)} von maximal {MAX_SEL}</div>", unsafe_allow_html=True)
    c1, c2, _ = st.columns([1, 1.4, 3])
    c1.button("Zurück", on_click=goto, args=(-1,), key="back")
    c2.button("Weiter" if ss.page < N - 1 else "Ergebnis anzeigen", on_click=goto, args=(1,), type="primary", disabled=len(chosen) == 0, key="next")

def page_result():
    chosen = [oid for q, _, _ in QUESTIONS for oid in ss.sel[q]]
    prof, top = M.top(chosen)
    ss.result = dict(chosen=chosen, top=top)
    best = max(t["rangwert"] for t in top)
    st.markdown("## Diese 5 Fachgebiete passen zu dir")
    st.markdown("<div class='dlr-mut'>Das sind Ideen zum Entdecken, keine Entscheidung. Sie sind nach Ähnlichkeit zu deinen Antworten sortiert – "
                "je länger der Balken, desto besser passt das Fachgebiet.</div>", unsafe_allow_html=True)
    for i, t in enumerate(top, 1):
        pct = max(8, min(100, 100 * t["rangwert"] / best))
        jobs = "".join(f"<li><b>{esc(j['name'])}</b><span class='dlr-tag'>{esc(j['typ'])} beim DLR</span><br><span class='dlr-mut'>{esc(kurz(j['desc']))}</span></li>" for j in t["jobs_dlr"])
        jobs += "".join(f"<li>{esc(j['name'])}<span class='dlr-tag'>mögliche Tätigkeit</span></li>" for j in t["jobs_moeglich"])
        st.markdown(f"<div class='dlr-card'><div class='dlr-mut'>Platz {i} · {esc(t['fg'])}</div><h3>{esc(t['name'])}</h3>"
                    f"<div class='dlr-bar'><div style='width:{pct:.0f}%'></div></div><p>{esc(t['desc'])}</p><ul>{jobs}</ul>"
                    f"<a href='{esc(t['url'])}' target='_blank' rel='noopener'>Mehr auf der DLR-Seite →</a></div>", unsafe_allow_html=True)
    with st.expander("Dein Interessenprofil anzeigen"):
        gc = {"A": "#6aa9ff", "B": "#4fd1c5", "C": "#7bd88f", "D": "#f6c453", "E": "#c792ea"}
        fi = [f["id"] for f in M.fields].index(top[0]["id"]); fp = M.fprof[fi]
        mx = max(prof.max(), fp.max())
        rows = "".join(f"<div class='dlr-prow'><div class='n'>{esc(d['name'])}</div><div style='flex:1;position:relative'>"
                       f"<div class='b' style='width:{prof[k] / mx * 100:.1f}%;background:{gc[d['code'][0]]}'></div>"
                       f"<div style='position:absolute;top:0;left:{fp[k] / mx * 100:.1f}%;width:3px;height:10px;background:#fff'></div></div></div>"
                       for k, d in enumerate(M.d["dims"]))
        st.markdown(f"<div class='dlr-mut'>Farbige Balken = dein Profil, weiße Markierung = Profil von Platz 1 ({esc(top[0]['name'])}).</div>{rows}", unsafe_allow_html=True)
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
            ratings[t["id"]] = st.radio(t["name"], ["👍 passt", "🤔 weiß nicht", "👎 passt nicht"], index=1, horizontal=True, key=f"rate_{t['id']}")
        note = st.text_area("Möchtest du noch etwas sagen? (bitte keine Namen oder persönlichen Daten)", height=90)
        sent = st.form_submit_button("Absenden", type="primary")
    if sent:
        rec = dict(session=ss.sid, zeit=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), version=M.d["version"],
                   antworten=ss.result["chosen"], top5=[t["id"] for t in top], passung=[round(t["passung"], 1) for t in top],
                   zufriedenheit=s1, nutzen=s2, bewertung=ratings, notiz=note.strip())
        save_record(rec); ss.last = rec
        goto(1); st.rerun()
    st.button("Zurück", on_click=goto, args=(-1,), key="back")

def page_thanks():
    st.markdown("# Danke!")
    st.markdown("Dein Feedback wurde gespeichert. Viel Spaß beim Entdecken der DLR-Karrierewelt.")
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
if admin_key and st.query_params.get("admin") == admin_key:
    page_admin(); st.stop()

t_to = ALTITUDE[ss.page]
with_rocket = ss.page < PAGE_RESULT
style(stars=not with_rocket)

if with_rocket:
    left, right = st.columns([4, 6], gap="large")
    with left:
        with st.container(key="rocketcol"):
            rocket(ss.t_prev, t_to)          # gleicher HTML-Text während einer Seite → Rakete wird nicht neu geladen
    with right:
        if ss.page == PAGE_START: page_start()
        else: page_question()
else:
    _, mid, _ = st.columns([1, 3, 1])
    with mid:
        if ss.page == PAGE_RESULT: page_result()
        elif ss.page == PAGE_FEEDBACK: page_feedback()
        else: page_thanks()

st.markdown("<div class='dlr-credit'>3D-Modell „ESA Ariane 6 (64)“ von "
            "<a href='https://sketchfab.com/clarence365' target='_blank' rel='noopener'>Clarence365</a> (Sketchfab), Lizenz "
            "<a href='http://creativecommons.org/licenses/by/4.0/' target='_blank' rel='noopener'>CC BY 4.0</a>.</div>", unsafe_allow_html=True)

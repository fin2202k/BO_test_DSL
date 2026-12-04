# -*- coding: utf-8 -*-
"""DLR-Karrierewelt – Testlauf (Version 3) als Streamlit-App.
Dateien im Repository (Hauptordner):  streamlit_app.py · matching_engine.py · app_data.json · requirements.txt · .streamlit/config.toml
"""
import base64, csv, datetime, io, json, os, random, uuid, html as _html
from pathlib import Path
import streamlit as st
import matching_engine as me

# =====================================================================================
# 1) EINSTELLUNGEN  (hier darfst du ändern)
# =====================================================================================
MAX_SEL = 6                    # höchstens so viele Antworten je Frage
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
              "Energie- und Verkehrsforschung, die zu dir passen könnten – mit Beispielen für Ausbildungen, duale Studiengänge und Tätigkeiten. "
              "Mit jeder Frage steigst du ein Stück höher – bis ins All.")
TEXT_ANON = ("Es gibt keine richtigen oder falschen Antworten. Die Teilnahme ist <b>anonym</b>: "
             "Wir speichern weder Namen noch E-Mail-Adressen, nur deine Antworten und dein Feedback.")

# Flughöhe je Seite (0 = Boden, 1 = Weltall). Reihenfolge: Start, 7 Fragen, Ergebnis, Feedback, Danke
N = len(QUESTIONS)
PAGE_START, PAGE_RESULT, PAGE_FEEDBACK, PAGE_THANKS = -1, N, N + 1, N + 2
ALTITUDE = {PAGE_START: 0.0, PAGE_RESULT: 0.90, PAGE_FEEDBACK: 1.0, PAGE_THANKS: 1.0}
for i in range(N):
    ALTITUDE[i] = 0.08 + i * (0.80 - 0.08) / (N - 1)

st.set_page_config(page_title="DLR Karrierewelt", page_icon="🚀", layout="centered")

# =====================================================================================
# 2) HINTERGRUND: Aufstieg vom Boden ins All (reines CSS, animiert) + Astronaut
# =====================================================================================
ASTRONAUT_SVG = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 220 320'>
<defs>
<linearGradient id='v' x1='0' y1='0' x2='1' y2='1'><stop offset='0' stop-color='#1b2a6b'/><stop offset='.55' stop-color='#0a1238'/><stop offset='1' stop-color='#2b4fa8'/></linearGradient>
<linearGradient id='w' x1='0' y1='0' x2='1' y2='0'><stop offset='0' stop-color='#ffffff'/><stop offset='1' stop-color='#cfd8f0'/></linearGradient>
<radialGradient id='e' cx='.3' cy='.7' r='.6'><stop offset='0' stop-color='#4fb0ff'/><stop offset='.6' stop-color='#2a64c8' stop-opacity='.2'/><stop offset='1' stop-color='#2a64c8' stop-opacity='0'/></radialGradient>
</defs>
<rect x='62' y='96' width='96' height='110' rx='26' fill='#8e9bc4'/>
<rect x='70' y='104' width='80' height='92' rx='22' fill='#a8b4d8'/>
<g transform='rotate(18 66 130)'><rect x='36' y='120' width='34' height='92' rx='17' fill='url(#w)'/><circle cx='53' cy='218' r='19' fill='#dfe5f7'/><rect x='38' y='168' width='30' height='9' fill='#3d6fe0'/></g>
<g transform='rotate(-24 156 130)'><rect x='150' y='118' width='34' height='92' rx='17' fill='url(#w)'/><circle cx='167' cy='216' r='19' fill='#dfe5f7'/><rect x='152' y='166' width='30' height='9' fill='#3d6fe0'/></g>
<rect x='74' y='186' width='34' height='96' rx='17' fill='url(#w)' transform='rotate(6 91 186)'/>
<rect x='112' y='186' width='34' height='96' rx='17' fill='url(#w)' transform='rotate(-10 129 186)'/>
<rect x='70' y='262' width='42' height='30' rx='13' fill='#5a6aa0' transform='rotate(6 91 270)'/>
<rect x='110' y='262' width='42' height='30' rx='13' fill='#5a6aa0' transform='rotate(-10 131 270)'/>
<rect x='66' y='92' width='88' height='118' rx='34' fill='url(#w)'/>
<rect x='88' y='128' width='44' height='34' rx='8' fill='#c4cdea'/>
<circle cx='99' cy='140' r='5' fill='#ff6b6b'/><circle cx='113' cy='140' r='5' fill='#4fd1c5'/><rect x='94' y='151' width='28' height='5' rx='2' fill='#3d6fe0'/>
<circle cx='110' cy='62' r='54' fill='url(#w)'/>
<circle cx='110' cy='62' r='54' fill='none' stroke='#b9c4e6' stroke-width='4'/>
<ellipse cx='112' cy='64' rx='40' ry='34' fill='url(#v)'/>
<ellipse cx='112' cy='64' rx='40' ry='34' fill='url(#e)'/>
<path d='M84 48 Q96 36 116 38' fill='none' stroke='#ffffff' stroke-opacity='.75' stroke-width='5' stroke-linecap='round'/>
<circle cx='132' cy='84' r='3' fill='#fff' fill-opacity='.7'/>
<rect x='96' y='108' width='28' height='10' rx='5' fill='#b9c4e6'/>
</svg>"""
ASTRONAUT_URI = "data:image/svg+xml;base64," + base64.b64encode(ASTRONAUT_SVG.encode("utf-8")).decode()

STARS_A = ",".join(f"radial-gradient(1.2px 1.2px at {x}px {y}px,#fff,transparent)" for x, y in
                   [(30, 40), (150, 120), (260, 60), (340, 200), (90, 230), (420, 90), (500, 260), (560, 30), (210, 320), (470, 350), (60, 370), (390, 20)])
STARS_B = ",".join(f"radial-gradient(1.8px 1.8px at {x}px {y}px,#cfe3ff,transparent)" for x, y in
                   [(70, 90), (200, 200), (310, 30), (400, 280), (130, 330), (250, 140), (350, 120)])

BG_CSS = """
<style>
@property --t { syntax: '<number>'; inherits: true; initial-value: 0; }
@keyframes __ANIM__ { from { --t: __FROM__; } to { --t: __TO__; } }
@keyframes drift   { from { transform: translateX(-8vw); } to { transform: translateX(8vw); } }
@keyframes twinkle { 0%,100% { opacity: .35; } 50% { opacity: 1; } }
@keyframes floaty  { 0%,100% { transform: translateY(0) rotate(-6deg); } 50% { transform: translateY(-22px) rotate(5deg); } }
@keyframes arrive  { from { transform: translate(70vw,-30vh) rotate(160deg) scale(.4); opacity: 0; } to { transform: translate(0,0) rotate(0) scale(1); opacity: 1; } }

html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"], [data-testid="stMain"] { background: transparent !important; }
[data-testid="stHeader"], footer, #MainMenu, [data-testid="stToolbar"] { visibility: hidden; }

.dlr-bg { position: fixed; inset: 0; z-index: -5; overflow: hidden; --t: __TO__; animation: __ANIM__ __DUR__s cubic-bezier(.45,.05,.25,1) both; background: #3f9be6; }
.dlr-bg .sky { position: absolute; inset: 0; }
.dlr-bg .s0 { background: linear-gradient(180deg,#3f9be6 0%,#8fd0f7 55%,#ffe2b8 100%); }
.dlr-bg .s1 { background: linear-gradient(180deg,#2872c8 0%,#58a4e6 60%,#a9d8f7 100%); opacity: clamp(0, calc((var(--t) - 0) * 4), 1); }
.dlr-bg .s2 { background: linear-gradient(180deg,#123d86 0%,#2461b5 65%,#4f94d8 100%); opacity: clamp(0, calc((var(--t) - .25) * 4), 1); }
.dlr-bg .s3 { background: linear-gradient(180deg,#050c33 0%,#0c2160 65%,#1f4c9a 100%); opacity: clamp(0, calc((var(--t) - .5) * 4), 1); }
.dlr-bg .s4 { background: linear-gradient(180deg,#01020b 0%,#060b2a 70%,#0d1a52 100%); opacity: clamp(0, calc((var(--t) - .75) * 4), 1); }

.dlr-bg .sun { position: absolute; right: 14vw; bottom: calc(24vh - var(--t) * 90vh); width: 110px; height: 110px; border-radius: 50%;
  background: radial-gradient(circle,#fffbe6 0%,#ffe9a8 35%,rgba(255,220,140,.0) 70%); box-shadow: 0 0 90px 40px rgba(255,230,160,.55);
  opacity: clamp(0, calc(1 - var(--t) * 3), 1); }
.dlr-bg .clouds { position: absolute; inset: 0; transform: translateY(calc(var(--t) * 85vh)); opacity: clamp(0, calc(1 - var(--t) * 2.4), 1); }
.dlr-bg .clouds i { position: absolute; display: block; background: #fff; border-radius: 50%; filter: blur(14px); opacity: .85; animation: drift 14s ease-in-out infinite alternate; }
.dlr-bg .stars { position: absolute; inset: -10% 0 0 0; opacity: clamp(0, calc((var(--t) - .38) * 2.4), 1); transform: translateY(calc(var(--t) * 12vh)); }
.dlr-bg .stars.a { background-image: __STARS_A__; background-size: 600px 400px; }
.dlr-bg .stars.b { background-image: __STARS_B__; background-size: 470px 360px; animation: twinkle 4s ease-in-out infinite; }
.dlr-bg .haze { position: absolute; left: 0; right: 0; bottom: 0; height: 45vh; background: linear-gradient(0deg,rgba(255,255,255,.55),rgba(255,255,255,0));
  opacity: clamp(0, calc(1 - var(--t) * 2.2), 1); }
.dlr-bg .ground { position: absolute; left: -5vw; right: -5vw; height: 30vh; bottom: calc(-1 * var(--t) * 140vh);
  background: radial-gradient(120% 100% at 18% 100%, #3a8f5c 0 54%, transparent 55%), radial-gradient(110% 90% at 82% 100%, #2a7549 0 54%, transparent 55%), radial-gradient(150% 70% at 50% 100%, #1f5f3c 0 60%, transparent 61%); }
.dlr-bg .earth { position: absolute; width: 230vw; height: 230vw; left: -65vw; border-radius: 50%;
  top: calc(100vh - 34vh * clamp(0, calc((var(--t) - .3) / .7), 1));
  background: radial-gradient(ellipse 14% 3% at 38% 1.2%, rgba(96,170,98,.75), transparent 70%), radial-gradient(ellipse 10% 2.5% at 56% 2.4%, rgba(212,190,120,.55), transparent 70%),
              radial-gradient(ellipse 22% 2% at 47% .8%, rgba(255,255,255,.55), transparent 70%),
              radial-gradient(circle at 50% 6%, #4fa3ff 0%, #1f5fc0 10%, #0b2f78 28%, #061a47 60%, #02081f 100%);
  box-shadow: 0 -6px 50px 8px rgba(120,195,255,.55), inset 0 12px 40px rgba(170,220,255,.55); }

.dlr-astro { position: fixed; right: 5vw; top: 16vh; width: min(230px, 24vw); aspect-ratio: 220/320; z-index: 0; pointer-events: none;
  background: url("__ASTRO__") center/contain no-repeat; filter: drop-shadow(0 0 28px rgba(140,190,255,.55));
  animation: arrive 3.6s cubic-bezier(.2,.7,.2,1) both, floaty 7s ease-in-out 3.6s infinite; }
@media (max-width: 1000px) { .dlr-astro { opacity: .30; width: 150px; } }

/* Inhalt als „Glasscheibe“, damit der Text bei jeder Flughöhe lesbar bleibt */
section.main > div.block-container, [data-testid="stMainBlockContainer"] { max-width: 820px; margin-top: 3vh; padding: 28px 30px 36px; border-radius: 18px;
  background: rgba(7,12,40,.74); border: 1px solid rgba(140,160,255,.32); }
/* WICHTIG: kein backdrop-filter/transform am Container, sonst bleibt der fixe Hintergrund im Textfeld gefangen */
.stApp, .stApp p, .stApp label, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp span, .stApp [data-testid="stMarkdownContainer"] { color: #e8ecff; }
.dlr-mut { color: #aab4e8 !important; font-size: 14px; }
div[data-testid="stCheckbox"] label { width: 100%; }
button[kind="primary"], button[data-testid="stBaseButton-primary"], button[data-testid="stBaseButton-primaryFormSubmit"] { background: linear-gradient(90deg,#3d6fe0,#7a4fd6) !important; border: 0 !important; color: #fff !important; }
button[kind="secondary"], button[data-testid="stBaseButton-secondary"] { background: #2a3270 !important; border: 1px solid rgba(140,160,255,.35) !important; color: #fff !important; }
textarea { background: #0d1433 !important; color: #e8ecff !important; }
[data-testid="stForm"] { border-color: rgba(140,160,255,.3) !important; }
[data-testid="stVerticalBlock"] { gap: .45rem; }
div[data-testid="stCheckbox"] { width: 100%; border: 1px solid rgba(140,160,255,.35); border-radius: 10px; padding: 9px 12px; margin: 6px 0; background: rgba(255,255,255,.06); }
div[data-testid="stCheckbox"]:has(input:checked) { background: rgba(106,169,255,.24); border-color: #6aa9ff; }
div[data-testid="stCheckbox"]:has(input:disabled):not(:has(input:checked)) { opacity: .45; }
.dlr-card { background: rgba(255,255,255,.07); border: 1px solid rgba(140,160,255,.35); border-radius: 12px; padding: 12px 16px; margin: 12px 0; }
.dlr-card h3 { margin: 2px 0 6px; font-size: 19px; }
.dlr-card a { color: #8fd3ff !important; }
.dlr-tag { display: inline-block; font-size: 11px; padding: 1px 8px; border-radius: 10px; margin-left: 6px; background: #27306b; color: #cfd6ff; }
.dlr-bar { height: 8px; background: #27306b; border-radius: 4px; margin: 6px 0; }
.dlr-bar > div { height: 8px; border-radius: 4px; background: linear-gradient(90deg,#6aa9ff,#c792ea); }
.dlr-prow { display: flex; align-items: center; gap: 8px; font-size: 12px; margin: 2px 0; }
.dlr-prow .n { width: 230px; text-align: right; color: #aab4e8; }
.dlr-prow .b { height: 10px; border-radius: 3px; }
</style>
<div class="dlr-bg">
  <div class="sky s0"></div><div class="sky s1"></div><div class="sky s2"></div><div class="sky s3"></div><div class="sky s4"></div>
  <div class="sun"></div>
  <div class="stars a"></div><div class="stars b"></div>
  <div class="clouds">
    <i style="left:6vw;top:14vh;width:32vw;height:11vh"></i><i style="left:58vw;top:6vh;width:30vw;height:9vh;animation-duration:19s"></i>
    <i style="left:30vw;top:34vh;width:38vw;height:12vh;animation-duration:23s"></i><i style="left:-6vw;top:52vh;width:34vw;height:10vh;animation-duration:17s"></i>
    <i style="left:64vw;top:62vh;width:36vw;height:11vh;animation-duration:21s"></i><i style="left:22vw;top:78vh;width:30vw;height:9vh;animation-duration:25s"></i>
  </div>
  <div class="haze"></div><div class="ground"></div><div class="earth"></div>
</div>
__ASTRONAUT__
"""

def background(t_from, t_to, animate, anim_id, astronaut):
    css = (BG_CSS.replace("__ANIM__", f"rise{anim_id}").replace("__FROM__", f"{t_from:.3f}").replace("__TO__", f"{t_to:.3f}")
           .replace("__DUR__", "2.4" if animate else "0.01").replace("__STARS_A__", STARS_A).replace("__STARS_B__", STARS_B)
           .replace("__ASTRO__", ASTRONAUT_URI).replace("__ASTRONAUT__", '<div class="dlr-astro"></div>' if astronaut else ""))
    st.markdown(css, unsafe_allow_html=True)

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
    ss.result = None; ss.t_prev = 0.0; ss.anim_n = 0; ss.anim_done_for = None; ss.last = None

if "sid" not in st.session_state:
    new_session()
ss = st.session_state

def goto(delta):
    """Seitenwechsel: Antworten der aktuellen Frage sichern, Flughöhen für die Animation merken."""
    if 0 <= ss.page < N:
        q = QUESTIONS[ss.page][0]
        ss.sel[q] = [oid for oid in ss.order[q] if ss.get(f"cb_{oid}")]
    ss.t_prev = ALTITUDE[ss.page]
    ss.page += delta; ss.anim_n += 1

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

# =====================================================================================
# 4) SEITEN
# =====================================================================================
def page_start():
    st.markdown("# 🚀 Deine Karriere beim DLR")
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
    st.markdown("<div class='dlr-mut'>Du hast das All erreicht – und jemanden getroffen. 👩‍🚀 Hilf uns, das Tool besser zu machen. Das dauert eine Minute.</div>", unsafe_allow_html=True)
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
    st.markdown("# Danke! 🌟")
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
animate = ss.anim_done_for != ss.page and ss.anim_n > 0
background(ss.t_prev if animate else t_to, t_to, animate, ss.anim_n, astronaut=ss.page >= PAGE_FEEDBACK)
ss.anim_done_for = ss.page

if ss.page == PAGE_START: page_start()
elif ss.page < N: page_question()
elif ss.page == PAGE_RESULT: page_result()
elif ss.page == PAGE_FEEDBACK: page_feedback()
else: page_thanks()

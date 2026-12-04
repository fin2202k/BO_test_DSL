# -*- coding: utf-8 -*-
"""Rechenkern DLR-Berufsorientierung (Version 3) – identisch zur Excel-Datei DLR_Mindmap_Matching_v3.xlsx.
Antworten -> Profil (32 Balken, Summe 100) -> Passung zu 43 Unterfachgebieten -> Top 5."""
import json
import numpy as np

class Matcher:
    def __init__(self, data):
        self.d = data
        self.codes = [x["code"] for x in data["dims"]]
        self.opts = data["options"]
        self.oid = [o["id"] for o in self.opts]
        self.q = np.array([o["q"] for o in self.opts])
        self.qs = sorted(set(self.q.tolist()))
        raw = np.array([[o["w"].get(c, 0.0) for c in self.codes] for o in self.opts], float)
        rs = raw.sum(1, keepdims=True)
        self.norm = np.divide(raw, rs, out=np.zeros_like(raw), where=rs > 0)          # Option -> Summe 1
        self.wq = np.array([data["qweights"][str(o["q"])] if isinstance(next(iter(data["qweights"])), str) else data["qweights"][o["q"]] for o in self.opts], float)
        nq = np.array([(self.q == o["q"]).sum() for o in self.opts], float)
        b = (self.wq / nq) @ self.norm
        self.base = b / b.sum() * 100                                                  # Basisniveau (alles angeklickt)
        self.use_basis = bool(data["basis"]); self.use_hub = bool(data["hub_on"])
        self.fields = data["fields"]
        P = np.array([f["prof"] for f in self.fields], float)
        self.fprof = P / P.sum(1, keepdims=True) * 100
        self.hub = np.array([f["hub"] for f in self.fields], float)
        self.jobs = {}
        for j in data["jobs"]:
            self.jobs.setdefault(j["field"], []).append(j)

    def profile(self, selected_ids):
        sel = set(selected_ids)
        ch = np.array([1.0 if i in sel else 0.0 for i in self.oid])
        n_q = {q: ch[self.q == q].sum() for q in self.qs}
        w = np.array([ch[k] * self.wq[k] / n_q[self.q[k]] if ch[k] and n_q[self.q[k]] > 0 else 0.0 for k in range(len(ch))])
        raw = w @ self.norm
        if raw.sum() == 0:
            return np.full(len(self.codes), 100 / len(self.codes))
        share = raw / raw.sum() * 100
        if self.use_basis:
            rel = share / self.base
            share = rel / rel.sum() * 100
        return share

    def scores(self, prof):
        passung = 100 - 0.5 * np.abs(prof[None, :] - self.fprof).sum(1)
        rang = passung + (self.hub if self.use_hub else 0)
        return passung, rang

    def top(self, selected_ids, k=5):
        prof = self.profile(selected_ids)
        passung, rang = self.scores(prof)
        order = np.argsort(-(rang + np.arange(len(rang)) / 1e6))[:k]   # Gleichstand: spätere Zeile vorn (wie Excel)
        out = []
        for i in order:
            f = self.fields[i]
            js = self.jobs.get(f["id"], [])
            green = [j for j in js if j["color"] == "Grün"][:2]
            orange = [j for j in js if j["color"] != "Grün"][:2]
            out.append(dict(id=f["id"], name=f["name"], fg=f["fg"], url=f["url"], desc=f["desc"],
                            passung=float(passung[i]), korrektur=float(self.hub[i] if self.use_hub else 0), rangwert=float(rang[i]),
                            jobs_dlr=green, jobs_moeglich=orange))
        return prof, out

def load(path="app_data.json"):
    return Matcher(json.load(open(path, encoding="utf-8")))

def selbsttest(m, verbose=True):
    """Vergleicht die Rechnung mit Ergebnissen, die aus der Excel-Datei übernommen wurden."""
    ok = True
    for n, c in enumerate(m.d["cases"], 1):
        prof, top = m.top(c["auswahl"])
        d_prof = float(np.abs(prof - np.array(c["profil"])).max())
        same = [t["name"] for t in top] == [t[0] for t in c["top5"]]
        d_rang = max(abs(t["rangwert"] - e[1]) for t, e in zip(top, c["top5"]))
        good = same and d_prof < 1e-3 and d_rang < 0.06
        ok &= good
        if verbose: print(f"Fall {n}: Top 5 gleich wie Excel: {same} | max. Profil-Abweichung {d_prof:.6f} | max. Rangwert-Abweichung {d_rang:.3f} -> {'OK' if good else 'FEHLER'}")
    return ok

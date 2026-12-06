#!/usr/bin/env python3
"""laufzeit_bericht.py <kettenlog> [--vorlauf <kettenlog>] [--aus <json>] [--ab-zeile N]

LAUFZEIT JE STUFE + DOPPELARBEIT (Erkenntnis 24.11.2026, modelle/ERKENNTNISSE.md): dichte Wolke 2x fusioniert (470 + 450 s), Modell 6x voll
gebaut (38 min), Schnelltest 2 -> 13 min - alles blieb unbemerkt, bis der Nutzer fragte "warum dauert das so lange". Pruefung am ersten Tag:
Zeit je Stufe aus dem Kettenlog summieren, gegen den Vorlauf vergleichen und wiederholte teure Arbeit benennen.

Liest Zeilen "[hh:mm:ss] <stufe>: <befehl>" + "    rc N (S s) ..." (gesamtkette.lauf). Stufen werden zu FAMILIEN zusammengefasst:
Suffixe je Wand/Foto/Teil (_f00, _w03, _eigen__..., _teil1) fallen weg; 'bauen_mit_x' -> 'bauen'. Doppelarbeit:
  - FUSION: jede "TEILFUSION"-/"Fusion:"-Meldung mit Laufzeit im Log zaehlt; >= 2 echte Fusionen in einem Lauf = Doppelarbeit.
  - FAMILIE: eine Familie mit >= 2 Laeufen, die je >= TEUER_S dauern (z. B. 6 volle Bauten) = Hinweis "Wiederholung".
Vergleich: Familie >= WACHS_FAKTOR x Vorlauf und >= WACHS_MIN_S mehr = "gewachsen"; neue teure Familie = "neu".
rc 0 = Bericht geschrieben (auch mit Hinweisen: Bericht, kein Tor), rc 2 = Log nicht lesbar.
"""
import argparse, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collections import OrderedDict

TEUER_S = 120          # ANNAHME: unter 2 min je Lauf lohnt das Zusammenlegen nicht (Kette 1122x: 163 min Summe, Stufen < 2 min zusammen ~25 %)
WACHS_FAKTOR = 1.5     # ANNAHME: Laufzeitschwankung gleicher Stufe zwischen Laeufen bisher <= 1,3x (1122x vs. 1122z fototor_bezug 168 / 150 s)
WACHS_MIN_S = 120

KOPF = re.compile(r"^(?:\[\d\d:\d\d:\d\d\] ([^:\s][^:]*):|=== (\S+)\s+\[)")   # Job-Log "[hh:mm:ss] stufe:" oder gesamtkette.log "=== stufe  [datum]"
RC = re.compile(r"^\s+rc (-?\d+) \((\d+) s\)")
FUSION = re.compile(r"TEILFUSION [0-9]+ Punkte aus [0-9]+ Teilen \((\d+) s\)")
SUFFIX = re.compile(r"_(f\d\d|w\d\d|teil\d+|l0neu|eigen__.*|netz_.*|commons.*|online.*|video.*|dl_.*|IMG.*)$")


def familie(stufe):
    s = SUFFIX.sub("", stufe)
    if s.startswith("bauen"): return "bauen"
    return s


ZEIT = re.compile(r"^=== (\S+)\s+\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\]")


def lesen(pfad, ab_zeile=0, bis_zeile=None):
    """-> (laeufe [(stufe, rc, sekunden)], fusionen [sekunden]) aus einem Kettenlog. gesamtkette.log ('=== stufe  [datum]') hat nicht fuer jede
    Stufe eine rc-Zeile -> Dauer = Abstand zur naechsten Kopfzeile (Wartezeiten zaehlen mit, das ist gewollt: Laufzeit, nicht Rechenzeit)."""
    import datetime as _dt
    kz = []
    with open(pfad, errors="ignore") as f:
        for i, z in enumerate(f):
            if i < ab_zeile: continue
            if bis_zeile is not None and i >= bis_zeile: break
            m = ZEIT.match(z)
            if m: kz.append((m.group(1), _dt.datetime.strptime(m.group(2), "%Y-%m-%d %H:%M:%S")))
    if kz:
        fus = lesen_fusionen(pfad, ab_zeile, bis_zeile)
        return [(n, 0, int((kz[k + 1][1] - t0).total_seconds())) for k, (n, t0) in enumerate(kz[:-1])], fus
    laeufe, fus, st = [], [], None
    with open(pfad, errors="ignore") as f:
        for i, z in enumerate(f):
            if i < ab_zeile: continue
            if bis_zeile is not None and i >= bis_zeile: break
            m = KOPF.match(z)
            if m: st = (m.group(1) or m.group(2)).strip(); continue
            m = RC.match(z)
            if m and st:
                laeufe.append((st, int(m.group(1)), int(m.group(2)))); st = None
            for m in FUSION.finditer(z): fus.append(int(m.group(1)))
    return laeufe, fus


def lesen_fusionen(pfad, ab_zeile=0, bis_zeile=None):
    fu = []
    with open(pfad, errors="ignore") as f:
        for i, z in enumerate(f):
            if i < ab_zeile: continue
            if bis_zeile is not None and i >= bis_zeile: break
            fu += [int(m.group(1)) for m in FUSION.finditer(z)]
    return fu


def summen(laeufe):
    d = OrderedDict()
    for st, rc, s in laeufe:
        e = d.setdefault(familie(st), dict(sekunden=0, laeufe=0, teuer=0))
        e["sekunden"] += s; e["laeufe"] += 1; e["teuer"] += s >= TEUER_S
    return d


def vorlauf_abschnitt(pfad, ab_zeile):
    """gesamtkette.log waechst ueber alle Laeufe: Vorlauf = von der letzten frueheren Kopfzeile mit derselben ERSTEN Stufe wie dieser Lauf bis ab_zeile."""
    kopf = []
    with open(pfad, errors="ignore") as f:
        for i, z in enumerate(f):
            m = KOPF.match(z)
            if m: kopf.append((i, (m.group(1) or m.group(2)).strip()))
    erste = next((n for i, n in kopf if i >= ab_zeile), None)
    vor = [i for i, n in kopf if i < ab_zeile and n == erste]
    return (vor[-1], ab_zeile) if (erste and vor) else None


def unterlog_fusionen(pfad, job):
    """Fusionen im Unterlog (pipe/pipeline.log, waechst ueber viele Laeufe) erst ab der ersten Zeile, die den Jobnamen nennt."""
    fu, dabei = [], False
    with open(pfad, errors="ignore") as f:
        for z in f:
            if not dabei and job in z: dabei = True
            if dabei: fu += [int(m.group(1)) for m in FUSION.finditer(z)]
    return fu


def bericht(log, vorlauf=None, ab_zeile=0, unterlog=None, job=None):
    la, fu = lesen(log, ab_zeile); S = summen(la); ges = sum(e["sekunden"] for e in S.values())
    if unterlog and job and os.path.exists(unterlog): fu = unterlog_fusionen(unterlog, job) + fu
    hinweise = []
    fu = list(dict.fromkeys(fu))                                             # dieselbe Meldung in Kettenlog und Unterlog zaehlt einmal (gleiche Sekundenzahl)
    if len(fu) >= 2: hinweise.append(f"DOPPELARBEIT Fusion: {len(fu)} Fusionen in einem Lauf ({' + '.join(str(x) for x in fu)} s) - Ausschlusslisten vor der ersten Fusion festlegen")
    for k, e in S.items():
        if e["teuer"] >= 2: hinweise.append(f"WIEDERHOLUNG {k}: {e['teuer']} teure Laeufe (je >= {TEUER_S} s), zusammen {e['sekunden'] / 60:.1f} min - Zwischenstaende wiederverwenden?")
    vgl = {}
    va = vorlauf_abschnitt(log, ab_zeile) if (not vorlauf and ab_zeile) else None
    if va: vorlauf = f"{log} Zeilen {va[0]}-{va[1]}"
    if va or (vorlauf and os.path.exists(vorlauf)):
        V = summen(lesen(log, va[0], va[1])[0] if va else lesen(vorlauf)[0])
        for k, e in S.items():
            v = V.get(k, {}).get("sekunden")
            if v is None:
                if e["sekunden"] >= TEUER_S: hinweise.append(f"NEU {k}: {e['sekunden'] / 60:.1f} min (im Vorlauf nicht)")
                continue
            vgl[k] = dict(vorher_s=v, jetzt_s=e["sekunden"])
            if e["sekunden"] >= WACHS_FAKTOR * v and e["sekunden"] - v >= WACHS_MIN_S:
                hinweise.append(f"GEWACHSEN {k}: {v / 60:.1f} -> {e['sekunden'] / 60:.1f} min")
    top = sorted(S.items(), key=lambda kv: -kv[1]["sekunden"])[:12]
    return dict(werkzeug="laufzeit_bericht.py", log=log, vorlauf=vorlauf, summe_min=round(ges / 60, 1), fusionen_s=fu,
                familien=[dict(familie=k, minuten=round(e["sekunden"] / 60, 1), anteil=round(e["sekunden"] / max(ges, 1), 3), laeufe=e["laeufe"]) for k, e in top],
                vergleich=vgl, hinweise=hinweise)


LEER_KERNE = 2.0          # ANNAHME: unter 2 belegten Kernen und < 5 % GPU = Leerlauf (die Kette selbst + Werkzeugstart belegen ~1 Kern)
LEER_GPU = 5.0
REGR_FAKTOR = 1.2         # ANNAHME: Wandzeit-Schwankung gleicher Laeufe bisher < 1,1x (1122zl 97 / 1122zm 107 min); ab 1,2x und +10 min = Hinweis
REGR_MIN = 10.0


def stufen_aus_bericht(pfad, ab_schritt=0):
    """Laeufe (mit 'sekunden') ab der Marke LAUF_START aus gesamtkette_bericht.json -> [dict(stufe, start, sekunden, parallel)], [Parallelnotizen]."""
    try: S = json.load(open(pfad)).get("schritte") or []
    except Exception: return [], []
    la = [dict(stufe=e["stufe"], start=e.get("start"), sekunden=int(e.get("sekunden") or 0), parallel=e.get("parallel")) for e in S[ab_schritt:] if "sekunden" in e and "rc" in e]
    pa = [e for e in S[ab_schritt:] if str(e.get("stufe", "")).startswith("parallel_")]
    return la, pa


def auslastung_lesen(pfad):
    out = []
    try:
        for z in open(pfad):
            try: out.append(json.loads(z))
            except Exception: pass
    except OSError: pass
    return sorted(out, key=lambda p: p.get("t") or 0)


def _mittel(ps, k):
    v = [p[k] for p in ps if p.get(k) is not None]
    return round(sum(v) / len(v), 2) if v else None


def auswerten(stufen, proben, parallel_notizen=(), ncpu=None):
    """Wandzeit, Auslastung je Stufe und gesamt, Leerlauf, Kosten (Kern-h, GPU-h), Top-5 mit 'parallelisierbar' laut tools/stufen_parallel.py."""
    import stufen_parallel as SP
    ncpu = ncpu or os.cpu_count() or 1
    mit_t = [s for s in stufen if s.get("start")]
    wand = (max(s["start"] + s["sekunden"] for s in mit_t) - min(s["start"] for s in mit_t)) if mit_t else sum(s["sekunden"] for s in stufen)
    rechen = sum(s["sekunden"] for s in stufen)
    for s in mit_t:
        ps = [p for p in proben if s["start"] <= (p.get("t") or 0) <= s["start"] + s["sekunden"]]
        s.update(kerne=_mittel(ps, "kerne"), gpu=_mittel(ps, "gpu"), proben=len(ps))
    G = {}
    if len(proben) >= 2:
        kh = gh = leer = 0.0; ges = 0.0
        for p0, p1 in zip(proben, proben[1:]):
            dt = max(0.0, (p1.get("t") or 0) - (p0.get("t") or 0)); ges += dt; k = p1.get("kerne") or 0.0; g = p1.get("gpu")
            kh += k * dt; gh += (g or 0.0) / 100.0 * dt; leer += dt if (k < LEER_KERNE and (g is None or g < LEER_GPU)) else 0.0
        G = dict(kerne_mittel=_mittel(proben, "kerne"), kerne_p_mittel=_mittel(proben, "kerne_p"), kerne_e_mittel=_mittel(proben, "kerne_e"), gpu_mittel=_mittel(proben, "gpu"),
                 vram_max_mb=max((p["vram_mb"] for p in proben if p.get("vram_mb") is not None), default=None),
                 ram_frei_min_mb=min((p["ram_frei_mb"] for p in proben if p.get("ram_frei_mb") is not None), default=None),
                 cpu_ungenutzt=round(1 - (_mittel(proben, "kerne") or 0) / ncpu, 3), leerlauf_anteil=round(leer / ges, 3) if ges else None,
                 kern_stunden=round(kh / 3600, 2), gpu_stunden=round(gh / 3600, 2), proben=len(proben), kerne_rechner=ncpu)
    top = sorted(stufen, key=lambda s: -s["sekunden"])[:5]
    for s in top:
        g = SP.graph_eintrag(s["stufe"])
        s["parallelisierbar"] = (f"ja (Gruppe {g['gruppe']}" + (", lief parallel)" if s.get("parallel") else ", Schalter RCPARK_STUFEN_PARALLEL=1)")) if g else \
                                (f"nein: {SP.NICHT_PARALLEL[s['stufe']]}" if s["stufe"] in SP.NICHT_PARALLEL else "ungeprueft (kein Eintrag im Abhaengigkeitsgraph tools/stufen_parallel.py)")
    grp = {}
    for s in stufen:
        g = SP.graph_eintrag(s["stufe"])
        if g and not s.get("parallel"): grp.setdefault(g["gruppe"], []).append(s["sekunden"])
    try: ub = {x.split(":")[0]: x for x in SP.gruppen_ueber_buchung()}                  # 29.11.2026 (1129b tor OOM): Schaetzung nur, wenn der GEMESSENE Bedarf passt
    except Exception as ex: ub = {}; print(f"WARNUNG laufzeit_bericht: gruppen_ueber_buchung nicht lesbar ({type(ex).__name__}: {ex})")
    schaetz = {k: (dict(summe_min=round(sum(v) / 60, 1), max_min=round(sum(v) / 60, 1), ersparnis_min=0.0, art=f"KEINE Ersparnis: {ub[k]} (Gruppe bleibt sequentiell)") if k in ub else
                   dict(summe_min=round(sum(v) / 60, 1), max_min=round(max(v) / 60, 1), ersparnis_min=round((sum(v) - max(v)) / 60, 1),
                        art="SCHAETZUNG aus gemessenen Stufenzeiten (nicht belegt bis ein echter Lauf parallel laeuft)")) for k, v in grp.items() if len(v) >= 2}
    for e in parallel_notizen:
        if e.get("parallel_gescheitert"): schaetz[e["stufe"].replace("parallel_", "").replace("_gescheitert", "")] = dict(summe_min=0.0, max_min=0.0, ersparnis_min=0.0,
                                                                                                                         art=f"parallel gescheitert: {e['parallel_gescheitert']} (dieser Lauf)")
    gemessen = {e["stufe"]: dict(wand_s=e.get("wand_s"), summe_s=e.get("summe_s"), ersparnis_s=e.get("ersparnis_s")) for e in parallel_notizen if e.get("wand_s") is not None}
    return dict(wand_min=round(wand / 60, 1), rechen_min=round(rechen / 60, 1), auslastung=G, top5=[{k: s.get(k) for k in ("stufe", "sekunden", "kerne", "gpu", "parallelisierbar")} for s in top],
                stufen=[{k: s.get(k) for k in ("stufe", "sekunden", "kerne", "gpu", "parallel")} for s in stufen], parallel_schaetzung=schaetz, parallel_gemessen=gemessen,
                kosten=dict(wand_stunden=round(wand / 3600, 2), kern_stunden=G.get("kern_stunden"), gpu_stunden=G.get("gpu_stunden")))


GPU_ARM_PROZENT = 5.0       # Stufe "ohne GPU": mittlere GPU-Last < 5 % (Befund LZ1 30.11.2026: gpu_wache.sh meldete nichts, weil die Kette kurz GPU nutzt)
GPU_ARM_ANTEIL = 0.5        # ANNAHME: mehr als die Haelfte der Stufen-Minuten ohne GPU = Werkzeuge pruefen (1130b: 135/188 min = 72 %)


def gpu_anteil(stufen):
    """Anteil der Stufen-Minuten mit gemessener GPU-Last < GPU_ARM_PROZENT (nur Stufen mit Auslastungsproben). -> (dict, hinweis | None)."""
    ms = [s for s in stufen if s.get("gpu") is not None and s.get("sekunden")]
    ges = sum(s["sekunden"] for s in ms); arm = sum(s["sekunden"] for s in ms if s["gpu"] < GPU_ARM_PROZENT)
    if not ges: return dict(gemessen_min=0.0), None
    an = arm / ges; gr = sorted((s for s in ms if s["gpu"] < GPU_ARM_PROZENT), key=lambda s: -s["sekunden"])[:4]
    d = dict(gemessen_min=round(ges / 60, 1), ohne_gpu_min=round(arm / 60, 1), anteil=round(an, 3), grenze=GPU_ARM_ANTEIL, rot=bool(an > GPU_ARM_ANTEIL))
    h = (f"GPU-ANTEIL ROT: {arm / 60:.0f} von {ges / 60:.0f} Stufen-min ({100 * an:.0f} % > {100 * GPU_ARM_ANTEIL:.0f} %) mit GPU < {GPU_ARM_PROZENT:.0f} % - groesste: "
         + ", ".join(f"{s['stufe']} {s['sekunden'] / 60:.1f} min" for s in gr) + " (Profil je Stufe, Hebel GPU/Prozess-Pool/Wiederverwendung)") if d["rot"] else None
    return d, h


def regression(neu, alt):
    """Wandzeit gegen den letzten Lauf (vorige audit/laufzeit.json): Hinweis, kein Abbruch."""
    try: a_, n_ = float(alt.get("wand_min") or alt.get("summe_min")), float(neu.get("wand_min") or neu.get("summe_min"))
    except (TypeError, ValueError, AttributeError): return []
    if n_ >= REGR_FAKTOR * a_ and n_ - a_ >= REGR_MIN: return [f"REGRESSION Laufzeit: {a_:.1f} -> {n_:.1f} min gegen den letzten Lauf ({alt.get('zeit') or '?'}) - nur Hinweis, Ursache je Stufe unter GEWACHSEN"]
    return []


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("log"); ap.add_argument("--vorlauf", default=""); ap.add_argument("--aus", default="")
    ap.add_argument("--ab-zeile", type=int, default=0)
    ap.add_argument("--unterlog", default="", help="pipe/pipeline.log (Fusionen der SfM-Stufe)"); ap.add_argument("--job", default="", help="Jobname (RCPARK_JOB) zum Abschnitt im Unterlog")
    ap.add_argument("--bericht", default="", help="gesamtkette_bericht.json: Stufen mit Start/Sekunden (Wandzeit, Parallelgruppen)"); ap.add_argument("--ab-schritt", type=int, default=0)
    ap.add_argument("--auslastung", default="", help="Proben von tools/auslastung_messen.py (jsonl)")
    a = ap.parse_args(argv)
    if not os.path.exists(a.log): print(f"Log fehlt: {a.log}"); return 2
    r = bericht(a.log, a.vorlauf or None, a.ab_zeile, a.unterlog or None, a.job or None)
    alt = None
    if a.aus and os.path.exists(a.aus):
        try: alt = json.load(open(a.aus))
        except Exception: alt = None
    st, pa = stufen_aus_bericht(a.bericht, a.ab_schritt) if a.bericht else ([], [])
    if st: r["summe_min"] = round(sum(s["sekunden"] for s in st) / 60, 1)    # Summe der Stufen aus dem Bericht (gesamtkette.log-Abstaende stimmen mit Parallelgruppen nicht)
    else: st = [dict(stufe=n, start=None, sekunden=s, parallel=None) for n, _, s in lesen(a.log, a.ab_zeile)[0]]
    r.update(auswerten(st, auslastung_lesen(a.auslastung) if a.auslastung else [], pa))
    if a.bericht and a.auslastung and os.environ.get("RCPARK_BEDARF_FORTSCHREIBEN", "an") != "aus":     # 05.12.2026 (Auftrag bedarf-real): Bedarfsregister je vollem Lauf fortschreiben (laut, nie Kettenfehler)
        try:
            import stufen_parallel as SP_; zz_, _ = SP_.bedarf_fortschreiben(a.bericht, a.auslastung, a.ab_schritt, lauf=a.job or "")
            r["bedarf_register"] = zz_; print("\n".join(zz_), flush=True)
        except Exception as e_: r["bedarf_register"] = [f"BEDARF-REGISTER FEHLER: {type(e_).__name__} {e_}"]; print(r["bedarf_register"][0], flush=True)
    r["gpu_anteil"], gh_ = gpu_anteil(r.get("stufen") or [])
    if gh_: r["hinweise"] = [gh_] + r["hinweise"]          # vorn: laufzeit_ergebnis (gesamtkette) uebernimmt nur die ersten 8 Hinweise
    r["zeit"] = __import__("time").strftime("%Y-%m-%d %H:%M:%S")
    if alt: r["hinweise"] = r["hinweise"] + regression(r, alt); r["vorher"] = dict(zeit=alt.get("zeit"), wand_min=alt.get("wand_min"), summe_min=alt.get("summe_min"))
    G = r.get("auslastung") or {}
    print(f"LAUFZEIT: {r.get('wand_min', r['summe_min'])} min Wandzeit, {r['summe_min']} min Rechenzeit"
          + (f"; Kerne Mittel {G.get('kerne_mittel')}/{G.get('kerne_rechner')}, GPU Mittel {G.get('gpu_mittel')} %, Leerlauf {round(100 * (G.get('leerlauf_anteil') or 0))} %, "
             f"{G.get('kern_stunden')} Kern-h, {G.get('gpu_stunden')} GPU-h" if G else "; keine Auslastungsproben")
          + "; " + " | ".join(f"{f['familie']} {f['minuten']} min ({100 * f['anteil']:.0f} %)" for f in r["familien"][:6]))
    for s in r.get("top5") or []: print(f"  TOP {s['stufe']}: {s['sekunden'] / 60:.1f} min, Kerne {s.get('kerne')}, GPU {s.get('gpu')} % - parallel: {s['parallelisierbar'][:140]}")
    for k, v in (r.get("parallel_schaetzung") or {}).items(): print(f"  PARALLEL {k}: {v['summe_min']} -> {v['max_min']} min, Ersparnis ~{v['ersparnis_min']} min ({v['art']})")
    for h in r["hinweise"]: print("  " + h)
    if a.aus:
        os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True); json.dump(r, open(a.aus, "w"), indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())

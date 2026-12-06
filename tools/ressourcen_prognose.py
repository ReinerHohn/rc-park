#!/usr/bin/env python3
"""ressourcen_prognose.py - BERICHTMODUS der Ressourcenprognose (Stufe 1 aus Doku/projekt/betrieb/ressourcen-prognose.md, 06.12.2026).
Verwandt: tools/stufen_parallel.py (bedarf(), Register modelle/stufen_bedarf.json), tools/auslastung_messen.py, tools/leistung_messen.py, tools/kette_grenze.py (auslastung_je_stufe)
Vorlaeufer: keiner (neu 06.12.; Berichtmodus, steuert nichts)
Synonyme: Prognose, Ressourcenplanung, Bedarfsvorhersage, RAM-/VRAM-Prognose, Laufzeitprognose, Prognosefehler.

Vor jeder Kettenstufe (gesamtkette.lauf) wird eine Prognose festgehalten, nach der Stufe die Messung; beides steht NEBENEINANDER in EINER JSON-Zeile je Stufe:
  stufe, prognose{ram_mb, vram_mb, laufzeit_s, quelle, n_messungen, unsicherheit}, messung{ram_mb, vram_mb, laufzeit_s, proben, quelle, nebenlaeufig},
  abweichung{ram_mb, vram_mb, laufzeit_s, *_anteil, unterschaetzt}, exit, ok, steuert_nichts=true.
DIE PROGNOSE STEUERT NICHTS: kein Start, keine Buchung, keine Arbeiterzahl; tools/stufen_parallel.py liest diese Datei nicht (Test E). Bestehende Berichte
(gesamtkette_bericht.json, Kettenlog, stdout) bleiben unveraendert - es entsteht nur die eigene Datei; ein Fehler hier bricht keine Stufe ab und meldet sich
EINMAL auf stderr ('PROGNOSE-BERICHT: ...', nie still).

Quellen (wiederverwendet, nicht dupliziert):
  RAM/VRAM   = tools/stufen_parallel.bedarf() (Register modelle/stufen_bedarf.json bzw. RCPARK_STUFEN_BEDARF, RCPARK_PARALLEL_BEDARF) - derselbe Wert, den der
               Gruppenplaner nimmt; n = 'laeufe', Spanne aus den 'belege'-Zeilen.
  Laufzeit   = fruehere Schritte gleichen Namens im gesamtkette_bericht.json (B['schritte'], nur ok, ohne Cache/eingefroren): Median, n, Spanne.
  Messung    = Auslastungsproben der Kette (tools/auslastung_messen.py -> <daten>/auslastung/<job>.jsonl), Fensterauswertung tools/kette_grenze.auslastung_je_stufe
               (RAM belegt = groesstes ram_frei des Laufs - ram_frei, VRAM = ganze Karte, wie bedarf_messen); Laufzeit/rc aus dem Bericht-Schritt.
  Einzelmessung eines Werkzeugs: tools/leistung_messen.py messen ... -> messung.json, dann 'leistung <messung.json> --stufe NAME' (rss_baum_spitze_mb,
               gpu.vram_mb_max - vram_mb_start, wall_s, rc).
Unsicherheit: klasse ungemessen | einzelmessung (n < 2) | streuung_gross (max/min > 2) | normal, dazu Hinweise (Probenabstand ~10 s, Mono-Obergrenze,
  Registerhinweis); Messung 'nebenlaeufig' (Faden/Fliessband) = Proben enthalten andere Stufen -> unsicher.

Schalter: an in Job-Laeufen (RCPARK_JOB gesetzt, nicht in Tests mit RCPARK_PLATZ_TOR=test_ersetzt), RCPARK_PROGNOSE=0 aus, =1 an auch ohne Job. Ausgabe: RCPARK_PROGNOSE_DIR (Standard
  /media/oem/rcdaten/rc-park_prognose, nie Root) / <RCPARK_JOB|ohne_job>.jsonl.
CLI (nur Standardbibliothek):
  python3 -I tools/ressourcen_prognose.py prognose <stufe> [--bericht gesamtkette_bericht.json]       Prognose als JSON
  python3 -I tools/ressourcen_prognose.py leistung <messung.json> --stufe NAME [--aus datei.jsonl]   Zeile aus einer leistung_messen-Messung
  python3 -I tools/ressourcen_prognose.py zeigen <datei.jsonl>                                       eine Textzeile je Stufe
rc: 0 = ok, 2 = Aufruffehler/Datei fehlt. Test: tools/test_ressourcen_prognose.py.
Noch NICHT (Stufen 2-4 des Dokuments): Abgleich ueber Modelle/Eingabegroessen, Eingabefingerabdruck, Planung, Rueckmeldung/Ruecksetzen.
"""
import os, sys, re, json, time, statistics, threading

T = os.path.dirname(os.path.abspath(__file__))
if T not in sys.path: sys.path.insert(0, T)
import stufen_parallel as SP

STANDARD_DIR = "/media/oem/rcdaten/rc-park_prognose"
AUSLASTUNG = [None]           # Pfad der Auslastungsproben dieses Laufs (gesamtkette.main setzt ihn, wenn auslastung_messen laeuft)
STREUUNG_GROSS = 2.0          # max/min der Belege > 2 -> streuung_gross (Beispiel Register: fenster_ortho 7322 vs 2669, Nebenlast)
LAUFZEIT_HIST = 10            # hoechstens die letzten 10 fruehere Schritte gleichen Namens
_LOCK = threading.Lock(); _GEMELDET = set()


def an(env=None):
    env = os.environ if env is None else env
    s = env.get("RCPARK_PROGNOSE")
    if s == "1": return True
    if s == "0" or env.get("RCPARK_PLATZ_TOR") == "test_ersetzt": return False     # Tests der Kette (geerbtes RCPARK_JOB) schreiben nicht in die Job-Datei
    return bool(env.get("RCPARK_JOB"))


def ziel_datei(env=None):
    env = os.environ if env is None else env
    return os.path.join(env.get("RCPARK_PROGNOSE_DIR") or STANDARD_DIR, (env.get("RCPARK_JOB") or "ohne_job") + ".jsonl")


def _melden(text):
    if text in _GEMELDET: return
    _GEMELDET.add(text); print("PROGNOSE-BERICHT: " + text, file=sys.stderr, flush=True)


def _belege(e):
    v = [(int(m.group(1)), int(m.group(2))) for b in (e.get("belege") or []) for m in [re.search(r"VRAM (\d+) RAM (\d+)", b)] if m]
    return [x[1] for x in v], [x[0] for x in v]


def _klasse(n, spannen):
    if n == 0: return "ungemessen"
    if n < 2: return "einzelmessung"
    for lo, hi in spannen:
        if lo is not None and hi and (lo <= 0 or hi / lo > STREUUNG_GROSS): return "streuung_gross"
    return "normal"


def _ram_vram(name, env):
    """(ram, vram, quelle, n, unsicherheit) - Werte immer = stufen_parallel.bedarf()."""
    b = SP.bedarf(name, env=env)
    reg = env.get("RCPARK_STUFEN_BEDARF") or SP.BEDARF_REGISTER
    try: u = json.loads(env.get("RCPARK_PARALLEL_BEDARF") or "{}")
    except Exception: u = {}
    hinweise = ["Proben ~10 s (auslastung_messen): kurze Spitzen koennen fehlen -> Spitze eher unterschaetzt",
                "VRAM = ganze Karte inkl. Kette/Xorg, RAM = Abfall von MemAvailable (maschinenweit, Nebenlast zaehlt mit)"]
    if b is None:
        return None, None, f"ungemessen (kein Eintrag in {reg})", 0, dict(klasse="ungemessen", hinweise=hinweise)
    if name in u:
        return b[0], b[1], "RCPARK_PARALLEL_BEDARF (Umgebung, keine Messung)", 0, dict(klasse="ungemessen", hinweise=hinweise + ["Wert von Hand gesetzt"])
    R = SP.bedarf_register(env)
    ee = [R[name]] if name in R else ([v for k, v in R.items() if k.startswith("mono_")] if name.startswith("mono_") else [])
    n = sum(int(e.get("laeufe") or 0) for e in ee)
    ram, vram = [], []
    for e in ee: r_, v_ = _belege(e); ram += r_; vram += v_
    sr = [min(ram), max(ram)] if ram else None; sv = [min(vram), max(vram)] if vram else None
    q = f"{reg} (stufen_parallel.bedarf, Spitze '{name}' aus {n} Laeufen)" if name in R else f"{reg} (stufen_parallel.bedarf, groesste gemessene Mono-Wand, {n} Laeufe)"
    if name.startswith("mono_"): hinweise.append(f"VRAM mindestens MONO_GPU_MB {SP.MONO_GPU_MB} (harte Obergrenze je Prozess, stufen_parallel)")
    if ee and not ram: hinweise.append("keine auswertbaren Belege - Spanne unbekannt")
    return b[0], b[1], q, n, dict(klasse=_klasse(n, [tuple(sr or (None, None)), tuple(sv or (None, None))]), spanne_ram_mb=sr, spanne_vram_mb=sv, hinweise=hinweise)


def _laufzeit(name, B):
    S = [e for e in ((B or {}).get("schritte") or []) if e.get("stufe") == name and e.get("ok") and e.get("sekunden") is not None
         and not str(e.get("cache") or "").startswith("treffer") and not e.get("eingefroren")][-LAUFZEIT_HIST:]
    s = [float(e["sekunden"]) for e in S]
    if not s: return None, "keine frueheren Schritte im gesamtkette_bericht.json", 0, dict(klasse="ungemessen")
    med = statistics.median(s); med = int(med) if med == int(med) else round(med, 1)
    return med, f"gesamtkette_bericht.json (Median der letzten {len(s)} ok-Schritte '{name}')", len(s), \
        dict(klasse=_klasse(len(s), [(min(s), max(s))]), spanne_s=[int(min(s)) if min(s) == int(min(s)) else min(s), int(max(s)) if max(s) == int(max(s)) else max(s)])


def prognose(name, B=None, env=None):
    env = os.environ if env is None else env
    r, v, q, n, u = _ram_vram(name, env); lz, ql, nl, ul = _laufzeit(name, B)
    return dict(ram_mb=r, vram_mb=v, laufzeit_s=lz, quelle=dict(ram_vram=q, laufzeit=ql), n_messungen=dict(ram_vram=n, laufzeit=nl),
                unsicherheit=dict(ram_vram=u, laufzeit=ul), zeit=time.strftime("%Y-%m-%d %H:%M:%S"))


def _abweichung(p, m):
    a = {}; unter = []
    for k, km in (("ram", "ram_mb"), ("vram", "vram_mb"), ("laufzeit", "laufzeit_s")):
        pk = p.get(km); mk = m.get(km)
        if pk is None or mk is None: a[km] = None; continue
        a[km] = round(mk - pk, 1) if isinstance(mk - pk, float) else mk - pk
        a[k + "_anteil"] = round((mk - pk) / pk, 3) if pk else None
        if mk > pk: unter.append(k)
    a["unterschaetzt"] = unter
    return a


def _messung_auslastung(t0, sek, pfad):
    if not pfad or not os.path.exists(pfad): return dict(ram_mb=None, vram_mb=None, proben=0, quelle="keine Auslastungsmessung (kein Job-Lauf oder RCPARK_AUSLASTUNG=0)")
    import kette_grenze as KG
    P = KG.proben_lesen(pfad); St = [dict(stufe="x", start=float(t0), sekunden=float(sek))]
    KG.auslastung_je_stufe(St, P); s = St[0]
    r = s.get("ram_spitze"); v = s.get("vram_spitze")
    return dict(ram_mb=int(round(r)) if r is not None else None, vram_mb=int(round(v)) if v is not None else None, proben=s.get("proben") or 0,
                kerne_mittel=round(s["kerne"], 2) if s.get("kerne") is not None else None, gpu_mittel=round(s["gpu"], 1) if s.get("gpu") is not None else None,
                quelle=f"{pfad} (kette_grenze.auslastung_je_stufe)" + ("" if s.get("proben") else " - keine Probe im Stufenfenster (Takt ~10 s)"))


def _schreiben(z, env=None):
    d = ziel_datei(env)
    with _LOCK:
        os.makedirs(os.path.dirname(d), exist_ok=True)
        with open(d, "a") as f: f.write(json.dumps(z, ensure_ascii=False) + "\n")
    return d


def vor(B, name, nebenlaeufig=False):
    """Vor dem Stufenstart: Prognose festhalten. -> Handle oder None (aus / Fehler). Steuert nichts."""
    try:
        if not an(): return None
        return dict(name=name, p=prognose(name, B), n0=len((B or {}).get("schritte") or []), t0=time.time(), nebenlaeufig=bool(nebenlaeufig))
    except Exception as x: _melden(f"Prognose {name} gescheitert: {type(x).__name__}: {x}"[:300]); return None


def nach(h, B, name):
    """Nach der Stufe (auch nach Abbruch): Messung neben die Prognose schreiben. Wirft nie."""
    if not h: return None
    try:
        neu = [e for e in ((B or {}).get("schritte") or [])[h["n0"]:] if e.get("stufe") == name and "rc" in e]
        e = neu[-1] if neu else None
        if e is None:
            m = dict(laufzeit_s=round(time.time() - h["t0"], 1), ram_mb=None, vram_mb=None, proben=0, quelle="kein Bericht-Schritt (Abbruch/Teilbau/Vorziehen)")
            ex, ok = "abbruch", False
        else:
            t0 = e.get("start") or h["t0"]; sek = e.get("sekunden") or 0
            m = _messung_auslastung(t0, sek, AUSLASTUNG[0]); m["laufzeit_s"] = sek
            if len(neu) > 1: m["versuche"] = len(neu); m["laufzeit_s"] = sum(x.get("sekunden") or 0 for x in neu)   # Speichermangel-Wiederholung
            if str(e.get("cache") or "").startswith("treffer"): m["cache"] = e["cache"]   # Treffer = nicht gerechnet, Messung ohne Aussage
            ex, ok = e.get("rc"), e.get("ok")
        m["nebenlaeufig"] = h["nebenlaeufig"]
        if h["nebenlaeufig"]: m["hinweis"] = "Stufe lief neben anderen (Faden/Fliessband) - Proben enthalten deren Last, unsicher"
        z = dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), job=os.environ.get("RCPARK_JOB"), stufe=name, prognose=h["p"], messung=m,
                 abweichung=_abweichung(h["p"], m), exit=ex, ok=ok, steuert_nichts=True)
        _schreiben(z); return z
    except Exception as x: _melden(f"Zeile {name} nicht geschrieben ({ziel_datei()}): {type(x).__name__}: {x}"[:300]); return None


def zeile_aus_leistung(messung_json, name, B=None, env=None):
    """Zeile aus einer tools/leistung_messen.py-Messung (messung.json) - fuer Einzelwerkzeuge ausserhalb der Kette."""
    M = json.load(open(messung_json)); g = M.get("gpu") or {}
    v = round(g["vram_mb_max"] - (g.get("vram_mb_start") or 0)) if g.get("vram_mb_max") is not None else None
    r = M.get("rss_baum_spitze_mb")
    m = dict(ram_mb=int(round(r)) if r is not None else None, vram_mb=v, laufzeit_s=M.get("wall_s"),
             quelle=f"{messung_json} (leistung_messen: rss_baum_spitze_mb, gpu.vram_mb_max - vram_mb_start)", nebenlaeufig=None)
    p = prognose(name, B, env)
    return dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), job=None, stufe=name, prognose=p, messung=m, abweichung=_abweichung(p, m),
                exit=M.get("rc"), ok=M.get("rc") == 0, steuert_nichts=True)


def text(z):
    p, m, a = z["prognose"], z["messung"], z["abweichung"]
    return (f"{z['stufe']}: RAM {p['ram_mb']} -> {m.get('ram_mb')} | VRAM {p['vram_mb']} -> {m.get('vram_mb')} | s {p['laufzeit_s']} -> {m.get('laufzeit_s')} | "
            f"n {p['n_messungen']['ram_vram']}/{p['n_messungen']['laufzeit']} | {p['unsicherheit']['ram_vram']['klasse']} | rc {z['exit']}"
            + (f" | UNTERSCHAETZT {','.join(a['unterschaetzt'])}" if a.get("unterschaetzt") else ""))


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0]); sub = ap.add_subparsers(dest="cmd", required=True)
    a1 = sub.add_parser("prognose"); a1.add_argument("stufe"); a1.add_argument("--bericht")
    a2 = sub.add_parser("leistung"); a2.add_argument("messung"); a2.add_argument("--stufe", required=True); a2.add_argument("--bericht"); a2.add_argument("--aus")
    a3 = sub.add_parser("zeigen"); a3.add_argument("datei")
    a = ap.parse_args(argv)
    try:
        B = json.load(open(a.bericht)) if getattr(a, "bericht", None) else None
        if a.cmd == "prognose": print(json.dumps(prognose(a.stufe, B), indent=1, ensure_ascii=False)); return 0
        if a.cmd == "leistung":
            z = zeile_aus_leistung(a.messung, a.stufe, B); print(text(z))
            if a.aus:
                os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True)
                with open(a.aus, "a") as f: f.write(json.dumps(z, ensure_ascii=False) + "\n")
            return 0
        for l in open(a.datei):
            if l.strip(): print(text(json.loads(l)))
        return 0
    except (OSError, ValueError) as x: print(f"FEHLER: {type(x).__name__}: {x}", file=sys.stderr); return 2


if __name__ == "__main__":
    sys.exit(main())

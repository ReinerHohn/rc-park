#!/usr/bin/env python3
"""test_stufen_parallel_warnung.py - Rueckfall der Parallelgruppen bei GESETZTEM Schalter ist laut (29.11.2026, Lauf 1129b: RCPARK_STUFEN_PARALLEL=1, aber ohne
JOB_GPU_MB gestartet -> RCPARK_GPU_MB=0 -> Gruppen still sequentiell, nur ein Bericht-Hinweis). Synthetisch, ohne GPU (nvidia-smi gemockt), < 1 s:
  1 Budget zu klein (RCPARK_GPU_MB=0, VRAM belegt) -> Zeile 'WARNUNG PARALLEL NICHT GELAUFEN' auf stdout UND im Kettenlog, Bericht parallel_tor
    parallel_gelaufen=False mit Grund inkl. 'OHNE VRAM-Buchung' + Vorschlag; Rueckgabe {} (alter Weg)          (ROT im alten Code: nur Hinweis, keine Zeile)
  2 Gruppe mono (breite=2) zu klein -> dieselbe Warnung
  3 Datei-Kollision -> Warnung mit Grund 'Datei-Kollision'
  4 Gegenprobe: Schalter AUS -> keine Warnung, kein Bericht-Eintrag (gewollt sequentiell)
  5 start_pruefung: Schalter an + RCPARK_GPU_MB=0 -> Grund mit 'JOB_GPU_MB=<n>'; mit Vorschlagsbuchung -> None; Schalter aus -> None
  6 buchung_vorschlag buchbar: VRAM <= GPU_GRENZE_MB - VRAM_RESERVE_MB < 7000 (job_start bucht nur bei gemessen + Buchung <= 7000); mono 2 x 2300 (Deckel 2200 + Kontext, seit 05.12.2026) passt, tor 5055 + 4439 bleibt 'ueber Buchung'
Aufruf: python3 -I tools/test_stufen_parallel_warnung.py
"""
import os, sys, io, contextlib, tempfile, shutil
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import stufen_parallel as SP
F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def notiz(B, stufe, ok, **kw): B["schritte"].append(dict(stufe=stufe, ok=ok, **kw))


def lauf(*a, **k): raise AssertionError("darf im Rueckfall nicht laufen")


def main():
    d = __import__("pfade").temp_ordner(prefix="test_sp_warn_"); log = os.path.join(d, "kette.log"); open(log, "w").close()
    SP._gpu_belegt_mb = lambda: 6900                                     # GPU fast voll (gemockt)
    A = [dict(name="bestand_tor", cmd=["true"], liest=["/x/a"], schreibt=["/x/b"]), dict(name="konvergenz", cmd=["true"], liest=["/x/a"], schreibt=["/x/c"])]
    env = {"RCPARK_STUFEN_PARALLEL": "1", "RCPARK_GPU_MB": "0", "RCPARK_RAM_MB": "11000"}
    try:
        B = dict(schritte=[]); o = io.StringIO()
        with contextlib.redirect_stdout(o): r = SP.ausfuehren(B, "tor", A, log, lauf, notiz, env=env)
        e = next((x for x in B["schritte"] if x["stufe"] == "parallel_tor"), {})
        pruef(r == {} and "WARNUNG PARALLEL NICHT GELAUFEN" in o.getvalue(), "1a Budget zu klein -> {} + Warnzeile auf stdout")
        pruef("WARNUNG PARALLEL NICHT GELAUFEN: Gruppe tor" in open(log).read(), "1b Warnzeile im Kettenlog")
        pruef(e.get("parallel_gelaufen") is False and "OHNE VRAM-Buchung" in str(e.get("grund")) and "JOB_GPU_MB=" in str(e.get("grund")), f"1c Bericht parallel_gelaufen=False, Grund mit Buchungshinweis ({str(e.get('grund'))[:90]})")
        B = dict(schritte=[]); o = io.StringIO()
        M = [dict(name=f"mono_w0{i}", cmd=["true"], liest=[f"/m/{i}"], schreibt=[f"/m/o{i}"]) for i in range(3)]
        with contextlib.redirect_stdout(o): r = SP.ausfuehren(B, "mono", M, log, lauf, notiz, env=env, breite=2)
        pruef(r == {} and "Gruppe mono" in o.getvalue(), "2 Gruppe mono zu klein -> Warnung")
        B = dict(schritte=[]); o = io.StringIO()
        K = [dict(name="bestand_tor", cmd=["true"], liest=[], schreibt=["/k/x"]), dict(name="konvergenz", cmd=["true"], liest=["/k/x"], schreibt=[])]
        with contextlib.redirect_stdout(o): r = SP.ausfuehren(B, "tor", K, log, lauf, notiz, env=dict(env, RCPARK_GPU_MB="6500"))
        pruef(r == {} and "Datei-Kollision" in o.getvalue(), "3 Datei-Kollision -> Warnung mit Grund")
        B = dict(schritte=[]); o = io.StringIO(); n0 = open(log).read().count("WARNUNG")
        with contextlib.redirect_stdout(o): r = SP.ausfuehren(B, "tor", A, log, lauf, notiz, env={"RCPARK_GPU_MB": "0"})
        pruef(r == {} and "WARNUNG" not in o.getvalue() and not B["schritte"] and open(log).read().count("WARNUNG") == n0, "4 Gegenprobe: Schalter aus -> still, kein Eintrag")
        g = SP.start_pruefung(env); rv, gv = SP.buchung_vorschlag()
        pruef(bool(g) and f"JOB_GPU_MB={gv}" in g, "5a start_pruefung: ohne Buchung -> Grund mit Vorschlag")
        pruef(SP.start_pruefung(dict(env, RCPARK_GPU_MB=str(gv), RCPARK_RAM_MB=str(rv))) is None, "5b mit Vorschlagsbuchung -> None")
        pruef(SP.start_pruefung({"RCPARK_GPU_MB": "0"}) is None, "5c Schalter aus -> None")
        pruef(gv <= SP.GPU_GRENZE_MB - SP.VRAM_RESERVE_MB < SP.GPU_GRENZE_MB and rv >= SP.KETTE_RAM_MIN_MB, f"6a Vorschlag buchbar (RAM {rv}, VRAM {gv} < {SP.GPU_GRENZE_MB})")
        pruef(not any(x.startswith("mono") for x in SP.gruppen_ueber_buchung()) and any(x.startswith("tor") for x in SP.gruppen_ueber_buchung()), "6b mono 2 x 2300 passt in die Buchung, tor (9494 MiB gemessen) wird als 'ueber Buchung' gemeldet")
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print(f"{F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())

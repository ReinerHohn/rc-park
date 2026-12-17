#!/usr/bin/env python3
"""test_kurzkette_auslastung.py - P-O 16.12.2026: die Auslastungsmessung (tools/auslastung_messen.py) haengt an der gesamtkette (--eltern) und endete VOR der
Auswertung der Kurzkette (kurz_20261216_182027: letzte Probe 18:45:26, Finder 18:47:39) -> Finder/Bestenliste/Tiefenprobe/Erfindung (~20 min) nie gemessen.
Fix: kurzkette.auslastung_auswertung startet fuer die Auswertung eine zweite Messung (--eltern = Kurzkette) in DIESELBE <daten>/auslastung/<job>.jsonl
(anhaengen), lauf() beendet sie nach auswerten(). RCPARK_AUSLASTUNG=0 oder ohne RCPARK_JOB: keine Messung (wie gesamtkette).
Prueft: Probe(n) mit t nach dem Start landen in der Datei, alte Zeilen bleiben, Prozess endet; Schalter aus -> None; lauf() ruft es um auswerten(). rc 0 = gut."""
import os, sys, json, time, tempfile, shutil, inspect
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
F = []
def pruef(ok, t):
    print(("ok   " if ok else "FEHLT") + " " + t)
    if not ok: F.append(t)
import kurzkette as K
import pfade; d = pfade.temp_ordner("test_kk_ausl_")
try:
    A = os.path.join(d, "auslastung", "job_x.jsonl"); os.makedirs(os.path.dirname(A)); open(A, "w").write(json.dumps(dict(t=1.0, kerne=1)) + "\n")
    pruef(hasattr(K, "auslastung_auswertung"), "kurzkette.auslastung_auswertung vorhanden")
    if hasattr(K, "auslastung_auswertung"):
        pruef(K.auslastung_auswertung(d, dict(RCPARK_AUSLASTUNG="1")) is None, "ohne RCPARK_JOB keine Messung")
        pruef(K.auslastung_auswertung(d, dict(RCPARK_JOB="job_x", RCPARK_AUSLASTUNG="0")) is None, "RCPARK_AUSLASTUNG=0 keine Messung")
        t0 = time.time(); p = K.auslastung_auswertung(d, dict(RCPARK_JOB="job_x"), takt=0.5)
        time.sleep(3.0); K.auslastung_ende(p)
        Z = [json.loads(z) for z in open(A)]
        pruef(Z[0]["t"] == 1.0 and any(z["t"] >= t0 for z in Z[1:]), f"Proben der Auswertung angehaengt ({len(Z) - 1} neu), alte Zeile bleibt")
        pruef(p.poll() is not None, "Messprozess beendet")
    src = inspect.getsource(K.lauf)
    pruef("auslastung_auswertung(" in src and "auslastung_ende(" in src, "lauf() misst die Auswertung (Start + Ende um auswerten)")
finally: shutil.rmtree(d)
print(f"test_kurzkette_auslastung: {len(F)} Fehler"); sys.exit(1 if F else 0)

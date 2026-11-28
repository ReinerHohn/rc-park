#!/usr/bin/env python3
"""Mini-Test (< 1 s) tools/foto_nutzung_bilanz.py + Kettenschritt foto_nutzung (28.11.2026: 399 registrierte Handyfotos gingen nur in die dichte Wolke, keine Stelle zaehlte,
wie viele davon eine Formstufe bekam). Der Test BEWEIST, dass genau dieser Fehler jetzt rot wird:
  1 Zusatzordner mit 5 registrierten Fotos, Ausrichtung OHNE sie (= Zustand vor dem Fix) -> rc 3, Meldung nennt "0 liegen der Kantenstufe vor"
  2 dieselbe Ausrichtung MIT den 5 Kameras, 1 davon in kam_wahl -> rc 0, keine Warnung
  3 mit Kameras, aber keins in kam_wahl -> rc 0 + WARNUNG; mit --streng rc 3
  4 nur 3 von 5 in der Ausrichtung (< 90 %) -> rc 0 + WARNUNG "nur 3 von 5"
  5 abgelehnte Fotos (status != registriert) zaehlen nicht mit; ohne 'zusatzfotos' im Objekt -> nichts zu pruefen, rc 0 (CLI)
  6 Zusatzordner ohne registrierung.json -> rc 3 mit Grund (kein stilles Weiter)
  7 Kette: gesamtkette.py ruft foto_nutzung_bilanz.py NACH der ersten Kantenstufe auf und meldet rc 3 als rote Notiz foto_nutzung_ergebnis
Python: python3 -I tools/test_foto_nutzung_bilanz.py"""
import os, sys, json, tempfile, shutil, subprocess
T_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T_)
import foto_nutzung_bilanz as fn

TMP = "/media/oem/rcdaten/tmp" if os.path.isdir("/media/oem/rcdaten/tmp") else None
d = tempfile.mkdtemp(prefix="test_foto_nutzung_", dir=TMP)
try:
    zo = os.path.join(d, "zusatz"); os.makedirs(os.path.join(zo, "lg"))
    namen = [f"IMG_20261128_00{i}.jpg" for i in range(5)]
    json.dump({"bilder": {**{n: {"status": "registriert"} for n in namen}, "IMG_abgelehnt.jpg": {"status": "abgelehnt"}}}, open(os.path.join(zo, "lg", "registrierung.json"), "w"))
    obj = {"zusatzfotos": [os.path.join(zo, "lg")]}
    kd = os.path.join(d, "kanten"); os.makedirs(kd)
    def ausr(ns): return {"kameras": {os.path.splitext(n)[0]: {"R": []} for n in ns}}
    def wahl(ns): json.dump({n: {} for n in ns}, open(os.path.join(kd, "kam_wahl.json"), "w"))
    alt = [f"alt_{i}" for i in range(20)]
    # 1 Zustand vor dem Fix
    wahl([]); b, rc = fn.bilanz(obj, {"kameras": {n: {} for n in alt}}, kd)
    assert rc == 3 and b["fehler"] and "0 liegen der Kantenstufe vor" in b["fehler"][0] and b["ordner"][0]["registriert"] == 5, (rc, b)
    # 2 mit Kameras, eins gewaehlt
    wahl([namen[0]]); b, rc = fn.bilanz(obj, ausr(namen), kd)
    assert rc == 0 and not b["fehler"] and not b["warnungen"] and b["ordner"][0]["verfuegbar"] == 5 and b["ordner"][0]["gewaehlt"] == 1, (rc, b)
    # 3 keins gewaehlt
    wahl(["alt_1"]); b, rc = fn.bilanz(obj, ausr(namen), kd)
    assert rc == 0 and any("KEINS" in w for w in b["warnungen"]), (rc, b)
    b, rc = fn.bilanz(obj, ausr(namen), kd, streng=True); assert rc == 3 and b["fehler"], (rc, b)
    # 4 nur 3 von 5
    b, rc = fn.bilanz(obj, ausr(namen[:3]), kd); assert rc == 0 and any("nur 3 von 5" in w for w in b["warnungen"]), (rc, b)
    # 5 CLI: ohne zusatzfotos nichts zu pruefen; mit: rc wie bilanz
    po = os.path.join(d, "o.json"); pa = os.path.join(d, "a.json"); json.dump({}, open(po, "w")); json.dump(ausr(namen), open(pa, "w"))
    assert fn.main([po, "--ausrichtung", pa, "--kanten", kd]) == 0
    po2 = os.path.join(d, "o2.json"); json.dump(obj, open(po2, "w")); json.dump({"kameras": {}}, open(pa, "w"))
    aus = os.path.join(d, "audit", "foto_nutzung.json")
    assert fn.main([po2, "--ausrichtung", pa, "--kanten", kd, "--aus", aus]) == 3 and json.load(open(aus))["fehler"]
    # 6 ohne registrierung.json
    b, rc = fn.bilanz({"zusatzfotos": [os.path.join(d, "gibtsnicht")]}, ausr(namen), kd); assert rc == 3 and "keine registrierung.json" in b["fehler"][0], (rc, b)
    # 7 Kettenverdrahtung
    src = open(os.path.join(T_, "gesamtkette.py")).read()
    i_k = src.index('"tools/kantenstufe.py", ZR, "--ausrichtung", AU_K'); i_n = src.index('"tools/foto_nutzung_bilanz.py"')
    assert i_n > i_k and 'notiz(B, "foto_nutzung_ergebnis", False' in src and "rc_n == 3" in src
    print("ok test_foto_nutzung_bilanz")
finally:
    shutil.rmtree(d, ignore_errors=True)

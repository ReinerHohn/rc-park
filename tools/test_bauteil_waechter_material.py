#!/usr/bin/env python3
"""test_bauteil_waechter_material.py - Materialzone (Stein/Putz) je Wand gegen Bestand: Wechsel = ROT (29.11.2026, Schwabentor Nord 1129a -> 1129b:
w00 bekam ein Fotostein-Feld z 10-36,4, w02 verlor die Steinzone z 0-8,95). Synthetische fassaden_kette.json mit genau diesen Werten; gleicher Stand = gruen.
WAECHTER_PFAD=<alte Datei> prueft eine andere Fassung (rot erwartet). Verwandt: tools/bauteil_bestand_waechter.py, tools/steine_aus_foto.py (paar_mehrheit)."""
import os, sys, json, tempfile, importlib.util
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
pfad = os.environ.get("WAECHTER_PFAD", os.path.join(HIER, "bauteil_bestand_waechter.py"))
sp = importlib.util.spec_from_file_location("bw_t", pfad); BW = importlib.util.module_from_spec(sp); sp.loader.exec_module(BW)
A = dict(waende=[dict(name="w00", quader=True), dict(name="w02", quader=False, steinzone=[0.0, 8.95]), dict(name="w03", quader=True, foto_feld=[0, 3.5, 10.0, 36.86]), dict(name="w05", quader=False, steinzone=[0.0, 6.0], steinzone_fotos=3)])
B = dict(waende=[dict(name="w00", quader=True, foto_feld=[0, 7.68, 10.0, 36.42]), dict(name="w02", quader=False), dict(name="w03", quader=True, foto_feld=[0, 3.5, 10.0, 36.86]), dict(name="w05", quader=False)])
fehler = []
with tempfile.TemporaryDirectory() as t:
    od = os.path.join(t, "obj"); os.makedirs(os.path.join(od, "audit")); oj = os.path.join(od, "objekt.json"); json.dump({}, open(oj, "w"))
    ab = os.path.join(t, "audit_a"); os.makedirs(ab); json.dump(A, open(os.path.join(ab, "fassaden_kette.json"), "w"))
    json.dump(B, open(os.path.join(od, "audit", "fassaden_kette.json"), "w"))
    bp = os.path.join(od, "bestand", "bauteile.json"); BW.bestand_schreiben(bp, ab, None, "test")
    V = BW.pruefen(oj, os.path.join(od, "audit"), bp); rot = [r for r in (V or {}).get("rot", []) if "MATERIAL" in r]
    if not any("w00" in r for r in rot): fehler.append("w00 Fotostein-Feld neu (Putz -> Stein) nicht ROT")
    if any("w02" in r for r in rot): fehler.append("w02 Steinzone weg, Bestand nur aus EINEM Paar (ungezaehlt) - trotzdem ROT statt Hinweis")
    if not any("w02" in h and "EINEM Paar" in h for h in (V or {}).get("hinweise", [])): fehler.append("w02: kein Hinweis 'Bestand war aus EINEM Paar belegt'")
    if not any("w05" in r for r in rot): fehler.append("w05 Steinzone aus 3 Fotos weg (Stein -> Putz) nicht ROT")
    if any("w03" in r for r in rot): fehler.append("w03 unveraendert, trotzdem ROT")
    json.dump(A, open(os.path.join(od, "audit", "fassaden_kette.json"), "w")); V = BW.pruefen(oj, os.path.join(od, "audit"), bp)
    if any("MATERIAL" in r for r in (V or {}).get("rot", [])): fehler.append("gleicher Stand ergibt MATERIAL ROT")
for f in fehler: print("FEHLER", f)
print(f"{len(fehler)} Fehler"); sys.exit(1 if fehler else 0)

#!/usr/bin/env python3
"""test_steine_materialzone.py - Materialzone (Stein/Putz) darf nicht an EINEM Fotopaar haengen (29.11.2026, Schwabentor Nord w02/w00, Kette 1129a -> 1129b).

Fall w02 (Probe 1129a, belegt): Hauptfotos 113608/113610 stimmen mit KEINEM Gegenfoto ueberein (0-3 %), nur 113432+113435 einig 42 % (knapp > 0,3).
Altes Verhalten: erstes Paar >= --paar genuegt -> Steinzone gebaut; nach neuer SfM rutschte 113431 auf Rang 3 -> rc 3. Neu (--streng): Hauptfoto + >= 2
zustimmende Gegenfotos anderer Standorte (>= 3 Fotos). STEINE_PFAD=<alte Datei> prueft eine andere Fassung (rot erwartet).
Verwandt: tools/steine_aus_foto.py (paar_mehrheit, --bestaetigt), tools/bauteil_bestand_waechter.py (Materialzone je Wand gegen Bestand)."""
import os, sys, importlib.util
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
pfad = os.environ.get("STEINE_PFAD", os.path.join(HIER, "steine_aus_foto.py"))
fehler = []
try:
    sp = importlib.util.spec_from_file_location("steine_aus_foto_t", pfad); S = importlib.util.module_from_spec(sp); sp.loader.exec_module(S)
except Exception as e:
    print("FEHLER Import", e); sys.exit(1)
if not hasattr(S, "paar_mehrheit"): fehler.append("paar_mehrheit fehlt: Materialzone haengt weiter am ersten einigen Fotopaar")
else:
    st = getattr(S, "BESTAETIGT_STRENG", 1)
    if st < 2: fehler.append(f"BESTAETIGT_STRENG {st} < 2: Materialzone nicht aus >= 3 Fotos")
    g, n, m = S.paar_mehrheit([0.42, 0.02, 0.03, 0.01], 0.3, st)
    if g: fehler.append(f"w02-Fall (ein Paar 42 %, Rest 0-3 %) gilt noch als belegt ({n}/{m})")
    g, n, m = S.paar_mehrheit([0.5, 0.1, 0.45], 0.3, st)
    if not g: fehler.append(f"zwei zustimmende Gegenfotos (50/45 %) werden verworfen ({n}/{m})")
    g, n, m = S.paar_mehrheit([0.42], 0.3, 1)
    if not g: fehler.append("ohne --streng (bestaetigt 1) muss das alte Verhalten bleiben")
src = open(pfad).read()
if "--bestaetigt" not in src: fehler.append("Option --bestaetigt fehlt")
for f in fehler: print("FEHLER", f)
print(f"{len(fehler)} Fehler"); sys.exit(1 if fehler else 0)

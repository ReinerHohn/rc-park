#!/usr/bin/env python3
"""test_rueckwand_gestalt.py - P-W 16.12.2026 (Kurzkette kurz_20261216_170815: BAUWEISE 64/67 rot, #116 'Rueckwand hinter 14 Oeffnungen in Leibungstiefe 0.22 m'
= ungemessen 'Feld gestalt_quelle fehlt'). Die Tiefe IST eine Fotomessung (tools/rueckwand_tiefe.py: Parallaxe der Einzelfoto-Orthos an >= 3 Fenstern, je Fenster
8-37 Fotos), das Messwerkzeug schrieb aber kein gestalt_quelle-Feld und der Generator gab keins an den Beleg (Klasse: Messwerkzeug ohne Quellenfeld, wie TOR75).
Prueft: (1) rueckwand_tiefe schreibt bei Messung eine GUELTIGE gestalt_quelle (n_fotos = kleinste Fotozahl der genutzten Fenster), (2) bei ANNAHME keine,
(3) Generator-Beleg der Schwabentor-Kette reicht sie weiter (Quelltext), (4) bauweise_bilanz.klasse zaehlt den Beleg dann nicht mehr als 'ungemessen'.
Aufruf: python3 -I tools/test_rueckwand_gestalt.py   rc 0 = gruen."""
import os, sys, json, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pfade import temp_ordner
import gestalt_quelle as GQ
from bauweise_bilanz import klasse

T = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(T); F = 0


def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F += 1


def lauf(werte):
    d = temp_ordner("test_rw_gq_"); os.makedirs(os.path.join(d, "audit"))
    json.dump(dict(name="t"), open(os.path.join(d, "objekt.json"), "w"))
    oa = {"f00": dict(oeffnungen=[dict(klasse="fenster", tiefe=t, ncc_innen=0.5, zone=[0, 1, 0, 1], fotos=n) for t, n in werte])}
    json.dump(oa, open(os.path.join(d, "audit", "oeffnungen_aussen.json"), "w"))
    subprocess.run([sys.executable, "-I", os.path.join(T, "rueckwand_tiefe.py"), os.path.join(d, "objekt.json"), os.path.join(d, "audit", "oeffnungen_aussen.json"), "--schreiben"],
                   capture_output=True, text=True)
    return json.load(open(os.path.join(d, "objekt.json"))).get("rueckwand") or {}


rw = lauf([(0.28, 24), (0.22, 8), (0.14, 29), (0.12, 37), (0.42, 9)])          # Werte des Laufs kurz_20261216_170815 (audit/rueckwand_auto.json)
ok, g = GQ.gueltig(rw.get("gestalt_quelle"))
pruef(ok and rw["gestalt_quelle"].get("n_fotos") == 8 and rw.get("tiefe") == 0.22, f"1. gemessene Tiefe {rw.get('tiefe')} traegt gueltige gestalt_quelle ({g})")
rw0 = lauf([(0.2, 10)])
pruef("ANNAHME" in str(rw0.get("quelle")) and not rw0.get("gestalt_quelle"), "2. ANNAHME (nur 1 Fenster) ohne gestalt_quelle")
src = open(os.path.join(ROOT, "modelle", "schwabentor-1122_gen.py")).read()
pruef(any("Rueckwand hinter" in l and "RW_[\"gestalt_quelle\"]" in l for l in src.splitlines()), "3. Generator schwabentor-1122 reicht RW_['gestalt_quelle'] an den Rueckwand-Beleg")
b = dict(seite="wand", element="Rueckwand hinter 14 Oeffnungen in Leibungstiefe 0.22 m (Kragen zum Hohlraum geschlossen)", quelle=rw.get("quelle"), gestalt_quelle=rw.get("gestalt_quelle"))
pruef(klasse(b)[0] != "ungemessen", f"4. BAUWEISE-Klasse mit gestalt_quelle: {klasse(b)}")
print("test_rueckwand_gestalt:", F, "Fehler")
sys.exit(1 if F else 0)

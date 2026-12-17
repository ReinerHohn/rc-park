#!/usr/bin/env python3
"""test_umgebung_verdecker.py - Klasse "geteiltes Lineal laesst einen Verdecker weg, den der Finder setzt" (17.12.2026, P1-L Haube Treppentuermchen, MM92).
Kurzkette kurz_20261217_112855: bestenliste@x1.8y23.2z13.5 ROT (15,1 m, 13 schlechter / 8 besser) an der Haube, die sich nur um <= 3 cm aenderte;
10 der 12 'schlechter'-Fotos zeigen die Haube nicht (Nachbarhaeuser der Strassenzeile davor). abweichungsfinder.main setzt AF.NACHBAR (LoD2-Nachbarn,
09.12.), aenderung_foto_tor.umgebung (Lineal von bestenliste_tor, aenderung_foto_tor, erfindung_tor) setzte es nie (Geschwister: ZEITV, 17.12. P-N).
Ohne GPU, ohne Rendern:
  1. QUELLTEXT: jeder Modul-Global-Verdecker, den abweichungsfinder.main per 'global X' setzt und den AF.foto_messen liest (VERD, NACHBAR, ZEITV),
     wird im geteilten Lineal gesetzt (aenderung_foto_tor) ODER ist mit Grund registriert (ZEITV: bestenliste_tor.zeitv_anwenden). Neuer Verdecker
     im Finder ohne Lineal-Gegenstueck = ROT.
  2. LAUFZEIT: nachbar_verdecker_setzen mit Attrappen-Nachbarn (Wuerfel) setzt AF.NACHBAR (mesh um rv verschoben, ray); umgebung() ruft es auf.
  3. Schalter RCPARK_UMGEBUNG_NACHBAR=0 = alter Weg (AF.NACHBAR None, laute Zeile); Ladefehler -> None + Zeile, kein Abbruch.
rc 0 = gruen, 1 = FEHLER."""
import os, sys, re, io, contextlib, inspect
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import abweichungsfinder as AF
import aenderung_foto_tor as AT

fehler = []
def pruef(bed, text):
    if not bed: fehler.append(text); print("FEHLER:", text)

# 1. Quelltext: Verdecker-Globals des Finders
LINEAL_ANDERSWO = {"ZEITV": "bestenliste_tor.zeitv_fuer_stls/zeitv_anwenden (Zeitkapseln je verglichenem Stand, test_bestenliste_zeitv.py)",
                   # Messschalter (kein Verdecker): Modul-Standard = Finder-Standard (argparse store_true, aus) -> Lineal misst wie der Finder ohne Setzen
                   }
# Messschalter (kein Verdecker): Modulwert = Finder-Standard ohne Kommandozeilenschalter -> das Lineal misst wie der Finder, ohne zu setzen
SCHALTER_STANDARD = dict(FLAECHE=False, KOERPER_VORN=False, BOGEN_UMRISS=True, KANTENTIEFE=True, ORTSPROBE=True)
for g, w in SCHALTER_STANDARD.items():
    pruef(getattr(AF, g, None) is w, f"Modulwert AF.{g} = {getattr(AF, g, None)} != Finder-Standard {w} - Lineal misst anders als der Finder")
    LINEAL_ANDERSWO[g] = f"Schalter, Modulwert = Finder-Standard {w}"
src_main = inspect.getsource(AF.main); src_fm = inspect.getsource(AF.foto_messen) + inspect.getsource(AF.nachbar_maske)
glob_main = set(g.strip() for z in re.findall(r"^\s*global\s+([\w ,]+)", src_main, re.M) for g in z.split(","))
verdecker = sorted(g for g in glob_main if re.search(r"\b%s\b" % g, src_fm) and g.isupper())
print("Finder-Verdecker (global in main, gelesen in foto_messen):", verdecker)
pruef({"VERD", "NACHBAR"} <= set(verdecker), f"Erkennung der Verdecker-Globals kaputt: {verdecker}")
src_at = open(os.path.join(HIER, "aenderung_foto_tor.py")).read()
for g in verdecker:
    gesetzt = re.search(r"AF\.%s\s*=" % g, src_at) is not None
    pruef(gesetzt or g in LINEAL_ANDERSWO, f"Lineal (aenderung_foto_tor) setzt AF.{g} nie und kein Register-Grund - Finder und Tor messen verschieden")

# 2. Laufzeit mit Attrappe
import trimesh
box = trimesh.creation.box(extents=(2, 2, 2))
AF.nachbarn_laden = (lambda obj, quelle=None: (box.copy(), "Attrappe 1 Gebaeude"))
o = io.StringIO()
with contextlib.redirect_stdout(o): txt = AT.nachbar_verdecker_setzen({}, np.array([10.0, 0, 0]))
pruef(AF.NACHBAR is not None, "nachbar_verdecker_setzen setzt AF.NACHBAR nicht")
if AF.NACHBAR is not None:
    pruef(abs(AF.NACHBAR["mesh"].bounds.mean(0)[0] - 10.0) < 1e-6, "Nachbarn nicht um rv verschoben (Kamerarahmen)")
    pruef(hasattr(AF.NACHBAR["ray"], "intersects_location"), "kein Strahlschnitt (ray) im NACHBAR-dict")
pruef("Nachbar-Verdecker: Attrappe" in o.getvalue(), "keine Logzeile Nachbar-Verdecker")
pruef("nachbar_verdecker_setzen(" in inspect.getsource(AT.umgebung), "umgebung() ruft nachbar_verdecker_setzen nicht auf")

# 3. Schalter + Fehlerpfad
AT.NACHBAR_AN = False
with contextlib.redirect_stdout(io.StringIO()) as o2: AT.nachbar_verdecker_setzen({}, np.zeros(3))
pruef(AF.NACHBAR is None and "RCPARK_UMGEBUNG_NACHBAR=0" in o2.getvalue(), "Schalter aus setzt NACHBAR nicht zurueck oder ist still")
AT.NACHBAR_AN = True
def kaputt(obj, quelle=None): raise OSError("gml weg")
AF.nachbarn_laden = kaputt
with contextlib.redirect_stdout(io.StringIO()) as o3: AT.nachbar_verdecker_setzen({}, np.zeros(3))
pruef(AF.NACHBAR is None and "FEHLER beim Laden" in o3.getvalue() and "WARNUNG" in o3.getvalue(), "Ladefehler nicht laut")

# 4. Zwischenspeicher (Klasse Frische MM71): Masken mit und ohne Nachbar-Verdecker duerfen nie denselben Cache-Ordner teilen
import bestenliste_tor as BT
U0 = dict(seg_dir=None, segnamen={}, wolke=None, hdirs=[]); U1 = dict(U0, nachbar="LoD2-Nachbarn 154 Gebaeude (x.gml)"); U2 = dict(U0, nachbar="aus (RCPARK_UMGEBUNG_NACHBAR=0, alter Weg)")
for pf in (False, True):
    BT.PFADSCHLUESSEL = pf
    k0, k1, k2 = BT._umgebung_schluessel(U0), BT._umgebung_schluessel(U1), BT._umgebung_schluessel(U2)
    pruef(len({k0, k1, k2}) == 3, f"Cache-Schluessel unterscheidet Nachbar-Verdecker nicht (PFADSCHLUESSEL={pf}): {k0} {k1} {k2}")

print("test_umgebung_verdecker:", "OK" if not fehler else f"{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)

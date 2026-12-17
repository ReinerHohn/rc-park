#!/usr/bin/env python3
"""test_abweichung_rauschen.py - Rauschband der Nullkontrolle (tools/abweichung_rauschen.py) mit Attrappen-abweichungen.json, ohne Finder/GPU, < 1 s.
Prueft: Band = max |Delta| ueber alle Paare (A, X); Restwert nur gepaart (gemeinsame Fotos); verschiedene STL/Finder-Versionen = Nullkontrolle ungueltig
(laut); echtes Band in tools/abweichung_rauschen.json vorhanden und vollstaendig (Datum, finder_version, Summe, je Art, Rest)."""
import os, sys, json
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import pfade, abweichung_rauschen as AR
F = 0
def pruef(ok, t):
    global F
    print(("ok    " if ok else "FEHLER ") + t)
    if not ok: F += 1

tmp = pfade.temp_ordner("test_abweichung_rauschen")
def lauf(name, befunde, rest, stl="s1", ver="v1"):
    d = os.path.join(tmp, "aus", name); os.makedirs(d, exist_ok=True)
    json.dump(dict(finder_version=ver, stl_sha1=stl, fotos_gemessen=len(rest), befunde=befunde, rest_je_foto={k: dict(rest_m=v) for k, v in rest.items()}),
              open(os.path.join(d, "abweichungen.json"), "w"))
b = lambda art, s: dict(art=art, schwere=s, mitte=[0, 0, 0])
lauf("A", [b("fehlt_kante", 2.0), b("versetzt", 1.0)], {"a": 0.3, "b": 0.4, "c": 0.5})
lauf("W", [b("fehlt_kante", 2.0), b("versetzt", 1.0)], {"a": 0.3, "b": 0.4, "c": 0.5})
lauf("D1", [b("fehlt_kante", 1.5), b("versetzt", 1.0), b("zuviel_kante", 0.2)], {"a": 0.3, "b": 0.42})                 # Foto c weg, b anders
lauf("T1", [b("fehlt_kante", 2.6), b("versetzt", 0.7), dict(b("ungeprueft", 0.0), element="tuer")], {"a": 0.3, "b": 0.4, "c": 0.5, "x": 9.0})  # x nicht in A: zaehlt nicht
j = os.path.join(tmp, "band.json"); rc = AR.auswerten(os.path.join(tmp, "aus"), j); B = json.load(open(j))["band"]
pruef(rc == 0 and abs(B["summe_schwere"] - 0.3) < 1e-9, f"Band Summe = max |Delta| ueber Paare ({B['summe_schwere']}; A 3.0, D1 2.7, T1 3.3)")
pruef(abs(B["summe_bewertet"] - 2.9) < 1e-9, f"Bewertetes Band kalibriert die Abdeckungsstrafe ({B['summe_bewertet']})")
pruef(abs(B["je_art"]["fehlt_kante"] - 0.6) < 1e-9 and abs(B["je_art"]["zuviel_kante"] - 0.2) < 1e-9 and B["n_flecken"] == 1, f"Band je Art und Fleckzahl ({B['je_art']}, {B['n_flecken']})")
pruef(abs(B["rest_mittel_m"] - 0.01) < 1e-6 and abs(B["rest_foto_m"] - 0.02) < 1e-6, f"Restwert nur gepaart auf gemeinsamen Fotos ({B['rest_mittel_m']}, {B['rest_foto_m']})")
bo = dict(summe_schwere=3.0, summe_bewertet=3.0, n_flecken=2, finder_version="v1")
J = json.load(open(j)); bw = J["paare"]["W"]["bootstrap"]; bd = J["paare"]["D1"]["bootstrap"]
pruef(bw["schwere_d"] == 0 and bw["schwere_ki95"] == [0.0, 0.0] and bw["rest_foto_abs_max_m"] == 0, f"Bootstrap Wiederholung W = 0 mit KI [0,0] ({bw})")
pruef(abs(bd["schwere_d"] + 0.3) < 1e-9 and bd["n_gemeinsam"] == 2 and abs(bd["rest_foto_abs_max_m"] - 0.02) < 1e-9 and B.get("summe_schwere_ki95") is not None,
      f"Bootstrap D1: Schwere-Differenz -0,3 = ungepaarte Summe, Restwert nur gemeinsame Fotos, Band traegt KI ({bd})")
from abweichung_rauschen import schwere_je_foto
sj = schwere_je_foto(dict(befunde=[dict(art="fehlt_kante", schwere=3.0, fotos=["a", "b", "c"], mitte=[0, 0, 0]), dict(art="versetzt", schwere=1.0, mitte=[0, 0, 0])]))
pruef(sj == {"a": 1.0, "b": 1.0, "c": 1.0, "_ohne_foto": 1.0}, f"Schwere je Foto: Fleck gleich auf seine Fotos verteilt, Summe erhalten ({sj})")
bn = dict(bo, summe_bewertet=4.0)
U = AR.AB.urteil(bo, bn, band=B)
pruef(U["urteil"] == "gleich", "Bilanz verwendet das bewertete Band fuer bewertete Schwere")
lauf("X", [], {"a": 0.3}, stl="s2")
try: AR.auswerten(os.path.join(tmp, "aus"), j); pruef(False, "anderes STL in der Nullkontrolle muss laut scheitern")
except ValueError: pruef(True, "anderes STL / anderer Finder in der Nullkontrolle -> laut ungueltig")
R = json.load(open(AR.JSON)) if os.path.isfile(AR.JSON) else {}
pruef(all(R.get(k) for k in ("datum", "finder_version", "stl_sha1")) and {"summe_schwere", "je_art", "rest_mittel_m"} <= set(R.get("band") or {}),
      f"echtes Rauschband {AR.JSON} vorhanden (Datum {R.get('datum')}, Finder {R.get('finder_version')})")
print(f"test_abweichung_rauschen: {F} Fehler"); sys.exit(1 if F else 0)

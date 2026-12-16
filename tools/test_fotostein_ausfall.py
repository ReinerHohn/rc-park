#!/usr/bin/env python3
"""Test Planschritt P-S Klasse C (16.12.2026): Fotostein-Stufe 5c (fassaden_kette, steine_aus_foto --streng) faellt nicht still aus.

Befund (Abdeckungsmessung 16.12.): in audit/fassaden_kette.json der Kette 161602 fehlt fuer w05/w07 'foto_feld' (z 10-37 m), gebaut wurde dort nur das Netz.
Gemessen (gesamtkette.log 07.12., Stufe fassaden_kette; Nachlauf 16.12. auf einer Kopie): w05 'QUADER-TOR MEHRHEIT (3 Fotos): 1 ja' -> rc 5, w07 'STRENG:
kein Ergebnis (kein Gegenfoto)' -> rc 3; beides stand nur im Log, die JSON hatte keinen Grund, kein Tor wurde rot. Klasse: STILLER EINGABEVERLUST.
Fix (tools/fassaden_kette.py): fotostufe() schreibt bei jedem Ausfall 'foto_feld_aus' {rc, grund}; fehlen Fotodaten (rc 2/3), baut sie das Feld aus dem
WANDBILD (Mehrfoto-Quaderraster, fotofeld_aus_wandbild) - nur wenn quader_raster dort ein Lagenraster findet; fotostein_rot() -> 'rot' in fassaden_kette.json
(rot_inventar liest es), wenn eine Steinwand (quader True/None) ohne Fotostein-Feld bleibt; verlustbilanz 'fassaden_fotostein' zaehlt Steinwaende -> Feld.

  A Echte Kettendaten 161602: fotostein_rot meldet w05 und w07 als ROT 'OHNE GRUND (stiller Eingabeverlust)'; w00/w01/w03 (Feld da), w04 (aus), w06 (Putz) nicht.
  B verlustbilanz auf denselben Daten: Stufe fassaden_fotostein mit ohne_grund >= 2 -> WARNUNG.
  C Synthetisch: fotostufe mit Werkzeug rc 5 -> foto_feld_aus {rc 5, Meldung}, KEIN Wandbild-Ersatz (Foto widerspricht), rot mit Grund; rc 3 ohne Wandbild ->
    foto_feld_aus.wandbild = Grund, rot; rc 0 + Datei -> foto_feld, nicht rot.
  D Gegenproben: quader False / 'aus' / Feld zu niedrig -> nicht rot.
  E Wandbild-Ersatz auf den echten Daten (Kopie von w07_putz.npz, Wandbild /media/oem/scan/.../fassade_fein): Feld nur z >= 10 m, Steine > 0, >= 2 Fotos,
    Putzzellen auf Putzniveau, Steinzellen >= Putzniveau + 2 cm (Konvention steine_aus_foto). Ohne Wandbild/Kettendaten: uebersprungen (gemeldet).
rc 0 = alles bestanden."""
import os, sys, json, shutil, tempfile
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import fassaden_kette as FK
import verlustbilanz as VB

F = 0
LAUF = os.environ.get("RCPARK_TEST_LAUF_161602", "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261216_161602/repo/modelle/schwabentor-1122")


def pruef(ok, text):
    global F
    print(("OK   " if ok else "FEHL ") + text); F += 0 if ok else 1


def rot_von(W):
    if not hasattr(FK, "fotostein_rot"): return None
    return FK.fotostein_rot(W, 10.0)


# A echte Kettendaten
fj = os.path.join(LAUF, "audit", "fassaden_kette.json")
if os.path.exists(fj):
    W = json.load(open(fj))["waende"]; R = rot_von(W)
    if R is None: pruef(False, "A fassaden_kette.fotostein_rot fehlt - Steinwand ohne Fotostein-Feld wird nicht rot (w05/w07 161602)")
    else:
        namen = sorted(z.split()[1].rstrip(":") for z in R)
        pruef({"w05", "w07"} <= set(namen) and not {"w00", "w01", "w03", "w04", "w06"} & set(namen), f"A 161602 rot: {namen} (Soll w05, w07 dabei; w00/01/03/04/06 nicht)")
        pruef(all("OHNE GRUND" in z for z in R if z.split()[1].rstrip(":") in ("w05", "w07")), "A alte JSON ohne foto_feld_aus -> 'OHNE GRUND (stiller Eingabeverlust)'")
    # B Verlustbilanz
    E = [e for e in VB.s_fassaden(os.path.dirname(os.path.dirname(fj)), None) if e["stufe"] == "fassaden_fotostein"]
    pruef(bool(E) and E[0]["ohne_grund"] >= 2, "B verlustbilanz fassaden_fotostein: " + (f"{E[0]['rein']} -> {E[0]['raus']}, ohne Grund {E[0]['ohne_grund']}" if E else "Stufe fehlt"))
else:
    print(f"UEBERSPRUNGEN A/B: {fj} nicht da")

# C fotostufe synthetisch (Werkzeug-Aufruf durch Attrappe ersetzt)
d = tempfile.mkdtemp(); obj = os.path.join(d, "modelle", "x", "objekt.json"); os.makedirs(os.path.dirname(obj)); json.dump({"stl": "x.stl"}, open(obj, "w"))
H, Wd = 120, 60; q = os.path.join(d, "q.npz")
np.savez(q, rel=np.full((H, Wd), 0.01, np.float32), putz=np.zeros((H, Wd), bool), putz_niveau_m=0.0, a=np.zeros(3), t=np.array([1.0, 0, 0]), n=np.array([0, -1.0, 0]),
         u0=0.0, z0=0.0, px=0.25, trend_je_m=np.zeros(2), ebene_abstand_m=0.0)
def attrappe(rc, zeile, datei=None):
    def lauf_(cmd, zeilen=None):
        if zeilen is not None: zeilen.append(zeile)
        if datei: np.savez(datei, rel=np.zeros((2, 2)), steine=np.int64(7), fotos_einig=np.int64(3))
        return rc
    return lauf_
if hasattr(FK, "fotostufe"):
    rfo = os.path.join(d, "w_foto.npz")
    w5 = dict(name="w05", quader=True, z1=30.0, laenge=15.0)
    FK.fotostufe(w5, q, rfo, 10.0, attrappe(5, "QUADER-TOR: kein Fugenraster (...)"), ["steine_aus_foto.py"], obj, False)
    pruef(w5.get("foto_feld_aus", {}).get("rc") == 5 and "QUADER-TOR" in w5["foto_feld_aus"].get("grund", "") and not w5.get("foto_feld"), f"C rc 5 -> foto_feld_aus {w5.get('foto_feld_aus')}, kein Ersatz")
    r5 = FK.fotostein_rot([w5], 10.0); pruef(len(r5) == 1 and "rc 5" in r5[0] and "QUADER-TOR" in r5[0], f"C rc 5 rot mit Grund: {r5}")
    w7 = dict(name="w07", quader=None, z1=30.0, laenge=15.0)
    FK.fotostufe(w7, q, rfo, 10.0, attrappe(3, "STRENG: kein Ergebnis (kein Gegenfoto)"), ["steine_aus_foto.py"], obj, False)
    pruef(w7.get("foto_feld_aus", {}).get("rc") == 3 and w7["foto_feld_aus"].get("wandbild") and not w7.get("foto_feld"), f"C rc 3 ohne Wandbild -> {w7.get('foto_feld_aus')}")
    pruef(len(FK.fotostein_rot([w7], 10.0)) == 1, "C rc 3 ohne Ersatz -> rot")
    w0 = dict(name="w00", quader=True, z1=30.0, laenge=15.0)
    FK.fotostufe(w0, q, rfo, 10.0, attrappe(0, "w00_foto.npz: 210 Steine", rfo), ["steine_aus_foto.py"], obj, False)
    pruef(w0.get("foto_feld") == [0.0, 15.0, 10.0, 30.0] and w0.get("foto_steine") == 7 and w0.get("foto_feld_quelle") == "foto" and not FK.fotostein_rot([w0], 10.0), f"C rc 0 -> foto_feld {w0.get('foto_feld')}, nicht rot")
else:
    pruef(False, "C fassaden_kette.fotostufe fehlt - Ausfall der Stufe 5c steht nur im Log")

# D Gegenproben
if hasattr(FK, "fotostein_rot"):
    G = [dict(name="a", quader=False, z1=30.0), dict(name="b", quader=True, z1=30.0, aus="Brandwand"), dict(name="c", quader=True, z1=11.0), dict(name="d", quader=True, z1=30.0, foto_feld=[0, 3, 10, 30])]
    pruef(FK.fotostein_rot(G, 10.0) == [], f"D Putzwand / aus / Feld zu niedrig / Feld da -> nicht rot ({FK.fotostein_rot(G, 10.0)})")

# E Wandbild-Ersatz auf echten Daten
pq = os.path.join(LAUF, "relief", "w07_putz.npz"); oj = os.path.join(LAUF, "objekt.json")
if hasattr(FK, "fotofeld_aus_wandbild") and os.path.exists(pq) and FK.fein_ordner(oj):
    rfo = os.path.join(d, "w07_foto.npz"); info = FK.fotofeld_aus_wandbild(pq, rfo, 10.0, oj)
    if not os.path.exists(rfo): pruef(False, f"E Wandbild-Ersatz w07: keine Datei ({info})")
    else:
        Z = np.load(rfo); Zq = np.load(pq); rel = Z["rel"]; niv = float(Z["putz_niveau_m"]); pz = Z["putz"].astype(bool); dat = rel != 0
        pruef(abs(float(Z["z0"]) - 10.0) <= float(Z["px"]) and rel.shape[1] == Zq["rel"].shape[1], f"E Feld ab z {float(Z['z0']):.2f} m (Soll 10), volle Breite")
        pruef(int(Z["steine"]) > 0 and int(Z["fotos_einig"]) >= 2 and str(Z["fotofeld_quelle"]) == "wandbild", f"E {int(Z['steine'])} Steine aus {int(Z['fotos_einig'])} Wandbild-Fotos")
        pruef(np.allclose(rel[pz & dat], niv if abs(niv) > 1e-6 else 1e-4) and (rel[~pz & dat] >= niv + 0.02 - 1e-6).all(), "E Putz auf Putzniveau, Stein >= Putzniveau + 2 cm")
elif not hasattr(FK, "fotofeld_aus_wandbild"):
    pruef(False, "E fassaden_kette.fotofeld_aus_wandbild fehlt")
else:
    print("UEBERSPRUNGEN E: Kettendaten oder Wandbild nicht da")
shutil.rmtree(d, ignore_errors=True)

print("ERGEBNIS:", "alle bestanden" if F == 0 else f"{F} FEHLER")
sys.exit(1 if F else 0)

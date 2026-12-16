#!/usr/bin/env python3
"""Test tools/ecken_linienschnitt.py (14.12.2026, synthetisch, CPU, < 30 s; braucht cv2/scipy -> tools/py).
S1 2D: Schnittpunkt zweier Segmente im Verlauf wird gefunden; parallele Segmente -> None; Schnittpunkt ueber die Spitze hinaus (Verlaengerung) -> None.
S2 3D: Kanten-Kontakt (Dachkante laeuft durch, Wandkante endet im Punkt) in 5 synthetischen Fotos -> Punkt auf <= METER_TOR, >= 3 Fotos, quelle 'linienschnitt'.
S3 Parallele 3D-Linien -> kein Kandidat (gueltig False).
S4 Zwei Linien, deren VERLAENGERUNGEN sich im Punkt schneiden, die Segmente enden aber weit davor (Spitze/Endpunkt ausserhalb des Verlaufs) -> verworfen.
S5 Lese-Funktion: gueltige Datei -> Kandidaten mit quelle; None/ungueltig -> {} (Standard AUS); zusammenfuehren erhaelt Basisnummern und entfernt Doppelte.
S6 ecken_peilung.py unveraendert (kein Import-Seiteneffekt: Schwellen gleich)."""
import sys, os, json, tempfile
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import ecken_linienschnitt as LS, ecken_peilung as EP, tor_meter as TM, pfade

FEHLER = []
def pruefe(ok, text):
    print(("OK    " if ok else "FEHLER ") + text)
    if not ok: FEHLER.append(text)

# ---- S1
a = LS._seg([0, 0], [100, 0]); b = LS._seg([50, -40], [50, 40]); X = LS.schnitt_im_verlauf(a, b)
pruefe(X is not None and np.allclose(X, [50, 0], atol=1e-6), f"S1 Kreuzung im Verlauf gefunden: {X}")
c = LS._seg([0, 10], [100, 10]); pruefe(LS.schnitt_im_verlauf(a, c) is None, "S1 parallele Segmente -> kein Schnittpunkt")
d = LS._seg([50, 30], [50, 80]); pruefe(LS.schnitt_im_verlauf(a, d) is None, "S1 Schnittpunkt der Geraden liegt 30 px hinter dem Ende von d -> verworfen")
e = LS._seg([50, 4], [50, 80]); pruefe(LS.schnitt_im_verlauf(a, e) is not None, "S1 Ende nur 4 px vom Schnitt (T-Kontakt, Schlupf) -> ok")
f = LS._seg([0, 0], [100, 30]); pruefe(LS.schnitt_im_verlauf(a, f) is None, "S1 zu flacher Winkel (17 Grad) -> verworfen")

# ---- Kameras
def kamera(C, Z, f=1500.0, W=3000, H=2000):
    C = np.array(C, float); z = np.array(Z, float) - C; z /= np.linalg.norm(z); x = np.cross(z, [0, 0, 1.0]); x /= np.linalg.norm(x); y = np.cross(z, x)
    R = np.array([x, y, z]); t = -R @ C
    return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=t.tolist(), f_px=f, cx=W / 2, cy=H / 2, k1=0.0, bild=[W, H], W=W, H=H)

def foto(name, K, linien):
    pr = EP._AM().projektion(K)[2]; g = np.zeros((K["bild"][1], K["bild"][0]), np.uint8); g[:] = 40
    for A, B in linien:
        ua, va, _ = pr(np.array(A, float)[None]); ub, vb, _ = pr(np.array(B, float)[None])
        cv2.line(g, (int(round(ua[0])), int(round(va[0]))), (int(round(ub[0])), int(round(vb[0]))), 230, 5, cv2.LINE_AA)
    return dict(name=name, K=K, gray=g)

CAMS = [[-3, -6, 1.5], [3, -6, 1.0], [0, -6.5, -1.0], [-5, -5, 2.0], [5, -4.5, 0.5]]; P0 = np.array([0.0, 0.0, 0.0])
def szene(linien): return [foto(f"s{i}", kamera(C, P0), linien) for i, C in enumerate(CAMS)]

# ---- S2
fo = szene([([-1.5, 0, 0], [1.5, 0, 0]), ([0, 0, -2.0], [0, 0, 0.0])])
r = LS.linienschnitt(fo, [0.1, 0.05, 0.1], 0.5)
pruefe(r["gueltig"] and np.linalg.norm(np.array(r["punkt"]) - P0) <= TM.METER_TOR and r["n_fotos"] >= 3 and r["quelle"] == "linienschnitt",
       f"S2 Kontakt gefunden: {r['punkt']} {r['n_fotos']} Fotos, Restfehler {r['fehler_m']} m, Grund {r['grund']}")
# ---- S3
fo = szene([([-1.5, 0, 0], [1.5, 0, 0]), ([-1.5, 0, 0.4], [1.5, 0, 0.4])])
r = LS.linienschnitt(fo, [0.0, 0.0, 0.2], 0.6)
pruefe(not r["gueltig"] and r["punkt"] is None, f"S3 parallele Linien -> kein Kandidat: {r['grund'][:90]}")
# ---- S4
fo = szene([([0.8, 0, 0], [2.0, 0, 0]), ([0, 0, 0.8], [0, 0, 2.0])])
r = LS.linienschnitt(fo, [0.0, 0.0, 0.0], 1.0)
pruefe(not r["gueltig"], f"S4 Verlaengerungsschnitt hinter den Spitzen (Luecke 0,8 m) -> verworfen: {r['grund'][:100]} | Trichter {r['trichter']}")
# ---- S5
d_ = pfade.temp_ordner("linienschnitt_test_"); p = os.path.join(d_, "L.json")
json.dump(dict(quelle="linienschnitt", gueltig=True, punkt=[1, 2, 3], n_fotos=5, alternativen=[dict(n=4, punkt=[1.5, 2, 3])]), open(p, "w"))
z = LS.kandidaten_zusatz_lesen(p, "L"); pruefe(len(z["L"]["kandidaten"]) == 2 and z["L"]["kandidaten"][0]["quelle"] == "linienschnitt" and z["L"]["kandidaten"][0]["stimmen"] == 5, "S5 Zusatz gelesen")
pruefe(LS.kandidaten_zusatz_lesen(None) == {} and LS.kandidaten_zusatz_lesen("") == {}, "S5 ohne Schalter (None) -> leer")
json.dump(dict(quelle="linienschnitt", gueltig=False, punkt=None), open(p, "w")); pruefe(LS.kandidaten_zusatz_lesen(p) == {}, "S5 ungueltige Datei -> leer")
basis = [dict(punkt=[0, 0, 0], stimmen=9), dict(punkt=[5, 5, 5], stimmen=3)]; zus = [dict(punkt=[0.05, 0, 0], stimmen=4, quelle="linienschnitt"), dict(punkt=[2, 2, 2], stimmen=4, quelle="linienschnitt")]
m = LS.kandidaten_zusammen(basis, zus); pruefe(len(m) == 3 and m[0]["punkt"] == [0, 0, 0] and m[1]["punkt"] == [5, 5, 5] and m[2]["quelle"] == "linienschnitt" and m[0]["quelle"] == "peilung", "S5 zusammenfuehren: Basis zuerst, Doppelter entfaellt")
# ---- S6
pruefe(EP.TOL_PX == 8.0 and EP.MIN_FOTOS == 3 and EP.ZUFALL_Z_MIN == 5.03, "S6 Peilungsschwellen unveraendert")
print("test_ecken_linienschnitt: " + ("ALLE OK" if not FEHLER else f"{len(FEHLER)} FEHLER"))
sys.exit(1 if FEHLER else 0)

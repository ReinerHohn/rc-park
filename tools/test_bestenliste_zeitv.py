#!/usr/bin/env python3
"""test_bestenliste_zeitv.py - Klasse "Messgeraet zaehlt zeitveraenderliche Teile, die der Finder ausnimmt" (17.12.2026, Kurzkette kurz_20261217_004231:
bestenliste@x-7.9y15.2z31.5 Sued-Uhr f01 'gewachsen x1.57' 249 -> 392 m, obwohl Bezug und Neu im Bild fast gleich sind; der Finder selbst sah an der
Uhr dieselben Flecken). Ursache: tools/bestenliste_tor.py (und das geteilte Lineal aenderung_foto_tor.masken_vergleich) luden elemente.json
'zeitveraenderlich.teile' nie - AF.ZEITV ist nur im Finder-Hauptprogramm gesetzt. Zeiger, deren Stellung aus EINEM Foto stammt, wurden in jedem
anderen Foto (andere Uhrzeit) als Formfehler gezaehlt; jede Zeigeraenderung (zwei Zeigerebenen, Endstueck, Strahlen) wuerfelte schlechter/besser.
Ohne Rendern, ohne GPU (kuenstliche Masken):
  1. Aenderung (Tiefe + Widerspruch) an einer Zeigerkapsel -> nach zeitv_ausschluss 0 m schlechter; ohne Ausschluss > 0 (der alte Weg zaehlte).
  2. Aenderung abseits der Kapseln (> r + TOL_M) bleibt sichtbar (kein Freibrief fuer die ganze Uhr).
  3. Kapseln JE ZEIGEREBENE: zwei Kapseln in verschiedener Tiefe (Stunden-/Minutenplatte) - jede maskiert ihre Ebene; Kapsel nur an der Stundenebene
     maskiert die 0,5 m davor liegende Platte NICHT (Tiefe zaehlt, r + TOL_M wie der Finder).
  4. Kapseln kommen aus elemente.json NEBEN jedem verglichenen STL (…/modelle/stl/X.stl -> …/modelle/<obj>/elemente.json), Vereinigung neu + Referenz;
     Referenz ohne elemente.json -> laute Zeile, kein Abbruch.
  5. RCPARK_BESTENLISTE_ZEITV=0 = alter Weg (gepaarte Messung alt/neu moeglich).
rc 0 = gruen, 1 = FEHLER."""
import os, sys, json, tempfile, io, contextlib
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import aenderung_foto_tor as AT
import bestenliste_tor as BT

fehler = []
def pruef(bed, text):
    if not bed: fehler.append(text); print("FEHLER:", text)

W = H = 200; F = 200.0
P0 = dict(W=W, H=H, f=F, cx=W / 2, cy=H / 2)
R = np.eye(3); t = np.zeros(3); rv = np.zeros(3)


def maske(dep, bad):
    hit = np.isfinite(dep)
    return dict(hit=hit, dep=dep, bad=bad, bad_positiv=bad.copy(), R=R, t=t, P0=P0, me=np.zeros((H, W), bool), kam_px=None)


def punkt(u, v, z):                       # Pixel (u, v) bei Tiefe z -> 3D (Kamera = Modellrahmen, R = I, t = 0)
    return np.array([(u + 0.5 - P0["cx"]) / F * z, (v + 0.5 - P0["cy"]) / F * z, z])


Z = 10.0
dep_a = np.full((H, W), Z, np.float32); dep_n = dep_a.copy()
# Stundenplatte bei Tiefe Z - 0.3 (Zeiger vor dem Blatt), Patch 1 um (60, 100); Patch 2 abseits um (150, 40)
dep_n[95:105, 50:70] = Z - 0.3
dep_n[35:45, 140:160] = Z - 0.3
bad_a = np.zeros((H, W), bool); bad_n = bad_a.copy()
bad_n[95:105, 50:70] = True; bad_n[35:45, 140:160] = True
A = maske(dep_a, bad_a); N = maske(dep_n, bad_n)
kap_stunde = dict(element="Uhr", a=punkt(50, 100, Z - 0.3), b=punkt(70, 100, Z - 0.3), r=0.03)

r0, _ = AT.masken_vergleich("f", A, N, rv, mit_bild=False)
pruef(r0["schlechter_m"] > 0.5, f"1 Vorbedingung: ohne Ausschluss zaehlen beide Patches ({r0['schlechter_m']} m)")
pruef(hasattr(BT, "zeitv_ausschluss") and hasattr(BT, "zeitv_anwenden"), "1 bestenliste_tor.zeitv_ausschluss/zeitv_anwenden fehlen (Tor laedt keine Zeitkapseln)")
if hasattr(BT, "zeitv_anwenden"):
    a1, n1, px = BT.zeitv_anwenden(A, N, [kap_stunde], rv)
    r1, _ = AT.masken_vergleich("f", a1, n1, rv, mit_bild=False)
    # Patch 2 allein: 10 x 20 Pixel, mpp = Z/F -> Laengenmass wie masken_vergleich (Pixelsumme x mpp, mit Dilatation nur ueber chg)
    nur2 = bad_n.copy(); nur2[95:105, 50:70] = False
    r2, _ = AT.masken_vergleich("f", A, maske(dep_n, nur2), rv, mit_bild=False)
    pruef(px > 0, f"1 Ausschluss meldet maskierte Pixel ({px})")
    pruef(abs(r1["schlechter_m"] - r2["schlechter_m"]) < 1e-6, f"1+2 mit Ausschluss nur noch Patch 2: {r1['schlechter_m']} m, erwartet {r2['schlechter_m']} m")
    pruef(r2["schlechter_m"] > 0.1, f"2 Aenderung abseits der Kapsel bleibt sichtbar ({r2['schlechter_m']} m)")
    pruef(N["bad"][100, 60], "1 Eingabemasken bleiben unveraendert (Cache-Masken nie ueberschreiben)")

    # 3 Ebenen: Minutenplatte 0,5 m vor der Stundenplatte an anderer Stelle; nur die Stundenkapsel -> Minutenplatte bleibt; mit Minutenkapsel weg
    dep_m = dep_a.copy(); bad_m = np.zeros((H, W), bool)
    dep_m[150:160, 90:110] = Z - 0.8; bad_m[150:160, 90:110] = True
    M_ = maske(dep_m, bad_m)
    kap_stunde_dort = dict(element="Uhr", a=punkt(90, 155, Z - 0.3), b=punkt(110, 155, Z - 0.3), r=0.03)   # gleiche Bildlage, falsche Tiefe (0,5 m)
    kap_minute = dict(element="Uhr", a=punkt(90, 155, Z - 0.8), b=punkt(110, 155, Z - 0.8), r=0.03)
    _, m3, _ = BT.zeitv_anwenden(A, M_, [kap_stunde_dort], rv)
    r3, _ = AT.masken_vergleich("f", A, m3, rv, mit_bild=False)
    _, m4, _ = BT.zeitv_anwenden(A, M_, [kap_stunde_dort, kap_minute], rv)
    r4, _ = AT.masken_vergleich("f", A, m4, rv, mit_bild=False)
    pruef(r3["schlechter_m"] > 0.1, f"3 Kapsel der Stundenebene maskiert die 0,5 m davor liegende Minutenplatte nicht ({r3['schlechter_m']} m)")
    pruef(r4["schlechter_m"] < 1e-6, f"3 Kapsel der Minutenebene maskiert ihre Platte ({r4['schlechter_m']} m)")

if hasattr(BT, "zeitv_fuer_stls"):
    with tempfile.TemporaryDirectory() as d:
        for st, n_ in (("neu", 2), ("ref", 1)):
            os.makedirs(os.path.join(d, st, "modelle", "stl")); os.makedirs(os.path.join(d, st, "modelle", "obj"))
            open(os.path.join(d, st, "modelle", "stl", "obj_1-87.stl"), "w").write("x")
            json.dump([dict(element=f"Uhr {st}", zeitveraenderlich=dict(teile=[dict(a=[0, 0, i], b=[0, 1, i], r=0.1) for i in range(n_)])),
                       dict(element="Wand")], open(os.path.join(d, st, "modelle", "obj", "elemente.json"), "w"))
        leer = os.path.join(d, "leer", "x.stl"); os.makedirs(os.path.dirname(leer)); open(leer, "w").write("x")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            K, info = BT.zeitv_fuer_stls([os.path.join(d, "neu", "modelle", "stl", "obj_1-87.stl"), os.path.join(d, "ref", "modelle", "stl", "obj_1-87.stl"), leer], "obj")
        pruef(len(K) == 3, f"4 Vereinigung neu (2) + Referenz (1) = 3 Kapseln, nicht {len(K)}")
        pruef("ohne elemente.json" in out.getvalue(), f"4 Referenz ohne elemente.json -> laute Zeile ({out.getvalue()[:120]!r})")
        pruef(info.get("kapseln") == 3 and len(info.get("quellen", [])) == 2, f"4 Info nennt Kapseln + Quellen ({info})")
else:
    pruef(False, "4 bestenliste_tor.zeitv_fuer_stls fehlt")

pruef(hasattr(BT, "ZEITV_AN"), "5 Schalter RCPARK_BESTENLISTE_ZEITV (BT.ZEITV_AN) fehlt")

print("test_bestenliste_zeitv:", "OK" if not fehler else f"{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)

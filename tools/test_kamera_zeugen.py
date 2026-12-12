#!/usr/bin/env python3
"""test_kamera_zeugen.py - ZEUGENFILTER der Mehrfoto-Messung (08.12.2026, Zweig kamera-zeugen-1208).

Klasse: ein Foto zaehlt als Zeuge, obwohl seine Kameralage falsch ist oder die Stelle im Bild nichts zeigen kann -> druckt Quote/Gruppenschnitt.
Echt: Treppendach-Bruecke Schwabentor, Gruppe az 164 (IMG_20261128_113731: Modell-Kugel neben der echten) und az 353 (Kiste klein, Fassade dahinter).
Synthetisch (CPU, Wahrheit bekannt; Szene test_abweichung_anbaudach.anbau mit Anschlussdach, Kameras wie test_verbindung_kanten K1):
  Z1 Lage-Guete: richtige Kamera -> nicht versetzt; dieselbe Kamera 5 px (Arbeitsaufloesung) versetzt -> 'versetzt', Versatz 5 +-1 px.
  Z2 zeuge()/zeugen_filtern: versetzte Ansicht hat kein Zeugenrecht, richtige schon.
  Z3 Wirkung auf die Quote: First-Bruecke mit 9 richtigen + 9 versetzten Ansichten: ohne Filter zaehlen die versetzten als 'sieht' (Quote sinkt),
     mit Filter sieht nur die 9 richtigen (Quote >= 0,8).
  Z4 Kisten-Sichtbarkeit: Kiste zu grob aufgeloest (< PX_JE_M_MIN px/m) -> nicht sichtbar; Verdecker vor der Kistenmitte -> nicht sichtbar; nah + frei -> ja.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_kamera_zeugen.py
"""
import sys, os, copy
import numpy as np, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verbindung_kanten as VK
import test_abweichungsfinder as TA
import test_abweichung_anbaudach as TD
import test_verbindung_kanten as TV
from trimesh.ray.ray_pyembree import RayMeshIntersector

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def versetzt(k, s, px=5.0):
    """Dieselbe Kamera, Bildpunkt um px Pixel der Arbeitsaufloesung (Faktor s) nach unten verschoben (Pose-/Rahmenfehler; quer zum First)."""
    k2 = copy.deepcopy(k); k2["cy"] = float(k2["cy"]) + px / s; return k2


def main():
    W_ = TD.WAND_Y; wahr, modell = TD.anbau(True), TD.anbau(False)
    kasten = VK.kasten_aus_fleck(dict(mitte=[0.0, W_ + 0.6, 11.8]), 1.7)
    K = TV.kameras((0.0, W_ + 0.6, 11.6), (45, 90, 135), 14.0, (13.0, 15.0, 17.0))
    ray = RayMeshIntersector(modell); gut, schief = [], []
    for i, k in enumerate(K):
        im, _ = TA.foto(wahr, k, None); a, g = VK.ansicht(f"k{i}", k, im, ray, modell, kasten)
        if a is None: continue
        b, g2 = VK.ansicht(f"v{i}", versetzt(k, a["s"]), im, ray, modell, kasten)
        gut.append(a); schief.append(b)
    L0 = [a["lage"] for a in gut]; L1 = [b["lage"] for b in schief if b is not None]
    pruef(len(gut) >= 6 and all(l.get("messbar") and not l["versetzt"] for l in L0),
          f"Z1a richtige Kameras nicht versetzt: {[(l.get('versatz_px'), l.get('anteil0'), l.get('anteil_best')) for l in L0]}")
    pruef(len(L1) == len(gut) and all(l["versetzt"] and abs(l["versatz_px"] - 5.0) <= 2.5 for l in L1),
          f"Z1b 5 px versetzt erkannt: {[(l.get('versatz_px'), l.get('anteil0'), l.get('anteil_best')) for l in L1]}")
    pruef(all(VK.zeuge(a)[0] for a in gut) and not any(VK.zeuge(b)[0] for b in schief),
          f"Z2 Zeugenrecht: richtig {[VK.zeuge(a) for a in gut][:2]} versetzt {[VK.zeuge(b) for b in schief][:2]}")
    # Z3 Wirkung auf die Quote der First-Bruecke (Kegelspitze -> Wand, z 12,2)
    A = np.array([[0.0, W_ + 0.02, 12.2]]); B = np.array([[0.0, TD.ACHSE[1] - 0.25, 12.2]]); V = gut + schief
    alt = VK.ZEUGEN_FILTER
    try:
        VK.ZEUGEN_FILTER = False; S, An = VK.stuetzung(VK.zeugen_filtern(V)[0], A, B); B0 = VK.bewerten(S, An, V)
        VK.ZEUGEN_FILTER = True; Vz, zg = VK.zeugen_filtern(V); S, An = VK.stuetzung(Vz, A, B); B1 = VK.bewerten(S, An, Vz)
    finally: VK.ZEUGEN_FILTER = alt
    q0, q1 = float(B0["quote"][0]), float(B1["quote"][0])
    pruef(int(B1["n_sicht"][0]) <= len(gut) and q1 >= 0.8 and q1 > q0,
          f"Z3 First-Quote ohne Filter {int(B0['n_stuetz'][0])}/{int(B0['n_sicht'][0])} = {q0:.2f}, mit Filter {int(B1['n_stuetz'][0])}/{int(B1['n_sicht'][0])} = {q1:.2f} ({zg})")
    # Z4 Kisten-Sichtbarkeit
    nah = K[4]; fern = TA.kamera([0.0, W_ + 0.6 + 60.0, 13.0], T=(0.0, W_ + 0.6, 11.6), f=1200.0, W=1600, H=1200)   # 20 px/m
    ok_n, g_n, _, pm_n = VK.kiste_sichtbar(nah, kasten, ray)
    ok_f, g_f, _, pm_f = VK.kiste_sichtbar(fern, VK.kasten_aus_fleck(dict(mitte=[0.0, W_ + 0.6, 11.8]), 3.0), ray)   # grosse Kiste: >= MIN_BOX_PX
    wand = trimesh.util.concatenate([modell, TV.box(-3, 3, W_ + 7.0, W_ + 7.3, 0, 25)])             # Verdecker zwischen Kamera (+y) und Kiste
    hinter = TA.kamera([0.0, W_ + 0.6 + 14.0, 13.0], T=(0.0, W_ + 0.6, 11.6), f=1800.0, W=1600, H=1200)
    ok_v, g_v, _, _ = VK.kiste_sichtbar(hinter, kasten, RayMeshIntersector(wand))
    pruef(ok_n and not ok_f and "zu grob" in g_f and not ok_v and "verdeckt" in g_v,
          f"Z4 Sichtbarkeit: nah {ok_n} ({pm_n:.0f} px/m) | fern {ok_f} {g_f} | Verdecker {ok_v} {g_v} (Schwelle {VK.PX_JE_M_MIN:.0f} px/m)")
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""test_verbindung_kanten.py - Verbindung zwischen zwei Modellkoerpern aus Fotokanten (08.12.2026, lueckenschluss-1208).

Synthetisch (Wahrheit bekannt, CPU): Fotos aus der WAHRHEIT gerendert, Modell = Wahrheit ohne die Verbindung.
Zwei VERSCHIEDENE Klassen, damit es nicht nur das Treppendach ist:
  K1 Dach-First: Turm + Rundanbau + Kegeldach (test_abweichung_anbaudach.anbau), Wahrheit mit Anschlussdach (First z 12,2 vom Kegel zur Wand).
  K2 senkrechte Wange: zwei Pfeiler mit 2 m Luft, Wahrheit mit Wange (Platte 0,2 m, z 2..5) dazwischen.
Je Klasse: (a) Erkennung findet >= 2 angebundene Kanten in der Luecke (K1: der First liegt dabei, Hoehe +-0,15 m), (b) Baustein
bauteile.verbindung_aus_kanten baut, (c) Rueckprojektion Kanten-F1 mit Verbindung > ohne.
  N  Nullkontrolle: Modell = Wahrheit (Verbindung schon da) -> keine Kante, kein Bauteil.
  G  Gegenprobe: nur EINE Blickwinkelgruppe (3 Fotos aus fast gleicher Richtung) -> keine Kante, kein Bauteil, Fotoauftrag mit Standpunkt.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_verbindung_kanten.py
"""
import sys, os, math
import numpy as np, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verbindung_kanten as VK
import bauteile as BT
import test_abweichungsfinder as TA
import test_abweichung_anbaudach as TD
from trimesh.ray.ray_pyembree import RayMeshIntersector

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def box(x0, x1, y0, y1, z0, z1):
    b = trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0]); b.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]); return b


def wange(mit=True):
    T = [box(-3, -1, -1, 1, 0, 6), box(1, 3, -1, 1, 0, 8)]
    if mit: T.append(box(-1.05, 1.05, -0.1, 0.1, 2.0, 5.0))
    return trimesh.util.concatenate(T)


def kameras(ziel, gruppen_az, abstand, hoehen, je=3, streu=5.0):
    K = []
    for az0 in gruppen_az:
        for i in range(je):
            az = math.radians(az0 + streu * (i - (je - 1) / 2)); h = hoehen[i % len(hoehen)]
            C = [ziel[0] + abstand * math.cos(az), ziel[1] + abstand * math.sin(az), h]
            K.append(TA.kamera(C, T=tuple(ziel), f=1800.0, W=1600, H=1200))
    return K


def ansichten(wahr, modell, kasten, K, albedo=None):
    ray = RayMeshIntersector(modell); V = []
    for i, k in enumerate(K):
        im, _ = TA.foto(wahr, k, albedo); a, grund = VK.ansicht(f"k{i}", k, im, ray, modell, kasten)
        if a is not None: V.append(a)
    return V


def lauf(name, wahr, modell, kasten, K, log=lambda *a: None, albedo=None):
    V = ansichten(wahr, modell, kasten, K, albedo); E = VK.erkennen(modell, kasten, V, log=log)
    teil, beleg = VK.schliessen(modell, kasten, V, E["segmente"])          # Baustein + Rueckprojektions-Tor
    return V, E, teil, beleg


def f1(beleg):
    r = beleg.get("rueckprojektion") or {}; return r.get("f1_ohne", float("nan")), r.get("f1_mit", float("nan"))


def kurz(E):
    return [(s["stufe"], s["a"], s["b"], f"{s['n_stuetz']}/{s['n_sicht']}", s["n_gruppen"]) for s in E["segmente"]]


def klasse1():
    W_ = TD.WAND_Y; wahr, modell = TD.anbau(True), TD.anbau(False)
    fleck = dict(mitte=[0.0, W_ + 0.6, 11.8]); kasten = VK.kasten_aus_fleck(fleck, 1.7)
    ziel = (0.0, W_ + 0.6, 11.6)
    K = kameras(ziel, (45, 90, 135), 14.0, (13.0, 15.0, 17.0))
    V, E, teil, beleg = lauf("K1", wahr, modell, kasten, K, log=print)
    seg = E["segmente"]
    first = [s for s in seg if abs(s["a"][0]) < 0.25 and abs(s["b"][0]) < 0.25 and abs(0.5 * (s["a"][2] + s["b"][2]) - 12.2) <= 0.15
             and min(s["a"][1], s["b"][1]) <= W_ + 0.3]
    pruef(len(seg) >= 2 and len(first) >= 1, f"K1a Dach-First: >= 2 Kanten, First (x 0, z 12,2 +-0,15, an der Wand) dabei: {kurz(E)} info {E['info']}")
    if first: print(f"     First-Streuung {first[0]['streuung']}")
    f0, f1_ = f1(beleg)
    pruef(teil is not None and f1_ > f0, f"K1b Baustein baut, Rueckprojektion Kanten-F1 ohne {f0} -> mit {f1_}: {beleg.get('ergebnis')} {beleg.get('grund', '')} {beleg.get('ausdehnung_m')}")
    if teil is not None:
        tm = teil
        d, au = VK.Oberflaeche(modell, kasten).abstand(np.asarray(tm.vertices)); pruef((~au).any(), f"K1c eingebunden (Ecken im Modell: {int((~au).sum())})")
    # N: Nullkontrolle
    _, En, tn, bn = lauf("K1N", wahr, wahr, kasten, K)
    pruef(not En["segmente"] and tn is None, f"K1N Nullkontrolle (Verbindung im Modell): keine Kante/kein Teil: {kurz(En)} {bn.get('grund')}")
    # G: Gegenprobe nur eine Blickwinkelgruppe
    Kg = kameras(ziel, (90,), 14.0, (15.0, 15.4, 15.8), je=3, streu=3.0)
    Vg, Eg, tg, bg = lauf("K1G", wahr, modell, kasten, Kg)
    auf = bg.get("fotoauftrag", "")
    pruef(not Eg["segmente"] and tg is None and "Standpunkt" in auf, f"K1G Gegenprobe eine Gruppe: keine Kante/kein Teil, Fotoauftrag: {kurz(Eg)} | {auf[:160]}")


def klasse2():
    wahr, modell = wange(True), wange(False)
    fleck = dict(kasten=[[-0.8, 0.0, 2.2], [0.8, 0.0, 4.8]]); kasten = VK.kasten_aus_fleck(fleck, 0.6)
    ziel = (0.0, 0.0, 3.5)
    K = kameras(ziel, (50, 90, 130), 12.0, (0.8, 3.5, 7.5))
    V, E, teil, beleg = lauf("K2", wahr, modell, kasten, K, log=print)
    seg = E["segmente"]
    oben = [s for s in seg if abs(s["a"][2] - 5.0) <= 0.15 and abs(s["b"][2] - 5.0) <= 0.15]
    unten = [s for s in seg if abs(s["a"][2] - 2.0) <= 0.15 and abs(s["b"][2] - 2.0) <= 0.15]
    pruef(len(seg) >= 2 and oben and unten, f"K2a Wange: Ober- und Unterkante gefunden: {kurz(E)} info {E['info']}")
    f0, f1_ = f1(beleg)
    pruef(teil is not None and f1_ > f0, f"K2b Baustein baut, Rueckprojektion Kanten-F1 ohne {f0} -> mit {f1_}: {beleg.get('ergebnis')} {beleg.get('grund', '')} {beleg.get('ausdehnung_m')}")
    if teil is not None:
        b = teil.bounds; pruef(b[0][2] <= 2.1 and b[1][2] >= 4.9 and b[0][0] < -1.0 and b[1][0] > 1.0,
                             f"K2c Wange spannt Pfeiler zu Pfeiler, z 2..5: {np.round(b, 2).tolist()}")
    _, En, tn, bn = lauf("K2N", wahr, wahr, kasten, K)
    pruef(not En["segmente"] and tn is None, f"K2N Nullkontrolle: keine Kante/kein Teil: {kurz(En)} {bn.get('grund')}")


def baustein_guard():
    t, b = BT.verbindung_aus_kanten([dict(a=[0, 0, 0], b=[1, 0, 0], n_stuetz=5, n_sicht=6, fotos=list("abcde"))])
    pruef(t is None and b["ergebnis"] == "nicht_gebaut", f"B1 eine Kante -> nicht gebaut: {b.get('grund')}")
    s = lambda a, b_, n=5, g=6: dict(a=a, b=b_, n_stuetz=n, n_sicht=g, fotos=[f"f{i}" for i in range(n)])
    t, b = BT.verbindung_aus_kanten([s([0, 0, 0], [1, 0, 0]), s([1.2, 0, 0], [2, 0, 0])])
    pruef(t is None, f"B2 kollineare Kanten -> nicht gebaut: {b.get('grund')}")
    luft = lambda X: (np.full(len(X), 9.0), np.ones(len(X), bool))                 # alles Luft (keine Koerper): Wangen-Regel parallel + Luft greift
    t, b = BT.verbindung_aus_kanten([s([0, 0, 0], [1, 0, 0], 3, 12), s([0, 0, 1], [1, 0, 1], 3, 12)], mesh_abstand=luft)
    pruef(t is None and "uneinig" in b.get("grund", ""), f"B3 Fotos uneinig (3 von 12) -> nicht gebaut: {b.get('grund')}")
    t, b = BT.verbindung_aus_kanten([s([0, 0, 0], [1, 0, 0]), s([0, 0, 1], [1, 0, 1])], mesh_abstand=luft)
    pruef(t is not None and b.get("dicke_m") and min(np.ptp(np.array(t.bounding_box()).reshape(2, 3), 0)) >= BT.DRUCK_MIN_M - 1e-6,
          f"B4 ebene Kanten -> Platte mit Druck-Mindestdicke: {b.get('dicke_m')} {b.get('hinweis')}")


def quaderwand(m):
    """Wahrheit + gemalte Quader (4 mm Platten, Albedo 0,35..1,0) auf der Turmwand +y: Textur im Foto, die das Modell nicht hat (wie das echte Mauerwerk)."""
    rng = np.random.default_rng(1); T = [m]; alb = [np.ones(len(m.faces))]
    for z0 in np.arange(8.0, 16.0, 0.4):
        for x0 in np.arange(-3.0 + rng.uniform(0, 0.3), 3.0, 0.65):
            b = box(x0, x0 + rng.uniform(0.35, 0.6), TD.WAND_Y, TD.WAND_Y + 0.004, z0, z0 + 0.32); T.append(b); alb.append(np.full(len(b.faces), rng.uniform(0.35, 1.0)))
    return trimesh.util.concatenate(T), np.concatenate(alb)


def klasse1_textur():
    """T: Mauerwerk-Textur auf der Wand hinter der Luecke (im Foto, nicht im Modell; Echtlauf Schwabentor: Schein-Bruecken vor Quadern).
    T1 First wird trotz Textur gefunden und gebaut (Tor: Mittel + Mehrheit der Fotos besser). T2 NULLKONTROLLE mit Textur: Modell = Wahrheit (Verbindung
    da), Foto voller Quaderkanten -> kein Bauteil (Bestand-Risiko: Textur darf keine Phantom-Verbindung bauen)."""
    W_ = TD.WAND_Y; wahr, alb = quaderwand(TD.anbau(True)); modell = TD.anbau(False)
    kasten = VK.kasten_aus_fleck(dict(mitte=[0.0, W_ + 0.6, 11.8]), 1.7); K = kameras((0.0, W_ + 0.6, 11.6), (45, 90, 135), 14.0, (13.0, 15.0, 17.0))
    _, E1, t1, b1 = lauf("K1T", wahr, modell, kasten, K, albedo=alb)
    first = [s for s in E1["segmente"] if abs(0.5 * (s["a"][2] + s["b"][2]) - 12.2) <= 0.15 and abs(s["a"][0]) < 0.25 and abs(s["b"][0]) < 0.25]
    pruef(first and t1 is not None, f"K1T1 mit Quadertextur: First gefunden + gebaut ({b1.get('ergebnis')} {b1.get('rueckprojektion')} {b1.get('grund', '')}): {kurz(E1)}")
    _, En, tn, bn = lauf("K1T2", wahr, TD.anbau(True), kasten, K, albedo=alb)
    pruef(tn is None, f"K1T2 Nullkontrolle mit Quadertextur: kein Bauteil ({bn.get('grund')}): {kurz(En)}")


def main():
    baustein_guard(); klasse2(); klasse1(); klasse1_textur()
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())

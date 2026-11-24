#!/usr/bin/env python3
"""test_bildwert_stufen.py - synthetischer Test fuer tools/bildwert_stufen.py (Bildwert als Grenznutzen, Stufe 1/2, Schichtschutz, Nullprobe). Nur CPU, ~10 s.
Szene: Turm 8 x 8 x 30 m (Waende + Dach als dichte Punkte), 4 Seiten im Modellrahmen (+x Nord ...).
  - 40 gute Strassenfotos rund um den Turm (Abstand 18-25 m), je 6 fast gleiche Videobilder dazu (Doppelte, 240),
  - 30 Fernbilder (120 m, Aufloesung > GSD_MAX -> wertlos), 20 verwackelte (Schaerfe 0,1),
  - 6 HOHE Bilder (Drohne, nur sie sehen das Dach gut) -> Schicht-/Dachschutz muss sie in Stufe 1 holen (Lehre Register BM/BN: obere Schichten fehlten).
Erwartet: Stufe 1 << alle, >= 95 % der gut gesehenen Zellen, keine Fern-/Wackelbilder in Stufe 1, alle Gruppen >= ZIEL_GRUPPE, Zufall gleich gross klar schlechter,
Kontrollbilder geschrieben; ausserdem Spur-Modus (dicht_bildwahl --stufe1) liefert eine Auswahl. Temp nur ueber pfade.temp_ordner."""
import os, sys, json
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import bildwert_stufen as BW, pfade

FEHLER = []
def pruefe(ok, txt):
    print(("OK   " if ok else "FEHL ") + txt)
    if not ok: FEHLER.append(txt)


def kam(name, C, ziel, f=1400.0, W=1600, H=1200):
    z = ziel - C; z /= np.linalg.norm(z); x = np.cross(z, [0, 0, 1.0])
    if np.linalg.norm(x) < 1e-6: x = np.array([1.0, 0, 0])
    x /= np.linalg.norm(x); y = np.cross(z, x); R = np.stack([x, y, z]); return dict(id=0, name=name, R=R, t=-R @ C, C=C, f=f, cx=W / 2, cy=H / 2, W=W, H=H)


def szene(rng):
    a, h, d = 4.0, 30.0, 0.06; P = []
    s = np.arange(-a, a, d); zz = np.arange(0, h, d); S, Z = np.meshgrid(s, zz)
    for nx, ny in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        X = np.where(nx != 0, nx * a, S); Y = np.where(ny != 0, ny * a, S); P.append(np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1))
    A, B = np.meshgrid(s, s); P.append(np.stack([A.ravel(), B.ravel(), np.full(A.size, h)], 1))
    P = np.vstack(P) + rng.normal(0, 0.005, (sum(len(p) for p in P), 3)); return P


def kameras(rng):
    cams, scharf = [], {}; ziel = lambda z: np.array([0, 0, z])
    for k in range(40):
        w = 2 * np.pi * k / 40; r = rng.uniform(18, 25); C = np.array([r * np.cos(w), r * np.sin(w), 1.6]); zz = rng.uniform(5, 25)
        cams.append(kam(f"foto_{k:02d}.jpg", C, ziel(zz)))
        for j in range(6): cams.append(kam(f"clip{k:02d}__vf_{j:03d}.jpg", C + rng.normal(0, 0.05, 3), ziel(zz) + rng.normal(0, 0.1, 3), f=1100, W=1920, H=1080))
    for k in range(30):
        w = 2 * np.pi * k / 30; cams.append(kam(f"fern_{k:02d}.jpg", np.array([120 * np.cos(w), 120 * np.sin(w), 2.0]), ziel(15)))
    for k in range(20):
        w = 2 * np.pi * k / 20 + 0.1; n = f"wackel_{k:02d}.jpg"; cams.append(kam(n, np.array([20 * np.cos(w), 20 * np.sin(w), 1.6]), ziel(12))); scharf[n] = 0.1
    for k in range(6):
        w = 2 * np.pi * k / 6; cams.append(kam(f"drohne_{k}.jpg", np.array([14 * np.cos(w), 14 * np.sin(w), 45.0]), ziel(29)))
    for c in cams: scharf.setdefault(c["name"], 1.0)
    return cams, scharf


def main():
    rng = np.random.default_rng(1); P = szene(rng); cams, scharf = kameras(rng); tmp = pfade.temp_ordner("bildwert_test_")
    A = BW.rechnen(None, cams, P, {"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}, scharf, modellrahmen=True, kern_fest=((0, 0, 15), (0, 0, 1), 8.0))
    E = BW.bericht(cams, A, tmp, 0); s1 = E["stufe1"]; nu = E["nullprobe"]; n = E["bilder"]
    namen1 = [r["name"] for r in E["rang"] if r["stufe"] == 1]
    pruefe(E["gut_gesehen_alle"] > 0.8 * E["zellen"], f"Vollmenge sieht die Szene ({E['gut_gesehen_alle']}/{E['zellen']} Zellen)")
    pruefe(s1["bilder"] <= 0.35 * n, f"Stufe 1 klein: {s1['bilder']} von {n}")
    pruefe(s1["anteil"] >= 0.95, f"Stufe 1 deckt >= 95 %: {s1['anteil']}")
    pruefe(s1["anteil_min_gruppe"] is not None and s1["anteil_min_gruppe"] >= BW.ZIEL_GRUPPE - 1e-9, f"jede Gruppe >= {BW.ZIEL_GRUPPE}: {s1['anteil_min_gruppe']}")
    pruefe(not any(x.startswith(("fern_", "wackel_")) for x in namen1), "keine Fern-/Wackelbilder in Stufe 1")
    pruefe(sum(x.startswith("drohne_") for x in namen1) >= 2, f"Dach-/Schichtschutz holt Drohnenbilder: {sum(x.startswith('drohne_') for x in namen1)}")
    pruefe(s1["anteil_dach"] >= 0.9, f"Dach in Stufe 1: {s1['anteil_dach']}")
    pruefe(nu["zufall_anteil_median"] < s1["anteil"] - 0.1 or (nu["zufall_min_gruppe_median"] or 0) < s1["anteil_min_gruppe"] - 0.2,
           f"Nullprobe: Zufall {nu['zufall_anteil_median']} / schwaechste Gruppe {nu['zufall_min_gruppe_median']} klar schlechter als Stufe 1")
    pruefe(os.path.isfile(os.path.join(tmp, "bildwert_kurve.jpg")) and os.path.isfile(os.path.join(tmp, "bildwert_karte.jpg")), "Kontrollbilder geschrieben")
    t1 = open(os.path.join(tmp, "stufe1.txt")).read().split(); t2 = open(os.path.join(tmp, "stufe2.txt")).read().split()
    pruefe(len(t1) == s1["bilder"] and len(t1) + len(t2) == n and not set(t1) & set(t2), "stufe1.txt/stufe2.txt vollstaendig und getrennt")
    # Auffuellen je Gruppe: knappes globales Ziel und eine harte Gruppenschwelle -> Fuellschritt muss jede Gruppe heben
    E2 = BW.stufen(cams, A["obs"], A["Z"]["X"], A["seite"], A["sch"], ziel=0.3, ziel_gruppe=0.99)
    _, _, gg = BW.menge_bewerten(cams, A["obs"], A["Z"]["X"], E2["folge"][:E2["k1"]], A["seite"], A["sch"], E2["schl"])
    schw = min(gg[k] / E2["g_all"][k] for k in E2["schl"] if E2["g_all"][k] >= BW.MIN_GRUPPE)
    pruefe(schw >= 0.99 - 1e-9, f"Auffuellen hebt jede Gruppe auf 0,99 (schwaechste {schw:.3f}, +{len(E2['aufgefuellt'])} Bilder)")
    # Knie-Funktion
    pruefe(BW.knie([10, 50, 80, 90, 95, 97, 98, 99, 99, 100]) <= 4, "Knie einer gesaettigten Kurve frueh")
    # Gruppen ohne Seitenkonvention: R1..R4
    se, sch, gr = BW.gruppen(A["Z"], A["B"], None); pruefe(set(se.tolist()) <= {"R1", "R2", "R3", "R4", "Dach"}, "ohne seiten_konvention nur Richtungen R1..R4")
    print("ERGEBNIS:", "BESTANDEN" if not FEHLER else f"{len(FEHLER)} FEHLER"); return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())

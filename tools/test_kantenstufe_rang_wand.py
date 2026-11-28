#!/usr/bin/env python3
"""test_kantenstufe_rang_wand.py - Waechter fuer den Kamerarang nach Wandabdeckung (--rang wand) in tools/kantenstufe.py (CPU, ohne Daten, < 15 s; 29.11.2026).

Befund (Schwabentor 28.11.): der Sichtanteil zaehlt jeden Messkoerperpunkt im Bildausschnitt, auch Rueckwaende und verdeckte Teile -> Uebersichtsfotos ~1,
Nahaufnahmen (Uhr/Giebel) auf den letzten Plaetzen. Fix: wand_kennwerte (zugewandt cos > 0,15, Tiefenpuffer gegen Verdeckung), Rang Abdeckung x px/m.
 A  Quader 10 x 8 x 10 m, Uebersichtsfoto von vorn (40 m): Rueckwand zaehlt NICHT (0 Punkte), Abdeckung ~ Flaechenanteil Vorderwand; alter Sichtanteil ~ 1.
 B  Verdeckung: Turm mit niedrigem Vorbau davor - Turm-Vorderwand unterhalb der Vorbauhoehe ist vom Frontfoto verdeckt (< 10 % gezaehlt), darueber gezaehlt.
 C  Nahaufnahme der Vorderwand (12 m, Zoom) steigt im Rang: alter Rang hinter allen Uebersichtsfotos, Rang wand vorn.
 D  Standard bleibt: waehlen() unveraendert (eingefrorene Kopie wie test_kantenstufe_zusatzanteil), CLI-Standard --rang sicht.
 E  Kombiniert mit Zusatzanteil 0,2: Quote erfuellt, keine Doppelten; 1300 Kameras in < 10 s.
rc 0 = bestanden.
Verwandt: tools/test_kantenstufe_zusatzanteil.py (Zusatzquote, eingefrorener alter Rang), tools/test_kantenstufe_kreis.py (Kamerawahl gegen Messkoerper).
Vorlaeufer: keiner.
"""
import sys, os, re, time
import numpy as np, trimesh
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import kantenstufe as KS
from test_kantenstufe_zusatzanteil import waehlen_alt, blick
F_ = 0


def pruef(ok, t):
    global F_
    print(("  ok     " if ok else "  FEHLER ") + t, flush=True); F_ += not ok


def kam(C, Z, f=3000.0):
    R, t = blick(np.asarray(C, float), np.asarray(Z, float)); C = np.asarray(C, float)
    return dict(Rn=R.tolist(), tn=t.tolist(), C=C.tolist(), f=f, cx=2000.0, cy=1500.0, W=4000, H=3000, modell="SIMPLE_RADIAL", params=[f, 2000.0, 1500.0, 0.0])


def main():
    box = trimesh.creation.box((10, 8, 10)); box.apply_translation([0, 0, 5])          # Vorderwand y = -4, Rueckwand y = +4
    V, N, geschl = KS.messkoerper_stichprobe(box)
    pruef(geschl and np.allclose(np.abs(N).sum(1), 1), f"Stichprobe {len(V)} Punkte mit Normalen, geschlossen={geschl}")
    U = kam([0, -40, 1.6], [0, 0, 5])
    ab, pxm, nv, M = KS.wand_kennwerte(U, V, N, maske=True)
    hinten = np.abs(V[:, 1] - 4) < 1e-6; vorne = np.abs(V[:, 1] + 4) < 1e-6
    sicht_alt = KS.sicht_abstand(U, V, V.mean(0))[0]
    pruef(M[hinten].sum() == 0 and M[vorne].mean() > 0.95, f"A Rueckwand gezaehlt {int(M[hinten].sum())} (soll 0), Vorderwand {M[vorne].mean():.2f}; alter Sichtanteil {sicht_alt:.2f}")
    pruef(abs(ab - vorne.mean()) < 0.03 and sicht_alt > 0.9, f"A Abdeckung {ab:.3f} ~ Flaechenanteil Vorderwand {vorne.mean():.3f}")
    turm = trimesh.creation.box((10, 8, 20)); turm.apply_translation([0, 0, 10])
    vorbau = trimesh.creation.box((10, 4, 6)); vorbau.apply_translation([0, -6, 3])      # vor der Turm-Vorderwand (y = -4), 6 m hoch
    S2 = trimesh.util.concatenate([turm, vorbau]); V2, N2, _ = KS.messkoerper_stichprobe(S2, 8000)
    _, _, _, M2 = KS.wand_kennwerte(kam([0, -40, 1.6], [0, 0, 8]), V2, N2, maske=True)
    tv = (np.abs(V2[:, 1] + 4) < 1e-6) & (np.abs(V2[:, 0]) < 4.5)
    unten = tv & (V2[:, 2] < 5.0); oben = tv & (V2[:, 2] > 7.0)
    pruef(M2[unten].mean() < 0.1 and M2[oben].mean() > 0.9, f"B Turmwand hinter dem Vorbau gezaehlt {M2[unten].mean():.2f} (soll < 0,1), darueber {M2[oben].mean():.2f}")
    K = {f"u{i}.jpg": kam([x, -35 - 2 * i, 1.6], [0, 0, 5]) for i, x in enumerate((-6, -3, 0, 3, 6, -1.5, 1.5))}
    K["nah.jpg"] = kam([0, -16, 1.6], [2, -4, 7], f=7000.0)                              # Nahaufnahme Wandausschnitt (Uhr/Giebel)
    n = len(K)
    alt, _ = waehlen_alt(K, V, n); neu, _, info, kenn = KS.waehlen_wand(K, V, N, n)
    pa = alt.index("nah.jpg") if "nah.jpg" in alt else len(alt); pn = neu.index("nah.jpg")
    pruef(pa >= len(alt) - 1 and pn == 0, f"C Nahaufnahme: alter Rang Platz {pa + 1} von {len(alt)} (Sicht {KS.sicht_abstand(K['nah.jpg'], V, V.mean(0))[0]:.2f}), Rang wand Platz {pn + 1} ({kenn['nah.jpg']})")
    for nn in (3, 8):
        pruef(KS.waehlen(K, V, nn) == waehlen_alt(K, V, nn), f"D Standard waehlen() bitgleich (n={nn})")
    src = open(os.path.join(H, "kantenstufe.py")).read()
    pruef(re.search(r'"--rang", choices=\("sicht", "wand"\), default=os.environ.get\("KANTEN_RANG", "sicht"\)', src) is not None and 'if a.rang == "wand":' in src,
          "D CLI-Standard --rang sicht (alter Weg), Umgebung KANTEN_RANG")
    rng = np.random.default_rng(5); K2 = {}; Q = {}
    for i in range(1300):
        w = rng.uniform(0, 2 * np.pi); r = rng.uniform(12, 70); f = f"k{i:04d}.jpg"
        K2[f] = kam([r * np.cos(w), r * np.sin(w), rng.uniform(1.5, 20)], [rng.uniform(-4, 4), rng.uniform(-3, 3), rng.uniform(2, 9)], rng.choice([3000.0, 6000.0]))
        Q[f] = "zusatz:handy" if i % 5 == 0 else "sfm"
    t0 = time.time(); w2, sek, info2, _ = KS.waehlen_wand(K2, V, N, 80, Q, 0.2); dt = time.time() - t0
    z = sum(KS.ist_zusatz(Q[f]) for f in w2)
    pruef(len(w2) == 80 and len(set(w2)) == 80 and z >= 16 and info2["zusatz_reserviert_gewaehlt"] == 16, f"E Rang wand + Anteil 0,2: {len(w2)} gewaehlt, Zusatz {z} >= 16, Sektoren {len(sek)}")
    pruef(dt < 10, f"E Laufzeit 1300 Kameras x {len(V)} Punkte: {dt:.1f} s (< 10 s)")
    print("BESTANDEN" if F_ == 0 else f"{F_} FEHLER"); return 1 if F_ else 0


if __name__ == "__main__":
    sys.exit(main())

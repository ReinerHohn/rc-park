#!/usr/bin/env python3
"""test_galerie_knagge_stehend.py - fester Test (11.12.2026, Planschritt P-C Galerie Nord, Finder-Fleck #2 'versetzt' z 10,97-11,77 im Bruestungsband,
Kurzkette kurz_20261211_065609). Bild /media/oem/rcdaten/tmp/galerie_pc_1211/bild_A/vier_eigen__IMG_20261106_113130_brue.jpg (rote Modellkanten aufs Foto):
am Foto 113130 (frontal), 153341 (Seite rechts) und vf_107 (Seite links) STEHEN die Bruestungsknaggen auf der Schwelle - breiter Fuss auf der Schwelle, schmaler
Kopf am Pfosten unter dem Holm ("A"); die Kette baute im Baustein Wand.galerie haengende Dreiecke (oben 0,38 m breit am Holm, unten spitz, 0,42 m hoch = "Y").
Die Kantenmessung der Bruestung (ebenen_masse.bruestung.knaggen) kannte die Richtung laengst (Kopfband: Fuss u 0,79 auf der Schwelle z 10,80, Kopf u 0,34 am
Pfosten) - im Zweig mit Baustein Wand.galerie (galerie_punkte) wurde sie nicht gelesen. Klasse: gemessene Bauart wird vom Baukasten-Zweig ignoriert.
Fix: bauteile.knagge_fuss_aus_kanten (Fussbreite je Pfostenseite = Median ueber die gemessenen Knaggen, Abstand Fuss <-> naechste Pfostenachse; nur wenn
mindestens eine Knagge als Kopfband mit Fuss UNTER dem Kopf gemessen ist = stehend) + Wand.galerie(knagge_fuss=...): Dreieck mit senkrechter Seite am Pfosten
von der Schwelle bis unter den Holm, Fuss auf der Schwelle. Ohne Messung unveraendert (haengend, Baukasten). ROTE PROBE OHNE_KNAGGE_STEHEND=1 = alter Weg.
  1. Realdaten (vorbauten_auto.json kurz_20261211_065609): Fussbreite 0,45 m aus 3 Knaggen (Median), stehend.
  2. Nur Haufen ohne Kopfband (keine Richtung gemessen) -> None (Baukasten bleibt).
  3. Kopfband mit Fuss UEBER dem Kopf (haengend gemessen) -> None.
  4. Geometrie: knapp ueber der Bodenplatte reicht der Koerper bis Pfostenachse +- Fussbreite, knapp unter dem Holm nur bis zur Pfostenflanke (+ Rand).
  5. Ohne knagge_fuss: altes haengendes Dreieck (breit oben) - Standard schwab_v3 unveraendert.
  6. ROTE PROBE OHNE_KNAGGE_STEHEND=1: knagge_fuss_aus_kanten liefert None.
< 5 s, CPU."""
import os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import numpy as np
import bauteile as B

F = []
def pruef(ok, t):
    print(("  ok     " if ok else "  FEHLER ") + t)
    if not ok: F.append(t)

# Realdaten kurz_20261211_065609 audit/vorbauten_auto.json f00 gruppe 0 kanten_mass.bruestung.knaggen + Pfosten (Baustein-Zweig: Kanten/Silhouette + Holm-Mehrheit)
KN = [dict(u0=-3.62, u1=-2.52, punkte=441), dict(art="kopfband", u_fuss=0.79, u_kopf=0.34, z_fuss=10.8, z_kopf=11.52, u0=0.34, u1=0.79, winkel_grad=57.3, punkte=1170),
      dict(u0=3.78, u1=4.18, punkte=195)]
PF = [-3.54, 0.34, 4.23]

if not hasattr(B, "knagge_fuss_aus_kanten"):
    pruef(False, "bauteile.knagge_fuss_aus_kanten fehlt (Stand vor dem Fix: Wand.galerie baut haengende Knaggen, Kantenmessung ungelesen)")
else:
    r = B.knagge_fuss_aus_kanten(KN, PF)
    pruef(r is not None and abs(r["fuss"] - 0.45) < 0.011 and r["n"] == 3, f"Realdaten: Fussbreite 0,45 m aus 3 Knaggen (ist {r})")
    pruef(B.knagge_fuss_aus_kanten([dict(u0=-3.62, u1=-2.52), dict(u0=3.78, u1=4.18)], PF) is None, "nur Kantenhaufen ohne Kopfband -> keine Richtung -> None")
    pruef(B.knagge_fuss_aus_kanten([dict(KN[1], z_fuss=11.6, z_kopf=10.9)], PF) is None, "Kopfband mit Fuss ueber dem Kopf (haengend) -> None")
    pruef(B.knagge_fuss_aus_kanten(KN, []) is None, "ohne Pfosten -> None")
    W = B.Wand(np.array([0.0, 0.0]), np.array([0.0, 1.0]), aussen=np.array([1.0, 0.0]))
    zb, zh, zd, w, b = 10.65, 11.97, 15.9, 1.0, 0.26
    def breite_bei(g, z, up):
        """u-Ausdehnung der Knagge rechts vom Pfosten (u > up + b/2) in der Hoehe z, Schnitt in der Knaggenebene w - 0.02 + 0.01."""
        me = g.to_mesh(); V = np.asarray(me.vert_properties)[:, :3]; T = np.asarray(me.tri_verts)
        tri = V[T]; zz = tri[:, :, 2]; sel = (zz.min(1) <= z) & (zz.max(1) >= z); P = []
        for t_ in tri[sel]:
            for i, j in ((0, 1), (1, 2), (2, 0)):
                a_, c_ = t_[i], t_[j]
                if (a_[2] - z) * (c_[2] - z) <= 0 and abs(a_[2] - c_[2]) > 1e-9:
                    s_ = (z - a_[2]) / (c_[2] - a_[2]); P.append(a_ + s_ * (c_ - a_))
        P = np.array(P)
        if not len(P): return 0.0
        # Weltkoordinate: Wand o=(0,0), d=(0,1) -> u = y, w = x; Knaggenebene w in [w-0.02, w+0.04], nur rechts vom Pfosten, nicht im Pfosten
        P = P[(P[:, 0] > w - 0.03) & (P[:, 0] < w + 0.05) & (P[:, 1] > up + b / 2 + 0.005) & (P[:, 1] < up + 1.2)]
        return float(P[:, 1].max() - (up + b / 2)) if len(P) else 0.0
    up = 0.34
    g_neu = W.galerie(-3.8, 4.5, zb, zh, zd, w, pfosten=[up], streben=0, b=b, tafeln=False, knaggen=True, w_wand=-0.4, bruestung=False, knagge_dicke=0.07, knagge_fuss=0.45)
    u_unten = breite_bei(g_neu, zb + 0.40, up); u_oben = breite_bei(g_neu, zh - 0.24, up)   # ueber der Bodenplatte (0,35): Schwelle/Boden liegen in der Knaggenebene
    pruef(u_unten > 0.18 and u_unten < 0.30, f"stehend: knapp ueber der Bodenplatte breit (Fuss bis Pfostenachse + 0,45: Flanke + {u_unten:.2f} m, soll ~0,25)")
    pruef(u_oben < 0.1, f"stehend: knapp unter dem Holm schmal (Flanke + {u_oben:.2f} m)")
    g_alt = W.galerie(-3.8, 4.5, zb, zh, zd, w, pfosten=[up], streben=0, b=b, tafeln=False, knaggen=True, w_wand=-0.4, bruestung=False, knagge_dicke=0.07)
    a_unten = breite_bei(g_alt, zh - 0.58, up); a_oben = breite_bei(g_alt, zh - 0.24, up)
    pruef(a_oben > 0.3 and a_unten < a_oben, f"ohne knagge_fuss: altes haengendes Dreieck, oben breit ({a_oben:.2f}) unten schmal ({a_unten:.2f}) - schwab_v3 unveraendert")
    os.environ["OHNE_KNAGGE_STEHEND"] = "1"
    pruef(B.knagge_fuss_aus_kanten(KN, PF) is None, "ROTE PROBE OHNE_KNAGGE_STEHEND=1: alter Weg (keine Fussbreite, haengende Knaggen)")
    del os.environ["OHNE_KNAGGE_STEHEND"]

print("FEHLER: %d" % len(F) if F else "ALLES OK")
sys.exit(1 if F else 0)

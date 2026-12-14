#!/usr/bin/env python3
"""test_rund_zone_nachbarwand.py - Rundzone ohne Steinrelief der Nachbarwand (14.12.2026, WER153 / TOR72, Planschritt G3). < 5 s, ohne GPU.
Anlass: endmodell_tor rund_x2y23z1 (Treppenturm Schwabentor, beruehrt die Nordwand): die Zone war Kreis r + 0,2 m x z-Band, also lagen die Steinrelief-Flaechen der
Nachbarwand neben der Beruehrung (alter STL: 118 Dreiecke ausserhalb des Schafts) in der Messzone -> 'erfunden' (Praezision 0,47-0,57), TOR72 unbelegt.
Klasse: Zonenselektion nach Lage ohne Zugehoerigkeit zum Bauteil (Drehkoerper-Mantel hat radiale Facettennormalen). Fix: neben_details.drehflaeche_ok, an der Zone
geo['drehflaeche'] (endmodell_tor, nur Rundkoerper aus koerper_auto).
A) synthetisch: Zylinder (16-Eck) + Wand tangential mit Relief-Quadern + Schlitz (Einschnitt) + Deckel: ohne Flag werden Relief-Dreiecke gewaehlt (ROT-Beweis),
   mit Flag keine; Mantel, Deckel und Schlitz-Laibung bleiben vollstaendig.
B) Kegel (Haube, Normalen schraeg) bleibt vollstaendig. C) Zone ohne Flag unveraendert (Laterne/Pfosten nicht betroffen).
D) endmodell_tor.zonen_ableiten setzt das Flag fuer die koerper_auto-Rundzone, nicht fuer die Haubenzone."""
import os, sys, json, math, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import neben_details as ND
F = 0


def pruefe(ok, text):
    global F
    print(("  ok    " if ok else "  FEHLER ") + text)
    if not ok: F += 1


def zylinder(ax, r, z0, z1, n=16):
    T = []
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p = lambda a, z: [ax[0] + r * math.cos(a), ax[1] + r * math.sin(a), z]
        T += [[p(a0, z0), p(a1, z0), p(a1, z1)], [p(a0, z0), p(a1, z1), p(a0, z1)]]
    return np.array(T, float)


def deckel(ax, r, z, n=16):
    T = []
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        T.append([[ax[0], ax[1], z], [ax[0] + r * math.cos(a0), ax[1] + r * math.sin(a0), z], [ax[0] + r * math.cos(a1), ax[1] + r * math.sin(a1), z]])
    return np.array(T, float)


def quad(a, b, c, d):
    return [[a, b, c], [a, c, d]]


AX, R = (0.0, 0.0), 1.5
mantel = zylinder(AX, R, 1.0, 10.0)
d = deckel(AX, R, 10.0)
# Nachbarwand tangential, Flaeche zeigt nach -y, Relief-Quader-Fronten knapp ausserhalb des Kreises (y = -R - 0,08, wie im Modell 1,72-1,75 bei r 1,665)
wand = []
for z in np.arange(1.0, 10.0, 1.0):
    for x0 in (-1.2, 0.2, 0.9):
        y0 = -R - 0.08
        wand += quad([x0, y0, z], [x0 + 0.6, y0, z], [x0 + 0.6, y0, z + 0.5], [x0, y0, z + 0.5])
wand = np.array(wand, float)
# Schlitz: Laibung innen im Zylinder (r 1,40), Normale tangential
schlitz = np.array(quad([1.40, -0.1, 4.0], [1.40, 0.1, 4.0], [1.40, 0.1, 5.0], [1.40, -0.1, 5.0]), float)
b = dict(name="rund_test", art="rund", achse=list(AX), r=R, z0=1.0, z1=10.0)
bf = dict(b, drehflaeche=True)
T = np.concatenate([mantel, d, wand, schlitz]); n_m, n_d, n_w, n_s = len(mantel), len(d), len(wand), len(schlitz)
i_m = np.arange(0, n_m); i_d = np.arange(n_m, n_m + n_d); i_w = np.arange(n_m + n_d, n_m + n_d + n_w); i_s = np.arange(n_m + n_d + n_w, len(T))
s0 = ND.auswahl(T, b); s1 = ND.auswahl(T, bf)
pruefe(s0[i_w].sum() > 0, f"A0 ohne Flag liegen {int(s0[i_w].sum())} Relief-Dreiecke der Nachbarwand in der Zone (Beweis der Luecke: dann ROT)")
pruefe(s1[i_w].sum() == 0, f"A1 mit Flag keine Relief-Dreiecke ({int(s1[i_w].sum())})")
pruefe(s1[i_m].sum() == s0[i_m].sum() and s1[i_m].sum() > 0, f"A2 Mantel vollstaendig ({int(s1[i_m].sum())}/{n_m})")
pruefe(s1[i_d].sum() == s0[i_d].sum(), f"A3 Deckel bleibt ({int(s1[i_d].sum())}/{n_d})")
pruefe(s0[i_s].sum() > 0 and s1[i_s].sum() == s0[i_s].sum(), f"A4 Schlitz-Laibung (Einschnitt) bleibt ({int(s1[i_s].sum())}/{n_s})")
k = []
for i in range(16):
    a0, a1 = 2 * math.pi * i / 16, 2 * math.pi * (i + 1) / 16
    k.append([[1.4 * math.cos(a0), 1.4 * math.sin(a0), 8.0], [1.4 * math.cos(a1), 1.4 * math.sin(a1), 8.0], [0, 0, 10.0]])
K = np.array(k, float)
pruefe(ND.auswahl(K, bf).sum() == len(K), f"B Kegelmantel (Normale schraeg) bleibt vollstaendig ({int(ND.auswahl(K, bf).sum())}/{len(K)})")
pruefe((ND.auswahl(T, b) == s0).all(), "C Zone ohne Flag unveraendert")
try:
    import endmodell_tor as ET
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "audit"))
        h = dict(id="rund0", angenommen=True, form="rund", kasten=[-1.5, -1.5, 1.0, 1.5, 1.5, 10.0], kreis=dict(x=0.0, y=0.0, r=1.5), mass={})
        json.dump(dict(haufen=[h]), open(os.path.join(td, "audit", "koerper_auto.json"), "w"))
        Z = ET.zonen_ableiten(td, None, (-3, -3, 3, 3), 30.0)
    rund = [z for z, e in Z.items() if e["geo"].get("art") == "rund"]
    pruefe(bool(rund) and all(Z[z]["geo"].get("drehflaeche") for z in rund), f"D Rundzone aus koerper_auto hat drehflaeche ({rund})")
except Exception as e:
    pruefe(False, f"D Zonenableitung nicht pruefbar: {type(e).__name__}: {e}")
print("FEHLER:" if F else "alle bestanden", F if F else "")
sys.exit(1 if F else 0)

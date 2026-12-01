#!/usr/bin/env python3
"""test_bogensteine.py - Bogenstein-Ring + Rahmenstufe um Torboegen (30.11.2026, V3-Rezept Zone oeffnung_bogen_f00: "Rahmenstufe und Bogensteine fehlen"), < 30 s, CPU.

Befund (/media/oem/rcdaten/tmp/zonen_vb_1130/ringe_f00.jpg, detail_oeffnung_bogen_f00.jpg): Nordtor = glatter Werkstein-Rahmen (0..~0,46 m vom lichten Umriss)
+ Ring rauer Bogensteine mit radialen Fugen (~0,5..0,9 m). Kette 1130: nur Band 0..0,22 m (+0,1 vor), Bogensteine nicht gebaut, keine Rahmenstufe.
  1 MESSEN     synthetisches Wandbild: innerer Rahmenring 0..0,22 (Stossfugen alle 0,5 m), glatter Rahmen 0,22..0,45, Bogensteine 0,45..0,85 (Fugen alle 0,3 m),
               Bruchstein aussen; 6 Einzelfotos (eigenes Rauschen) -> bogen_gewaende.steinring_messen: Ring 0,45..0,85 +- 0,06, >= 5 Fotos einig, gestalt_quelle.
  2 ROT-PROBE  Bruchstein direkt am Rahmen (keine Bogensteine) -> kein Ring (None + Grund).
  3 BAUEN      bauteile.bogensteine_bauen: Rahmen 'stufe' hinter der Oberflaeche, Steinkoepfe vor, Fuge auf Oberflaeche, ausserhalb unveraendert, ein Koerper.
"""
import sys, os, json, numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(HIER), "tools")); sys.path.insert(0, HIER)
import bogen_gewaende as BG
import test_bogen_gewaende as TB

U0, U1, Z0, Z1, C, TOR = TB.U0, TB.U1, TB.Z0, TB.Z1, TB.C, TB.TOR
F = 0


def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F += 1


def bild(mit_steinen, seed=5, rausch=0.0):
    import cv2
    rng = np.random.default_rng(seed); im = TB.bild(False, seed).astype(np.float64)       # Bruchstein + Loch
    H, W = im.shape[:2]
    Q, N, teil = BG.umriss_pfad(TOR); rand = np.ones((H, W), np.uint8); idx = np.zeros((H, W), np.int32)
    for k, q in enumerate(Q):
        i, j = int(round((Z1 - q[1]) / C)), int(round((TOR["u"] + q[0] - U0) / C))
        if 0 <= i < H and 0 <= j < W: rand[i, j] = 0; idx[i, j] = k
    dist, lab = cv2.distanceTransformWithLabels(rand, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    nl = np.zeros(lab.max() + 1, np.int32); nl[lab[rand == 0]] = idx[rand == 0]; s = nl[lab] * 0.01; d = dist * C
    loch = (im.sum(2) < 100)
    r1 = (d <= 0.22) & ~loch; r2 = (d > 0.22) & (d <= 0.45) & ~loch; r3 = (d > 0.45) & (d <= 0.85) & ~loch
    im[r1] = np.array([95, 105, 150]) + rng.normal(0, 3, (int(r1.sum()), 3)); im[r1 & ((s % 0.5) < 0.015)] = [60, 60, 70]
    im[r2] = np.array([95, 105, 150]) + rng.normal(0, 3, (int(r2.sum()), 3))
    if mit_steinen:
        farben = np.array([110, 125, 180]) + rng.normal(0, 14, (400, 3)); st = (s / 0.3).astype(int) % 400
        im[r3] = farben[st[r3]] + rng.normal(0, 4, (int(r3.sum()), 3)); im[r3 & (((s % 0.3) < 0.015) | (d > 0.835))] = [150, 160, 170]
    im += np.random.default_rng(seed + 100).normal(0, rausch, im.shape) if rausch else 0
    return np.clip(im, 0, 255).astype(np.uint8)


def teil_messen():
    print("1 Messen: Bogensteinring 0,45..0,85 aus 6 Einzelfotos")
    rast = dict(u0=U0, z1=Z1, zelle=C); ref = bild(True)
    G = dict(aussen=0.22, innen=0.0)
    einz = [(f"foto{i}", bild(True, 5, rausch=4.0 + i)) for i in range(6)]
    E, ber = BG.steinring_messen(ref, einz, rast, TOR, G)
    pruef(E is not None, f"Ring gemessen ({ber.get('fehler', '') or ber.get('fotos_einig')})")
    if E:
        pruef(abs(E["innen"] - 0.45) <= 0.06 and abs(E["aussen"] - 0.85) <= 0.06, f"Ring {E['innen']:.2f}..{E['aussen']:.2f} (soll 0,45..0,85 +- 0,06)")
        pruef(E["fotos"] >= BG.STEIN_MEHRHEIT, f"{E['fotos']} Fotos einig (>= {BG.STEIN_MEHRHEIT})")
        import gestalt_quelle as GQ
        pruef(GQ.gueltig(E["gestalt_quelle"])[0], f"gestalt_quelle gueltig ({GQ.gueltig(E['gestalt_quelle'])[1]})")
        pruef("ANNAHME" in E["stufe_quelle"], "ohne Tiefe je Zelle: Rahmenstufe als ANNAHME benannt")
    E2, b2 = BG.steinring_messen(ref, einz[:3], rast, TOR, G)
    pruef(E2 is None and "fehler" in b2, f"nur 3 Fotos -> nicht gebaut ({b2.get('fehler', '')[:60]})")
    return E


def teil_rot():
    print("2 Rot-Probe: Bruchstein direkt am Rahmen")
    rast = dict(u0=U0, z1=Z1, zelle=C); ref = bild(False)
    einz = [(f"foto{i}", bild(False, 5, rausch=4.0 + i)) for i in range(6)]
    E, ber = BG.steinring_messen(ref, einz, rast, TOR, dict(aussen=0.22, innen=0.0))
    pruef(E is None, f"kein Steinring erfunden ({ber.get('fehler', '') or ber.get('wandbild')})"[:160])


def teil_bauen(E):
    print("3 Bauen: bauteile.bogensteine_bauen")
    import bauteile as B
    o = np.array([0.0, 0.0]); W = B.Wand(o, o + np.array([1.0, 0.0]), aussen=o + np.array([0.0, -1.0])); s_ = -1.0 if W.spiegel else 1.0
    k = W.kasten(-5, 5, 0, 9, -2.0, 0.0) + W.kasten(-5, 5, 0, 9, -0.1, 0.1)
    k = k - W.prisma(B.bogen_querschnitt(TOR["form"], TOR["breite"], TOR["kaempfer"], TOR["scheitel"], -0.5), u=0.0, w0=-2.5, w1=0.5)
    v0 = k.volume(); n0 = len(k.decompose())
    dm = float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
    BS = dict(E or dict(innen=0.45, aussen=0.85), stufe=0.05, vorsprung=0.0, fugen=[dict(q=[0.0, TOR["scheitel"]], n=[0.0, 1.0], fotos=5, s=1.0)],
              gestalt_quelle=dict(id="fm:test", werkzeug="bogen_gewaende", art="foto", n_fotos=6))
    k2, bel = B.bogensteine_bauen(k, W, s_, TOR, BS, dm, T_=2.0)
    pruef(isinstance(bel, dict) and len(k2.decompose()) == n0, f"gebaut, ein Koerper ({bel if isinstance(bel, str) else 'Beleg'})")
    st = max(0.05, dm); vv = dm; ri, ra = BS["innen"], BS["aussen"]
    pk = [(TOR["breite"] / 2 + 0.5 * ri, 2.0), (0.0, TOR["scheitel"] + 0.5 * (ri + ra)), (TOR["breite"] / 2 * 0.0 + 0.4, TOR["scheitel"] + 0.5 * (ri + ra) - 0.05), (TOR["breite"] / 2 + ra + 0.4, 2.0),
          ((TOR["breite"] / 2 + 0.5 * (ri + ra)), TOR["kaempfer"] - 1.0)]
    w = B._oberflaeche_w(k2, W, [(s_ * u, z) for u, z in pk])
    pruef(w[0] is not None and abs(w[0] - (0.1 - st)) < 0.01, f"Rahmen (Pfosten) {st:.3f} m hinter der Oberflaeche (w {w[0]}, soll {0.1 - st:.3f})")
    pruef(w[1] is not None and abs(w[1] - 0.1) < 0.01, f"gemessene Fuge im Scheitel auf Oberflaeche (w {w[1]})")
    pruef(w[2] is not None and abs(w[2] - (0.1 + vv)) < 0.01, f"Bogenstein neben der Fuge {vv:.3f} vor (w {w[2]})")
    pruef(w[3] is not None and abs(w[3] - 0.1) < 0.01, f"ausserhalb unveraendert (w {w[3]})")
    pruef(w[4] is not None and abs(w[4] - 0.1) < 0.01, f"unter dem Kaempfer keine Bogensteine (w {w[4]})")
    pruef(isinstance(bel, dict) and bel.get("gestalt_quelle"), "Beleg traegt gestalt_quelle")


def main():
    os.environ.setdefault("MINMM", "0.8"); os.environ.setdefault("SCALE", "87")
    if not hasattr(BG, "steinring_messen"): print("FEHLER bogen_gewaende.steinring_messen fehlt (Bogensteine werden nicht gemessen)"); return 1
    E = teil_messen(); teil_rot(); teil_bauen(E)
    print("FEHLER gesamt:", F)
    return 1 if F else 0


if __name__ == "__main__": sys.exit(main())

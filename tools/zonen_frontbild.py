#!/usr/bin/env python3
"""zonen_frontbild.py - FRONTANSICHT + Ecken/m je Bauteilzone aus einem Modell-STL (02.12.2026, KET51 Oeffnungen zackig).
WARUM: Das Detailbild (neben_details) zeigt das Bauteil aus einer Fotokamera; ob ein Gewaende ZACKIG ist (Spitzen ueber den Rand, ausgefranste Kante),
sieht man frontal im Fassadenrahmen am besten - und vorher/nachher am GLEICHEN Rahmen. Zahl dazu: stufigkeit_tor.messen (Ecken/m, stufig_anteil).
Verwandt: tools/stufigkeit_tor.py (Messung, Kachelurteil; Bild nur fuer rote Zonen), tools/bestand_tor.zonen_einfrieren (Zonen aus neben_details.json),
tools/konvergenz.teile_schreiben (Ausschnitt). Vorlaeufer: stufigkeit_tor.bild (nur rote Zonen, keine Gegenueberstellung).

  zonen_frontbild.py <objekt-ordner> <stl> --aus DIR [--zonen fenster_f03,fenster_f01,...] [--daten D] [--titel T]
-> DIR/<zone>.png (Frontansicht, Schattierung nach Normalen, Zonenrahmen gestrichelt) + DIR/zonen_frontbild.json (ecken_je_m, dreiecke je Zone).
Nur Bericht/Bild, kein Tor (rc 0 = Bilder geschrieben, rc 3 = keine Zone).
"""
import os, sys, json, argparse
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)


def front(T, g):
    """Dreiecke (n, 3, 3) in Metern -> (u, z, w) im Fassadenrahmen der Zone."""
    o, d, n = (np.asarray(g[k], float) for k in ("o", "d", "n"))
    rel = T[..., :2] - o
    return rel @ d[:2], T[..., 2], rel @ n[:2]


def bild(T, g, pfad, titel=""):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection
    u, z, w = front(T, g)
    N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    nn = np.asarray(g["n"], float); licht = np.array([0.35 * nn[0] - 0.4 * nn[1], 0.35 * nn[1] + 0.4 * nn[0], 0.55]) + np.r_[nn[:2], 0.0]
    licht /= np.linalg.norm(licht); hell = np.clip(np.abs(N @ licht), 0.15, 1.0)
    vorne = (N[:, :2] @ nn[:2]) > -0.05                                          # Rueckseiten weg
    reihen = np.argsort(w.mean(1))                                              # Maler: hinten zuerst
    reihen = reihen[vorne[reihen]]
    P = np.stack([u, z], -1)[reihen]
    A = 0.5 * np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
    wm = w.mean(1); fr = (N[:, :2] @ nn[:2]) > 0.9
    wref = float(np.average(wm[fr], weights=A[fr])) if fr.any() else 0.0      # Wandebene der Zone (flaechengewichtet, nur frontale Flaechen)
    farbe = plt.cm.coolwarm(np.clip((wm[reihen] - wref) / 0.30 + 0.5, 0, 1))  # Tiefe gegen die Wand: blau = dahinter (Loch), rot = davor (Gewaende); +-0,15 m
    farbe[:, :3] *= (hell[reihen] * 0.5 + 0.5)[:, None]
    fig, ax = plt.subplots(figsize=(5, 5), dpi=130)
    ax.add_collection(PolyCollection(P, facecolors=farbe, edgecolors="k", linewidths=0.05))
    ax.plot([g["u0"], g["u1"], g["u1"], g["u0"], g["u0"]], [g["z0"], g["z0"], g["z1"], g["z1"], g["z0"]], "r--", lw=0.7)
    du, dz = 0.25 * (g["u1"] - g["u0"]) + 0.2, 0.25 * (g["z1"] - g["z0"]) + 0.2
    ax.set_xlim(g["u0"] - du, g["u1"] + du); ax.set_ylim(g["z0"] - dz, g["z1"] + dz); ax.set_aspect("equal")
    ax.set_title(titel, fontsize=7); ax.set_xlabel("u [m]"); ax.set_ylabel("z [m]")
    fig.tight_layout(); fig.savefig(pfad); plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("objekt"); ap.add_argument("stl"); ap.add_argument("--aus", required=True)
    ap.add_argument("--zonen", default=""); ap.add_argument("--daten", default=None); ap.add_argument("--titel", default="")
    a = ap.parse_args(argv)
    import bestand_tor as BT, neben_details as ND, stufigkeit_tor as ST
    obj = json.load(open(os.path.join(a.objekt, "objekt.json")))
    Z = BT.zonen_einfrieren(a.objekt, a.daten or os.path.join("/media/oem/scan/rc-park_daten", os.path.basename(os.path.normpath(a.objekt))), 8)
    nur = [x for x in a.zonen.split(",") if x]
    if nur: Z = {k: v for k, v in Z.items() if k in nur}
    Z = {k: v for k, v in Z.items() if v["geo"].get("art") == "fassade"}
    if not Z: print("keine Zone"); return 3
    os.makedirs(a.aus, exist_ok=True)
    fk = float(obj.get("stl_massstab", 87)) / 1000.0 if obj.get("stl_einheit_mm", True) else 1.0
    T = ND.stl_laden(a.stl, fk); erg = {}
    for nm, e in sorted(Z.items()):
        g = dict(e["geo"], name=nm); kmin, kmax = __import__("konvergenz").bauteil_kasten(g, rand=0.3)
        sel = ND.auswahl(T, g)
        lo_, hi_ = T.min(1), T.max(1); im = (hi_ >= kmin).all(1) & (lo_ <= kmax).all(1)
        Tz = T[im]
        if not len(Tz): continue
        m = __import__("trimesh").Trimesh(vertices=T[sel].reshape(-1, 3), faces=np.arange(3 * int(sel.sum())).reshape(-1, 3), process=True) if sel.any() else None
        ms = ST.messen(m, 0.5 * ST.D_MIN_H0_MM * 87 / 1000.0, g) if m is not None and len(m.faces) else {}
        erg[nm] = dict(dreiecke=int(sel.sum()), ecken_je_m=ms.get("ecken_je_m"), stufig=ms.get("stufig_anteil"), kanten_m=ms.get("kanten_m"))
        bild(Tz, g, os.path.join(a.aus, nm + ".png"), f"{a.titel} {nm}: Ecken/m {ms.get('ecken_je_m')}, Dreiecke {int(sel.sum())}")
        print(nm, erg[nm])
    json.dump(dict(stl=a.stl, zonen=erg), open(os.path.join(a.aus, "zonen_frontbild.json"), "w"), indent=1)
    return 0


if __name__ == "__main__": sys.exit(main())

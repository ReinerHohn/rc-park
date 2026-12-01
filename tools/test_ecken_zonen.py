#!/usr/bin/env python3
"""test_ecken_zonen.py - bestand_tor.ecken_zonen (29.11.2026, Grundkoerper aus Fotokanten R3): Gebaeudeecke als eigene Foto-Zone, < 5 s, nur CPU.

Befund: der Grundkoerper (Wandebenen/Ecken aus Fotokanten) wurde nur INDIREKT ueber Teile auf der Wand beurteilt (Gesims, Fenster); eine eigene Zone fehlte.
Szene: Ecke der Waende fa (n = -y) und fb (n = +x) bei Foto-Ecke (0, 0), LoD2-Ecke (0,4, -0,3); Wandhoehe aus Fotos 20 m. Kameras (K-Dateien wie messprotokoll):
  k1..k3 schraeg vor beiden Waenden (sehen die Ecke), k4 nur vor fa, k5 hinter dem Gebaeude, k6 schaut weg.
Pruefungen: (1) Zone ecke_fa_fb, Kasten im Rahmen von fa enthaelt Foto- UND LoD2-Ecke, z 0,5..19,5; (2) Fotos: k1..k3 zuerst (beide Waende), dann k4, nie k5/k6;
ROT: (3) nur 2 sehende Fotos -> keine Zone + Meldung; (4) ohne grundkoerper_fotokanten.json -> keine Zone + Meldung.
"""
import sys, os, json, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from pfade import temp_ordner
import bestand_tor as BT
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


def rvec(R):
    th = np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))
    if th < 1e-9: return [0.0, 0.0, 0.0]
    w = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) / (2 * np.sin(th)); return list(w * th)


def kamera(C, Z):
    C = np.array(C, float); z = np.array(Z, float) - C; z /= np.linalg.norm(z); x = np.cross(z, [0, 0, 1.0]); x /= np.linalg.norm(x); y = np.cross(z, x)
    R = np.stack([x, y, z]); return dict(rvec=rvec(R), t=list(-R @ C), f_px=1500.0, cx=1000.0, cy=750.0, bild=[2000, 1500], standort_xyz=list(C))


def szene(d, kams, mit_gk=True):
    od = os.path.join(d, "modelle", "obj"); os.makedirs(os.path.join(od, "messprotokoll"), exist_ok=True); os.makedirs(os.path.join(od, "audit"), exist_ok=True)
    da = os.path.join(d, "daten"); os.makedirs(os.path.join(da, "fassade"), exist_ok=True)
    json.dump(dict(fassaden=[dict(id="fa", o=[5.0, 0.0], d=[-1.0, 0.0], n=[0.0, -1.0], fotos={k: dict(zellen=10) for k in kams}),
                             dict(id="fb", o=[0.0, 5.0], d=[0.0, -1.0], n=[1.0, 0.0], fotos={})]), open(os.path.join(da, "fassade", "fassaden.json"), "w"))
    for k, (C, Z) in kams.items(): json.dump(dict(foto=k, kamera=kamera(C, Z)), open(os.path.join(od, "messprotokoll", f"K-{k}.json"), "w"))
    gp = os.path.join(od, "audit", "grundkoerper_fotokanten.json")
    if mit_gk: json.dump(dict(waende=[dict(fassade="fa", hoehe=dict(z_wand_foto=20.0)), dict(fassade="fb", hoehe=dict(z_wand_foto=21.0))],
                              ecken=[dict(ecke="fa/fb", waende=["fa", "fb"], foto_uv=[0.0, 0.0], lod2_uv=[0.4, -0.3])]), open(gp, "w"))
    elif os.path.exists(gp): os.remove(gp)
    return od, da


def main():
    d = temp_ordner("test_ecken_zonen_")
    K = {"k1": ((8, -8, 1.6), (0, 0, 10)), "k2": ((12, -6, 1.6), (0, 0, 10)), "k3": ((6, -12, 1.6), (0, 0, 10)), "k4": ((-3, -15, 1.6), (0, 0, 10)),
         "k5": ((-8, 8, 1.6), (0, 0, 10)), "k6": ((8, -8, 1.6), (20, -20, 10))}
    od, da = szene(d, K); E, m = BT.ecken_zonen(od, da)
    e = E.get("ecke_fa_fb"); g = (e or {}).get("geo") or {}
    if e:
        o = np.array(g["o"]); dd = np.array(g["d"]); nn = np.array(g["n"])
        drin = all(g["u0"] <= (np.array(p) - o) @ dd <= g["u1"] and g["w0"] <= (np.array(p) - o) @ nn <= g["w1"] for p in ([0, 0], [0.4, -0.3]))
    else: drin = False
    pruef(e is not None and drin and abs(g["z0"] - 0.5) < 1e-9 and abs(g["z1"] - 19.5) < 1e-9, f"(1) Zone ecke_fa_fb, Kasten enthaelt Foto- und LoD2-Ecke, z {g.get('z0')}..{g.get('z1')} ({m})")
    ff = (e or {}).get("fotos") or []
    pruef(sorted(ff[:3]) == ["k1", "k2", "k3"] and ff[3:] == ["k4"] and (e or {}).get("ecke", {}).get("fotos_beide_waende") == 3, f"(2) Fotos {ff} (k1-k3 beide Waende, dann k4, ohne k5/k6)")
    K2 = {k: K[k] for k in ("k1", "k2", "k5", "k6")}
    od2, da2 = szene(temp_ordner("test_ecken_zonen2_"), K2); E2, m2 = BT.ecken_zonen(od2, da2)
    pruef(not E2 and any("nur 2 Fotos" in x for x in m2), f"ROT (3) nur 2 sehende Fotos -> keine Zone: {m2}")
    od3, da3 = szene(temp_ordner("test_ecken_zonen3_"), K, mit_gk=False); E3, m3 = BT.ecken_zonen(od3, da3)
    pruef(not E3 and any("grundkoerper_fotokanten" in x for x in m3), f"ROT (4) ohne Grundkoerper-Beleg keine Zone: {m3}")
    print("ERGEBNIS:", "OK" if F == 0 else f"{F} FEHLER"); sys.exit(1 if F else 0)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""test_dach_punkte.py - synthetischer Test fuer tools/dach_punkte.py + bauteile.zeltdach_aus_punkten (< 5 s, ohne Daten).
Zeltdach mit konkavem Knick (Aufschiebling) + Turm darunter, 16 Kameras ringsum, Himmelsmasken gerendert. Die Vorlage ist absichtlich falsch
(Traufe +1,2 m wie die Sichthuelle Schwabentor-1122, Ecken 0,6 m daneben). Erwartet: Traufecken auf 5 cm, Knick s/z zurueck, Modell 'ein_knick',
Ueberstand aus den Wandkanten. ROT: Huellen-/gehobenes Dach 1,25 m ueber dem Laser -> laser_tor rot; wahres Dach gruen. Bauteil: nur bei 'gewaehlt' gebaut, Guard.
06.12.2026 Paket A3: blick_abhaengigkeit (Konturende flach/steil) + traufecken_ebene (Verwindung unter der Blickabhaengigkeit -> Ausgleichsebene; ROT echte Verwindung bleibt)."""
import os, sys, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dach_punkte as DP

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text)
    if not ok: F.append(text)

H, Wd = 6.0, 5.2                              # Traufe halb, Wand halb (Ueberstand 0,8)
ZT, KN_S, KN_Z, S_TOP, Z_TOP = 30.0, 0.6, 32.5, 0.25, 37.0
ECK = [np.array([sx * H, sy * H, ZT]) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
WAHR = DP.ringe(ECK, (0.0, 0.0), [(1.0, ZT), (KN_S, KN_Z), (S_TOP, Z_TOP)])
WAND = [[[sx * Wd, sy * Wd, z] for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z in (0.0, ZT - 0.3)]


def kamera(az, dist=34.0, h=1.7, f=1100.0, W=1600, Hh=1200):
    C = np.array([dist * np.cos(az), dist * np.sin(az), h]); z = np.array([0, 0, 27.0]) - C; z /= np.linalg.norm(z)
    x = np.cross(z, [0, 0, 1.0]); x /= np.linalg.norm(x); y = np.cross(z, x); R = np.stack([x, y, z]); t = -R @ C
    return dict(name=f"k{int(np.degrees(az)):03d}", R=R, t=t, f=f, cx=W / 2, cy=Hh / 2, k1=0.0, W0=W, H0=Hh, C=C)


def maske(k, ringe_, wand):
    m = np.full((k["H0"], k["W0"]), 255, np.uint8)
    for a, b in list(zip(ringe_[:-1], ringe_[1:])) + [tuple(wand)]:
        u, v, z = DP.proj(np.vstack([a, b]), k, 1.0); cv2.fillConvexPoly(m, cv2.convexHull(np.stack([u, v], 1).round().astype(np.int32)), 0)
    return m


def main():
    from pfade import temp_ordner
    tmp = temp_ordner("test_dach_punkte_")
    try:
        kams = []
        for i in range(16):
            k = kamera(np.radians(10 + i * 22.5)); p = os.path.join(tmp, f"umriss_{k['name']}.png"); cv2.imwrite(p, maske(k, WAHR, WAND)); k["maske"] = p; kams.append(k)
        V = dict(o=np.zeros(2), d=np.array([1.0, 0]), n=np.array([0, 1.0]), ecken=[e + np.array([0.6 * np.sign(e[0]), -0.4 * np.sign(e[1]), 1.2]) for e in ECK], z_traufe=ZT + 1.2, z_oben=Z_TOP + 1.5)
        erg, kk = DP.messen(kams, V, dict(spitze_foto=dict(krempe_halb=0.0)), log=lambda *a: None)
        pruef(erg.get("gueltig"), f"Messung gueltig ({erg.get('grund')})")
        if not erg.get("gueltig"): return 1
        fe = [float(np.linalg.norm(np.array(e["P"]) - w)) for e, w in zip(erg["ecken"], ECK)]; print("Eckfehler", [np.round(np.array(e["P"]) - w, 3).tolist() for e, w in zip(erg["ecken"], ECK)])
        pruef(max(fe) < 0.05, f"4 Traufecken trianguliert auf {max(fe):.3f} m (Vorlage 1,2 m zu hoch), Fotos je Ecke {[len(e['fotos']) for e in erg['ecken']]}")
        pruef(all(len(e["fotos"]) >= 3 for e in erg["ecken"]), "jede Ecke aus >= 3 Fotos")
        p = erg["profil"]; kn = p["knoten"]
        pruef(p["modell"] == "ein_knick", f"Profil mit konkavem Knick erkannt ({p['modell']}, Rest {p['rest_m']})")
        k1 = min(kn[1:-1], key=lambda q: abs(q[0] - KN_S)) if len(kn) > 2 else (0, 0)
        pruef(abs(k1[0] - KN_S) <= 0.05 and abs(k1[1] - KN_Z) <= 0.15, f"Knick s {k1[0]} (wahr {KN_S}), z {k1[1]} (wahr {KN_Z})")
        zo = np.interp(S_TOP, [q[0] for q in kn[::-1]], [q[1] for q in kn[::-1]])
        pruef(abs(zo - Z_TOP) <= 0.2, f"oberes Ende z {zo:.2f} (wahr {Z_TOP})")
        ue = list(erg["ueberstand_m"].values())
        pruef(len(ue) == 4 and max(abs(u - (H - Wd)) for u in ue) <= 0.1, f"Ueberstand je Seite {erg['ueberstand_m']} (wahr {H - Wd:.2f})")
        # Laser nur Hoehe: wahres Dach gruen, Huellen-/gehobenes Dach ROT
        import rahmen_absolut as RA                      # TOR80: Dach im Kamerarahmen, Laser absolut -> Laser = wahres Dach x k (Register)
        BZ = RA.bezug(None, "test_dach_punkte"); WA = RA.punkte_absolut(WAHR, BZ, mitte=(0.0, 0.0)).tolist()
        lp = [(x, y, DP.dach_hoehe(WA, x, y)) for x in np.arange(-6.5, 6.6, 1.0) for y in np.arange(-6.5, 6.6, 1.0)]
        lp = [q for q in lp if q[2] is not None]
        gut = DP.laser_tor(erg["ringe"], lp, bezug=BZ); hoch = DP.laser_tor([[[x, y, z + 1.25] for x, y, z in r] for r in WAHR], lp, bezug=BZ)
        pruef(not gut["rot"] and abs(gut["median_m"]) < 0.15, f"Punktedach am Laser: {gut}")
        pruef(hoch["rot"], f"ROT-Probe: Dach 1,25 m ueber dem Laser -> rot ({hoch})")
        # Bauteil: nur gewaehlt bauen, Guard
        import bauteile as B
        P = [[ZT - 0.6, -5.5, 5.5, -5.5, 5.5, 0, []], [ZT - 0.1, -6.5, 6.5, -6.5, 6.5, 0, []], [ZT + 1, -5, 5, -5, 5, 0, []]]
        D = dict(o=[0, 0], d=[1, 0], n=[0, 1], punkte_foto=dict(erg, gewaehlt=False, wahl_grund="Laser ROT"))
        r0, b0 = B.zeltdach_aus_punkten([list(q) for q in P], D); pruef(r0 is None and b0 and "NICHT gewaehlt" in b0[0]["element"], "nicht gewaehlt -> nicht gebaut, Beleg nennt Grund")
        D["punkte_foto"]["gewaehlt"] = True; r1, b1 = B.zeltdach_aus_punkten([list(q) for q in P], D)
        pruef(r1 is not None and len(r1[1]) == len(erg["ringe"]) + 1 and r1[0] == 0, f"gewaehlt -> Ringe + Anschlussscheibe (ir {r1[0] if r1 else None})")
        PQ = [list(q) for q in P]; B.zeltdach_aus_punkten(PQ, D); pruef(PQ[0][1] >= -6.0 - 1e-6 and PQ[0][2] <= 6.0 + 1e-6, "Scheiben unter der Traufe auf den Traufring begrenzt")
        D["punkte_foto"]["ringe"] = erg["ringe"][::-1]; r2, _ = B.zeltdach_aus_punkten([list(q) for q in P], D); pruef(r2 is None, "Guard: Ringe nicht steigend -> nicht gebaut")
        if r1 is not None:
            from manifold3d import Manifold as M
            k_ = M.hull_points(r1[1][0] + r1[1][1])
            for a, b in zip(r1[1][1:-1], r1[1][2:]): k_ = k_ + M.hull_points(a + b)
            pruef(len(k_.decompose()) == 1 and k_.volume() > 100, f"Vektorkoerper zusammenhaengend, Volumen {k_.volume():.0f} m3")
        # Paket A3 06.12.2026: Traufecken-Schiefe. Konturende blickabhaengig: steile Blicke treffen die Ecke 0,12 m tiefer -> blick_abhaengigkeit ~0,12;
        # Verwindung +-0,085 (Schwabentor 38,05/37,82/37,97/37,86) < Blickabhaengigkeit -> Ecken auf die Ausgleichsebene (Neigung/Mittel bleiben);
        # ROT-Probe: echte Verwindung 0,3 m > Blickabhaengigkeit bleibt.
        Pk = np.array([2.0, 3.0, 30.0]); O_, D_, f_ = [], [], []
        for i in range(12):
            el = np.radians(5 + 6 * i); az = np.radians(30 * i); C = Pk + 40 * np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), -np.sin(el)])
            Z_ = Pk - np.array([0, 0, 0.12 if i >= 6 else 0.0]); d_ = Z_ - C; O_.append(C); D_.append(d_ / np.linalg.norm(d_)); f_.append(f"b{i}")
        ba = DP.blick_abhaengigkeit(Pk - [0, 0, 0.06], O_, D_, [20.0] * 12, (f_, f_))
        pruef(ba is not None and abs(ba - 0.12) < 0.03, f"Blickabhaengigkeit des Konturendes {ba} (wahr 0,12: steile Blicke 0,12 m tiefer)")
        EC4 = [[-8.4, 8.3, 38.05], [-8.9, 21.7, 37.823], [4.1, 22.4, 37.973], [4.5, 8.8, 37.864]]
        z4, i4 = DP.traufecken_ebene(EC4, [0.125, 0.085, 0.136, 0.058])
        pruef(i4["angewandt"] and abs(z4[0] - z4[3]) < 0.05 and abs(np.mean(z4) - np.mean([e[2] for e in EC4])) < 1e-3,
              f"Verwindung {i4['verwindung_m']} < Blickabhaengigkeit {i4['grenze_m']} -> eben: Ost {z4[0]:.3f}/{z4[3]:.3f} (roh 38,05/37,86 = 0,19 schief)")
        EC5 = [[x, y, z + (0.3 if k_ % 2 == 0 else -0.3)] for k_, (x, y, z) in enumerate(EC4)]
        z5, i5 = DP.traufecken_ebene(EC5, [0.125, 0.085, 0.136, 0.058])
        pruef(not i5["angewandt"] and z5 == [e[2] for e in EC5], f"ROT-Probe echte Verwindung 0,3 m >= Blickabhaengigkeit bleibt ({i5['grund'][:60]})")
        pruef(not erg.get("traufecken_ebene", {}).get("angewandt") or max(abs(np.array(e["P"])[2] - ZT) for e in erg["ecken"]) < 0.05, f"synthetisch: Ebene stoert die Ecken nicht ({erg.get('traufecken_ebene')})")
    finally:
        pass
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""test_dach_veto_fototor.py - FOTO-TOR DES DOM1-VETO-ZUGS (tools/dach_veto_fototor.py veto_foto_tor / rahmen_versatz / foto_tor_anwenden / main, bauteile.flaeche_aus_foto), 25.11.2026.

Anlass: Lauf 1122zh (Stand 20261125_202029). Das Knotenveto (knoten_dom1_veto, 99c8f0792) legte den Knick des Foto-Polygonzugs von t 0,36 / z 39,88 (43/59 Grad)
auf t 0,56 / z 40,08 (33/67 Grad): flacher Kragen bis zur halben Dachhoehe, die Fotos zeigen ein steiles gerades Zeltdach mit schmalem Knick. Ursache: Fotozug und
Laser haben DIESELBE Gestalt, der Laser liegt nur ~1,1 m tiefer (Rahmen/Hoehe; Rest nach reinem Hoehenversatz 0,09-0,11 m rms; rohe Wolke so breit wie die Fotos).
Mit Traufring und Fuss aus den Fotos fest erfuellt ein Zug den Hoehenversatz nur durch Umformen. Regel: Laser nur Veto - ein Veto-Zug gilt nur, wenn die Fotos ihn
nicht ablehnen.
Synthetisch (keine Werte eines echten Objekts): Zeltdach mit Knick, 7 Kameras (Masken = gerenderte wahre Gestalt +-1 px), Laser = gleiche Gestalt dz tiefer.
ROTE PROBE (T1): ohne Foto-Tor (Stand 99c8f0792) aendert das Veto die Neigungen um > 4 Grad; mit Foto-Tor bleibt der Fotozug (T2), Befund Hoehenversatz ~dz (T3),
der Generator baut den Fotozug mit Beleg WIDERSPRUCH (T4). GEGENPROBE (T5): zeigen die Fotos die Lasergestalt und ist nur der Fotozug zu breit, besteht das Veto.
"""
import sys, os, math, numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import dachflaeche_aus_umriss as DF, dach_veto_fototor as VF

F_ = 0
A = np.zeros(2); D = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0])
EAVE = (np.zeros(2), np.array([1.0, 0.0]), np.array([0.0, 1.0]), -6.6, 6.6, -6.6, 6.6); FUSS = (A, 0.8, None); ZT, ZF = 37.5, 45.6
UNTER = [np.array([[u, v, z] for u in (-6.6, 6.6) for v in (-6.6, 6.6) for z in (36.5, ZT)]), np.array([[u, v, z] for u in (-6.0, 6.0) for v in (-6.0, 6.0) for z in (0.0, 36.5)])]
KN = [(0.0, ZT), (0.33, 39.4), (1.0, ZF)]                    # wahre Gestalt (Fotozug): Knick an der Traufe, dann steil
DZ = 1.1                                                     # Laser liegt so viel tiefer (Rahmen-/Hoehenfehler, nicht Form)


def pr(ok, txt):
    global F_; F_ += (not ok); print(("OK   " if ok else "FEHL ") + txt)


def kamera(az, dist, h, W=1000, Hh=900, f=1100.0):
    C = np.array([dist * math.cos(math.radians(az)), dist * math.sin(math.radians(az)), h]); Z = np.array([*(A - C[:2]), 41.5 - h]); Z /= np.linalg.norm(Z)
    X = np.cross(Z, [0, 0, 1.0]); X /= np.linalg.norm(X); Y = np.cross(Z, X)
    def proj(P):
        P = np.atleast_2d(P) - C; zc = P @ Z; return np.c_[f * (P @ X) / zc + W / 2, f * (P @ Y) / zc + Hh / 2], zc
    return proj, C, (Hh, W)


KAMS = [(10, 70, 1.5), (60, 55, 8.0), (120, 85, 1.5), (190, 60, 15.0), (240, 75, 2.0), (300, 90, 25.0), (345, 65, 1.6)]


def fotos(knoten, seed=1):
    import cv2
    rng = np.random.default_rng(seed); zs = np.round(np.arange(ZT, ZF + 2.5, DF.SCHRITT), 2); out = []
    for i, (az, dist, h) in enumerate(KAMS):
        proj, C, sh = kamera(az, dist, h)
        M = DF.hypothese_maske(sh, proj, DF.ringe_knoten(EAVE, FUSS, knoten), UNTER + [DF.aufsatz(A, FUSS[1], ZF)]).astype(np.uint8)
        k = rng.integers(0, 3)
        if k == 1: M = cv2.erode(M, np.ones((3, 3), np.uint8))
        elif k == 2: M = cv2.dilate(M, np.ones((3, 3), np.uint8))
        M = M > 0; hz = DF.breite_messen(M, proj, A, zs, C); g, _ = DF.gewinn_aus_foto(hz, proj, A, C, 0.5 * (ZT + ZF))
        out.append((str(i), M, proj, C, hz, g))
    return out


def laser_aus(knoten, dz):
    """Laser = Gestalt des Zugs dz tiefer (Rechteckringe um den Ursprung), Laterne r < 0,7 hoch, Strasse vor der Traufkante."""
    ts = [q[0] for q in knoten]; zk = [q[1] for q in knoten]
    def h(x, y):
        r = np.maximum(np.abs(np.asarray(x, float)), np.abs(np.asarray(y, float))); t = (6.6 - r) / (6.6 - 0.8)
        z = np.interp(t, ts, zk) - dz
        z = np.where(r < 0.7, 49.0, z); return np.where(r > 6.6, 0.5, z)
    return h


def neig(kn): return DF.segment_neigungen(kn, EAVE, FUSS)["-d"]


zs = np.round(np.arange(ZT, ZF + 0.5 + 1e-9, 0.1), 2)
L1 = laser_aus(KN, DZ); iso1 = DF.laser_isolinien(D, L1, zs); FOT = fotos(KN)

# T1 ROTE PROBE: Stand 99c8f0792 (Knotenveto ohne Foto-Tor) formt die Gestalt um
kv, vi = DF.knoten_dom1_veto(KN, EAVE, FUSS, iso1)
dn = max(abs(a - b) for a, b in zip(neig(kv), neig(KN))) if kv and len(kv) == len(KN) else 99.0
pr(kv is not None and dn > 4.0, f"T1 ROT ohne Foto-Tor: Veto formt {KN} (Neigung {neig(KN)}) -> {kv} (Neigung {neig(kv) if kv else None}), Aenderung {dn:.1f} Grad (> 4)")

# T2 Foto-Tor lehnt den Veto-Zug ab -> veto_block: Knoten nicht angewandt
ft = VF.veto_foto_tor(KN, kv, FOT, A, EAVE, FUSS, ZF, UNTER) if kv else {}
FF = dict(gueltig=True, familie="gerade", c=0.0, z_traufe=ZT, z_fuss=ZF, achse=[0, 0], fuss=dict(halb=0.8, theta=None, quelle="t"),
          segmente=dict(gueltig=True, k=2, knoten=[list(q) for q in KN], form="2 gerade Segmente (1 Knick)"))
V = VF.foto_tor_anwenden(DF.veto_block(D, {}, EAVE, FUSS, ZT, FF, hoehe=L1)["dom1_veto"], FF["segmente"], EAVE, FUSS, ZT, ZF, FOT, UNTER); VK = V.get("knoten") or {}
pr(ft.get("abgelehnt") is True and VK.get("angewandt") is False and (VK.get("foto_tor") or {}).get("abgelehnt") and "WIDERSPRUCH" in str(VK.get("grund")),
   f"T2 Foto-Tor lehnt ab: {ft.get('grund')}; veto_block angewandt={VK.get('angewandt')}")

# T3 Befund: Hoehenversatz ~ DZ bei gleicher Gestalt (Rest klein), Hinweis auf Rahmen/Massstab
rv = VK.get("rahmen_versatz") or {}
pr(rv and abs(rv["dz_m"] - DZ) <= 0.15 and rv["rms_m"] <= 0.15 and rv["rms_ohne_m"] > 0.4 and rv["gleiche_gestalt"] and "Rahmen" in rv["text"], f"T3 Rahmenbefund: {rv.get('text')}")

# T4 Generator: bauteile.flaeche_aus_foto baut den FOTOZUG (Ring bei r 4 m wie ohne Laser), Beleg 'DOM1-VETO rot' + Klasse ROT (29.11.: Veto formt nie um, Quelle als Feld)
import bauteile as BT
P = [[37.0, -6.5, 6.5, -6.5, 6.5, 50, []], [ZT, -6.6, 6.6, -6.6, 6.6, 50, []], [40.0, -4, 4, -4, 4, 50, []]]
f1, b1 = BT.flaeche_aus_foto([list(p) for p in P], dict(D, flaeche_foto=dict(FF, dom1_veto=V)))
f0, b0 = BT.flaeche_aus_foto([list(p) for p in P], dict(D, flaeche_foto=dict(FF)))
def z_ring(rs_, r):
    """Flaechenhoehe bei Abstand r (Mitte der Seite -d) aus den gebauten Ringen (Ringe steigen nach innen)."""
    q = sorted((float(-np.min(x[:, 0])), float(x[0, 2])) for x in rs_); return float(np.interp(r, [a for a, _ in q], [b for _, b in q]))
pr(f1 is not None and f0 is not None and "DOM1-VETO rot" in b1[0]["hinweis"] and b1[0].get("klasse") == "ROT" and abs(z_ring(f1[1], 4.0) - z_ring(f0[1], 4.0)) < 0.05,
   f"T4 Generator baut Fotozug: Ring r 4 m z {z_ring(f1[1], 4.0):.2f} (ohne Laser {z_ring(f0[1], 4.0):.2f}), Beleg '...{b1[0]['hinweis'][-170:]}'")

# T5 GEGENPROBE: Fotos zeigen die Lasergestalt (kein Versatz), nur der Fotozug ist zu breit -> Veto besteht das Foto-Tor
KN_breit = [(0.0, ZT), (0.18, 40.3), (1.0, ZF)]
L5 = laser_aus(KN, 0.0); iso5 = DF.laser_isolinien(D, L5, zs)
kv5, _ = DF.knoten_dom1_veto(KN_breit, EAVE, FUSS, iso5)
FF5 = dict(FF, segmente=dict(FF["segmente"], knoten=[list(q) for q in KN_breit]))
V5 = VF.foto_tor_anwenden(DF.veto_block(D, {}, EAVE, FUSS, ZT, FF5, hoehe=L5)["dom1_veto"], FF5["segmente"], EAVE, FUSS, ZT, ZF, FOT, UNTER); VK5 = V5.get("knoten") or {}
pr(kv5 is not None and VK5.get("angewandt") is True and not (VK5.get("foto_tor") or {}).get("abgelehnt") and not (VK5.get("rahmen_versatz") or {}).get("gleiche_gestalt", False),
   f"T5 Gegenprobe zu breiter Fotozug {KN_breit} -> Veto {kv5} besteht: {(VK5.get('foto_tor') or {}).get('grund')}")

# T6 knoten_fehler = Restfehler von foto_segmente (gleiche Zahl, keine zweite Rechnung)
nm, M, proj, C, hz, g = FOT[0]; erg = DF.foto_segmente(M, proj, A, C, EAVE, FUSS, ZT, ZF, UNTER, hz, k_max=1)
pr(erg is not None and abs(erg[1][1] - VF.knoten_fehler(M, proj, A, C, EAVE, FUSS, ZF, UNTER, hz, [(0.0, ZT), (1.0, ZF)])) < 1e-9, f"T6 knoten_fehler = foto_segmente-Restfehler ({erg[1][1] if erg else None:.4f})")
# T7 Kettenstufe: dach_veto_fototor.main haengt sich an segmente_block/veto_block von dachflaeche_aus_umriss.main (Namen dort als Modul-Globale aufgerufen)
import inspect
src = inspect.getsource(DF.main)
pr("segmente_block(" in src and "veto_block(" in src and "def segmente_block" not in src and "def veto_block" not in src,
   "T7 dachflaeche_aus_umriss.main ruft segmente_block/veto_block als Modulnamen (Haken der Kettenstufe greift)")
print("FEHLER:", F_); sys.exit(1 if F_ else 0)

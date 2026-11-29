#!/usr/bin/env python3
"""test_dach_fuss_knick.py - FUSSHOEHE DER DACHFLAECHE GEMEINSAM MIT DEM KNICK (tools/dachflaeche_aus_umriss.py fuss_segmente_foto / fuss_konsens), 29.11.2026.

Anlass: Schwabentor-1122 Hoehen-Tor +1,25 m, Foto-Dachflaeche 0,3-1,2 m je Seite ausserhalb von Laser/Wolke. Ursache-Kandidat (c): der Fuss z_f des Polygonzugs
kam aus foto_form, also aus der Familie g(t; c) OHNE Knick, und blieb dann fest. Synthetisch (keine Werte eines echten Objekts): Zeltdach mit flachem Fuss-Segment
(Aufschiebling) und steiler Hauptflaeche, gerenderte Himmelsmasken aus 7 Kameras (Rand +-1 px).
ROT vorher: foto_form-Fuss (c-Familie) liegt >= 0,25 m ueber dem wahren Fuss (Gitterrand) -> Polygonzug mit diesem Fuss kippt nach aussen.
GRUEN nachher: fuss_segmente_foto + fuss_konsens treffen den wahren Fuss auf 0,1 m; gerades Dach: entweder richtig oder 'unbestimmt' (Fallback), nie falsch;
Tauschtest: verschobenes Suchgitter (Vormodell) aendert das Ergebnis nicht; Vergleichshoehen fest (z_hi) - Restfehler je z_f vergleichbar.
"""
import sys, os, math, numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import dachflaeche_aus_umriss as DF

F_ = 0; A = np.array([-3.0, 4.0]); o = A.copy(); d = np.array([math.cos(-0.5), math.sin(-0.5)]); n = np.array([-d[1], d[0]])
EAVE = (o, d, n, -5.2, 5.2, -4.8, 4.8); FUSS = (A, 0.6, None); ZT, ZF = 30.0, 37.0
UNTER = [np.array([[*(o + u * d + v * n), z] for u in (-5.2, 5.2) for v in (-4.8, 4.8) for z in (29.4, ZT)]), np.array([[*(o + u * d + v * n), z] for u in (-4.5, 4.5) for v in (-4.1, 4.1) for z in (0.0, 29.4)])]
KAMS = [(20, 38, 1.7), (75, 44, 8.0), (140, 33, 2.0), (205, 48, 12.0), (260, 40, 3.0), (310, 55, 18.0), (350, 31, 1.6)]


def pr(ok, txt):
    global F_; F_ += (not ok); print(("OK   " if ok else "FEHL ") + txt)


def kamera(az, dist, h, W=900, Hh=700, f=850.0):
    C = np.array([A[0] + dist * math.cos(math.radians(az)), A[1] + dist * math.sin(math.radians(az)), h]); Z = np.array([*(A - C[:2]), ZT + 3 - h]); Z /= np.linalg.norm(Z)
    X = np.cross(Z, [0, 0, 1.0]); X /= np.linalg.norm(X); Y = np.cross(Z, X)
    def proj(P):
        P = np.atleast_2d(P) - C; zc = P @ Z; return np.c_[f * (P @ X) / zc + W / 2, f * (P @ Y) / zc + Hh / 2], zc
    return proj, C, (Hh, W)


def fotos(knoten, seed):
    import cv2
    rng = np.random.default_rng(seed); out = []
    for az, dist, h in KAMS:
        proj, C, sh = kamera(az, dist, h)
        M = DF.hypothese_maske(sh, proj, DF.ringe_knoten(EAVE, FUSS, knoten), UNTER + [DF.aufsatz(A, FUSS[1], ZF, 2.5)]).astype(np.uint8)
        k = rng.integers(0, 3)
        if k == 1: M = cv2.erode(M, np.ones((3, 3), np.uint8))
        elif k == 2: M = cv2.dilate(M, np.ones((3, 3), np.uint8))
        out.append((M > 0, proj, C))
    return out


def fuss_neu(knoten, seed, z_fs):
    zs = np.round(np.arange(ZT, ZF + 3.0, DF.SCHRITT), 2); fj = []
    for M, proj, C in fotos(knoten, seed):
        hz = DF.breite_messen(M, proj, A, zs, C); r = DF.fuss_segmente_foto(M, proj, A, C, EAVE, FUSS, ZT, z_fs, UNTER, hz)
        if r: r.update(gut=min(r["fehler"].values()) <= DF.GUT_FEHLER); fj.append(r)
    return DF.fuss_konsens(fj, -1.0)


def fuss_alt(knoten, seed, z_fs):
    zs = np.round(np.arange(ZT, ZF + 3.0, DF.SCHRITT), 2); zb = []
    for M, proj, C in fotos(knoten, seed):
        hz = DF.breite_messen(M, proj, A, zs, C); r = DF.foto_form(M, proj, A, zs, C, EAVE, FUSS, ZT, z_fs, UNTER, cs=DF.C_GROB, hz=hz)
        if r: zb.append(r[1])
    return float(np.median(zb))


KNICK = [(0.0, ZT), (0.45, 30.8), (1.0, ZF)]          # flaches Fuss-Segment (Aufschiebling), dann steil
GERADE = [(0.0, ZT), (1.0, ZF)]
Z_FS = np.round(np.arange(ZF - 1.0, ZF + 1.01, 0.25), 2)

za = fuss_alt(KNICK, 3, Z_FS)
pr(za - ZF >= 0.25, f"T1 Ursache: Fuss aus der knickfreien Familie g(t; c) bei Dach mit Knick {za:.2f} (wahr {ZF}) - zu hoch")
K = fuss_neu(KNICK, 3, Z_FS)
pr(K.get("gueltig") and abs(K["z_fuss"] - ZF) <= 0.1, f"T2 Fuss gemeinsam mit dem Knick: {K.get('z_fuss')} (wahr {ZF}, {K.get('fotos')} Fotos, unbestimmt {K.get('unbestimmt')}) {K.get('grund') or ''}")
K2 = fuss_neu(KNICK, 3, np.round(Z_FS + 0.1, 2))
pr(K2.get("gueltig") and abs(K2["z_fuss"] - K.get("z_fuss", 99)) <= 0.1, f"T3 Tauschtest Suchgitter +0,1 m: {K2.get('z_fuss')} gegen {K.get('z_fuss')}")
KG = fuss_neu(GERADE, 4, Z_FS)
pr((not KG.get("gueltig")) or abs(KG["z_fuss"] - ZF) <= 0.1, f"T4 gerades Dach: {'unbestimmt -> Familien-Fuss bleibt' if not KG.get('gueltig') else KG['z_fuss']} ({KG.get('grund') or 'bestimmt'})")
M, proj, C = fotos(KNICK, 5)[0]; zs = np.round(np.arange(ZT, ZF + 3.0, DF.SCHRITT), 2); hz = DF.breite_messen(M, proj, A, zs, C)
e1 = DF.foto_segmente(M, proj, A, C, EAVE, FUSS, ZT, ZF - 0.5, UNTER, hz, k_max=2, z_hi=ZF + 1.0); e2 = DF.foto_segmente(M, proj, A, C, EAVE, FUSS, ZT, ZF, UNTER, hz, k_max=2, z_hi=ZF + 1.0)
pr(e1 is not None and e2 is not None and min(v[1] for v in e2.values()) < min(v[1] for v in e1.values()), f"T5 feste Vergleichshoehen: Restfehler wahrer Fuss {min(v[1] for v in e2.values()):.3f} < Fuss -0,5 m {min(v[1] for v in e1.values()):.3f}")
# T6 (29.11.2026, Laufzeit Dachstufe 13 -> 24 min): Fusssuche je Foto parallel (fuss_segmente_alle, fork) == serieller Weg, bitgleich, Reihenfolge erhalten
import json, time
zs = np.round(np.arange(ZT, ZF + 3.0, DF.SCHRITT), 2); aufg = []
for M, proj, C in fotos(KNICK, 3)[:4]: aufg.append((M, proj, A, C, EAVE, FUSS, ZT, Z_FS, UNTER, DF.breite_messen(M, proj, A, zs, C)))
t0 = time.time(); ser = [DF.fuss_segmente_foto(*a) for a in aufg]; t1 = time.time()
par = DF.fuss_segmente_alle(aufg, jobs=4) if hasattr(DF, "fuss_segmente_alle") else None; t2 = time.time()
pr(par is not None and json.dumps(par, sort_keys=True) == json.dumps(ser, sort_keys=True), f"T6 parallel (4 Prozesse) bitgleich zum seriellen Weg: {'gleich' if par is not None and json.dumps(par, sort_keys=True) == json.dumps(ser, sort_keys=True) else 'FEHLT/ANDERS'} (seriell {t1 - t0:.1f} s, parallel {t2 - t1:.1f} s)")
pr(par is not None and json.dumps(DF.fuss_segmente_alle(aufg, jobs=1), sort_keys=True) == json.dumps(ser, sort_keys=True), "T6b jobs=1 = serieller Weg")
# T7 (29.11.2026): Aenderungen an dachflaeche_aus_umriss.py duerfen den Code-Stand der Fassaden-Stufen nicht beruehren (sonst verweigert die Teilbau-Schleife die Dach-Familie)
from code_stand import stand_und_teile
_t7 = {w: sorted(stand_und_teile(w, wurzel=H_)[1]) for w in ("fassaden_kette.py", "netz_aus_dicht.py", "fassade_ortho.py", "relief_aus_fotos_mono.py")}
pr(all("dachflaeche_aus_umriss.py" not in v for v in _t7.values()), f"T7 Fassaden-Stufen erreichen dachflaeche_aus_umriss.py nicht: {[w for w, v in _t7.items() if 'dachflaeche_aus_umriss.py' in v] or 'keine'}")
print(f"FEHLER: {F_}"); sys.exit(1 if F_ else 0)

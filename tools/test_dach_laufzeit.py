#!/usr/bin/env python3
"""test_dach_laufzeit.py - Gleichheitstest der Beschleunigung der Kettenstufe bauplan_dachflaeche_foto (Befund LZ1, 30.11.2026).

Anlass: Lauf 1130b, bauplan_dachflaeche_foto 8,1 min auf ~5 Kernen, GPU 0 %. Profil (cProfile, 20 Fotos): 55 % foto_segmente, 24 % foto_form - beide seriell
je Foto; darin 35 % breite_messen (Python-Schleife je Hoehe). Hebel: (1) breite_messen vektorisiert (alle Hoehen + beide Seiten auf einmal),
(2) foto_form, foto_segmente (segmente_block) und knoten_fehler (dach_veto_fototor.veto_foto_tor) je Foto per fork-Pool (je_foto_parallel).
Reine Beschleunigung - Ergebnis muss BITGLEICH bleiben (Gestalt unveraendert):
 L1 breite_messen (neu) == _breite_messen_schleife (alt) auf synthetischen Masken (echte Silhouette, Hypothesen, Strahl am Bildrand).
 L2 je_foto_parallel(foto_form) und je_foto_parallel(foto_segmente, mit Schluesselwort k_max) == serieller Weg, Reihenfolge erhalten.
 L3 segmente_block mit DACHFLAECHE_JOBS=1 == parallel (json).
 L4 dach_veto_fototor.veto_foto_tor mit DACHFLAECHE_JOBS=1 == parallel.
Synthetisch (keine Werte eines echten Objekts), < 10 s. Echter Beleg: Ausgabe-JSON alt/neu byte-gleich auf schwabentor-1122 (Logbuch LZ1).
"""
import sys, os, math, json, time, numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import dachflaeche_aus_umriss as DF, dach_veto_fototor as VT

F_ = 0; A = np.array([-3.0, 4.0]); o = A.copy(); d = np.array([math.cos(-0.5), math.sin(-0.5)]); n = np.array([-d[1], d[0]])
EAVE = (o, d, n, -5.2, 5.2, -4.8, 4.8); FUSS = (A, 0.6, None); ZT, ZF = 30.0, 37.0
UNTER = [np.array([[*(o + u * d + v * n), z] for u in (-5.2, 5.2) for v in (-4.8, 4.8) for z in (29.4, ZT)]), np.array([[*(o + u * d + v * n), z] for u in (-4.5, 4.5) for v in (-4.1, 4.1) for z in (0.0, 29.4)])]
KAMS = [(20, 38, 1.7), (140, 33, 2.0), (260, 40, 3.0)]
KNICK = [(0.0, ZT), (0.45, 30.8), (1.0, ZF)]


def pr(ok, txt):
    global F_; F_ += (not ok); print(("OK   " if ok else "FEHL ") + txt)


def kamera(az, dist, h, W=900, Hh=700, f=850.0):
    C = np.array([A[0] + dist * math.cos(math.radians(az)), A[1] + dist * math.sin(math.radians(az)), h]); Z = np.array([*(A - C[:2]), ZT + 3 - h]); Z /= np.linalg.norm(Z)
    X = np.cross(Z, [0, 0, 1.0]); X /= np.linalg.norm(X); Y = np.cross(Z, X)
    def proj(P):
        P = np.atleast_2d(P) - C; zc = P @ Z; return np.c_[f * (P @ X) / zc + W / 2, f * (P @ Y) / zc + Hh / 2], zc
    return proj, C, (Hh, W)


def fotos(knoten):
    out = []
    for az, dist, h in KAMS:
        proj, C, sh = kamera(az, dist, h)
        out.append((DF.hypothese_maske(sh, proj, DF.ringe_knoten(EAVE, FUSS, knoten), UNTER + [DF.aufsatz(A, FUSS[1], ZF, 2.5)]), proj, C))
    return out


J = repr      # repr: Gleitkommazahlen exakt, Tupel-Schluessel erlaubt, Reihenfolge zaehlt mit
t0 = time.time(); zs = np.round(np.arange(ZT, ZF + 3.0, DF.SCHRITT), 2); FO_ = fotos(KNICK)

# L1 breite_messen
n_gl = n_alle = 0; n_hz = 0
for M, proj, C in FO_:
    for mk in (M, ~M, np.zeros_like(M), M[:, :300].copy()):          # Silhouette, invertiert, ohne Himmel, beschnitten (Strahlen laufen aus dem Bild)
        a_, b_ = DF._breite_messen_schleife(mk, proj, A, zs, C), DF.breite_messen(mk, proj, A, zs, C); n_alle += 1; n_gl += J(a_) == J(b_); n_hz += len(a_)
pr(n_gl == n_alle and n_hz > 50, f"L1 breite_messen vektorisiert == Schleife: {n_gl}/{n_alle} Masken bitgleich ({n_hz} Hoehen)")

# L2 je_foto_parallel
Z_FS = np.round(np.arange(ZF - 0.5, ZF + 0.51, 0.25), 2); hzs = [DF.breite_messen(M, proj, A, zs, C) for M, proj, C in FO_]
auf = [DF.mit_kw(M, proj, A, zs, C, EAVE, FUSS, ZT, Z_FS, UNTER, cs=DF.C_GROB, hz=hz) for (M, proj, C), hz in zip(FO_, hzs)]
ser = [DF.foto_form(M, proj, A, zs, C, EAVE, FUSS, ZT, Z_FS, UNTER, cs=DF.C_GROB, hz=hz) for (M, proj, C), hz in zip(FO_, hzs)]
par = DF.je_foto_parallel(DF.foto_form, auf, jobs=3)
pr(J(par) == J(ser) and all(r is not None for r in ser), f"L2a foto_form parallel (3 Prozesse) bitgleich zum seriellen Weg, Reihenfolge erhalten")
auf = [DF.mit_kw(M, proj, A, C, EAVE, FUSS, ZT, ZF, UNTER, hz, k_max=2) for (M, proj, C), hz in zip(FO_, hzs)]
ser = [DF.foto_segmente(M, proj, A, C, EAVE, FUSS, ZT, ZF, UNTER, hz, k_max=2) for (M, proj, C), hz in zip(FO_, hzs)]
par = DF.je_foto_parallel(DF.foto_segmente, auf, jobs=3)
pr(J(par) == J(ser) and all(r is not None for r in ser), f"L2b foto_segmente parallel (mit k_max als Schluesselwort) bitgleich")

# L3 segmente_block seriell vs parallel
sicht = {f"f{i}": (M, proj, C, hz) for i, ((M, proj, C), hz) in enumerate(zip(FO_, hzs))}; n_max = int(round((ZF + 0.8 - ZT - 0.3) / DF.SCHRITT)) + 1
je = [dict(foto=k, hoehen=n_max) for k in sicht]
os.environ["DACHFLAECHE_JOBS"] = "1"; s1 = DF.segmente_block(je, sicht, A, EAVE, FUSS, ZT, ZF, UNTER, n_max, k_max=2)
os.environ["DACHFLAECHE_JOBS"] = "3"; s3 = DF.segmente_block(je, sicht, A, EAVE, FUSS, ZT, ZF, UNTER, n_max, k_max=2)
pr(J(s1) == J(s3) and len(s1.get("je_foto", [])) == 3, f"L3 segmente_block DACHFLAECHE_JOBS=1 == 3 ({len(s1.get('je_foto', []))} Fotos)")

# L4 veto_foto_tor seriell vs parallel
fo = [(k, v[0], v[1], v[2], v[3], None) for k, v in sicht.items()]; kv = [(0.0, ZT), (0.6, 32.0), (1.0, ZF)]
os.environ["DACHFLAECHE_JOBS"] = "1"; v1 = VT.veto_foto_tor(KNICK, kv, fo, A, EAVE, FUSS, ZF, UNTER)
os.environ["DACHFLAECHE_JOBS"] = "3"; v3 = VT.veto_foto_tor(KNICK, kv, fo, A, EAVE, FUSS, ZF, UNTER)
pr(J(v1) == J(v3) and v1["fotos"] == 3, f"L4 veto_foto_tor DACHFLAECHE_JOBS=1 == 3 ({v1['fotos']} Fotos, {v1['grund']})")
os.environ.pop("DACHFLAECHE_JOBS", None)

# L5 (09.12.2026) projektor(c, s) == flaeche_ortho.projektion (Rodrigues einmal, eine Projektion je Aufruf) BITGLEICH: k1, rahmen_verschiebung, Skala Liste/Zahl,
# Einzelpunkt (atleast_2d), Punkt nahe z = 0; Gegenprobe: andere Kamera -> anderes Ergebnis (kein Zwischenspeicher ueber Kameras hinweg)
import flaeche_ortho as FO, cv2
rng = np.random.default_rng(5); gl = []
for i in range(6):
    c = dict(rvec=rng.normal(0, 0.8, 3).tolist(), t=rng.normal(0, 20, 3).tolist(), f_px=float(rng.uniform(800, 3000)), cx=960.0, cy=720.0, k1=[0.0, -0.08, 0.03][i % 3])
    if i % 2: c["rahmen_verschiebung"] = rng.normal(0, 2, 3).tolist()
    s = [0.5, 0.5] if i % 2 else 0.25; X = rng.normal(0, 30, (500, 3)); pj = DF.projektor(c, s)
    R_ = cv2.Rodrigues(np.asarray(c["rvec"], float))[0]; X[0] = R_.T @ (np.array([1.0, 1.0, 0.0]) - np.asarray(c["t"])) - np.asarray(c.get("rahmen_verschiebung", [0, 0, 0]))   # Tiefe 0
    q0, z0, _ = FO.projektion(X, c); q1, z1 = pj(X); qa, za, _ = FO.projektion(np.atleast_2d(X[3]), c); qb, zb = pj(X[3])
    gl.append(np.array_equal(q0 * s, q1, equal_nan=True) and np.array_equal(z0, z1) and np.array_equal(qa * s, qb) and np.array_equal(za, zb))
c2 = dict(c, rvec=(np.asarray(c["rvec"]) + 0.01).tolist())
pr(all(gl) and not np.array_equal(DF.projektor(c2, s)(X)[0], q1), f"L5 projektor == flaeche_ortho.projektion bitgleich ({sum(gl)}/{len(gl)} Kameras), andere Kamera -> anderes Ergebnis")
print(f"Dauer {time.time() - t0:.1f} s"); print(f"FEHLER: {F_}"); sys.exit(1 if F_ else 0)

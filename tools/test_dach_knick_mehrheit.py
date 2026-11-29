#!/usr/bin/env python3
"""test_dach_knick_mehrheit.py - KNICKDACH + LASER-VETO NUR MIT WOLKENMEHRHEIT + DACHPROFIL OHNE VORMODELL (28.11.2026).

Anlass: Schwabentor-1122 Lauf 1127b (Analyse 28.11.): Turmdach 84 % der Dachpunkte > 15 cm neben dem Modell, waagrechte Krempe ~1,6 m an der Traufe, senkrechtes Band
z 42-43, Kopf 0,3-0,6 m zu breit. Ursachen: gemessenes c 0,5 auf 'gerade' (c 0) gerundet; Ringveto "Laser gewinnt immer" schob 72 Ringseiten bis 1,64 m nach innen auf die
Hoehenlinie des 1-m-Rasters (Laser lag ~1,2 m tiefer = Rahmenversatz, Wolke stand auf der Fotoflaeche); Dachprofil nur einmal gerechnet, 21 Scheibenseiten aus dem Vormodell.
Synthetisch (keine Werte eines echten Objekts): Zeltdach mit Knick (Aufschiebling 34 Grad, darueber 58 Grad), Laser = dasselbe Dach im 1-m-Raster 1,2 m zu tief,
Kettenwolke = das wahre Dach.
  T1 ROT-PROBE alter Stand: Ringveto ohne Wolke ("Laser gewinnt immer") erzeugt eine waagrechte Stufe > 0,5 m gegen die Wolke.
  T2 Familie g(t; c) + Ringveto (bauteile.flaeche_aus_foto): keine Stufe > 0,5 m, Kopf nicht breiter als Wolke + 0,2 m, gemessenes c gebaut, Klasse ROT, formt nicht um.
  T3 Knick-Polygonzug (Segmente) + Knotenveto: Wolke stuetzt das Foto -> Knickdach aus den Fotos gebaut, keine Stufe, Kopf <= Wolke + 0,2 m, Klasse ROT.
  T4 Veto ohne Wolke -> dasselbe wie mit Wolke (nicht umgeformt, ROT).
  T5 seit 29.11.2026 (Quelle als Feld): Laser UND Wolke einig, Foto zu breit -> NICHT umgeformt, ROT (frueher Mehrheit -> umgeformt = alter Zustand rot).
  T6 TAUSCHTEST dach_profil_wolke: Scheiben aus der Wolke, Seite ohne Wolke = LUECKE mit Laser-Isolinie, nichts aus dem Vormodell (seiten_aus_modell 0); --neu_messen mit
     ANDEREM Vormodell (STL) -> dieselben Scheiben.
  T7 profil_veraltet: Stempel wolke_mtime; neuere Wolke / anderer Pfad / Altstand ohne Stempel -> neu messen (gesamtkette rechnete das Profil nur einmal).
"""
import sys, os, json, math, tempfile, numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import dachflaeche_aus_umriss as DF, bauteile as BT

F = 0


def pr(ok, txt):
    global F; F += (not ok); print(("OK   " if ok else "FEHL ") + txt)


ZT, ZK, ZF = 37.5, 39.0, 45.4               # Traufkante, Knick, Fuss des Aufsatzes
AT, AK, AF = 7.0, 4.8, 0.8                  # Abstand nach aussen dort (Traufe 7,0 -> Knick 4,8: 34 Grad; Knick -> Fuss 0,8: 58 Grad)
VERSATZ = -1.2                              # Laser 1,2 m tiefer (Rahmenversatz wie Schwabentor 1122: +1,28 m)


def z_wahr(a):
    a = np.asarray(a, float); return np.interp(-a, [-AT, -AK, -AF], [ZT, ZK, ZF])


def a_wahr(z):
    return np.interp(np.asarray(z, float), [ZT, ZK, ZF], [AT, AK, AF])


def laser_mit(dz=VERSATZ):
    def laser(x, y):
        xc = np.floor(np.asarray(x, float)) + 0.5; yc = np.floor(np.asarray(y, float)) + 0.5; r = np.maximum(np.abs(xc), np.abs(yc))   # 1-m-Raster (Zellmitte)
        z = np.where(r < AF, 49.0, z_wahr(np.clip(r, AF, AT)) + dz)
        return np.where(r > AT, 0.5, z)
    return laser


def wolke(fehlende_seite=None, n=160000, seed=0):
    """Kettenwolke = wahres Knickdach (Rauschen 2 cm), optional ohne eine Seite."""
    rng = np.random.default_rng(seed); x, y = rng.uniform(-AT, AT, (2, n)); r = np.maximum(np.abs(x), np.abs(y)); m = r >= AF
    x, y, r = x[m], y[m], r[m]; z = z_wahr(r) + rng.normal(0, 0.02, len(r))
    if fehlende_seite == "-n": k = ~((-y > np.abs(x)) & (z > ZT + 0.1)); x, y, z = x[k], y[k], z[k]
    p = os.path.join(__import__("pfade").temp_ordner(), "wolke.npy"); np.save(p, np.c_[x, y, z]); return p


D0 = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0])
EAVE = (np.zeros(2), np.array([1.0, 0]), np.array([0, 1.0]), -AT, AT, -AT, AT); FUSS = (np.zeros(2), AF, None)
P = [[37.0, -6.5, 6.5, -6.5, 6.5, 50, []], [ZT, -AT, AT, -AT, AT, 50, []], [40.0, -4, 4, -4, 4, 50, []]]
W = wolke()


def stufe_kopf(rs):
    """Groesste waagrechte Stufe gegen die Wolke (Aenderung der Seitenlage zwischen zwei Ringen minus Aenderung des wahren Dachs) und Kopf (oberstes Drittel: Modell minus Wolke)."""
    zs, A = DF.flaeche_seiten(rs, D0["o"], D0["d"], D0["n"]); aw = a_wahr(zs)
    st = float(max(np.abs(np.diff(A[:, j]) - np.diff(aw)).max() for j in range(4)))
    ob = zs >= ZF - (ZF - ZT) / 3; kopf = float((A[ob] - aw[ob, None]).max()) if ob.any() else 0.0
    return st, kopf


zs_ = np.round(np.arange(ZT, ZF + 0.5 + 1e-9, 0.1), 2); L1 = laser_mit(); iso = DF.laser_isolinien(D0, L1, zs_)
FF = dict(gueltig=True, familie="gerade", c=0.5, z_traufe=ZT, z_fuss=ZF, achse=[0, 0], fuss=dict(halb=AF, theta=None, quelle="t"))

# T1 ROT-PROBE: alter Stand = Familie auf c 0 gerundet + Ringveto ohne Wolke (jede Ringseite > 0,3 m ausserhalb auf die Isolinie)
r_alt = DF.ringe(EAVE, FUSS, ZT, ZF, 0.0, n=int(math.ceil((ZF - ZT) / 0.3))); r_alt, ein_alt = DF.ringe_dom1_veto(r_alt, D0["o"], D0["d"], D0["n"], iso)
st1, kp1 = stufe_kopf(r_alt)
pr(st1 > 0.5, f"T1 ROT alter Stand (c 0 + Ringveto 'Laser gewinnt immer'): {len(ein_alt)} Ringseiten umgeformt, waagrechte Stufe {st1:.2f} m gegen die Wolke (> 0,5)")

# T2 Familie + Ringveto mit Wolkenmehrheit
D2 = dict(D0, wolke=W); V2 = DF.veto_block(D2, {}, EAVE, FUSS, ZT, FF, hoehe=L1)["dom1_veto"]
f2, b2 = BT.flaeche_aus_foto([list(p) for p in P], dict(D2, flaeche_foto=dict(FF, dom1_veto=V2)))
st2, kp2 = stufe_kopf(f2[1]); h2 = b2[-1]["hinweis"]
# 29.11.2026 QUELLE ALS FELD: das Veto formt nicht um (frueher: Mehrheit Laser + Wolke entschied, Beleg "kostet") -> Fotoflaeche c 0,5, Klasse ROT, "formt nicht um"
pr(f2 is not None and st2 <= 0.5 and kp2 <= 0.2 and "gebaut c 0.5" in b2[-1]["element"] and b2[-1].get("klasse") == "ROT" and "formt nicht um" in h2,
   f"T2 Familie g(t; 0,5) + Ringveto mit Wolkenmehrheit: Stufe {st2:.2f} m (<= 0,5), Kopf {kp2:+.2f} m (<= 0,2), Klasse {b2[-1].get('klasse')}, Beleg '...{h2[-200:]}'")

# T3 Knick-Polygonzug aus den Fotos (Segmente) + Knotenveto: Wolke stuetzt das Foto -> Fotozug
SG = dict(gueltig=True, k=2, knoten=[[0.0, ZT], [round((AT - AK) / (AT - AF), 4), ZK], [1.0, ZF]], form="2 gerade Segmente (1 Knick)")
FF3 = dict(FF, segmente=SG); V3 = DF.veto_block(D2, {}, EAVE, FUSS, ZT, FF3, hoehe=L1)["dom1_veto"]
f3, b3 = BT.flaeche_aus_foto([list(p) for p in P], dict(D2, flaeche_foto=dict(FF3, dom1_veto=V3))); st3, kp3 = stufe_kopf(f3[1])
kv3 = (V3.get("knoten") or {}); wu3 = (kv3.get("wolke") or {}).get("urteil")
pr(kv3.get("angewandt") and wu3 == "foto" and b3[0].get("klasse") == "ROT" and st3 <= 0.5 and kp3 <= 0.2 and "Segment-Knoten (t, z) [(0.0, 37.5), (0.355, 39.0)" in b3[0]["element"],
   f"T3 Knickdach aus Fotos, Knotenveto {kv3.get('angewandt') and 'gerechnet'} / Wolke '{wu3}' -> Fotozug gebaut: Stufe {st3:.2f}, Kopf {kp3:+.2f}, Klasse {b3[0].get('klasse')}, Neigung {DF.segment_neigungen([(0.0, ZT), (0.355, ZK), (1.0, ZF)], EAVE, FUSS)['-d']}")

# T4 ROT-PROBE Veto ohne Wolkenbeleg
f4, b4 = BT.flaeche_aus_foto([list(p) for p in P], dict(D0, wolke=None, flaeche_foto=dict(FF3, dom1_veto=V3)))
rf4 = DF.ringe_knoten(EAVE, FUSS, [tuple(q) for q in SG["knoten"]], dz=None)
pr(b4[0].get("klasse") == "ROT" and len(f4[1]) == len(rf4) and all(np.allclose(a, b) for a, b in zip(f4[1], rf4)) and all(np.allclose(a, b) for a, b in zip(f4[1], f3[1])),
   f"T4 Veto ohne Wolke = mit Wolke: Fotozug nicht umgeformt, Klasse {b4[0].get('klasse')} (Wolke stimmt nicht mit, 29.11.2026)")

# T5 (29.11.2026 umgeschrieben, alter Zustand = ROT): Laser UND Wolke einig, Fotozug zu breit -> frueher formte das Veto um (Wolke/Laser = Gestalt). Jetzt:
#    gebaut bleibt der Fotozug, Element ROT ("Ursache klaeren": Foto, Rahmen oder Massstab), keine Mehrheit.
L0 = laser_mit(0.0); SGb = dict(SG, knoten=[[0.0, ZT], [0.15, 40.4], [1.0, ZF]]); FF5 = dict(FF, segmente=SGb)
V5 = DF.veto_block(D2, {}, EAVE, FUSS, ZT, FF5, hoehe=L0)["dom1_veto"]; f5, b5 = BT.flaeche_aus_foto([list(p) for p in P], dict(D2, flaeche_foto=dict(FF5, dom1_veto=V5)))
st5, kp5 = stufe_kopf(f5[1]); h5 = b5[0]["hinweis"]
rf5 = DF.ringe_knoten(EAVE, FUSS, [tuple(q) for q in SGb["knoten"]], dz=None)
pr(b5[0].get("klasse") == "ROT" and "Mehrheit" not in h5 and len(f5[1]) == len(rf5) and all(np.allclose(a, b) for a, b in zip(f5[1], rf5)),
   f"T5 Laser + Wolke einig, Foto zu breit: NICHT umgeformt (Fotozug), Klasse {b5[0].get('klasse')}, Beleg '...{h5[-150:]}'")

# T6 TAUSCHTEST dach_profil_wolke: Seite -n ohne Wolke -> LUECKE mit Laser-Isolinie, kein Vormodell; --neu_messen mit anderem STL -> gleiche Scheiben
import trimesh, dach_profil_wolke as DPW
T = __import__("pfade").temp_ordner(); os.makedirs(os.path.join(T, "audit")); Wn = wolke("-n", n=120000, seed=1)
rng = np.random.default_rng(2); wz = rng.uniform(20, 37.6, 40000); ws = rng.integers(0, 4, 40000); wt = rng.uniform(-6, 6, 40000)
wand = np.c_[np.where(ws == 0, -6, np.where(ws == 1, 6, wt)), np.where(ws == 2, -6, np.where(ws == 3, 6, wt)), wz]
np.save(Wn, np.vstack([np.load(Wn), wand]))
json.dump(dict(fassaden=[dict(d=[1.0, 0.0], n=[0.0, 1.0], flaeche_m2=100.0)]), open(os.path.join(T, "fassaden.json"), "w")); json.dump(dict(stl="x.stl"), open(os.path.join(T, "objekt.json"), "w"))
turm = trimesh.creation.box(extents=(12, 12, 37.6)); turm.apply_translation((0, 0, 18.8))     # Wand bis knapp ueber die Traufkante
dach_b = trimesh.creation.cone(radius=8.0, height=9.0, sections=4); dach_b.apply_translation((0, 0, 37.6))       # ANDERES Vormodell: Pyramidendach, breiter als jede Wolke
for nm, m_ in (("a.stl", turm), ("b.stl", trimesh.util.concatenate([turm, dach_b]))): m_ = m_.copy(); m_.apply_scale(1000.0 / 87); m_.export(os.path.join(T, nm))
DPW.laser_im_rahmen = lambda obj, art="dom1", klippe=None: laser_mit(0.0)
def lauf(*arg):
    sys.argv = ["dach_profil_wolke.py", os.path.join(T, "objekt.json"), Wn, os.path.join(T, "fassaden.json")] + list(arg); rc = DPW.main()
    return rc, json.load(open(os.path.join(T, "audit", "dach_profil.json")))
rcA, PA = lauf("--stl", os.path.join(T, "a.stl"))
rcB, PB = lauf("--stl", os.path.join(T, "b.stl"), "--neu_messen")
luecke = [p for p in PA["scheiben"] if "-n" in p[6]]
las_ok = all(abs(-p[3] - float(a_wahr(p[0] + 0.25))) <= 1.2 for p in luecke)          # Laser-Isolinie (1-m-Raster) statt Vormodell (Pyramide 8 m / flacher Turm)
pr(rcA == 0 and rcB == 0 and PA["seiten_aus_modell"] == 0 and PA.get("seiten_aus_laser", 0) == len(luecke) > 0 and las_ok and PB["scheiben"] == PA["scheiben"] and PB.get("neu_gemessen"),
   f"T6 TAUSCHTEST: {len(PA['scheiben'])} Scheiben, Seite -n LUECKE in {len(luecke)} (Laser-Isolinie, aus Vormodell {PA['seiten_aus_modell']}); anderes Vormodell + --neu_messen -> gleiche Scheiben {PB['scheiben'] == PA['scheiben']}")

# T7 profil_veraltet
dp = os.path.join(T, "audit", "dach_profil.json"); v0 = DPW.profil_veraltet(dp, Wn)
os.utime(Wn, (os.path.getmtime(Wn) + 100, os.path.getmtime(Wn) + 100)); v1 = DPW.profil_veraltet(dp, Wn)
D_ = json.load(open(dp)); D_.pop("wolke_mtime"); json.dump(D_, open(dp, "w")); v2 = DPW.profil_veraltet(dp, Wn); v3 = DPW.profil_veraltet(os.path.join(T, "fehlt.json"), Wn)
pr(not v0[0] and v1[0] and v2[0] and v3[0], f"T7 profil_veraltet: frisch {v0}, Wolke neuer {v1}, ohne Stempel {v2}, fehlt {v3}")

print("FEHLER:", F); sys.exit(1 if F else 0)

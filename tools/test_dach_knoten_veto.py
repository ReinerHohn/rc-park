#!/usr/bin/env python3
"""test_dach_knoten_veto.py - DOM1-VETO DES DACH-POLYGONZUGS (tools/dachflaeche_aus_umriss.knoten_dom1_veto, bauteile.flaeche_aus_foto), 25.11.2026.

Anlass: Kette 1122zf HOEHEN-TOR +1,43 m (k 0,965). Seit cd693bf62 (25.11. 08:46, "Dachprofil als Folge gerader Segmente") war DOM1 beim Polygonzug nur PRUEFUNG;
die Fotoflaeche stand an z 38-42 auf allen vier Seiten 0,6-1,7 m ausserhalb der Laser-Isolinie (Wolke und Laser einig). Gut-gegen-Schlecht: 1122zd (02:36, vor
cd693bf62) baute mit Ringveto, 1122zf (16:46, danach) ohne.
Synthetisch (keine Werte eines echten Objekts): 56-Grad-Zeltdach-Laser mit flachem Aufschiebling an der Traufkante, Laterne blind; Foto-Polygonzug zu breit.
ROTE PROBE: der Fotozug ohne Veto (Stand cd693bf62) liegt > 1 m ueber dem Laser; mit Knotenveto |Median| <= 0,5 m (HOEHEN-TOR tol).
Gestalt: gleiches t auf allen Seiten (ebene Flaechen, gerade Grate), <= K_MAX Segmente, Guard, Traufring/Fuss unveraendert; passender Fotozug bleibt; Laser
konstant (keine Neigung) -> kein Veto; Laser seitlich verschoben -> Seitenmedian haelt das Ergebnis; Grenze aus Daten (Herleitung im Info).
"""
import sys, os, numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import dachflaeche_aus_umriss as DF

F = 0


def pr(ok, txt):
    global F; F += (not ok); print(("OK   " if ok else "FEHL ") + txt)


def laser_mit(dx=0.0):
    def laser(x, y):
        x = np.asarray(x, float) - dx; r = np.maximum(np.abs(x), np.abs(np.asarray(y, float)))
        z = np.where(r <= 5.3, 45.5 - 1.48 * r, 37.65 - 0.15 * (r - 5.3) / 1.7)    # Ebene 56 Grad, Aufschiebling 5,3 -> 7,0 m
        z = np.where(r < 0.7, 49.0, z)                                              # Laterne
        return np.where(r > 7.0, 0.5, z)                                            # Strasse vor der Traufkante
    return laser


def hoehe_ueber_laser(kn, eave, fuss, laser, rs_bau=None):
    """Median (Flaeche - Laser) an Laserpunkten r 2..5 m auf allen vier Seiten (Flaechenhoehe aus dem Polygonzug, Rechteckringe um den Ursprung)."""
    sa = DF.seiten_abstaende(eave, fuss); d_ = []
    for j, (ux, uy) in enumerate(((-1, 0), (1, 0), (0, -1), (0, 1))):
        for r in np.arange(2.0, 5.01, 0.25):
            e, f = sa[j]; t = (e - r) / (e - f)
            d_.append(float(np.interp(t, [q[0] for q in kn], [q[1] for q in kn])) - float(laser(ux * r, uy * r + 0.3 * ux)))
    return float(np.median(d_))


def wolke_aus_laser(hoehe, r_max=7.0, schritt=0.05, z_min=30.0):
    """28.11.2026: synthetische Kettenwolke, die DIESELBE Dachflaeche zeigt wie der Laser (Laser UND Wolke einig) - das Veto formt nur mit Wolkenmehrheit um
    (dachflaeche_aus_umriss.veto_mehrheit). -> Pfad einer .npy (x, y, z) im Temp-Ordner."""
    import tempfile
    g = np.arange(-r_max, r_max + 1e-9, schritt); X, Y = [a.ravel() for a in np.meshgrid(g, g)]; Z = np.asarray(hoehe(X, Y), float); m = (Z > z_min) & (Z < 46.5)
    p = os.path.join(__import__("pfade").temp_ordner(), "wolke.npy"); np.save(p, np.c_[X[m], Y[m], Z[m]]); return p


D = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0])
ZT, ZF = 37.5, 45.9
zs = np.round(np.arange(ZT, ZF + 0.5 + 1e-9, 0.1), 2)
L0 = laser_mit(); iso = DF.laser_isolinien(D, L0, zs)
eave = (np.zeros(2), np.array([1.0, 0]), np.array([0, 1.0]), -7.0, 7.0, -7.0, 7.0); fuss = (np.zeros(2), 0.8, None)
KN = [(0.0, ZT), (0.3, 40.4), (1.0, ZF)]                                            # Foto-Polygonzug: Knick, aber 1-1,5 m zu breit (wie Schwabentor 1122zf)

# T1 ROTE PROBE + Veto
d_alt = hoehe_ueber_laser(KN, eave, fuss, L0)
kv, info = DF.knoten_dom1_veto(KN, eave, fuss, iso)
d_neu = hoehe_ueber_laser(kv, eave, fuss, L0) if kv else 99
pr(d_alt > 1.0 and kv is not None and abs(d_neu) <= 0.5,
   f"T1 ROT Fotozug ohne Veto (Stand cd693bf62) {d_alt:+.2f} m ueber dem Laser (> 1,0); Knotenveto {kv} -> {d_neu:+.2f} m (|.| <= 0,5), Info {info.get('tol_herleitung')}")

# T2 Gestalt: Endknoten aus den Fotos, Guard, <= K_MAX Segmente, gleiches t je Seite (jeder Ring = E + t (F - E))
E, Fq = DF.ecken(eave, fuss)
rs = DF.ringe_knoten(eave, fuss, kv or KN)
gleich_t = all(min(np.abs(r[:, :2] - (E + t * (Fq - E))).max() for t in np.linspace(0, 1, 2001)) < 5e-3 for r in rs)
pr(kv is not None and kv[0] == (0.0, ZT) and abs(kv[-1][0] - 1.0) < 1e-9 and abs(kv[-1][1] - ZF) < 1e-6 and DF.knoten_guard(kv, eave, fuss) is None
   and len(kv) - 1 <= DF.K_MAX and gleich_t,
   f"T2 Gestalt erhalten: {len(kv or []) - 1} Segmente, Neigungen {DF.segment_neigungen(kv, eave, fuss) if kv else None}, gleiches t je Seite {gleich_t}")

# T3 Fotozug innerhalb des Lasers -> unveraendert
KN_ok = [(0.0, 37.65), (1.0, 44.3)]; eave_ok = (np.zeros(2), np.array([1.0, 0]), np.array([0, 1.0]), -5.3, 5.3, -5.3, 5.3)
kv3, i3 = DF.knoten_dom1_veto(KN_ok, eave_ok, fuss, iso)
pr(kv3 is None and not i3["angewandt"], f"T3 passender Fotozug bleibt ({i3.get('grund')})")

# T4 Laser ohne Neigung (konstant) bzw. blind -> kein Veto, Grund genannt
kv4, i4 = DF.knoten_dom1_veto(KN, eave, fuss, {z: [1.0] * 4 for z in zs}); kv4b, i4b = DF.knoten_dom1_veto(KN, eave, fuss, {z: [None] * 4 for z in zs})
pr(kv4 is None and kv4b is None and i4.get("grund") and i4b.get("grund"), f"T4 Laser konstant/blind: kein Veto ({i4.get('grund')} / {i4b.get('grund')})")

# T5 Laser 0,6 m seitlich verschoben (Lagefehler): Seitenmedian -> Ergebnis wie ohne Verschiebung (+-0,3 m Hoehe)
iso5 = DF.laser_isolinien(D, laser_mit(0.6), zs); kv5, _ = DF.knoten_dom1_veto(KN, eave, fuss, iso5)
d5 = hoehe_ueber_laser(kv5, eave, fuss, L0) if kv5 else 99
pr(kv5 is not None and abs(d5 - d_neu) <= 0.3, f"T5 Laser 0,6 m verschoben: Knoten {kv5}, Flaeche - Laser {d5:+.2f} (unverschoben {d_neu:+.2f})")

# T6 Grenze aus Daten: tol aus DOM1-Hoehenfehler / gemessener Laserneigung (tan ~ 1,48) und Raster, Traufmischzelle ausgenommen
tol, tan_, _ = DF.veto_toleranz(iso, ZT, ZF)
pr(tol is not None and abs(tan_ - 1.48) <= 0.15 and 0.25 <= tol <= 0.5 and abs(info["z_ab"] - (ZT + tan_)) < 0.02, f"T6 Grenze aus Daten: tan {tan_:.2f} (Soll 1,48), tol {tol:.2f} m, Laser ab z {info['z_ab']}")

# T7 Generator: bauteile.flaeche_aus_foto baut IMMER den Fotozug; das Laser-Veto markiert nur ROT (29.11.2026, frueher: Veto-Knoten gebaut)
import bauteile as BT
FF = dict(gueltig=True, familie="gerade", c=0.0, z_traufe=ZT, z_fuss=ZF, achse=[0, 0], fuss=dict(halb=0.8, theta=None, quelle="t"),
          segmente=dict(gueltig=True, k=2, knoten=[list(q) for q in KN], form="2 gerade Segmente (1 Knick)"))
D = dict(D, wolke=wolke_aus_laser(L0))                                            # 28.11.2026: Wolke zeigt die Laserflaeche (Mehrheit Laser + Wolke)
V = DF.veto_block(D, {}, eave, fuss, ZT, FF, hoehe=L0)["dom1_veto"]
P = [[37.0, -6.5, 6.5, -6.5, 6.5, 50, []], [ZT, -7.0, 7.0, -7.0, 7.0, 50, []], [40.0, -4, 4, -4, 4, 50, []]]
f1, b1 = BT.flaeche_aus_foto([list(p) for p in P], dict(D, flaeche_foto=dict(FF, dom1_veto=V)))
f0, b0 = BT.flaeche_aus_foto([list(p) for p in P], dict(D, flaeche_foto=dict(FF)))
z_ring = lambda rs_, r: next((float(q[0, 2]) for q in reversed(rs_) if np.abs(q[:, :2]).max() >= r - 1e-6), np.nan)
rf_ = DF.ringe_knoten(eave, fuss, KN, dz=None)                                      # Fotozug wie ohne Laserblock (29.11.: Veto aendert auch die Ringteilung nicht)
# 29.11.2026 QUELLE ALS FELD (Tore-Audit Formverstoss 4): der Laser FORMT NICHT UM. Alt (rot): Ring bei r 4 m > 0,5 m tiefer = Veto-Knoten gebaut. Neu: gebaut = Fotozug,
# Klasse ROT ("DOM1-VETO ... Ursache klaeren"), Veto-Eintrag; gestalt_quelle = dachflaeche_aus_umriss.
pr(f1 is not None and len(f1[1]) == len(rf_) and all(np.allclose(a, b) for a, b in zip(f1[1], rf_)) and b1[0].get("klasse") == "ROT" and "DOM1-VETO" in b1[0]["hinweis"]
   and (b1[0].get("gestalt_quelle") or {}).get("werkzeug") == "dachflaeche_aus_umriss" and f0 is not None and "DOM1" not in b0[0]["hinweis"],
   f"T7 Generator: Laser-Veto formt NICHT um (Ring r 4 m z {z_ring(f1[1], 4.0):.2f} = Fotozug {z_ring(rf_, 4.0):.2f}), Klasse {b1[0].get('klasse')}, Beleg '{b1[0]['hinweis'][-120:]}'")
# T8 Wolke stimmt nicht mehr mit: ohne Wolke dasselbe Ergebnis (alt: Mehrheit Laser + Wolke entschied)
f2, b2 = BT.flaeche_aus_foto([list(p) for p in P], dict(D, wolke=None, flaeche_foto=dict(FF, dom1_veto=V)))
pr(b2[0].get("klasse") == "ROT" and len(f2[1]) == len(f1[1]) and all(np.allclose(a, b) for a, b in zip(f2[1], f1[1])),
   f"T8 Wolke ohne Stimme: mit/ohne Wolke gleicher Fotozug, Klasse {b2[0].get('klasse')} (Ring r 4 m z {z_ring(f2[1], 4.0):.2f})")
print("FEHLER:", F); sys.exit(1 if F else 0)

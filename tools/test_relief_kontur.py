#!/usr/bin/env python3
"""test_relief_kontur.py - WANDRELIEF ALS HOEHENSCHICHTEN AUS VEKTORKONTUREN statt Zellraster (26.11.2026, tools/relief_einsatz._koerper_kontur).
Anlass: Kettenlauf 1122zi2, Stufigkeits-Tor ROT in fenster_f03, linien_band_f03, linien_gesims_f01, oeffnung_bogen_f01, uhr_f01 - die roten Zellflanken lagen auf
dem Raster der Wandreliefs (relief_einsatz.koerper, 2-5 cm), vierter Rueckfall 'Raster als Gestalt'. CPU, < 60 s. Werte sind Testgeometrie, keine Objektmasse.
Verwandt: tests/test_stufigkeit_tor.py (Tor), tests/test_zifferblatt_vektor.py (Uhr-Vektorkontur), tools/test_relief_trend.py (Trend).
  1 ROTE PROBE   synthetisches Relief (Raster 2 cm: um 30 Grad gedrehter Quader +4 cm, Scheibe +7 cm, Fuge 4 cm, sanfter Buckel): alter Zellraster-Bau ist im
                 Stufigkeits-Tor ROT ('STUFIGER ALS FOTOTOLERANZ'); derselbe Datensatz mit Vektorschichten 0 % stufig/schraeg, Tor gruen.
  2 TREUE        Volumen +-2 % zum Zellraster-Bau, Guard IoU >= 0,95, Quader/Scheibe/Fuge an der Stelle (Hoehe in der Mitte je Teil, Fuge offen), ein Koerper.
  3 TREND        trend=True (Wand geneigt, Ebene 0,3 m hinter der Wand -> fast alles auf der Klemme): Volumen +-2 %, 0 % stufig.
  4 FALLBACK     Guard verletzt (GUARD_IOU > 1) -> Zellraster wie bisher, KONTUR_BERICHT ok=False mit Grund; OHNE_RELIEF_KONTUR=1 -> Zellraster.
  5 GUARD        verschlucktes/erfundenes Teil >= d_min^2 ist rot, leere Kontur ist rot, Maske = Vektor ist gruen.
  6 MARSCH       Marching Squares: Quadrat 10 x 10 Zellen -> eine Schleife, Flaeche 10 x 10 (+-1 %); Sattel (Schachbrett 2 x 2) gibt geschlossene Schleifen."""
import sys, os, json, io, contextlib, shutil
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from pfade import temp_ordner
import relief_einsatz as RE, stufigkeit_tor as ST
import trimesh

F = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: F.append(text)

PX, TOL = 0.02, 0.01                                                     # Relief-Raster und Fototoleranz (synthetisch)
GEO = dict(art="fassade", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], u0=0.1, u1=3.1, z0=0.0, z1=2.0)


def tri(m):
    M = m.to_mesh(); return trimesh.Trimesh(np.asarray(M.vert_properties)[:, :3].astype(float), np.asarray(M.tri_verts), process=True)


def relief(td, name="r.npz", trend=None):
    W, H = 150, 100; jj, ii = np.meshgrid(np.arange(W), np.arange(H)); u = 0.1 + (jj + .5) * PX; z = (H - 1 - ii + .5) * PX
    c, s = np.cos(np.radians(30)), np.sin(np.radians(30)); du, dz_ = u - 1.0, z - 1.0
    quader = (np.abs(c * du + s * dz_) < 0.35) & (np.abs(-s * du + c * dz_) < 0.2)
    scheibe = np.hypot(u - 2.3, z - 1.1) < 0.4; fuge = np.abs(z - 1.6) < 0.02
    rel = 0.04 * quader + 0.07 * scheibe + 0.015 * np.exp(-((u - 2.2) ** 2 + (z - 0.3) ** 2) / 0.08)
    rel[fuge & (u < 1.6)] = -0.03
    kw = dict(rel=rel.astype(np.float32), a=np.array([0.0, 0.0]), t=np.array([1.0, 0.0]), n=np.array([0.0, -1.0]), u0=0.1, z0=0.0, px=PX)
    if trend: kw.update(trend_je_m=np.array(trend[:2]), ebene_abstand_m=trend[2])
    f = os.path.join(td, name); np.savez(f, **kw); return f, dict(quader=quader, scheibe=scheibe, fuge=fuge & (u < 1.6), u=u, z=z)


def front(T, uu, zz):
    """Vorderste Tiefe (Welt -y) des Netzes auf einem Strahl bei (u, z)."""
    loc, _, _ = T.ray.intersects_location([[uu, -5.0, zz]], [[0.0, 1.0, 0.0]])
    return float(-loc[:, 1].min()) if len(loc) else None


td = temp_ordner("test_relief_kontur_")
try:
    f, Mk = relief(td)
    RE.KONTUR_BERICHT.clear()
    mr = RE.koerper(f, tiefe=0.05, kontur=False, rand_auslauf=False); mk = RE.koerper(f, tiefe=0.05, kontur=True, rand_auslauf=False); inf = RE.KONTUR_BERICHT[-1]
    Tr, Tk = tri(mr), tri(mk)
    sr, sk = ST.messen(Tr, TOL, GEO), ST.messen(Tk, TOL, GEO)
    Ur, Uk = ST.urteil({}, {"z": sr}), ST.urteil({}, {"z": sk})
    pruef(sr["stufig_anteil"] > 0 and any("STUFIGER ALS FOTOTOLERANZ" in r for r in Ur["rot"]),
          f"1 ROTE PROBE Zellraster: stufig {100 * sr['stufig_anteil']:.2f} %, schraeg {100 * sr['schraeg_anteil']:.1f} %, Tor {Ur['rot'][:1]}")
    pruef(sk["stufig_anteil"] == 0 and sk["schraeg_anteil"] == 0 and not Uk["rot"],
          f"1 Vektorschichten: stufig {sk['stufig_anteil']}, schraeg {sk['schraeg_anteil']}, Tor gruen ({mk.num_tri()} statt {mr.num_tri()} Dreiecke)")
    dv = mk.volume() / mr.volume() - 1
    pruef(inf.get("ok") and inf.get("iou", 0) >= 0.95 and abs(dv) <= 0.02 and len(mk.decompose()) == 1,
          f"2 Treue: Volumen {100 * dv:+.2f} %, Guard IoU {inf.get('iou')}, {inf.get('schichten')} Schichten dz {inf.get('dz_m')} m, {len(mk.decompose())} Koerper")
    hq, hs, hw, hf = front(Tk, 1.0, 1.0), front(Tk, 2.3, 1.1), front(Tk, 0.4, 0.4), front(Tk, 0.8, 1.6)
    dzs = inf["dz_m"]
    pruef(hq is not None and abs(hq - 0.045) <= dzs / 2 + 1e-6 and abs(hs - 0.075) <= dzs / 2 + 1e-6 and abs(hw - 0.005) <= dzs / 2 + 1e-6 and hf < hw - 0.01,
          f"2 Gestalt an der Stelle: Quader {hq:.3f} (0,045), Scheibe {hs:.3f} (0,075), Wand {hw:.3f} (0,005), Fuge {hf:.3f} offen")
    # 3 Trend: Ebene 0,3 m HINTER der Wand, geneigt -> fast alles auf der Klemme (wie Schwabentor w01_mono), Rest geschert
    f3, _ = relief(td, "t.npz", trend=(0.02, -0.01, -0.3))
    m3r = RE.koerper(f3, tiefe=0.05, kontur=False, trend=True, versatz=0.3, rand_auslauf=False); m3k = RE.koerper(f3, tiefe=0.05, kontur=True, trend=True, versatz=0.3, rand_auslauf=False)
    s3 = ST.messen(tri(m3k), TOL, GEO); d3 = m3k.volume() / m3r.volume() - 1
    pruef(RE.KONTUR_BERICHT[-1].get("ok") and abs(d3) <= 0.02 and s3["stufig_anteil"] == 0,
          f"3 Trend (geschert): Volumen {100 * d3:+.2f} %, stufig {s3['stufig_anteil']}, Bericht {RE.KONTUR_BERICHT[-1].get('grund') or 'ok'}")
    # 4 Fallback
    alt = RE.GUARD_IOU; RE.GUARD_IOU = 1.01
    o = io.StringIO()
    with contextlib.redirect_stdout(o): m4 = RE.koerper(f, tiefe=0.05, rand_auslauf=False)
    RE.GUARD_IOU = alt; b4 = RE.KONTUR_BERICHT[-1]
    pruef(m4.num_tri() == mr.num_tri() and not b4.get("ok") and "IoU" in b4.get("grund", "") and "FALLBACK" in o.getvalue(),
          f"4 FALLBACK bei verletztem Guard: Zellraster ({m4.num_tri()} Dreiecke), Grund '{b4.get('grund')}'")
    os.environ["OHNE_RELIEF_KONTUR"] = "1"; n_ = len(RE.KONTUR_BERICHT); m5 = RE.koerper(f, tiefe=0.05, rand_auslauf=False); del os.environ["OHNE_RELIEF_KONTUR"]
    pruef(m5.num_tri() == mr.num_tri() and len(RE.KONTUR_BERICHT) == n_, "4 OHNE_RELIEF_KONTUR=1 = alter Stand (Zellraster, kein Konturversuch)")
    # 5 Guard
    dmin = 0.8 * 87 / 1000.0; M_ = np.zeros((60, 60), bool); M_[10:30, 10:30] = True; V_ = M_.copy(); V_[12:18, 12:18] = False
    g_ok = RE._kontur_guard([M_], [M_.copy()], PX, dmin); g_leer = RE._kontur_guard([M_], [np.zeros_like(M_)], PX, dmin)
    M2 = M_.copy(); M2[40:50, 40:50] = True; g_vs = RE._kontur_guard([M2], [M_], PX, dmin); g_er = RE._kontur_guard([M_], [M2], PX, dmin)
    pruef(g_ok["ok"] and not g_leer["ok"] and not g_vs["ok"] and "verschluckt" in g_vs["grund"] and not g_er["ok"] and "erfunden" in g_er["grund"],
          f"5 Guard: gleich gruen, leer rot ({g_leer['grund'][:30]}), verschluckt rot, erfunden rot")
    # 5b Guard-Toleranz (Handprobe 26.11.: 5 Fassaden-Reliefs unnoetig im Fallback): Randbuckel, dessen Zellmitten die Kontur um < tol verfehlt, ist gedeckt;
    #    1 Zelle breiter Streifen zaehlt nicht; ein ganz fehlender Teil bleibt rot
    M3 = np.zeros((60, 60), bool); M3[20:40, 0:2] = True; M3[20:24, 1] = M3[36:40, 1] = False; V3 = M3.copy(); V3[:, 0] = False
    g_rb = RE._kontur_guard([M3], [V3], PX, dmin); M4 = np.zeros((60, 60), bool); M4[5:55, 30] = True
    g_st = RE._kontur_guard([M4], [np.zeros_like(M4)], PX, dmin); M5 = M3.copy(); M5[20:40, 40:44] = True
    g_fe = RE._kontur_guard([M5], [V3], PX, dmin)
    pruef("verschluckt" not in g_rb["grund"] and "verschluckt" not in g_st["grund"] and not g_fe["ok"] and "verschluckt" in g_fe["grund"],
          f"5b Guard-Toleranz: Randbuckel nicht verschluckt (nur IoU des Kleinstfalls: {g_rb['grund'][:28]}), 1-Zellen-Streifen kein Teil, fehlender 4x20-Teil rot ({g_fe['grund'][:30]})")
    # 6 Marching Squares
    Q = np.zeros((20, 20)); Q[5:15, 5:15] = 1.0; S = RE._marsch_konturen(Q); A = abs(RE._flaeche(S[0])) if S else 0
    Sd = np.zeros((6, 6)); Sd[2, 2] = Sd[3, 3] = 1.0; S2 = RE._marsch_konturen(Sd)
    pruef(len(S) == 1 and abs(A - 100) <= 1.0 and len(S2) >= 1 and all(len(s_) >= 3 for s_ in S2),
          f"6 Marching Squares: Quadrat {len(S)} Schleife, Flaeche {A:.1f} (100); Sattel {len(S2)} Schleife(n)")
finally:
    shutil.rmtree(td, ignore_errors=True)
print("FEHLER: %d" % len(F) if F else "ALLE BESTANDEN (Wandrelief als Vektorschichten: rote Probe, Treue, Trend, Fallback, Guard, Marching Squares)")
sys.exit(1 if F else 0)

#!/usr/bin/env python3
"""test_stufigkeit_tor.py - fester synthetischer Test des STUFIGKEITS-TORS (25.11.2026, tools/stufigkeit_tor.py; ERKENNTNISSE 25.11. "Hoehenfeld als Gestalt
zum DRITTEN Mal" - Uhr 1122zd verpixelt). CPU, < 60 s. Verwandt: tests/test_zifferblatt_vektor.py (Zweig agent-uhr), tools/test_bestand_tor.py, tools/test_vorbau_keine_treppe.py.
Werte sind Testgeometrie, kein Objektmass (keine Schwabentor-Werte).
  1 MESSUNG   synthetisches Zifferblatt (36 Striche unter allen Winkeln): Vektorbau (senkrecht hochgezogene Kontur) 0 % stufig/schraeg; ALTER Hoehenfeld-Bau
              (tools/relief_einsatz.koerper im Raster 2,32 cm) deutlich stufig und mehr Ecken/m.
  2 NULLKONTROLLE  derselbe Stand gegen sich selbst: d = 0, rc 0.
  3 ROTE PROBE BESTAND  Bestand = Vektorbau, neu = Hoehenfeld -> rc 7, 'STUFIGER ALS BESTAND' fuer die Zone.
  4 ROTE PROBE FOTO     Hoehenfeld ohne Bestand und Hoehenfeld gegen Hoehenfeld-Bestand -> rc 7, 'STUFIGER ALS FOTOTOLERANZ' (kein Bestand-Grund im zweiten Fall).
  5 KEIN FEHLALARM  Rundteil mit glatter Haube (48-Eck) + einzelnem Fasenring, Kasten mit Absatz (Vorbau) -> 0 % stufig, gruen.
  6 FOTOTOLERANZ  aus einer Messkamera: Abstand / f_px x max(2 px, rms_px), gekappt auf d_min/2; ohne Kamera d_min/2.
  7 NICHT GEMESSEN  keine Zone -> rc 7 'NICHT GEMESSEN' (nie still gruen).
  8 KETTE     gesamtkette.stufigkeit_urteil: Zeile 'STUFIGKEIT ROT: <zone>', rote Notiz, Liste (rc 6); Bericht fehlt -> 'STUFIGKEIT NICHT GEMESSEN' rot.
  9 MERGE-SPERRE  stufigkeit_tor.json mit 'rot' -> merge_sperre.sh Exit 1 'STUFIGKEIT ROT'; ohne -> Exit 0."""
import sys, os, json, io, contextlib, subprocess, time, shutil
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.join(os.path.dirname(HIER), "tools"); sys.path.insert(0, TOOLS)
from pfade import temp_ordner
import stufigkeit_tor as ST, relief_einsatz as RE
import trimesh
from manifold3d import CrossSection as CS, Manifold

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

RA, RI, HO, PX, TOL = 1.5, 1.0, 0.03, 0.0232, 0.022                       # Scheibe, Zeichenhoehe, ALTES Relief-Raster, Fototoleranz (synthetisch)
GEO = dict(art="fassade", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], u0=0.5, u1=4.5, z0=0.5, z1=4.5)


def striche():
    P = []
    for n_ in range(12):
        a = np.radians(30 * n_ + 3 * (n_ % 2)); c, s = np.cos(a), np.sin(a); R = np.array([[c, s], [-s, c]])
        for o in (-0.11, 0.0, 0.11):
            P.append(np.array([[o - 0.035, RI + 0.08], [o + 0.035, RI + 0.08], [o + 0.035, RA - 0.10], [o - 0.035, RA - 0.10]]) @ R.T)
    return P


def tri(m):
    M = m.to_mesh(); return trimesh.Trimesh(np.asarray(M.vert_properties)[:, :3].astype(float), np.asarray(M.tri_verts), process=True)


def vektorbau():
    m = CS.circle(RA, 256).extrude(0.05).translate((0, 0, -0.05)) + CS(striche()).extrude(HO + 0.005).translate((0, 0, -0.005))
    return tri(m.transform(np.array([[1, 0, 0, 2.5], [0, 0, -1, 0], [0, 1, 0, 2.5]], float)))      # lokal (u, z, w) -> Welt (x = u, y = -w, z)


def hoehenfeldbau(td):
    import cv2
    N = int(np.ceil(2 * RA / PX)); g = (np.arange(N) + .5) * PX - RA; X, Y = np.meshgrid(g, -g); msk = np.zeros((N, N), np.uint8)
    for p in striche():
        q = np.c_[(p[:, 0] + RA) / PX - .5, (RA - p[:, 1]) / PX - .5]; cv2.fillPoly(msk, [np.round(q * 16).astype(np.int32)], 1, shift=4)
    f = os.path.join(td, "zb.npz")
    np.savez(f, rel=np.where(np.hypot(X, Y) <= RA, 0.0, -0.04) + HO * msk, a=np.array([2.5 - RA, 0.0]), t=np.array([1.0, 0.0]), n=np.array([0.0, -1.0]),
             u0=0.0, z0=2.5 - RA, px=PX)
    return tri(RE.koerper(f, tiefe=0.05, rand_auslauf=False, kontur=False))      # ALTER Weg = Zellraster (seit 26.11. nur noch Fallback)


def rundteil():
    """Turmaufsatz: Zylinder (48-Eck) + Fasenring (3 cm, 45 Grad) + Kegelhaube - glatte Kruemmung und eine einzelne Fase, keine Treppe."""
    prof = [(0.0, 0.0), (1.0, 0.0), (1.0, 2.0), (1.03, 2.0), (1.0, 2.03), (1.0, 2.5), (1.15, 2.5), (0.0, 4.0)]
    return tri(Manifold.revolve(CS([np.array(prof)]), 48).translate((5.0, 5.0, 0.0)))


def kasten():
    """Vorbau: Kasten mit Absatz (Gesims) und Fenster-Nische - nur achsgerechte Flaechen."""
    m = Manifold.cube((3.0, 0.8, 2.5)) + Manifold.cube((3.2, 0.9, 0.1)).translate((-0.1, -0.05, 2.5)) - Manifold.cube((0.6, 0.2, 1.0)).translate((1.2, -0.05, 0.8))
    return tri(m.translate((0.5, -0.8, 0.5)))


td = temp_ordner("test_stufigkeit_tor_")
try:
    V, H = vektorbau(), hoehenfeldbau(td)
    mv, mh = ST.messen(V, TOL, GEO), ST.messen(H, TOL, GEO)
    pruef(mv["stufig_anteil"] == 0 and mv["schraeg_anteil"] == 0, f"1 Vektorbau: {mv['dreiecke']} Dreiecke, stufig {mv['stufig_anteil']}, schraeg {mv['schraeg_anteil']}, {mv['ecken_je_m']} Ecken/m")
    pruef(mh["stufig_anteil"] > 0.02 and mh["ecken_je_m"] > 2 * mv["ecken_je_m"] and mh["zelle_flanke_m"] and mh["zelle_flanke_m"] < 2 * PX,
          f"1 Hoehenfeld-Bau (alter Weg): {mh['dreiecke']} Dreiecke, stufig {100 * mh['stufig_anteil']:.1f} %, schraeg {100 * mh['schraeg_anteil']:.1f} %, "
          f"{mh['ecken_je_m']} Ecken/m, Flanke {mh['zelle_flanke_m']} m (Raster {PX})")
    gj = os.path.join(td, "geo.json"); json.dump({"uhr_test": GEO}, open(gj, "w"))
    def ordner(name, m):
        d = os.path.join(td, name); os.makedirs(d, exist_ok=True)
        if m is not None: m.export(os.path.join(d, "uhr_test.stl"))
        return d
    dv, dh, dl = ordner("vektor", V), ordner("hoehenfeld", H), ordner("leer", None)
    def lauf(*arg):
        aus = os.path.join(td, "aus.json"); o = io.StringIO()
        with contextlib.redirect_stdout(o): rc = ST.main(["--einheit", "m", "--geo", gj, "--toleranz", str(TOL), "--aus", aus] + list(arg))
        return rc, json.load(open(aus)), o.getvalue()
    rc, J, o = lauf("--zonen_dir", dv, "--bestand_dir", dv)
    b = J["zonen"]["uhr_test"]["bestand"]
    pruef(rc == 0 and not J["rot"] and b["stufig"]["d"] == 0 and b["ecken"]["d"] == 0, f"2 NULLKONTROLLE Vektor gegen sich: rc {rc}, d {b['stufig']['d']}/{b['ecken']['d']}")
    rc, J, o = lauf("--zonen_dir", dh, "--bestand_dir", dv)
    pruef(rc == ST.RC_ROT and any("uhr_test STUFIGER ALS BESTAND" in r for r in J["rot"]) and "STUFIGKEIT ROT: uhr_test" in o,
          f"3 ROTE PROBE Bestand Vektor -> neu Hoehenfeld: rc {rc}, {J['rot'][:2]}")
    pruef(os.path.exists(os.path.join(td, "stufigkeit_uhr_test.jpg")), "3 Bild der roten Zone geschrieben (stufigkeit_uhr_test.jpg)")
    rc, J, o = lauf("--zonen_dir", dv, "--bestand_dir", dh)
    pruef(rc == 0 and not J["rot"], f"3 umgekehrt (Hoehenfeld -> Vektor) ist gruen: rc {rc}")
    rc, J, o = lauf("--zonen_dir", dh)
    pruef(rc == ST.RC_ROT and any("STUFIGER ALS FOTOTOLERANZ" in r for r in J["rot"]), f"4 ROTE PROBE Foto ohne Bestand: rc {rc}, {J['rot'][:1]}")
    rc, J, o = lauf("--zonen_dir", dh, "--bestand_dir", dh)
    pruef(rc == ST.RC_ROT and J["rot"] and not any("ALS BESTAND" in r for r in J["rot"]), f"4 Hoehenfeld gegen Hoehenfeld-Bestand: nur Foto-Grund ({J['rot'][:1]})")
    # 5 kein Fehlalarm
    for nm, m, g in (("rund", rundteil(), dict(art="rund", achse=[5.0, 5.0], r=1.15, z0=0, z1=4)), ("kasten", kasten(), GEO)):
        r_ = ST.messen(m, TOL, g)
        pruef(r_["stufig_anteil"] == 0, f"5 {nm}: stufig {r_['stufig_anteil']}, schraeg {100 * r_['schraeg_anteil']:.1f} %, {r_['ecken_je_m']} Ecken/m")
    # 6 Fototoleranz aus einer Messkamera (Kamera 20 m vor der Zone, f 4000 px, rms 1,5 px -> 20/4000 x 2 = 1,0 cm)
    od = os.path.join(td, "obj"); os.makedirs(os.path.join(od, "messprotokoll"))
    json.dump(dict(kamera=dict(rvec=[0.0, 0.0, 0.0], t=[0.0, 0.0, 20.0], f_px=4000.0, cx=2000, cy=1500, rms_px=1.5)), open(os.path.join(od, "messprotokoll", "K-f1.json"), "w"))
    json.dump(dict(kamera=dict(rvec=[0.0, 0.0, 0.0], t=[0.0, 0.0, 20.0], f_px=4000.0, cx=2000, cy=1500, rms_px=3.0)), open(os.path.join(od, "messprotokoll", "K-f2.json"), "w"))
    t1, q1 = ST.toleranz_fotos(od, ["f1", "f2", "fehlt"], [0.0, 0.0, 0.0]); t0, q0 = ST.toleranz_fotos(od, ["fehlt"], [0.0, 0.0, 0.0])
    json.dump(dict(kamera=dict(rvec=[0.0, 0.0, 0.0], t=[0.0, 0.0, 200.0], f_px=1000.0, cx=2000, cy=1500)), open(os.path.join(od, "messprotokoll", "K-f3.json"), "w"))
    t3, q3 = ST.toleranz_fotos(od, ["f3"], [0.0, 0.0, 0.0]); dm = ST.D_MIN_H0_MM * 87 / 1000.0
    pruef(abs(t1 - 0.010) < 1e-9 and "f1" in q1 and abs(t0 - dm / 2) < 1e-9 and "keine Messkamera" in q0 and abs(t3 - dm / 2) < 1e-9 and "gekappt" in q3,
          f"6 Fototoleranz: feinstes Foto {t1 * 100:.2f} cm ({q1}), ohne Kamera {t0 * 100:.2f} cm, grob gekappt {t3 * 100:.2f} cm")
    # 7 nicht gemessen
    rc, J, o = lauf("--zonen_dir", dl)
    pruef(rc == ST.RC_ROT and any("NICHT GEMESSEN" in r for r in J["rot"]), f"7 keine Zone -> rc {rc}, {J['rot']}")
    # 8 Kette
    import gesamtkette as GK
    GK.notiz = lambda B_, name, ok, **k: B_["schritte"].append(dict(stufe=name, ok=ok, **k))
    rc, J, o = lauf("--zonen_dir", dh, "--bestand_dir", dv); ap_ = os.path.join(td, "aus.json"); Bk = dict(schritte=[]); L = []; out = io.StringIO()
    with contextlib.redirect_stdout(out): GK.stufigkeit_urteil(Bk, 7, ap_, time.time() - 5, L)
    pruef(L and "STUFIGKEIT ROT: uhr_test" in out.getvalue() and Bk["schritte"][-1]["ok"] is False, f"8 Kette: Zeile + rote Notiz + Liste ({len(L)} Eintraege)")
    Bk = dict(schritte=[]); L = []
    with contextlib.redirect_stdout(io.StringIO()): GK.stufigkeit_urteil(Bk, 1, os.path.join(td, "gibtsnicht.json"), time.time(), L)
    pruef(L and "STUFIGKEIT NICHT GEMESSEN" in L[0] and Bk["schritte"][-1]["ok"] is False, f"8 Bericht fehlt -> {L[:1]}")
    # 9 Merge-Sperre
    wz = os.path.join(td, "modelle"); os.makedirs(os.path.join(wz, "obj_t", "audit"))
    shutil.copy(ap_, os.path.join(wz, "obj_t", "audit", "stufigkeit_tor.json"))
    json.dump(dict(zeit="x", rueckschritt=[]), open(os.path.join(wz, "obj_t", "audit", "bestand_tor.json"), "w"))
    env = dict(os.environ, RCPARK_MERGE_SPERRE_WURZEL=wz)
    r = subprocess.run(["bash", os.path.join(TOOLS, "merge_sperre.sh"), "obj_t"], capture_output=True, text=True, env=env)
    r2 = subprocess.run(["bash", os.path.join(TOOLS, "merge_sperre.sh")], capture_output=True, text=True, env=env)
    pruef(r.returncode == 1 and "STUFIGKEIT ROT" in r.stdout and "uhr_test" in r.stdout and r2.returncode == 1, f"9 merge_sperre mit Stufigkeit rot: Exit {r.returncode}/{r2.returncode}")
    json.dump(dict(zeit="y", rot=[]), open(os.path.join(wz, "obj_t", "audit", "stufigkeit_tor.json"), "w"))
    r = subprocess.run(["bash", os.path.join(TOOLS, "merge_sperre.sh"), "obj_t"], capture_output=True, text=True, env=env)
    pruef(r.returncode == 0, f"9 ohne Rot frei: Exit {r.returncode}")
finally:
    shutil.rmtree(td, ignore_errors=True)
if FEHLER: print("FEHLER test_stufigkeit_tor:", len(FEHLER)); sys.exit(1)
print("ALLE BESTANDEN (Stufigkeits-Tor: Vektor 0 %, Hoehenfeld rot gegen Bestand und Fototoleranz, Nullkontrolle, kein Fehlalarm Rund/Kasten, Kette + Merge-Sperre)")

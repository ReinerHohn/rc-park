#!/usr/bin/env python3
"""bruecke_ba_flach.py <teil> <orig> [--m-je X]   (23.11.2026)

FLACHHEITS-PROBE: Ist die Eigenverformung eines neu gerechneten Teils ein Mapper-Artefakt (Teil steckt nicht im Minimum) oder ein schwach bestimmter Modus
seiner eigenen Daten (auch die WAHREN Posen erklaeren die Beobachtungen fast gleich gut)? Setzt die Kameras des Teils auf die Posen des Ursprungsmodells (per
beste Sim3 in den Rahmen des Teils), Punkte mit festen Posen/Intrinsik neu ausgleichen (Cauchy 1,5 px), Rueckprojektionsfehler gegen den eigenen Stand.
Danach ein freier BA ab den wahren Posen: wohin laeuft er (zurueck zur Teilform = Teilform ist das bessere Minimum; bleibt bei der Wahrheit = flach)?"""
import os, sys, argparse, numpy as np, pycolmap
T = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, T)
import bruecke_ba as BB, seiten_eck_koppeln as EK
from sim3_robust import sim3_meter, anwenden


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("teil"); ap.add_argument("orig"); ap.add_argument("--m-je", type=float, default=1.0); a = ap.parse_args()
    r, o = pycolmap.Reconstruction(a.teil), pycolmap.Reconstruction(a.orig); on = {im.name: im for im in o.images.values() if im.has_pose}
    ids = [i for i in r.reg_image_ids() if r.images[i].name in on]; C = np.array([r.images[i].projection_center() for i in ids]); Y = np.array([on[r.images[i].name].projection_center() for i in ids])
    M = sim3_meter(Y, C, schwelle_m=float("inf"), min_anteil=0)["M"]; s, Rm, tm = EK.zerlegen(M)   # Wahrheit -> Rahmen des Teils
    info = dict(klasse={}, ids_b=set()); f_eigen = float(np.median(BB.fehler(r, info)["a"])); c0 = BB.zentren(r, ids)
    w = pycolmap.Reconstruction(r)
    for i in ids:
        cw = on[w.images[i].name].cam_from_world(); R = np.asarray(cw.rotation.matrix()) @ Rm.T; t = s * np.asarray(cw.translation) - R @ tm
        w.frame(w.images[i].frame_id).rig_from_world = BB._rigid(R, t)
    for i in set(w.reg_image_ids()) - set(ids): w.deregister_frame(w.images[i].frame_id)
    f_vor = float(np.median(BB.fehler(w, info)["a"]))
    BB._ba(w, sorted(w.reg_image_ids()), konstant=sorted(w.reg_image_ids()), skala=1.5)
    f_wahr = float(np.median(BB.fehler(w, info)["a"])); cw0 = BB.zentren(w, ids)
    BB._ba(w, sorted(w.reg_image_ids()), skala=1.5, eichung_zwei=True); f_frei = float(np.median(BB.fehler(w, info)["a"])); cw1 = BB.zentren(w, ids)
    n = sorted(c0); A0 = np.array([c0[k] for k in n]); W0 = np.array([cw0[k] for k in n]); W1 = np.array([cw1[k] for k in n])
    def abst(X, Z):
        m = sim3_meter(X, Z, schwelle_m=float("inf"), min_anteil=0)["M"]; return round(float(np.median(np.linalg.norm(anwenden(m, X) - Z, axis=1))) / s * a.m_je, 3)
    print(f"FLACH {os.path.basename(os.path.dirname(a.teil.rstrip('/')))}: eigen {f_eigen:.3f} px | wahre Posen roh {f_vor:.2f} px, Punkte neu {f_wahr:.3f} px | "
          f"freier BA ab Wahrheit {f_frei:.3f} px | Abstand Teil-Wahrheit {abst(A0, W0)} m, frei-Ende zur Wahrheit {abst(W1, W0)} m, zum Teil {abst(W1, A0)} m")


if __name__ == "__main__": main()

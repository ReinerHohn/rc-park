#!/usr/bin/env python3
"""test_ecken_fotowahl_pose.py - Posen-/Herkunftsfilter der Ecken-Fotowahl (14.12.2026, synthetisch, < 2 s). Tore: Doku/projekt/pipeline/ecken_klickseite_1214/regel_fotowahl.md T1.
Aufruf: tools/py tools/test_ecken_fotowahl_pose.py   rc 0 = alles ok.
Verwandt: tools/ecken_fotowahl.py (pose_guete, pose_filter), tools/ecken_klickseite.py."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import ecken_fotowahl as EF

F = 0
def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1

def K(**kw):
    d = dict(rvec=[0, 0, 0], t=[0, 0, 5], f_px=2000.0, cx=1000.0, cy=1500.0, k1=0.0); d.update(kw); return d
def kand(name, k): return (100.0, 0.0, 0.0, np.zeros(3), name, k, "/x/" + name + ".jpg")

web_gut = K(rest_px_median=1.2, inlier_je_wand={"0": 900, "1": 400, "2": 3000})
web_1wand = K(rest_px_median=4.97, inlier_je_wand={"0": 15, "1": 4, "2": 2662, "3": 12})
web_rest = K(rest_px_median=9.0, inlier_je_wand={"0": 500, "1": 600})
buendel = K(sfm_guete=dict(klasse="gut", n_beob=704), rms_px=0.8, bild=[3000, 4000])
schlecht = K(sfm_guete=dict(klasse="schlecht", n_beob=90))
zusatz = K(sfm_guete=dict(n_beob=596))              # Handy-Zusatz: nur n_beob, keine Klasse
ohne = K()                                          # gar kein Beleg

ok, g, w = EF.pose_guete(web_1wand); pruef(not ok and "Wand" in g, f"Pose nur an einer Wand verworfen ({g})")
ok, g, w = EF.pose_guete(web_rest); pruef(not ok and "Restfehler" in g, f"Restfehler 9 px verworfen ({g})")
ok, g, w = EF.pose_guete(schlecht); pruef(not ok and "schlecht" in g, f"SfM schlecht verworfen ({g})")
ok, g, w = EF.pose_guete(ohne); pruef(not ok and "ohne" in g, f"ganz ohne Posenbeleg verworfen ({g})")
for nm, k in (("Web-Foto gut belegt", web_gut), ("Buendel gut", buendel), ("Zusatz n_beob", zusatz)):
    ok, g, w = EF.pose_guete(k); pruef(ok, f"{nm} bleibt ({g or 'ok'})")
pruef(EF.herkunft("commons_orig2__082") == "web" and EF.herkunft("eigen__IMG_1") == "eigen" and EF.herkunft("dl_openverse__ov_1") == "web" and EF.herkunft("video_frames_x__vf_1") == "video", "Herkunft aus Namenspraefix")

kl = [kand("commons_orig2__082", web_1wand), kand("dl_commons__025", web_gut), kand("eigen__IMG_1", buendel), kand("IMG_2", zusatz)]
ok_k, weg = EF.pose_filter(kl)
pruef([c[4] for c in ok_k] == ["dl_commons__025", "eigen__IMG_1", "IMG_2"], f"pose_filter behaelt 3, verwirft Ampel-Foto ({[c[4] for c in ok_k]})")
pruef(len(weg) == 1 and weg[0][0] == "commons_orig2__082" and weg[0][1] and weg[0][2] == "web", f"Ausgabe nennt Name, Grund, Herkunft ({weg})")
pruef("1 Fotos wegen Pose/Herkunft" in EF.filter_zeile(weg), f"Kopfzeile: {EF.filter_zeile(weg)}")
pruef("0 Fotos" in EF.filter_zeile([]), f"Kopfzeile ohne Verluste ist sichtbar: {EF.filter_zeile([])}")
print("FEHLER gesamt:", F); sys.exit(1 if F else 0)

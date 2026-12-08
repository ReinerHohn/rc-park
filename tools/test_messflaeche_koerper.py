#!/usr/bin/env python3
"""test_messflaeche_koerper.py - Messflaeche (Wandbild) und Koerper (Bau) muessen dieselbe Tiefe haben (TOR123/TOR102-Rest, 08.12.2026).

Befund TOR123 (Lauf main1207c, West f03): Fenster z 17,8 F1 0,358 -> 0,208, oberes Fenster u +0,95 z 34,31 'fehlt' gegenueber Bestand; ALLE f03-Fenster
lagen hoeher als in main1206d (+0,04 bei z 11, +0,09 bei z 18, +0,15 bei z 23, +0,27/+0,34 bei z 34-35). Ursache-KLASSE: die Messflaeche des Wandbilds
bekam seit ABW106 einen ANZUG w(z) = -0,096 - 0,00592 (z - 17,65) (Korrektur 'messflaeche_anzug', von main1206d um 22:28 geschrieben, erst ab main1207c
gelesen), der Koerper bleibt lotrecht bei w ~ 0 (bauteile.NUR_MESSFLAECHE). Wandbild-Leser (nischen_fenster, schlitze_wandbild, ortsteine, loch_gewaende,
oeffnung_bauart ...) setzen (u, z) des Wandbilds unveraendert auf den Koerper -> Hoehenversatz dz = dw * tan(Blickhoehe) des Bezugsfotos. Beleg: die
1207c-Hoehen ueber den Bezugsstrahl (IMG_20261123_153436, tan 0,5-1,8) auf w = 0 zurueckgerechnet ergeben die 1206d-Hoehen auf 0,6-7 cm.
Regel: der Anzug gilt fuer die Messflaeche nur, wenn er ueber die GANZE Wandhoehe hoechstens ANZUG_KOERPER_MAX_M neben der Koerperwand (Wandversatz)
liegt - vorher nur bei z_ref gegen 0,15 m geprueft.

  A ROTE PROBE echter f03-Anzug (main1207c) gegen lotrechten Koerper w 0: wird verworfen, laut, mit Abweichung oben.
  B Physik: Bezugsstrahl mit tan 1,8 -> der abgelehnte Anzug verschiebt z 34 um > Druckmass; ein angenommener Anzug (<= Grenze) um <= halbes Druckmass.
  C kleiner Anzug (f02-artig, Hub 2 cm, auf dem Wandversatz) bleibt angenommen; RCPARK_MESSFLAECHE_ANZUG=aus wie bisher.
CPU, < 2 s. Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_messflaeche_koerper.py"""
import os, sys, json, tempfile
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import fassade_ortho as FO
fehler = []


def pruef(ok, text):
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: fehler.append(text)


O = [-1.5459415024223213, 21.216985409295155]; D = [-0.9991775400966542, -0.04054927084916809]; N = [-0.04054927084916809, 0.9991775400966542]
F03 = dict(id="f03", o=O, d=D, n=N, u=[-5.095, 6.672], z=[-0.028, 36.421])
MA_F03 = dict(id="ma_f03", ebene="f03_wand", art="messflaeche_anzug", fassade="f03", o=O, d=D, n=N, w_a=-0.096, c_z=-0.00592, z_ref=17.65, angenommen=True)


def objekt_mit(korr, d):
    od = os.path.join(d, "obj"); os.makedirs(os.path.join(od, "audit"), exist_ok=True); ob = os.path.join(od, "objekt.json"); json.dump({}, open(ob, "w"))
    json.dump(dict(korrekturen=korr), open(os.path.join(od, "audit", "schleife_korrekturen.json"), "w")); return ob


grenze = getattr(FO, "ANZUG_KOERPER_MAX_M", None)
pruef(grenze is not None and 0 < grenze <= 0.05, f"Grenze ANZUG_KOERPER_MAX_M vorhanden ({grenze})")
grenze = grenze or 0.02

with tempfile.TemporaryDirectory() as d:
    # ---------- A echter f03-Anzug gegen den lotrechten Koerper (Wandversatz 0,0 = LoD2-Ebene, wie fassaden.json main1207c)
    ob = objekt_mit([MA_F03], d)
    az, h = FO.messflaeche_anzug(ob, dict(F03), 0.0)
    pruef(az is None, f"ROTE PROBE f03 main1207c: Anzug -5,9 mm/m (w oben -0,21 m) neben lotrechtem Koerper verworfen (war: angenommen {az})")
    pruef(h.startswith("Anzug") and "verworfen" in h and "Koerper" in h, f"laut, Grund nennt Koerper: '{h[:150]}'")

    # ---------- B Physik des Hoehenversatzes (Bezugsfoto f03: Kamera 18,6 m vor der Wand, Augenhoehe 1,66 m -> tan 1,8 bei z 35)
    def dz_bezug(w_mess, z_true, wC=18.61, zC=1.66):
        """Merkmal liegt auf dem Koerper (w 0, z_true); das Wandbild bildet es auf der Messflaeche w_mess(z) ab -> z im Wandbild (Fixpunkt) minus z_true."""
        z = z_true
        for _ in range(30): z = zC + (z_true - zC) * (wC - w_mess(z)) / wC
        return z - z_true
    druck = 0.8e-3 * 87
    w_echt = lambda z: MA_F03["w_a"] + MA_F03["c_z"] * (z - MA_F03["z_ref"])
    dz_alt = dz_bezug(w_echt, 34.0)
    pruef(dz_alt > druck, f"Anzug f03 verschiebt z 34 im Wandbild um {dz_alt:+.3f} m (> Druckmass {druck:.3f}; gemessen 1207c +0,27..+0,34)")
    dz_neu = dz_bezug(lambda z: -grenze, 34.0)
    pruef(abs(dz_neu) <= druck / 2 + 1e-9, f"an der Grenze ({grenze} m) hoechstens halbes Druckmass: {dz_neu:+.3f} m")

    # ---------- C kleiner Anzug auf dem Wandversatz bleibt; Schalter aus wie bisher
    klein = dict(MA_F03, id="ma_fk", w_a=-0.446, c_z=-0.0006, z_ref=16.64)
    ob2 = objekt_mit([klein], os.path.join(d, "k"))
    az2, h2 = FO.messflaeche_anzug(ob2, dict(F03), -0.446)
    pruef(az2 is not None and abs(az2["c_z"] + 0.0006) < 1e-9, f"kleiner Anzug (Hub 2 cm) auf dem Wandversatz bleibt angenommen ({h2 or az2['quelle']})")
    os.environ["RCPARK_MESSFLAECHE_ANZUG"] = "aus"
    az3, h3 = FO.messflaeche_anzug(ob2, dict(F03), -0.446); os.environ.pop("RCPARK_MESSFLAECHE_ANZUG")
    pruef(az3 is None and "aus" in h3, "RCPARK_MESSFLAECHE_ANZUG=aus wie bisher")

print("FEHLER: " + str(len(fehler)) if fehler else "ALLE OK")
sys.exit(1 if fehler else 0)

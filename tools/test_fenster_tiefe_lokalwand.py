#!/usr/bin/env python3
"""test_fenster_tiefe_lokalwand.py - fenster_tiefe_tor misst 'hinten/vorn' gegen die Wand UM DEN KASTEN, nicht gegen die haeufigste Tiefe der ganzen Fassade
(07.12.2026, Befund TOR119), < 10 s, nur CPU.

Befund Lauf main1207b (Schwabentor-1122 Sued f01): das vergitterte Stichbogenfenster u -0,64..0,34 z 23,1..24,6 (Erkenner 6 von 6 Stimmen) wurde VERWORFEN
(hinten 0 %, vorn 18 %). In main1206d stand derselbe Ort nur als grosser Aussenkasten (OWLv2 'gothic window', 3 Stimmen; Ring 69 % < 70 % -> kein Urteil);
in main1207b stimmte der Erkenner fuer diesen Kasten 'gaube' (4 Stimmen) - die innere Zone kam allein ins Tor. Gemessen (tiefe_f01.npz beider Laeufe bitgleich):
wand_versatz_m der Fassade -0,30 (haeufigste Tiefe der GANZEN Wand), Ring 0,5 m um das Fenster -0,20 (Quartile -0,25/-0,20), Fensterkern -0,25..-0,35.
Gegen -0,30 ist nichts 'hinten' (< -0,40), gegen die Wand am Ort (-0,20) liegen 32 % > 0,1 m dahinter = Nische. Die Fassade ist nicht eben (Anzug, Versatz
je Hoehe; wandlage_fotokanten.py misst f03 21 cm Hub) - eine Nische ist ein Ruecksprung gegen die UMGEBENDE Wand.
Klasse: Bezugsebene global statt lokal. Fix: Bezug = Median der sicheren Ringzellen (0,5 m) im Wandband der Fassade (ww - hinten .. ww + vorn); zu wenige -> ww.
Faelle (synthetisch, ww -0,30, Wand am Ort -0,20, Loch 0,9 x 1,2 m > 2 x Sweep-Mittelung, also KEIN Schutz durch loch_unter_aufloesung):
  A  Fenster, Kern -0,34 (0,14 hinter der Wand am Ort)      -> bleibt
  B  helles Konsolenfeld auf Wandtiefe am Ort (-0,20)        -> verworfen (keine Nische, wie bisher)
  C  Feld mit Streben 0,5 m davor (vorn >= 20 %)             -> verworfen
  D  Bezug fehlt (Ring unsicher) -> wie bisher ww, Urteil 'kein Urteil'
ROT-PROBE: auf dem Stand vor dem Fix faellt A weg (= TOR119)."""
import sys, os, json, subprocess, numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from pfade import temp_ordner
import cv2

F = 0
def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F += 1

T = temp_ordner("test_fenster_tiefe_lokalwand_"); au = os.path.join(T, "audit"); fo = os.path.join(T, "fassade")
for p_ in (au, fo): os.makedirs(p_, exist_ok=True)
U0, Z1, C, H, W = -6.0, 14.0, 0.04, 350, 300
WAND, SAND, DUNKEL = (200, 205, 212), (95, 108, 165), (25, 25, 30)
im = np.zeros((H, W, 3), np.uint8); im[:] = WAND
px = lambda u, z: (int(round((u - U0) / C)), int(round((Z1 - z) / C)))
def kasten(u0, u1, z0, z1, farbe):
    a, b = px(u0, z1), px(u1, z0); cv2.rectangle(im, a, b, farbe, -1)
WW, WORT = -0.30, -0.20
w = np.full((H, W), WW, np.float32); g = np.ones((H, W), bool)
def tiefe(u0, u1, z0, z1, wert, jede=1):
    a, b = px(u0, z1), px(u1, z0); w[a[1]:b[1]:jede, a[0]:b[0]] = wert
# Wand am Ort (oberer Teil der Fassade) 10 cm vor der haeufigsten Tiefe - wie Sued f01 z 23-25
tiefe(-6.0, 6.0, 6.0, 14.0, WORT)
# A: Gewaende 1,3 x 1,6 m, Loch 0,9 x 1,2 m, Kern 0,14 hinter der Wand am Ort
kasten(-4.6, -3.3, 9.8, 11.4, SAND); kasten(-4.4, -3.5, 10.0, 11.2, DUNKEL); tiefe(-4.3, -3.6, 10.1, 11.1, WORT - 0.14)
# B: helles Feld (Wandfarbe im Sandsteinrahmen), Wandtiefe am Ort
kasten(-1.0, 0.2, 10.0, 11.6, SAND); kasten(-0.9, 0.1, 10.1, 11.5, WAND)
# C: Feld mit Streben davor (jede zweite Zeile 0,5 m vor der Wand am Ort)
kasten(1.5, 2.5, 10.0, 11.4, SAND); kasten(1.6, 2.4, 10.1, 11.3, DUNKEL); tiefe(1.4, 2.6, 9.9, 11.5, WORT + 0.5, jede=2)
# D: Fenster wie A, Ring unsicher
kasten(4.0, 5.3, 9.8, 11.4, SAND); kasten(4.2, 5.1, 10.0, 11.2, DUNKEL); tiefe(4.3, 5.0, 10.1, 11.1, WORT - 0.14)
a_, b_ = px(3.4, 12.0), px(5.9, 9.2); g[a_[1]:b_[1], a_[0]:b_[0]] = False; a_, b_ = px(4.0, 11.4), px(5.3, 9.8); g[a_[1]:b_[1], a_[0]:b_[0]] = True
rng = np.random.default_rng(1); im = np.clip(im.astype(int) + rng.integers(-3, 4, im.shape), 0, 255).astype(np.uint8)
cv2.imwrite(os.path.join(fo, "ortho_f00.png"), im)
json.dump(dict(fassaden=[dict(id="f00", raster=dict(u0=U0, z1=Z1, nu=W, nz=H, zelle=C))]), open(os.path.join(fo, "fassaden.json"), "w"))
np.savez(os.path.join(fo, "tiefe_f00.npz"), w=w, gut=g, sicher=g.astype(np.float32), zelle=C, u0=U0, z1=Z1, fenster_m=0.44)
json.dump(dict(wand_versatz_m=WW), open(os.path.join(fo, "vorbauten_f00.json"), "w"))
json.dump(dict(fassaden={"f00": dict(elemente=[])}), open(os.path.join(fo, "elemente.json"), "w"))
KA = dict(u0=-4.45, u1=-3.45, z0=9.95, z1=11.25); KB = dict(u0=-1.0, u1=0.2, z0=10.0, z1=11.6); KC = dict(u0=1.5, u1=2.5, z0=10.0, z1=11.4); KD = dict(u0=4.15, u1=5.15, z0=9.95, z1=11.25)

json.dump({"f00": dict(fenster=[KA, KB, KC, KD])}, open(os.path.join(au, "fenster_auto.json"), "w"))
r = subprocess.run([sys.executable, "-I", os.path.join(HIER, "fenster_tiefe_tor.py"), os.path.join(au, "fenster_auto.json"), fo, "--fein", fo], capture_output=True, text=True)
pruef(r.returncode == 0, f"fenster_tiefe_tor rc 0 {r.stderr[-300:]}")
FE = json.load(open(os.path.join(au, "fenster_auto.json")))["f00"]["fenster"]; B = json.load(open(os.path.join(au, "fenster_tiefe_tor.json")))["f00"]
da = lambda k: any(abs(q["u0"] - k["u0"]) < 1e-6 and abs(q["z0"] - k["z0"]) < 1e-6 for q in FE)
pruef(da(KA), f"A Fenster 0,14 m hinter der Wand am Ort (Fassade sonst -0,30) bleibt: {B[0]}")
pruef(not da(KB), f"B helles Feld auf Wandtiefe am Ort verworfen: {B[1]['urteil']}")
pruef(not da(KC), f"C Feld mit Streben davor verworfen: {B[2]['urteil']}")
pruef(da(KD) and "kein Urteil" in B[3]["urteil"], f"D Ring unsicher -> kein Urteil: {B[3]['urteil']}")
pruef(abs(B[0].get("wand_bezug", WW) - WORT) < 0.03, f"A Bericht nennt den Bezug (Wand am Ort {WORT}): {B[0].get('wand_bezug')}")
print("FEHLER: %d" % F if F else "alle Pruefungen bestanden"); sys.exit(1 if F else 0)

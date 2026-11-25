#!/usr/bin/env python3
"""test_band_am_rund.py - fester synthetischer Test (25.11.2026): Wolkenrest-Band/Ring AM RUNDKOERPER wird nicht als eckige Platte gebaut (bauteile.wolkenrest_am_rundkoerper
in ringkoerper_aus_wolkenrest). Anlass: Nutzerbefund Kette 1122zd ("so ganz viele komische eckige Quader ... war mal besser", Treppenturm rechts unten): band0/band1
(z 10,2-11,6 m, Ausladung 0,40/0,55 m, Kasten zu 84-95 % im Turmraum) wurden als Versatz des Modellquerschnitts (LoD2-Prisma des Rundanbaus) im Rechteck gebaut.
Verwandt: tools/test_kranz_radius.py (Kranzradius), tools/test_rund_kranz.py, tools/test_wolke_rest_formen.py.
 ROT  (MIT_WOLKENREST_AM_RUND=1): Band am Turm gebaut (Volumen > 0 in seinem Rechteck).
 A: Band am Turm NICHT gebaut, Beleg 'NICHT gebaut ... Raum des Rundkoerpers'; Band an der freien Wand und umlaufender Ring am Hauptbau GEBAUT (keine Ueberreaktion).
 B: verworfener Rundkoerper (angenommen false) spannt keinen Raum auf -> Band gebaut.
 C: Echtdaten 1122zd (falls modelle/schwabentor-1122/audit/koerper_auto.json da): band0/band1 im Turmraum, band2/3/4/9 (Vorbau, anderer Agent) nicht.
CPU, < 5 s."""
import sys, os, json, numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import bauteile as BT, pfade
from manifold3d import Manifold as M

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

td = pfade.temp_ordner("test_band_am_rund_")
# Hauptbau 10 x 10 x 20 m (x 0..10, y 0..10), Rundturm Achse (5, 11.6) r 1.6 bis z 12 (steht an der Wand y 10), im Modell als LoD2-Prisma x 3.4..6.6 y 10..13.2
haupt = M.cube((10.0, 10.0, 20.0)) + M.cube((3.2, 3.2, 13.0)).translate((3.4, 10.0, 0.0))   # + LoD2-Prisma des Rundanbaus (wie 1122 "Teil 1")
def band(id_, kasten, z0, z1, aus, grenzen, form="band", sektoren=None):
    m = dict(c=[5.0, 5.0], z0=z0, z1=z1, ausladung=aus, grenzen=grenzen, rest=0.01, abdeckung=0.1, umlaufend=False)
    if sektoren is not None: m["sektoren"] = sektoren
    return dict(id=id_, form=form, kandidat=True, angenommen=True, punkte=500, kasten=kasten, mass=m)
rund = dict(id="rund0", form="rund", kandidat=True, angenommen=True, punkte=9000, kasten=[3.4, 10.0, 1.0, 6.6, 13.2, 11.9],
            kreis=dict(x=5.0, y=11.6, r=1.6), profil=[[0.5, 1.6, 50], [6.0, 1.6, 50], [11.75, 1.6, 50], [11.9, 1.85, 50]])
b_turm = band("band0", [4.0, 11.9, 10.2, 7.0, 13.6, 10.6], 10.2, 10.6, 0.40, [4.0, 11.9, 7.0, 13.6])          # wie 1122zd band0: am Turmkopf
b_wand = band("band1", [10.0, 2.0, 8.0, 10.6, 8.0, 8.6], 8.0, 8.6, 0.50, [10.0, 2.0, 10.6, 8.0])              # freie Ostwand (x 10), weit vom Turm
ring = band("ring0", [-0.5, -0.5, 15.0, 10.5, 10.5, 15.4], 15.0, 15.4, 0.45, None, form="ring", sektoren=[1] * 24)   # umlaufendes Gesims am Hauptbau
def schreiben(H):
    p = os.path.join(td, "koerper_auto.json"); json.dump(dict(haufen=H), open(p, "w")); return p

def vol_in(k, box):
    b = M.cube(tuple(np.subtract(box[3:], box[:3]))).translate(tuple(box[:3])); return (k ^ b).volume()

# ---- ROT: alter Weg ----
p = schreiben([rund, b_turm, b_wand, ring])
os.environ["MIT_WOLKENREST_AM_RUND"] = "1"
k_alt, bel_alt = BT.ringkoerper_aus_wolkenrest(haupt, p)
del os.environ["MIT_WOLKENREST_AM_RUND"]
v_turm_alt = vol_in(k_alt, [3.0, 13.22, 10.2, 7.2, 13.8, 10.6])
pruef(v_turm_alt > 0.05, f"ROT alter Weg: Band am Turm gebaut ({v_turm_alt:.2f} m3 eckige Platte vor dem Hauptbau)")
# ---- A ----
k_neu, bel_neu = BT.ringkoerper_aus_wolkenrest(haupt, p)
v_turm = vol_in(k_neu, [3.0, 13.22, 10.2, 7.2, 13.8, 10.6]); v_wand = vol_in(k_neu, [10.02, 2.0, 8.0, 10.6, 8.0, 8.6]); v_ring = vol_in(k_neu, [-0.5, -0.5, 15.0, -0.02, 10.5, 15.4])
txt = " | ".join(b["element"] for b in bel_neu)
pruef(v_turm < 1e-6 and "band0 NICHT gebaut" in txt and "Rundkoerpers rund0" in txt, f"A Band am Turm nicht gebaut ({v_turm:.3f} m3); Beleg: {txt[:160]}")
pruef(v_wand > 0.5 and v_ring > 0.5, f"A Band an freier Wand ({v_wand:.2f} m3) und umlaufender Ring ({v_ring:.2f} m3) gebaut (keine Ueberreaktion)")
# ---- B ----
p = schreiben([dict(rund, angenommen=False), b_turm])
aus_b = BT.wolkenrest_am_rundkoerper(p)
pruef("band0" not in aus_b, f"B verworfener Rundkoerper spannt keinen Raum auf: {aus_b}")
# ---- C: Echtdaten ----
ka = os.path.join(os.path.dirname(H_), "modelle", "schwabentor-1122", "audit", "koerper_auto.json")
if os.path.exists(ka):
    aus_c = BT.wolkenrest_am_rundkoerper(ka); ids = {h.get("id"): h for h in json.load(open(ka)).get("haufen", [])}
    if "band0" in ids and "band1" in ids and ids["band0"].get("angenommen"):
        pruef("band0" in aus_c and "band1" in aus_c and not ({"band2", "band3", "band4", "band9"} & set(aus_c)), f"C Echtdaten 1122zd: am Rundkoerper {aus_c}")
    else: print("    --   C Echtdaten: andere koerper_auto.json (band0/band1 fehlen oder verworfen) - uebersprungen")
else: print("    --   C Echtdaten fehlen - uebersprungen")
print("alle Tests bestanden" if not fehler else f"{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)

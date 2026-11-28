#!/usr/bin/env python3
"""test_lose_teile.py - feste synthetische Tests (Sekunden, ohne Dateien) fuer den Kontakt-Guard in bauteile.kastenkoerper_aus_wolkenrest und tools/lose_teile.py.

Anlass 28.11.2026 (Kette 1128d/e, schwabentor-1122): loser 12-Dreiecks-Quader 7 x 7 x 13 mm = kasten0 aus koerper_auto.json; w0 aus dem Modell der Wolkenmessung,
die Abweichungsschleife hatte die Wand f01 danach um 0,26 m zurueckgesetzt -> Quader 0,24 m vor der Wand, Pruefstand 'Anzahl Koerper' rot.
A) Wand 0,26 m hinter der gemessenen Rueckseite -> Quader bis an die Wand verlaengert, EIN Koerper, Front bleibt gemessen, Beleg nennt die Verlaengerung.
   Rot-Probe: alter Bau (nur w0 - 5 cm) ergibt 2 Koerper.
B) Wand 1,0 m dahinter (> luecke_max 0,5) -> NICHT gebaut, Beleg 'kein Kontakt', Koerper unveraendert.
C) Quader an der Wand (wie bisher) -> unveraendert gebaut, keine Verlaengerung.
D) lose_teile.teile_bericht: Hauptkoerper + entfernter Quader (Luecke, Wand, Beleg 'Mitte x y') + Splitter < 0,8 mm + Kneifstelle (nur gemeinsame Ecke)."""
import json, os, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from manifold3d import Manifold as M
import bauteile as BT
from pfade import temp_ordner                                         # Temp auf der Datenplatte, beim Ende aufgeraeumt (Schnelltest temp_ordner)

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

def wand():          # Wandscheibe x -1..0 (Aussenflaeche x = 0, Normale +x), y -3..3, z 0..5
    return M.cube((1.0, 6.0, 5.0)).translate((-1.0, -3.0, 0.0))

def kasten_json(ox, w0=-0.033, w1=0.543):
    H = dict(form="kasten", id="kasten0", angenommen=True, punkte=221, mass=dict(o=[ox, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], u0=-0.2, u1=0.43, w0=w0, w1=w1, z0=1.0, z1=1.17,
             bis_boden=True, flaechen={"front": 0.5}, winkel_front=2.6, rest=0.007))
    f = os.path.join(temp_ordner("test_lose_teile_"), "koerper_auto.json"); json.dump(dict(haufen=[H]), open(f, "w")); return f

# ---- A: Wand 0,26 m zurueckgesetzt -------------------------------------------------------------------------------------------------------------
f = kasten_json(0.26)
k, bel = BT.kastenkoerper_aus_wolkenrest(wand(), f)
b = k.bounding_box()
pruef(len(k.decompose()) == 1, f"A: Quader vor zurueckgesetzter Wand -> 1 Koerper (ist {len(k.decompose())})")
pruef(abs(b[3] - (0.26 + 0.543)) < 1e-6, f"A: Front bleibt gemessen x {0.26 + 0.543:.3f} (ist {b[3]:.3f})")
pruef(bel and abs(bel[0].get("rueckseite_verlaengert_m", 0) - 0.227) < 0.01 and "KONTAKT" in bel[0]["hinweis"], f"A: Beleg nennt Verlaengerung 0,26 - 0,033 = 0,227 m ({bel[0].get('rueckseite_verlaengert_m') if bel else None})")
alt = wand() + M.hull_points([[0.26 + w, u, z] for u in (-0.2, 0.43) for w in (-0.033 - 0.05, 0.543) for z in (0.0, 1.17)])
pruef(len(alt.decompose()) == 2, f"A Rot-Probe: alter Bau (w0 - 5 cm) -> 2 Koerper (ist {len(alt.decompose())})")

# ---- B: Wand 1 m dahinter -> nicht gebaut ------------------------------------------------------------------------------------------------------
k, bel = BT.kastenkoerper_aus_wolkenrest(wand(), kasten_json(1.0))
pruef(abs(k.volume() - wand().volume()) < 1e-9 and bel and "NICHT gebaut" in bel[0]["element"] and "kein Kontakt" in bel[0]["element"], "B: keine Wand bis 0,5 m -> NICHT gebaut, Beleg 'kein Kontakt'")

# ---- C: an der Wand (bisheriges Verhalten) -----------------------------------------------------------------------------------------------------
k, bel = BT.kastenkoerper_aus_wolkenrest(wand(), kasten_json(0.0))
alt = wand() + M.hull_points([[w, u, z] for u in (-0.2, 0.43) for w in (-0.033 - 0.05, 0.543) for z in (0.0, 1.17)])
pruef(len(k.decompose()) == 1 and abs(k.volume() - alt.volume()) < 1e-9 and bel[0].get("rueckseite_verlaengert_m") == 0, "C: Quader an der Wand -> unveraendert (gleiches Volumen wie bisher, keine Verlaengerung)")

# ---- D: lose_teile.teile_bericht -------------------------------------------------------------------------------------------------------------
import trimesh
import lose_teile as LT
K = 1000.0 / 87
haupt = trimesh.creation.box(extents=(6.0, 6.0, 5.0)); haupt.apply_translation((-3.0, 0.0, 2.5))                # Wand bei x = 0
quader = trimesh.creation.box(extents=(0.6, 0.6, 1.2)); quader.apply_translation((0.6, 0.0, 0.6))                    # 0,3 m vor der Wand
kruemel = trimesh.creation.box(extents=(0.05, 0.05, 0.05)); kruemel.apply_translation((0.2, 2.0, 3.0))             # 0,6 mm im Druck
kneif = trimesh.creation.box(extents=(0.2, 0.2, 0.2)); kneif.apply_translation((0.1, 3.1, 4.9))                    # beruehrt die Ecke (0, 3, 5) des Hauptkoerpers
ges = trimesh.util.concatenate([haupt, quader, kruemel, kneif]); ges.apply_scale(K); ges.merge_vertices()
W = [dict(name="w01", a=[0.0, -3.0], b=[0.0, 3.0], aussen=[1.0, 0.0])]
E = [dict(element="Kasten kasten0: breit 0.60 m, 0.60 m vor der Wand, z 0.00..1.20 m (Mitte x 0.62 y 0.02)")]
B = LT.teile_bericht(ges, K, 0.8, W, E)
L = {round(e["mitte_m"][1], 1): e for e in B["lose"]}
pruef(B["koerper"] == 4 and len(B["lose"]) == 3, f"D: 4 Koerper, 3 lose (ist {B['koerper']}, {len(B['lose'])})")
q = L.get(0.0, {}); pruef(q and abs(q["luecke_m"] - 0.3) < 0.01 and q.get("wand", {}).get("wand") == "w01" and abs(q["wand"]["w_m"] - 0.6) < 0.01 and q.get("belege"), f"D: Quader Luecke 0,3 m, Wand w01 w +0,6, Beleg gefunden ({q.get('luecke_m')}, {q.get('wand')})")
pruef(L.get(2.0, {}).get("splitter") is True and q.get("splitter") is False, "D: 5-cm-Kruemel = Splitter (< 0,8 mm im Druck), Quader nicht")
pruef(L.get(3.1, {}).get("kontakt_ecken", 0) >= 1 and L.get(3.1, {}).get("luecke_mm") == 0.0, "D: Kneifstelle erkannt (gemeinsame Ecke, Luecke 0)")
pruef(any("LOSE TEILE: 3" in z for z in LT.zeilen(B)), "D: Summenzeile 'LOSE TEILE: 3'")

print("ALLE OK" if not fehler else f"{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)

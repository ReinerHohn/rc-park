#!/usr/bin/env python3
"""Fester Test (synthetisch, ~5 s) fuer tools/foto_auftrag_ziele.py - Fotoauftrag je Zielraum aus Kameras mit Sicht (11.12.2026, Planschritt S04).
Turm 10 x 10 x 30 m (Rahmen: +x Nord), Kameras nur im Norden und Westen (Augenhoehe, 15-25 m), ein 12-m-Haus suedlich.
  1 belegt        Nordwand-Band: >= 3 Standpunkte, Faecher >= 30 Grad -> keine Gruende, Prioritaet wird C (auch wenn die Datei A sagt).
  2 Koerper Sued  keine Kamera sieht den Fuss der Suedseite (West-Kameras nur streifend > 75 Grad zur Normale - zaehlen nicht) -> Grund 'Standpunkte', Prioritaet A bleibt; Standpunkte suedlich, nie im Haus, mit GPS.
  3 verdeckt      Sichtsuche: Standpunkt hinter dem Haus wird verworfen oder nach aussen geschoben (Sichtlinie nicht durch das Haus).
  4 Untersicht    Traufe z 28 von unten: Kameras nur flach -> Grund 'steiler als 55 Grad'; Standpunkt ~ (28 - 1,6) / tan 55 vor der Wand.
  4b Ueberstand  Vorschlag wird mit einer gedachten Kamera gegen das EIGENE Modell geprueft: unter einem Ueberstand verworfen.
  4c Vorzeichen   Hoehenwinkel = Blick der Kamera nach oben (steile Bodenkamera > 55 Grad hebt den Untersicht-Grund auf).
  5 Verdeckung    ein Raum HINTER einer Wand (im Turm) wird von keiner Kamera frei gesehen (Kameras im Bild, Strahl trifft vorher das Modell).
  6 Format        auftraege tragen die Felder von foto_auftrag.py (nr, titel, standort, peilung, lat, lon, ziel_xy, rat ...); Route + Zeit > 0.
  8 innen        standort_normalen: Standorte vor beiden Oeffnungen mit gleichem Querversatz, Blick auf die Raummitte; Route ohne Springen zwischen Zielen.
  7 extern        befund_extern zaehlt als Grund (Messung ohne Trennschaerfe), auch wenn die Kameras reichen.
  Q keine Objekt-Literale im Werkzeug.
Python: tools/py tools/test_foto_auftrag_ziele.py (trimesh + cv2)."""
import os, sys, math
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import trimesh
import foto_auftrag_ziele as FZ, foto_auftrag_skizze as F

fehler = []
def pruef(b, t):
    if not b: fehler.append(t); print("FEHLER:", t)


obj = dict(name="Test", rahmen=dict(mitte_utm=[414525.9, 5316153.75], xhat_utm=[0.0, 1.0], yhat_utm=[-1.0, 0.0], gelaende=0.0),
           rahmen_wand=dict(u0=-5, u1=5, v0=-5, v1=5), zentrierung="achse")
turm = trimesh.creation.box(extents=[10, 10, 30]); turm.apply_translation([0, 0, 15]); NB = FZ.Belegung(turm); rv = np.zeros(3)


def kamera(C, Z, nr, gut=True, f=2500.0, W=4000, H=3000):
    C, Z = np.asarray(C, float), np.asarray(Z, float); z = Z - C; z /= np.linalg.norm(z); x = np.cross(z, [0, 0, 1.0]); x /= np.linalg.norm(x); y = np.cross(z, x)
    R = np.stack([x, y, z]); t = -R @ C
    return dict(nr=nr, k=dict(t=t.tolist(), f_px=f, cx=W / 2, cy=H / 2, bild=[W, H]), R=R, C=C, klasse="gut" if gut else "grob", zugelassen=gut)


kams = []
for i, w in enumerate(np.linspace(-50, 50, 9)):                       # Norden, Augenhoehe, 20 m
    a = math.radians(w); kams.append(kamera([5 + 20 * math.cos(a), 20 * math.sin(a), 1.6], [5, 0, 8], f"nord_{i}"))
for i, w in enumerate(np.linspace(-40, 40, 5)):                       # Westen (+y), 25 m
    a = math.radians(w); kams.append(kamera([25 * math.sin(a), 5 + 25 * math.cos(a), 1.6], [0, 5, 8], f"west_{i}"))
kams.append(kamera([5 + 30, 0, 1.6], [5, 0, 8], "nord_grob", gut=False))
haus = dict(id="haus", ringe=[np.array([[-16.0, -3], [-12, -3], [-12, 3], [-16, 3]])], oben=12.0)
sicht = F.Sicht([haus], F.Rahmen(obj), None, None, radius=200.0)
ziele = [dict(name="Nordband", kaesten=[dict(xy=[[5.0, -3], [5.3, -3], [5.3, 3], [5.0, 3]], z=[3.0, 9.0])], normale=[1, 0], art="wand", prioritaet="A"),
         dict(name="FussSued", kaesten=[dict(xy=[[-6.5, -1], [-5.0, -1], [-5.0, 1], [-6.5, 1]], z=[0.1, 3.0])], normale=[-1, 0], art="koerper", prioritaet="A",
              winkel_grad=[-45, 0, 45], abstand_m=8.0, bilder=6),
         dict(name="TraufeNord", kaesten=[dict(xy=[[5.0, -4], [6.0, -4], [6.0, 4], [5.0, 4]], z=[28.0, 29.5])], normale=[1, 0], art="unten", prioritaet="B"),
         dict(name="Innenraum", kaesten=[dict(xy=[[-1.0, -1], [1.0, -1], [1.0, 1], [-1.0, 1]], z=[10.0, 12.0])], normale=[1, 0], art="wand", prioritaet="B"),
         dict(name="NordExtern", kaesten=[dict(xy=[[5.0, -3], [5.3, -3], [5.3, 3], [5.0, 3]], z=[3.0, 9.0])], normale=[1, 0], art="koerper", prioritaet="A",
              befund_extern=["Trennschaerfe 0,30 < 0,5 (Messung X)"])]
e = FZ.erzeugen(obj, kams, ziele, NB, rv, sicht=sicht)
S = {s["name"]: s for s in e["ziele"]}; A = e["auftraege"]
# 1
s = S["Nordband"]; pruef(s["standpunkte"] >= 3 and s["faecher_grad"] >= 30 and not s["gruende"] and s["prioritaet"] == "C", f"1 Nordband belegt erwartet: {s}")
pruef(s["frei_nicht_zugelassen"] >= 1 and s["frei_zugelassen"] >= 9, f"1 Zaehlung zugelassen/nicht: {s['frei_zugelassen']}/{s['frei_nicht_zugelassen']}")
# 2
s = S["FussSued"]; pruef(s["standpunkte"] < FZ.MIN_STANDPUNKTE and s["frei_streifend"] >= 1 and any("Standpunkte" in g for g in s["gruende"]) and s["prioritaet"] == "A", f"2 FussSued Luecke erwartet: {s}")
from matplotlib.path import Path
fs = [a for a in A if a["ziel"] == "FussSued"]
pruef(len(fs) >= 2 and all(a["standort"][0] < -5 for a in fs), f"2 Standpunkte nicht suedlich: {[a['standort'] for a in fs]}")
pruef(all(not Path(haus["ringe"][0]).contains_point(a["standort"][:2]) for a in fs), "2 Standpunkt im Haus")
pruef(all(a.get("lat") and a.get("lon") and a["bilder"] == 6 and a["schritt_m"] > 0 for a in fs), "2 ohne GPS/Bilderzahl/Schritt")
# 3 Sichtlinie nicht durchs Haus (Haus 12 m hoch, Ziel z <= 3)
def durchs_haus(p, q): return any(Path(haus["ringe"][0]).contains_point(p + t * (q - p)) for t in np.linspace(0.02, 0.98, 300))
pruef(not any(durchs_haus(np.array(a["standort"][:2]), np.array(a["ziel_xy"])) for a in fs), "3 Sichtlinie eines Standpunkts geht durchs Haus")
pruef(any(n["ziel"] == "FussSued" for n in e["nicht_moeglich"]) or any(a["abstand_m"] > 8.0 for a in fs) or len(fs) < 3, "3 Gegenprobe: Haus hat nichts verschoben/verworfen (Test trivial)")
# 4
s = S["TraufeNord"]; pruef(any("steiler als" in g for g in s["gruende"]), f"4 Untersicht-Grund fehlt: {s['gruende']}")
tu = [a for a in A if a["ziel"] == "TraufeNord"]; d_soll = (28.0 - 1.6) / math.tan(math.radians(FZ.UNTEN_GRAD))
pruef(len(tu) == 3 and all(abs(a["standort"][0] - 6.0 - d_soll) < 0.6 and a["hoehenwinkel_grad"] >= FZ.UNTEN_GRAD - 3 for a in tu), f"4 Untersicht-Standpunkte: {[(a['standort'], a['hoehenwinkel_grad']) for a in tu]}")
# 4b Ueberstand: Platte (Umgangsboden) 3,5 m vor der Nordwand auf z 27,45-27,75 - der Raum DARUEBER an der Wand (z 27,8-28,6) ist von unten nicht zu sehen -> verworfen
dach = trimesh.creation.box(extents=[4.0, 10, 0.3]); dach.apply_translation([6.5, 0, 27.6]); BEL2 = FZ.Belegung(trimesh.util.concatenate([turm, dach]))
e3 = FZ.erzeugen(obj, kams, [dict(name="Wandkopf", kaesten=[dict(xy=[[5.0, -3], [5.5, -3], [5.5, 3], [5.0, 3]], z=[27.8, 28.6])], normale=[1, 0], art="unten", prioritaet="B")], BEL2, rv)
pruef(not e3["auftraege"] and any("eigenes Modell" in n["notiz"] for n in e3["nicht_moeglich"]), f"4b Standpunkt unter dem Ueberstand nicht verworfen: {[(a['standort'], a['hoehenwinkel_grad']) for a in e3['auftraege']]}")
e3b = FZ.erzeugen(obj, kams, [dict(name="Wandkopf", kaesten=[dict(xy=[[5.0, -3], [5.5, -3], [5.5, 3], [5.0, 3]], z=[27.8, 28.6])], normale=[1, 0], art="unten", prioritaet="B")], NB, rv)
pruef(len(e3b["auftraege"]) == 3, f"4b Gegenprobe: ohne Ueberstand muessen die Standpunkte bleiben ({len(e3b['auftraege'])})")
# 4c Vorzeichen: eine Kamera 10 m vor der Wand auf Augenhoehe sieht die Traufe steil von UNTEN -> Hoehenwinkel > 55, kein Untersicht-Grund
k_unten = kamera([5 + 10, 0, 1.6], [5.5, 0, 28.7], "steil_0"); k_unten2 = kamera([5 + 11, 4, 1.6], [5.5, 0, 28.7], "steil_1"); k_unten3 = kamera([5 + 11, -4, 1.6], [5.5, 0, 28.7], "steil_2")
e4 = FZ.erzeugen(obj, kams + [k_unten, k_unten2, k_unten3], [ziele[2]], NB, rv)
s4 = e4["ziele"][0]; pruef(s4["hoehenwinkel_max"] is not None and s4["hoehenwinkel_max"] > 55 and not any("steiler als" in g for g in s4["gruende"]), f"4c Hoehenwinkel-Vorzeichen: {s4.get('hoehenwinkel_max')} {s4['gruende']}")
# 5
s = S["Innenraum"]; pruef(s["frei_alle"] == 0 and s["im_bild"] > 0, f"5 Raum im Turm frei gesehen: {s}")
# 6
need = {"nr", "seite", "titel", "warum", "soll_mpp", "fotos_bisher", "auto", "ist_mpp", "bestes_foto", "standort", "abstand_m", "zoom", "rat", "peilung", "richtung", "ziel_geo", "lat", "lon", "ziel_xy"}
pruef(A and all(need <= set(a) for a in A), f"6 Felder fehlen: {need - set(A[0]) if A else 'keine Auftraege'}")
pruef([a["nr"] for a in A] == list(range(1, len(A) + 1)) and e["route"]["zeit_min"] > 0 and e["route"]["weg_m"] > 0, f"6 Nummern/Route: {e['route']}")
pruef(A[0]["prioritaet"] != "C" and all(a["prioritaet"] == "C" for a in A if a["ziel"] == "Nordband"), "6 Kontrolle (C) nicht hinten/ falsch")
zl = [a["ziel"] for a in A if a["prioritaet"] != "C"]; pruef(all(zl.index(n) + zl.count(n) - 1 == len(zl) - 1 - zl[::-1].index(n) for n in set(zl)), f"6 Route springt zwischen Zielen: {zl}")
# 8 Innenraum mit Standort-Normalen: Innenwand (Sicht-Normale quer) wird von den Oeffnungen aus angepeilt, Standorte ausserhalb, beide Enden
bl1 = trimesh.creation.box(extents=[8, 4, 8]); bl1.apply_translation([0, -3, 4]); bl2 = trimesh.creation.box(extents=[8, 4, 8]); bl2.apply_translation([0, 3, 4])
NBg = FZ.Belegung(trimesh.util.concatenate([bl1, bl2]))                   # Durchgang y -1..1 zwischen zwei Bloecken
e2 = FZ.erzeugen(obj, kams, [dict(name="Innenwand", kaesten=[dict(xy=[[-4.0, -1.1], [4.0, -1.1], [4.0, -1.0], [-4.0, -1.0]], z=[0.5, 3.0])], normale=[0, 1],
                                  standort_normalen=[[1, 0], [-1, 0]], seitlich_m=[2.5], abstand_m=3.0, art="innen", prioritaet="A", befund_extern=["x"])], NBg, rv)
ia = e2["auftraege"]; pruef(len(ia) == 2 and sorted(round(a["standort"][0]) for a in ia) == [-7, 7] and all(abs(a["standort"][1] - 1.45) < 0.2 for a in ia)
                           and all(a["ziel_xy"] == [0.0, -1.05] for a in ia), f"8 Innenraum-Standorte: {[(a['standort'], a['ziel_xy']) for a in ia]}")
# 7
s = S["NordExtern"]; pruef(s["prioritaet"] == "A" and any(g.startswith("extern:") for g in s["gruende"]), f"7 externer Befund nicht als Grund: {s['gruende']}")
md = FZ.markdown(e, obj); pruef("Route" in md and "FussSued" in md, "6 Markdown unvollstaendig")
# Q
q = open(os.path.join(T, "foto_auftrag_ziele.py")).read().lower()
pruef(not any(w in q for w in ("schwabentor", "brunnen", "durchfahrt", "414525", "5316153")), "Q Objekt-Literal im Werkzeug")
print("OK" if not fehler else f"{len(fehler)} FEHLER"); sys.exit(1 if fehler else 0)

#!/usr/bin/env python3
"""test_schnellspur.py - reine Logik von tools/schnellspur.py (P-O 16.12.2026, Schnellschleife 12.12.) und der Kamerawahl je Kasten in
tools/aenderung_foto_tor.py. Kein Rendern, keine GPU, keine Kopie.
  1. Stufen aus dem Diff: direktes Werkzeug geaendert -> Stufe laeuft; Leser ihrer Ausgabe (Datei-Spur) laeuft transitiv mit; Schreiber ohne Bezug nicht;
     Stufe ohne Befehl im Basislauf (z. B. Gruppe fassaden) -> NICHT GEPRUEFT (laut); Bau-Stufen laufen nie als Stufe (Bau kommt am Ende einmal).
  2. Pfade der Basis werden in den Befehlen auf die Kopie umgeschrieben (nur Praefix, nicht Teilstrings anderer Laeufe).
  3. Urteil: gleiches STL -> gleich; Region schlechter -> schlechter; nur besser -> besser; Tor rc 2 / Stufe abgestuerzt / Patch scheitert -> unvergleichbar.
  4. Zone 'fNN' -> Kasten aus fassaden.json (u, z, w um die Wand); Zone aus bestand.json geo -> Kasten.
  5. aenderung_foto_tor.kameras_im_kasten: Kamera, die auf den Kasten blickt, bleibt; Kamera mit Kasten hinter sich oder ausserhalb des Bildes faellt.
rc 0 = gruen, 1 = FEHLER."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import schnellspur as S
import aenderung_foto_tor as AT

fehler = []
def pruef(bed, text):
    if not bed: fehler.append(text); print("FEHLER:", text)

# 1 Stufen aus dem Diff -------------------------------------------------------------------------------------------------------
B = [dict(stufe="bauplan_nischen_fenster", argv=["py", "-I", "tools/nischen_fenster.py", "x"]),
     dict(stufe="bauplan_oeffnung_bauart", argv=["py", "-I", "tools/oeffnung_bauart.py", "x"]),
     dict(stufe="bauplan_laibung", argv=["py", "-I", "tools/laibung_aus_fotos.py", "x"]),
     dict(stufe="bauplan_uhren", argv=["py", "-I", "tools/uhren_wandbild.py", "x"]),
     dict(stufe="bauen_mit_bauplan", argv=["bash", "tools/bauen_abnehmen.sh", "obj"]),
     dict(stufe="bauplan_sohlbank", argv=["py", "-I", "tools/sohlbank_aus_fotos.py", "x"])]
spur = {"bauplan_nischen_fenster": dict(ausgaben=["/r/a/nischen.json"], eingaben=[]),
        "bauplan_oeffnung_bauart": dict(ausgaben=["/r/a/fenster_auto.json"], eingaben=["/r/a/nischen.json"]),
        "bauplan_laibung": dict(ausgaben=["/r/a/laibung.json"], eingaben=["/r/a/fenster_auto.json"]),
        "bauplan_uhren": dict(ausgaben=["/r/a/uhren.json"], eingaben=["/r/a/objekt.json"]),
        "bauen_mit_bauplan": dict(ausgaben=["/r/stl"], eingaben=["/r/a/fenster_auto.json"]),
        "bauplan_sohlbank": dict(ausgaben=["/r/a/sohl.json"], eingaben=["/r/a/laibung.json"]),
        "fassaden_kette": dict(ausgaben=["/r/a/fassaden_kette.json"], eingaben=["/r/a/fenster_auto.json"])}
karte = {"fassaden_kette": dict(gruppe="fassaden", werkzeuge=["fassaden_kette.py"]),
         "bauplan_oeffnung_bauart": dict(gruppe="bauplan", werkzeuge=["oeffnung_bauart.py"])}
reihe = ["bauplan_nischen_fenster", "bauplan_oeffnung_bauart", "bauplan_laibung", "fassaden_kette", "bauplan_uhren", "bauen_mit_bauplan", "bauplan_sohlbank"]
A = S.stufen_ableiten(B, {"oeffnung_bauart.py"}, spur, karte, reihe=reihe)
pruef(A["laufen"] == ["bauplan_oeffnung_bauart", "bauplan_laibung", "bauplan_sohlbank"], f"Stufen falsch: {A['laufen']}")
pruef("bauplan_nischen_fenster" not in A["laufen"] and "bauplan_uhren" not in A["laufen"], "Stufe ohne Bezug laeuft mit")
pruef(any("fassaden_kette" in x for x in A["nicht_geprueft"]), f"nicht teilbarer Leser fassaden_kette nicht gemeldet: {A['nicht_geprueft']}")
pruef(A["bau"], "Bau nicht vorgesehen")
# IN-PLACE-KETTE (16.12., Nische-Fix dde6fc79d: Schnellspur rechnete oeffnung_bauart auf der fenster_auto.json NACH dem Fehler -> Nische f00 blieb 2,639
# statt 3,399): liest eine direkte Stufe F vor dem Schreiben, laufen die frueheren In-Place-Schreiber von F mit, F kommt aus dem Eingangsstand.
spur3 = dict(spur); spur3["bauplan_nischen_fenster"] = dict(ausgaben=["/r/a/nischen.json", "/r/a/fenster_auto.json"], eingaben=[])
lvs = {"bauplan_nischen_fenster": ["/r/a/fenster_auto.json"], "bauplan_oeffnung_bauart": ["/r/a/fenster_auto.json"]}
A = S.stufen_ableiten(B, {"oeffnung_bauart.py"}, spur3, karte, reihe=reihe, lvs=lvs)
pruef(A["laufen"][:2] == ["bauplan_nischen_fenster", "bauplan_oeffnung_bauart"], f"In-Place-Vorgaenger fehlt: {A['laufen']}")
pruef(A.get("wiederherstellen") == ["/r/a/fenster_auto.json"], f"Eingangsdatei nicht wiederhergestellt: {A.get('wiederherstellen')}")

# Leser eines ZWISCHENBAU-Produkts (STL) laufen nicht mit (ein Bau am Ende; sonst zieht jede Fenster-Aenderung die halbe Kette)
B2 = B + [dict(stufe="bauplan_abweichung", argv=["py", "-I", "tools/ebenen_abweichung.py", "x"])]
spur2 = dict(spur, bauplan_abweichung=dict(ausgaben=["/r/a/abw.json"], eingaben=["/r/stl"]))
spur2["bauplan_uhren"] = dict(ausgaben=["/r/stl"], eingaben=["/r/a/laibung.json"])     # schreibt das STL wie der Bau (uhr_variante)
A = S.stufen_ableiten(B2, {"oeffnung_bauart.py"}, spur2, karte, reihe=reihe + ["bauplan_abweichung"])
pruef("bauplan_abweichung" not in A["laufen"], f"Leser des Zwischenbau-STL laeuft mit: {A['laufen']}")
pruef("bauplan_uhren" in A["laufen"], f"Leser von laibung.json fehlt: {A['laufen']}")
A = S.stufen_ableiten(B, {"fassaden_kette.py", "relief_einsatz.py"}, spur, karte, reihe=reihe)
pruef(A["laufen"] == [], f"Generator-Fix zieht Stufen: {A['laufen']}")
pruef(any("fassaden_kette" in x for x in A["nicht_geprueft"]), "geaenderte Stufe der Gruppe fassaden nicht als NICHT GEPRUEFT gemeldet")
pruef(A["bau"], "Generator-Fix ohne Bau")
A = S.stufen_ableiten(B, set(), spur, karte, reihe=reihe, hand=["bauplan_uhren"])
pruef(A["laufen"] == ["bauplan_uhren"], f"Hand-Stufe: {A['laufen']}")
A = S.stufen_ableiten(B, {"README.md"}, spur, karte, reihe=reihe)
pruef(not A["laufen"] and not A["bau"], f"Doku-Aenderung baut: {A}")

# 2 Pfade umschreiben ----------------------------------------------------------------------------------------------------------
alt = "/x/kurz_1"; neu = "/y/spur_2"
a2 = S.argv_umschreiben(["py", f"{alt}/repo/o.json", f"--aus={alt}/daten/k", "/x/kurz_10/daten", alt], alt, neu)
pruef(a2 == ["py", f"{neu}/repo/o.json", f"--aus={neu}/daten/k", "/x/kurz_10/daten", neu], f"umschreiben falsch: {a2}")

# 3 Urteil ----------------------------------------------------------------------------------------------------------------------
pruef(S.urteil(None, gleiches_stl=True)[0] == "gleich", "gleiches STL nicht 'gleich'")
pruef(S.urteil(dict(rc=5, regionen=[dict(urteil="schlechter"), dict(urteil="besser")]))[0] == "schlechter", "schlechter nicht erkannt")
pruef(S.urteil(dict(rc=0, regionen=[dict(urteil="besser")]))[0] == "besser", "besser nicht erkannt")
pruef(S.urteil(dict(rc=0, regionen=[]))[0] == "gleich", "ohne Region nicht gleich")
pruef(S.urteil(dict(rc=2, regionen=[]))[0] == "unvergleichbar", "rc 2 nicht unvergleichbar")
pruef(S.urteil(dict(rc=0, regionen=[dict(urteil="besser")]), fehler=["Stufe x rc 1"])[0] == "unvergleichbar", "Stufenfehler nicht unvergleichbar")

# 4 Zone -> Kasten --------------------------------------------------------------------------------------------------------------
F = dict(fassaden=[dict(id="f00", o=[3.0, 15.0], d=[0.0, 1.0], n=[1.0, 0.0], u=[-6.0, 6.0], z=[0.0, 36.0])])
k = S.zone_kasten("f00", fassaden=F, bestand={})
pruef(k is not None and abs(k[0][0] - (3.0 - S.WAND_TIEFE_M)) < 1e-6 and abs(k[1][0] - (3.0 + S.WAND_TIEFE_M)) < 1e-6 and k[0][1] == 9.0 and k[1][1] == 21.0
      and k[0][2] == 0.0 and k[1][2] == 36.0, f"Wandkasten falsch: {k}")
Bz = dict(zonen=dict(fenster_f00=dict(geo=str(dict(art="fassade", o=[3.0, 15.0], d=[0.0, 1.0], n=[1.0, 0.0], u0=-2.3, u1=-1.8, z0=24.5, z1=24.8, w0=-0.3, w1=0.3)))))
k = S.zone_kasten("fenster_f00", fassaden=F, bestand=Bz)
pruef(k is not None and abs(k[0][1] - 12.7) < 1e-6 and abs(k[1][1] - 13.2) < 1e-6 and abs(k[0][0] - 2.7) < 1e-6, f"Zonenkasten falsch: {k}")
pruef(S.zone_kasten("gibtsnicht", fassaden=F, bestand=Bz) is None, "unbekannte Zone liefert Kasten")

# 5 Kamerawahl je Kasten --------------------------------------------------------------------------------------------------------
def kam(t, R=np.eye(3)): return dict(nr=str(t), R=R, k=dict(bild=[1000, 800], f_px=800, cx=500, cy=400, t=list(-(R @ np.asarray(t, float)))))
kasten = (np.array([-1.0, -1.0, 9.0]), np.array([1.0, 1.0, 11.0]))       # vor der Kamera im Ursprung (Blick +z)
K = [kam([0, 0, 0]), kam([0, 0, 20]), kam([40, 0, 0])]
w = AT.kameras_im_kasten(K, kasten)
pruef([c["nr"] for c in w] == ["[0, 0, 0]"], f"Kamerawahl je Kasten falsch: {[c['nr'] for c in w]}")

# 6 Ergebnis-JSON des Aenderungs-Tors: je_foto ohne Voxel-Woerterbuecher (Tupel-Schluessel; 16.12. TypeError nach 675 s Messung, ket138_beleg JSON abgeschnitten)
import json
F = [dict(nr="a", aender_px=50, voxel={(1, 2, 3): [0.1, 0.0]}, voxel_fein={(4, 5, 6): [0.1, 0.0]}, kam_px=3.0)]
try: json.dumps(AT.je_foto_bericht(F)); ok = True
except (TypeError, AttributeError) as e: ok = False; print(e)
pruef(ok, "aenderung_foto_tor je_foto nicht als JSON schreibbar (Tupel-Schluessel voxel_fein)")

# 7 Zone 'auto': gleiche Geometrie anders vernetzt -> KEIN Kasten (16.12.: Stichproben-Abstand 15 cm > 2 cm Toleranz gab den ganzen Turm als Kasten,
#   210 Kameras, 0 Fotos mit Aenderung); ein verschobenes Teil -> Kasten nur dort.
import tempfile, trimesh
d = tempfile.mkdtemp()
A_ = trimesh.creation.box(extents=(400, 400, 400)); B_ = A_.subdivide().subdivide()
kl = trimesh.creation.box(extents=(20, 20, 20)); kl.apply_translation((0, 0, 300)); C_ = trimesh.util.concatenate([A_, kl])
for n, m in (("a", A_), ("b", B_), ("c", C_)): m.export(os.path.join(d, n + ".stl"))
k, n_ = S.kasten_auto(os.path.join(d, "a.stl"), os.path.join(d, "b.stl"), 87)
pruef(k is None, f"gleiche Geometrie, andere Vernetzung -> Kasten {k} ({n_} Punkte)")
k, n_ = S.kasten_auto(os.path.join(d, "a.stl"), os.path.join(d, "c.stl"), 87)
pruef(k is not None and k[0][2] > 290 * 0.087 - 0.5 and k[1][0] - k[0][0] < 3.0, f"verschobenes Teil: Kasten {k}")

print("test_schnellspur:", "GRUEN" if not fehler else f"ROT ({len(fehler)})")
sys.exit(1 if fehler else 0)

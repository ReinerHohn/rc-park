#!/usr/bin/env python3
"""test_durchfahrt_d5.py - Formwahl Durchfahrt D5: Innenwaende je Seite aus den Fotos BEIDER Stirnseiten (P-D 15.12.2026). Ohne Fotos/GPU, < 1 s.
Anlass (gemessen, gepaarte Kurzkette kurz_20261215_100344 vs _104154): D4 setzte die linke Innenwand 0,55 m hinter die Stirnkante - Wert aus nur 2 Referenzfotos
(je Foto 0,35 +-0,25 / 0,50 +-0,50 m), Finder-Kasten Durchfahrt 8,22 -> 11,33. Die Gegenseite f01 sieht dieselbe Wand in 4 Fotos einig (0,15-0,20 m hinter IHRER
Stirnkante). Attrappe = echte Zahlen der Stufe (oeffnungen_auto.json der Kurzkette, je_foto aus dem Wiederholungslauf der Stufe mit diesem Code).
Pruefklassen: (J) je_foto je Referenzfoto nur mit >= WAND_MIN_ZELLEN Zellen; (P) gepoolte Lage beider Seiten im Rahmen von fid; (V) D5 nur bei Messung beider Waende,
D4 unveraendert, kein Zwischenbogen ohne Messung; (R) Rueckleser: D5 gewaehlt -> Innenwaende der Wahl, Zwischenbogen-Parameter -> laut."""
import sys, os, copy
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import form_klickseite as FK, form_wahl_lesen as FW, durchfahrt_innen_fotos as DI

FAIL = []
def pruefe(c, t):
    print(("ok   " if c else "FAIL ") + t)
    if not c: FAIL.append(t)

OE = {"f00": {"o": [3.7363, 15.2852], "d": [-0.029656, 0.99956], "n": [0.99956, 0.029656], "oeffnungen": [{"art": "bogen", "durchfahrt": True, "breite": 4.398, "u": 0.238, "kaempfer": 3.813, "scheitel": 6.652, "form": "spitz", "tiefe_m": 5.892, "gegen": "f01", "innen": {"decke": 7.313, "u_links": -1.961, "u_rechts": 2.437, "stirn_vorn": 0.75, "dicke": 11.684, "gestalt_quelle": {"n_fotos": 26}}, "innen_foto": {"ok": True, "art": "flach", "decke": 7.313, "decke_mad": 0.55, "stirn_vorn": 0.75, "waende": {"links": {"ok": True, "art": "ruecksprung", "wand": 0.55, "je_foto": {"eigen__IMG_20261106_113447_1": {"delta": 0.35, "mad": 0.25, "zellen": 237}, "IMG_20261126_155017": {"delta": 0.5, "mad": 0.5, "zellen": 245}}}, "rechts": {"ok": True, "art": "ruecksprung", "wand": 0.425, "je_foto": {"eigen__IMG_20261106_113142": {"delta": 0.4, "mad": 0.05, "zellen": 130}, "eigen__IMG_20261106_113233": {"delta": 0.45, "mad": 0.15, "zellen": 81}, "IMG_20261126_163950": {"delta": 0.45, "mad": 0.05, "zellen": 143}, "eigen__IMG_20261106_113208": {"delta": 0.4, "mad": 0.05, "zellen": 211}}}}}}]}, "f01": {"o": [-7.9413, 14.9032], "d": [0.043685, -0.999045], "n": [-0.999045, -0.043685], "oeffnungen": [{"art": "bogen", "durchfahrt": True, "breite": 4.748, "u": -0.188, "kaempfer": 3.8, "scheitel": 6.841, "form": "spitz", "tiefe_m": 5.892, "gegen": "f00", "innen": {"decke": 7.313, "u_links": -2.562, "u_rechts": 2.186, "stirn_vorn": 0.75, "dicke": 11.683, "gestalt_quelle": {"n_fotos": 26}}, "innen_foto": {"ok": False, "waende": {"links": {"ok": True, "art": "ruecksprung", "wand": 0.5, "je_foto": {"IMG_20261126_154756": {"delta": 0.45, "mad": 0.4, "zellen": 332}, "commons_orig2__217": {"delta": 0.175, "mad": 0.25, "zellen": 62}, "eigen__IMG_20261106_113830": {"delta": 0.15, "mad": 0.15, "zellen": 175}, "eigen__eigen__IMG_20261123_153556_usb0": {"delta": 0.3, "mad": 0.1, "zellen": 170}, "eigen__eigen__IMG_20261123_153633_usb0": {"delta": 0.25, "mad": 0.25, "zellen": 302}, "eigen__eigen__IMG_20261123_153131_usb0": {"delta": 0.125, "mad": 0.125, "zellen": 159}}}, "rechts": {"ok": False, "grund": "weder Ruecksprung noch buendige Wand ueberwiegt", "je_foto": {"dl_openverse__ov_0044": {"delta": 0.15, "mad": 0.1, "zellen": 65}, "online_orig__od_02": {"delta": 0.2, "mad": 0.1, "zellen": 78}, "eigen__IMG_20261106_113930": {"delta": 0.15, "mad": 0.1, "zellen": 208}, "eigen__IMG_20261106_113937": {"delta": 0.15, "mad": 0.1, "zellen": 290}}}}}}]}}

# ---- J je_foto
S = dict(w=np.arange(0.1, 6, 0.2), z=np.arange(0.4, 3.8, 0.2), je_ref={
    "viel": dict(delta=[0.3] * 30 + [0.5] * 10, w=[0.1 + 0.2 * (i % 10) for i in range(40)], z=[0.4 + 0.2 * (i // 10) for i in range(40)]),   # 40 Zellen
    "wenig": dict(delta=[1.0] * 40, w=[0.1] * 40, z=[0.4 + 0.2 * (i % 5) for i in range(40)]), "leer": dict(delta=[], w=[], z=[])})          # 5 Zellen
J = DI.je_foto(S)
pruefe(set(J) == {"viel"} and J["viel"]["delta"] == 0.3 and J["viel"]["zellen"] == 40, f"J1 je_foto: nur Fotos mit >= {DI.WAND_MIN_ZELLEN} Zellen, Median delta")

# ---- P gepoolt
R = FK.ruecksprung_gepoolt(OE, "f00")
pruefe(R["links"]["n_fotos"] == 6 and R["rechts"]["n_fotos"] == 10, "P1 beide Stirnseiten zaehlen: links 2+4, rechts 4+6 Fotos")
pruefe(abs(R["links"]["u"] - (-2.30)) < 0.02 and abs(R["links"]["delta"] - 0.34) < 0.02, f"P2 links u {R['links']['u']} (Ruecksprung {R['links']['delta']}) statt D4 -2,511 (0,55)")
pruefe(abs(R["rechts"]["u"] - 2.848) < 0.02 and abs(R["rechts"]["delta"] - 0.41) < 0.02, f"P3 rechts u {R['rechts']['u']} (Ruecksprung {R['rechts']['delta']}) ~ D4 2,862")
pruefe(R["links"]["mad"] < 0.05 and R["rechts"]["mad"] < 0.1, f"P4 Streuung ueber Fotos klein (links {R['links']['mad']}, rechts {R['rechts']['mad']} m)")
R1 = FK.ruecksprung_gepoolt(OE, "f01"); pruefe(abs(R1["rechts"]["u"] - (0.31 + 2.186)) < 0.4 and R1["rechts"]["n_fotos"] == 6, "P5 von f01 aus: dieselbe Wand (f00 links) ist f01 rechts, gleiche 6 Fotos")
O2 = copy.deepcopy(OE); O2["f01"]["oeffnungen"][0]["innen_foto"]["waende"]["rechts"]["je_foto"] = {}
pruefe("fehlt" in FK.ruecksprung_gepoolt(O2, "f00")["links"], "P6 nur 2 Fotos (eigene Seite) -> links nicht belegt")

# ---- V Varianten
V, P, h = FK.varianten_durchfahrt(OE, "f00"); ids = [v["id"] for v in V]
pruefe(ids == ["D1", "D2", "D3", "D4", "D5"], f"V1 Varianten {ids}: D5 neu")
d4 = V[3]["parameter"]["waende"]; d5 = V[4]["parameter"]["waende"]
pruefe(abs(d4["links"] - (-2.511)) < 1e-6 and abs(d4["rechts"] - 2.862) < 1e-6, "V2 D4 unveraendert (Zellen-Urteil der eigenen Seite)")
pruefe(abs(d5["links"] - R["links"]["u"]) < 1e-9 and abs(d5["rechts"] - R["rechts"]["u"]) < 1e-9 and V[4]["parameter"]["stirn_vorn"] == 0.75 and V[4]["parameter"]["decke"] == 7.313, "V3 D5 = gepoolte Waende, Stirn 0,75, Decke 7,313")
pruefe(len({v["param_sha"] for v in V}) == len(V), "V4 Varianten unterscheidbar (Pruefsumme)")
pruefe("D6" not in ids and "Zwischenbogen" in h, "V5 kein Zwischenbogen ohne Messung, Grund als Hinweis")
pruefe(FK.varianten_durchfahrt(O2, "f00")[0][-1]["id"] == "D4", "V6 Wand nicht belegt -> kein D5")
pruefe(all(any(L["name"] == "Wand links oben" for L in V[i]["linien"]) for i in (2, 3, 4)), "V7 D3/D4/D5 zeichnen die Innenwaende gleich (vergleichbar)")

# ---- R Rueckleser
def gew(v_):
    return dict(quelle=dict(seite_id="s1"), bauteile={"durchfahrt": dict(variante=v_["id"], parameter=v_["parameter"], gewaehlt=True, klicks=[dict(foto="f", foto_sha256="x", variante=v_["id"])])})
B0 = dict(OE["f00"]["oeffnungen"][0]["innen_foto"]); B1, wd = FW.durchfahrt_anwenden(B0, "f00", gew(V[4]))
pruefe(B1["form_wahl"]["variante"] == "D5" and wd == d5 and B1["decke"] == 7.313, "R1 Rueckleser: D5 -> Innenwaende der Wahl, Marke form_wahl")
x = copy.deepcopy(OE["f00"]["oeffnungen"][0]); x["innen_foto"]["gestalt_quelle"] = dict(n_fotos=26); os.environ.pop(FW.SCHALTER, None)
import tempfile, json
with tempfile.TemporaryDirectory() as td:
    g = os.path.join(td, "g.json"); json.dump(gew(V[4]), open(g, "w")); os.environ[FW.SCHALTER] = g
    try: DI.eintragen(x, copy.deepcopy(x["innen_foto"]), None, oe=copy.deepcopy(OE), fid="f00")
    finally: os.environ.pop(FW.SCHALTER, None)
pruefe(abs(x["innen"]["u_links"] - d5["links"]) < 1e-3 and abs(x["innen"]["u_rechts"] - d5["rechts"]) < 1e-3, f"R2 Stufe mit Schalter: innen u {x['innen']['u_links']}/{x['innen']['u_rechts']} = D5")
# R4 (16.12.2026): OHNE Schalter, versionierte <od>/wahlen/form_wahl.json, Stufe gibt od mit -> D5 (Lauf ohne Umgebung verlor die Wahl still, Finder 54,3 statt 51,5)
import hashlib
x4 = copy.deepcopy(OE["f00"]["oeffnungen"][0]); x4["innen_foto"]["gestalt_quelle"] = dict(n_fotos=26)
with tempfile.TemporaryDirectory() as td:
    od = os.path.join(td, "modelle", "obj"); fd = os.path.join(td, "fotos"); os.makedirs(os.path.join(od, "wahlen")); os.makedirs(fd)
    open(os.path.join(fd, "f.jpg"), "wb").write(b"foto"); g4 = gew(V[4]); g4["bauteile"]["durchfahrt"]["klicks"][0]["foto_sha256"] = hashlib.sha256(b"foto").hexdigest()
    json.dump(g4, open(os.path.join(od, "wahlen", "form_wahl.json"), "w"))
    DI.eintragen(x4, copy.deepcopy(x4["innen_foto"]), None, oe=copy.deepcopy(OE), fid="f00", od=od, fd=fd)
pruefe(abs(x4["innen"]["u_links"] - d5["links"]) < 1e-3 and abs(x4["innen"]["u_rechts"] - d5["rechts"]) < 1e-3 and x4["innen_foto"].get("form_wahl", {}).get("variante") == "D5",
       f"R4 Stufe OHNE Schalter mit versionierter Wahl: innen u {x4['innen']['u_links']}/{x4['innen']['u_rechts']} = D5")
pz = dict(V[4]["parameter"], zwischenbogen=dict(w=5.8)); vz = dict(V[4], parameter=pz)
try: FW.durchfahrt_anwenden(B0, "f00", gew(vz)); pruefe(False, "R3 Zwischenbogen gewaehlt -> laut")
except SystemExit: pruefe(True, "R3 Zwischenbogen gewaehlt (kein Generator, keine Messung) -> laut")
print("ERGEBNIS", "FEHLER" if FAIL else "alles gruen", len(FAIL))
sys.exit(1 if FAIL else 0)

#!/usr/bin/env python3
"""test_erfindung_tor.py - Tor "Erfindung ohne Fotobeleg" + ANNAHME-Register (09.12.2026, TOR132 Nachbesserung: Umgang-Eckmauer aus ANNAHME, kein Tor rot).
Ohne GPU/Render: (A) Abstimmung urteil() mit allen Ausgaengen, (B) Register gestalt_quelle.annahme -> audit/annahme_register.json -> register_laden, Eintraege aus
Beleg-Texten (echte Belege Lauf kurz_20261209_213122), (C) Raum-Test im_raum + Gegenvariante (manifold3d) am Wuerfel, (D) ECHTE Messwerte des Tors auf dem STL von
kurz_20261209_213122 (tools/testdaten/tor132_erfindung_messung.json, je Foto fuer/gegen): die 4 Stufe-3-Eckmauern muessen ROT sein, der Laufgang -y (Oeffnung, 4 Fotos
dafuer) BELEGT; (E) Quelltext-Beweis (keine Orts-/Fall-Literale in urteil/im_raum/variante), (F) Kurzkette liest es.
rc 0 = gruen."""
import os, sys, json, re, inspect, tempfile
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import erfindung_tor as ET
import gestalt_quelle as GQ
fehler = []

# (A) Abstimmung
f = lambda nr, fu, ge: dict(nr=nr, fuer_m=fu, gegen_m=ge)
u = ET.urteil([f("a", 2.0, 0.1), f("b", 1.5, 0.0), f("c", 0.9, 0.2), f("d", 0.0, 0.0)])
if u["urteil"] != "belegt": fehler.append(f"A belegt erwartet: {u}")
u = ET.urteil([f("a", 0.0, 2.0), f("b", 0.1, 1.5), f("c", 0.0, 0.9), f("d", 1.0, 0.0)])
if u["urteil"] != "rot" or not u["grund"].startswith("gegen"): fehler.append(f"A gegen erwartet: {u}")
u = ET.urteil([f(c, 0.05, 0.0) for c in "abcdef"])
if u["urteil"] != "rot" or not u["grund"].startswith("unentschieden"): fehler.append(f"A unentschieden (Fotos sehen keinen Unterschied) muss ROT sein: {u}")
u = ET.urteil([f("a", 5.0, 0.0), f("b", 5.0, 0.0)])
if u["urteil"] != "rot" or not u["grund"].startswith("ungesehen"): fehler.append(f"A ungesehen (< MIN_FOTOS) muss ROT sein: {u}")
u = ET.urteil([f("a", 2.0, 0.0), f("b", 2.0, 0.0), f("c", 2.0, 0.0), f("d", 0.0, 2.0), f("e", 0.0, 2.0)])
if u["urteil"] != "rot": fehler.append(f"A Mehrheit 3:2 (< 2/3) darf nicht belegt sein: {u}")

# (B) Register
GQ.zuruecksetzen()
with tempfile.TemporaryDirectory() as td:
    with GQ.im_schritt("probe", td):
        GQ.annahme("Probe-Kasten", "ANNAHME: Standardtiefe", kaesten=[dict(xy=[[0, 0], [1, 0], [1, 1], [0, 1]], z=[0, 1])], art="voll", volumen_m3=1.0)
    p = os.path.join(td, "audit", "annahme_register.json")
    if not os.path.exists(p): fehler.append("B annahme_register.json nicht geschrieben")
    else:
        R = ET.register_laden(p)
        if len(R) != 1 or R[0]["art"] != "voll" or R[0]["schritt"] != "probe" or not R[0]["kennung"].startswith("annahme@"): fehler.append(f"B Register gelesen: {R}")
B = json.load(open(os.path.join(H, "testdaten", "tor132_erfindung_messung.json")))
T = GQ.annahmen_aus_belegen(B["belege_213122"])
if not any("Eckfeld Mauer" in e["zweig"] for e in T): fehler.append("B Beleg-Text des Laufs 213122 ('ANNAHME: Eckfeld Mauer') nicht als Register-Zeile erkannt")
if any(e["kaesten"] or e["art"] != "text" for e in T): fehler.append("B Text-Eintraege muessen ohne Ort (art text) sein - nie 'belegt'")

# (C) Raum + Gegenvariante
P = np.array([[0.5, 0.5, 0.5], [1.3, 0.5, 0.5], [1.5, 0.5, 0.5], [0.5, 0.5, 1.3], [0.5, 0.5, 2.0]])
m = ET.im_raum(P, [dict(xy=[[0, 0], [1, 0], [1, 1], [0, 1]], z=[0, 1])], r=0.4)
if list(m) != [True, True, False, True, False]: fehler.append(f"C im_raum {list(m)}")
try:
    import trimesh
    W = trimesh.creation.box((4, 4, 4)); W.apply_translation((0, 0, 2))
    k = [dict(xy=[[-1, -1], [1, -1], [1, 1], [-1, 1]], z=[1, 3])]
    vv, vl = ET.variante(W, k, "voll"), ET.variante(W, [dict(xy=[[1.5, -1], [3, -1], [3, 1], [1.5, 1]], z=[1, 3])], "leer")
    if abs((W.volume - vv.volume) - 8.0) > 1e-3: fehler.append(f"C Gegenvariante voll: {W.volume - vv.volume:.3f} statt 8")
    if abs((vl.volume - W.volume) - 4.0) > 1e-3: fehler.append(f"C Gegenvariante leer: {vl.volume - W.volume:.3f} statt 4 (1 x 2 x 2 ausserhalb)")
except ImportError as e_: fehler.append(f"C trimesh/manifold3d fehlt ({e_}) - Test in venv-seg laufen lassen (tools/py)")

# (D) ECHTE Messwerte (Lauf kurz_20261209_213122, Tor-Lauf mit Register Stufe 3 nachgetragen + Kontrollen, s. testdaten)
for e in B["eintraege_vorher"]:
    u = ET.urteil(e["fotos"], e["n_gesehen"])
    # Soll: Stufe-3-Eckmauern ROT (hoechstens 2 Fotos dafuer - Fotos zeigen den dunklen Eckbereich ohne Entscheidung); Laufgang -y (Oeffnung, 4 Fotos dafuer) BELEGT
    soll = "rot" if "Stufe 3" in e["element"] else ("belegt" if e["element"] == "Umgang Laufgang -y" else None)
    if soll and u["urteil"] != soll: fehler.append(f"D {e['element']}: {u['urteil']} statt {soll} ({u['grund']})")
if sum("Stufe 3" in e["element"] for e in B["eintraege_vorher"]) != 4 or not any(e["element"] == "Umgang Laufgang -y" for e in B["eintraege_vorher"]):
    fehler.append("D Testdaten ohne 4 Stufe-3-Ecken oder ohne belegten Laufgang -y")

# (E) Quelltext-Beweis: keine Einzelfall-Literale (Koordinaten, Fotonamen, Seiten) in der Urteilslogik
for fn in (ET.urteil, ET.im_raum, ET._innen, ET.variante):
    src = "\n".join(z.split("#")[0] for z in inspect.getsource(fn).splitlines() if not z.strip().startswith(('"""', "'")))
    src = re.sub(r'"""[\s\S]*?"""', "", src)
    lit = [x for x in re.findall(r"(?<![\w.])-?\d+\.\d+", src) if x not in ("0.0", "1.0", "0.5")]
    if lit or re.search(r"\b(schwab|IMG_|od_|commons|[+-][xy]\b)", src): fehler.append(f"E Literal im Quelltext {fn.__name__}: {lit}")

# (F) Kurzkette: rc 5 -> ROT-Zeile, Register fehlt -> Warnung, nie still
import kurzkette as KK
with tempfile.TemporaryDirectory() as td:
    R_ = os.path.join(td, "R"); A_ = os.path.join(R_, "modelle", "obj", "audit"); os.makedirs(A_)
    ctx = dict(ziel="obj", aus=td, R=R_, stl=os.path.join(td, "x.stl"), env=dict(os.environ))
    rot, info = KK.erfindung_pruefung(ctx)
    if rot or "Register fehlt" not in (info.get("warnung") or ""): fehler.append(f"F ohne Register: rot {rot} info {info}")
    json.dump(dict(schritte={}), open(os.path.join(A_, "annahme_register.json"), "w"))
    def lauf(cmd, aus):
        os.makedirs(aus, exist_ok=True); json.dump(dict(rot=[dict(text="ERFINDUNG OHNE FOTOBELEG Probe")], n_mit_ort=1, n_ohne_ort=0), open(os.path.join(aus, "erfindung_tor.json"), "w")); return 5
    rot, info = KK.erfindung_pruefung(ctx, lauf_fn=lauf)
    if not rot or "ERFINDUNG OHNE FOTOBELEG" not in rot[0]: fehler.append(f"F rc 5 muss ROT-Zeile geben: {rot}")
    rot, info = KK.erfindung_pruefung(ctx, lauf_fn=lambda c, a: 2)
    if not rot or "KEIN URTEIL" not in rot[0]: fehler.append(f"F rc 2 muss ROT (kein Urteil) geben: {rot}")

if fehler: print("FEHLER erfindung_tor:", "; ".join(fehler)); sys.exit(1)
print("OK erfindung_tor (TOR132): Abstimmung belegt/gegen/unentschieden/ungesehen, Register geschrieben+gelesen, Beleg-Texte ohne Ort nie belegt, "
      f"echte Messung 213122: {sum(1 for e in B['eintraege_vorher'] if 'Stufe 3' in e['element'])} Stufe-3-Eckmauern ROT, Laufgang -y belegt; Kurzkette ROT/Warnung")

#!/usr/bin/env python3
"""test_knaggen_richtung.py - Knaggen-/Kopfband-RICHTUNG an Pfosten aus Fotokanten statt Baukasten-ANNAHME (16.12.2026, Planschritt F2, Stelle 2).

Befund (Kurzkette kurz_20261216_004625, Fleck #2 versetzt Nord z 11,3, Wahl 'gespiegelt'): Foto commons_orig2__051 zeigt an jedem Galeriepfosten eine Knagge in
Lambda-Form (schmal oben am Pfosten, breit unten auf der Schwelle). Der Baustein Wand.galerie baute fest die V-Form (breit oben unter dem Holm, Spitze unten) -
die Richtung war eine Baukasten-ANNAHME, nie gemessen. Klasse: 'Orientierung eines Baukastenteils fest statt aus Fotokanten' - gilt fuer jede Knagge/jedes Kopfband
an jedem Pfosten jeder Galerie.
Pruefungen (ohne Fotos/GPU, < 2 s):
  1. galerie_punkte.knagge_richtung_wert: synthetischer Streifen Lambda -> > 0, V -> < 0, leer/nur Pfosten -> |w| klein; spiegelfest in u.
  2. galerie_punkte.knaggen_richtung: Mehrheit je Pfosten (>= 3 Fotos), uneinig -> richtung None (nicht raten).
  3. Wand.galerie(knagge_richtung='unten'): Knaggen-Dreieck breit an der Schwelle, Spitze oben am Pfosten (V3-Standard 'oben' unveraendert).
  4. vorbauten_aus_json liest galerie_punkte.json 'knaggen.richtung': 'unten' -> Lambda gebaut; uneinig -> keine Knaggen + Beleg; ohne Feld -> alter Bau.
"""
import os, sys, json, tempfile
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import pfade
import galerie_punkte as GP
fehler = []
def pruef(ok, text):
    print(("OK   " if ok else "FAIL ") + text)
    if not ok: fehler.append(text)

# 1. Richtungswert am synthetischen Streifen (Zeile 0 = oben, Spalten = u, Pfosten in der Mitte)
def streifen(form, h=36, b=80, px=GP.PX):
    S = np.full((h, b), 200.0, np.float32); c = b // 2; S[:, c - 6:c + 6] = 40.0                 # Pfosten 0,24 m dunkel
    for r in range(h):
        t = r / (h - 1.0)                                                                           # 0 oben .. 1 unten
        a = int(round((t if form == "unten" else 1 - t) * 0.4 / px)) if form else 0
        if a: S[r, c - 6 - a:c - 6] = 40.0; S[r, c + 6:c + 6 + a] = 40.0
    return S
wL = GP.knagge_richtung_wert(streifen("unten")); wV = GP.knagge_richtung_wert(streifen("oben")); w0 = GP.knagge_richtung_wert(streifen(None))
pruef(wL > GP.KNAGGE_WERT_MIN, f"Lambda (breit unten) -> Wert {wL:.2f} > {GP.KNAGGE_WERT_MIN}")
pruef(wV < -GP.KNAGGE_WERT_MIN, f"V (breit oben) -> Wert {wV:.2f} < -{GP.KNAGGE_WERT_MIN}")
pruef(abs(w0) < GP.KNAGGE_WERT_MIN, f"nur Pfosten -> Wert {w0:.2f} unentschieden")
pruef(abs(GP.knagge_richtung_wert(streifen("unten")[:, ::-1]) - wL) < 1e-4, "spiegelfest in u (Blick von links/rechts gleich)")

# 2. Mehrheit je Pfosten
R = GP.knaggen_richtung({0.3: [0.4, 0.3, 0.5, -0.2, 0.05], -3.5: [0.2, 0.3, 0.25]})
pruef(R["richtung"] == "unten", f"Mehrheit 'unten' an beiden Pfosten -> {R['richtung']}")
R2 = GP.knaggen_richtung({0.3: [0.4, 0.3, 0.5], -3.5: [-0.3, -0.4, -0.2]})
pruef(R2["richtung"] is None, f"Pfosten widersprechen sich -> nicht raten ({R2['richtung']})")
R3 = GP.knaggen_richtung({0.3: [0.4, -0.3, 0.02]})
pruef(R3["richtung"] is None, f"< 3 entscheidende Fotos -> None ({R3['richtung']})")

# 3. Baustein Wand.galerie
import bauteile as B
W = B.Wand((0.0, 0.0), (10.0, 0.0), aussen=(0.0, -1.0))
def gal(richtung, knaggen=True):     # Galerie u 0..6, Boden z 10 (Schwelle bis 10,22, Bodenplatte bis 10,35), Holm unten 11,1, ein Pfosten bei u 3
    return W.galerie(0.0, 6.0, 10.0, 11.3, 13.0, 1.0, pfosten=[3.0], streben=0, b=0.2, tafeln=False, knaggen=knaggen, bruestung=False, knagge_richtung=richtung)
def ausladung(m, z):                 # groesster Abstand der Knaggenflaeche von der Pfostenmitte im Schnitt z (Pfosten selbst +-0,11 ausgenommen)
    P = [np.asarray(c) for c in m.slice(z).to_polygons()]; P = np.vstack(P) if P else np.zeros((0, 2))
    d = np.abs(P[:, 0] - 3.0) if len(P) else np.zeros(0); d = d[(d > 0.11) & (d < 1.0)]; return float(d.max()) if len(d) else 0.0
g_alt, g_o, g_u = gal(None), gal("oben"), gal("unten")
pruef(abs(g_alt.volume() - g_o.volume()) < 1e-9, "Standard (None) = 'oben' = bisheriger V3-Bau")
pruef(ausladung(g_u, 10.40) > ausladung(g_u, 11.0) + 0.2, f"'unten': breit unten ({ausladung(g_u, 10.40):.2f} bei z 10,40) schmal oben ({ausladung(g_u, 11.0):.2f} bei z 11,0)")
pruef(ausladung(g_o, 11.05) > ausladung(g_o, 10.75) + 0.2, f"'oben': breit oben ({ausladung(g_o, 11.05):.2f}), Spitze unten ({ausladung(g_o, 10.75):.2f}) wie bisher")
pruef(ausladung(gal("unten", knaggen=False), 10.40) < 0.12, "ohne Knaggen nichts neben dem Pfosten (Messung selbst)")

# 4. Bau aus vorbauten_auto.json + galerie_punkte.json (Gruppe wie test_galerie_punkte)
from manifold3d import Manifold as M
def vb_bau(richtung_feld):
    d = pfade.temp_ordner(); KM = dict(kasten=dict(z_unten=10.6, z_oben=12.0, u0=-3.8, u1=4.4, breite=8.2), ausladung=1.3,
                                     pfosten=[dict(u=-3.5, breite=0.26), dict(u=0.3, breite=0.26), dict(u=4.2, breite=0.26)],
                                     konsolen=dict(z_unten=10.45, anzahl=2, lage=[[-2.1, -1.8], [1.0, 1.3]], abstand=3.1), bruestung=dict(holm_unten=11.55, holm_front=1.38, schwelle_oben=10.8, knaggen=[], offen=True))
    g = dict(u0=-3.8, u1=4.4, kanten_mass=KM, galerie=dict(z_dach=15.9, pfosten=[-3.7, 0.6, 4.5], z_fuss=9.3, vordach=None))
    json.dump(dict(fassaden=[dict(id="f00", nr=0, o=[0, 0], d=[1, 0], n=[0, -1], w_wand=0.0, gruppen=[g])]), open(os.path.join(d, "vorbauten_auto.json"), "w"))
    gp = dict(id="f00", gruppe=0, streben=dict(anzahl=2, u=[-1.95, 1.15], mad=[0.02, 0.02], einig=5, fotos_gut=6, z_fuss=9.0, z_fuss_mad=0.05, konsole=None))
    if richtung_feld is not None: gp["knaggen"] = richtung_feld
    json.dump(dict(fassaden=[gp]), open(os.path.join(d, "galerie_punkte.json"), "w"))
    wand = M.cube((12, 1, 20)).translate((-6, 0, 0))                     # Wand hinter der Fassade (n = -y zeigt nach aussen)
    return B.vorbauten_aus_json(wand, os.path.join(d, "vorbauten_auto.json"))
def knaggen_belege(bel): return " ".join(str(b.get("hinweis", "")) for b in bel)
try:
    k_alt, b_alt = vb_bau(None); k_u, b_u = vb_bau(dict(richtung="unten", je_pfosten=[], fotos=7)); k_n, b_n = vb_bau(dict(richtung=None, je_pfosten=[], fotos=7, grund="uneinig"))
    pruef(abs(k_alt.volume() - k_u.volume()) > 1e-4, f"Richtung 'unten' aendert den Bau (Volumen {k_alt.volume():.4f} -> {k_u.volume():.4f})")
    pruef("Knaggen" in knaggen_belege(b_u) and "unten" in knaggen_belege(b_u), "Beleg nennt Knaggenrichtung 'unten' aus Fotos")
    pruef(k_n.volume() < k_alt.volume() - 1e-4 and "NICHT gebaut" in knaggen_belege(b_n), f"uneinig -> Knaggen nicht gebaut + Beleg (Volumen {k_n.volume():.4f} < {k_alt.volume():.4f})")
except Exception as x:
    import traceback; traceback.print_exc(); pruef(False, f"Bau aus JSON: {type(x).__name__} {x}")

# 5. Stelle 6 'Balken ungenau' (Bild 113514: je Konsole ZWEI Streben und zwei Balkenkoepfe, einer 0,56 m breit): ein Bauteil, eine Quelle.
#    GALERIE_STREBE_EINE=kanten: je Kanten-Konsole EIN Kragbalken + EINE Strebe (Konsolen-Zweig, triangulierte Fotokanten), auch KEIN zweiter Streifen-Balkenkopf
#    (neu 16.12.); 'aus' = Doppelbau (rote Probe). Standard bleibt bis zur Strebenbreite aus Fotos der Doppelbau (gepaarte Messung gemischt, Doku galerie_f2_1216.md).
def vb_bau2(env=None):
    d = pfade.temp_ordner(); KM = dict(kasten=dict(z_unten=10.6, z_oben=12.0, u0=-3.8, u1=4.4, breite=8.2), ausladung=1.3, pfosten=[dict(u=-3.5, breite=0.26), dict(u=0.3, breite=0.26)],
                                     konsolen=dict(z_unten=10.45, anzahl=2, lage=[[-2.1, -1.8], [1.0, 1.3]], abstand=3.1), streben=dict(z_fuss=9.0),
                                     bruestung=dict(holm_unten=11.55, holm_front=1.38, schwelle_oben=10.8, knaggen=[], offen=True))
    g = dict(u0=-3.8, u1=4.4, kanten_mass=KM, galerie=dict(z_dach=15.9, pfosten=[-3.7, 0.6], z_fuss=9.3, vordach=None))
    json.dump(dict(fassaden=[dict(id="f00", nr=0, o=[0, 0], d=[1, 0], n=[0, -1], w_wand=0.0, gruppen=[g])]), open(os.path.join(d, "vorbauten_auto.json"), "w"))
    KN = dict(h=0.21, b=0.56, z_oben=10.6, h_mad=0.03, b_mad=0.04, fotos=3, gemessen=True)
    gp = dict(id="f00", gruppe=0, streben=dict(anzahl=2, u=[-1.85, 1.25], mad=[0.02, 0.02], einig=5, fotos_gut=6, z_fuss=9.35, z_fuss_mad=0.05, konsole=KN))
    json.dump(dict(fassaden=[gp]), open(os.path.join(d, "galerie_punkte.json"), "w"))
    alt = {k_: os.environ.get(k_) for k_ in (env or {})}; os.environ.update(env or {})
    try: return B.vorbauten_aus_json(M.cube((12, 1, 20)).translate((-6, 0, 0)), os.path.join(d, "vorbauten_auto.json"))
    finally:
        for k_, v_ in alt.items():
            if v_ is None: os.environ.pop(k_, None)
            else: os.environ[k_] = v_
def teile_vor_wand(k, z):
    vor = k ^ M.cube((12, 3, 1)).translate((-6, -3, z - 0.5)); return [c for c in vor.slice(z).decompose() if c.area() > 1e-4]
try:
    k_std, b_std = vb_bau2({"GALERIE_STREBE_EINE": "kanten"}); k_alt2, _ = vb_bau2({"GALERIE_STREBE_EINE": "aus"})
    ns, na = len(teile_vor_wand(k_std, 9.9)), len(teile_vor_wand(k_alt2, 9.9))
    fs, fa = sum(c.area() for c in teile_vor_wand(k_std, 9.9)), sum(c.area() for c in teile_vor_wand(k_alt2, 9.9))
    pruef(fa > 1.3 * fs, f"ROTE PROBE Doppelbau (GALERIE_STREBE_EINE=aus): Strebenschnitt z 9,9 {fa:.3f} m2 gegen eine Strebe je Konsole {fs:.3f} m2")
    pruef(ns == 2, f"kanten: je Konsole EINE Strebe ({ns} Schnitte bei z 9,9, Soll 2)")
    bk = sum(c.area() for c in teile_vor_wand(k_std, 10.5)); bk_alt = sum(c.area() for c in teile_vor_wand(k_alt2, 10.5))
    pruef(bk < bk_alt - 0.2, f"kanten: kein zweiter, breiterer Balkenkopf (Schnitt z 10,5: {bk:.2f} m2 statt {bk_alt:.2f} m2)")
    pruef("NICHT zusaetzlich gebaut" in knaggen_belege(b_std), "Beleg nennt den weggelassenen Streifen-Balkenkopf")
except Exception as x:
    import traceback; traceback.print_exc(); pruef(False, f"Bau Stelle 6: {type(x).__name__} {x}")

print("ERGEBNIS:", "alle Pruefungen bestanden" if not fehler else f"{len(fehler)} Fehler")
sys.exit(1 if fehler else 0)

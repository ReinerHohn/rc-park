#!/usr/bin/env python3
"""test_galerie_baender.py - Schwelle/Holm der offenen Galerie-Bruestung als PUNKTE AUS FOTOS statt Baukasten-ANNAHME (18.12.2026, Planschritt P-W2).

Befund (Finder-Liste mg1217/aus_neu, Finder a76d78c6053d, STL f456c650): zwei Flecken am Nord-Vorbau vorbau_f00_z106-120 - #7 versetzt z 11,3 (Modellumriss vorn
bei z ~11,0 ohne Fotokante) und #8 fehlt_kante z 10,5. Rueckprojektion des Kantenkastens in 113130/commons_orig2__051 (z 10,65 / 11,97 liegen auf Schwellen-
unterkante / Holmoberkante): Schwellenoberkante am Foto ~11,1, Holmunterkante ~11,65. Wand.galerie baute Schwelle bis z_boden+0,22 (10,87), Bodenplatte bis 11,00,
Holm z_holm-0,20..+0,08 (11,77..12,05) - Baukasten-ANNAHME, nie gemessen. Klasse: 'Hoehe eines Baukastenteils fest statt aus Fotokanten' (wie Knaggenrichtung F2).
Pruefungen (ohne Fotos/GPU, < 3 s):
  1. galerie_punkte.bruestung_baender: synthetischer Frontstreifen (Holm dunkel, Feld hell, Fuge = Schwellenoberkante, Schwelle gleich hell wie das Feld, Unterseite
     dunkel) -> Holmunterkante und Schwellenoberkante auf +-1 Pixel; ohne Fuge / ohne Dunkel-Hell-Dunkel -> None (nicht raten).
  2. Wand.galerie(schwelle_oben, holm_unten): Holm liegt im Schnitt zwischen holm_unten und z_holm, Schwelle bis schwelle_oben; ohne Angabe = bisheriger Bau (Volumen gleich).
  3. vorbauten_aus_json liest galerie_punkte.json 'bruestung_baender' (gemessen) -> Bau folgt + Beleg; gemessen=False oder OHNE_GALERIE_BAENDER=1 -> alter Bau (rote Probe).
"""
import os, sys, json
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import pfade
import galerie_punkte as GP
fehler = []
def pruef(ok, text):
    print(("OK   " if ok else "FAIL ") + text)
    if not ok: fehler.append(text)

# 1. Frontstreifen: Zeile 0 = z_oben = 12,12; PX 0,02 m. Holm 11,97..11,65 dunkel, Feld hell (Wandbild mit Rauschen), Fuge bei 11,09, Schwelle 11,09..10,69 so hell
#    wie das Feld (Grauwert), darunter dunkle Bodenunterseite; dunkle Knaggen auf 30 % der Breite stoeren den Zeilen-Median nicht.
def streifen(fuge=True, feld_hell=True, z_oben=12.12, px=GP.PX, b=400, seed=3):
    rng = np.random.default_rng(seed); zs = z_oben - (np.arange(int(round((z_oben - 10.55) / px))) + 0.5) * px
    S = np.empty((len(zs), b), np.float32)
    for j, z in enumerate(zs):
        S[j] = 150.0 if z > 11.97 else 30.0 if z > 11.65 else (110.0 if feld_hell else 32.0) if z > 10.69 else 20.0
    S += rng.normal(0, 6, S.shape).astype(np.float32)
    if fuge: S[np.argmin(np.abs(zs - 11.09)), :] -= 45.0
    S[(zs < 11.65) & (zs > 11.09), :int(0.3 * b)] = 35.0
    return S, z_oben
S, zo = streifen(); r = GP.bruestung_baender(S, zo)
pruef(r is not None, f"Dunkel-Hell-Dunkel mit Fuge -> gemessen ({r})")
if r:
    pruef(abs(r["holm_unten"] - 11.65) <= 0.03, f"Holmunterkante {r['holm_unten']} ~ 11,65")
    pruef(abs(r["schwelle_oben"] - 11.09) <= 0.03, f"Schwellenoberkante {r['schwelle_oben']} ~ 11,09 (Fuge, gleiche Helligkeit wie das Feld)")
    pruef(abs(r["schwelle_unten"] - 10.69) <= 0.03, f"Schwellenunterkante {r['schwelle_unten']} ~ 10,69")
S2, _ = streifen(fuge=False); r2 = GP.bruestung_baender(S2, zo)
pruef(r2 is None, f"ohne Fuge keine Schwellenoberkante -> None ({r2})")
S3, _ = streifen(feld_hell=False); r3 = GP.bruestung_baender(S3, zo)
pruef(r3 is None, f"Feld so dunkel wie Holm (geschlossen/kontrastlos) -> None ({r3})")

# 2. Baustein Wand.galerie
import bauteile as B
W = B.Wand((0.0, 0.0), (10.0, 0.0), aussen=(0.0, -1.0))
def gal(**kw): return W.galerie(0.0, 6.0, 10.65, 11.97, 15.0, 1.3, pfosten=[3.0], streben=0, b=0.25, tafeln=False, knaggen=True, bruestung=False, knagge_richtung="unten", **kw)
def front_z(m, u=1.5):     # z-Intervalle der Front (w 1,28..1,32) im senkrechten Schnitt bei u
    zs = np.arange(10.5, 12.2, 0.01); voll = []
    for z in zs:
        s = m.slice(float(z)).to_polygons(); hit = False
        for p in s:
            p = np.asarray(p)
            if len(p) and p[:, 0].min() <= u <= p[:, 0].max() and (-p[:, 1]).max() >= 1.29: hit = True; break
        voll.append(hit)
    return zs, np.array(voll)
g0, g1 = gal(), gal(schwelle_oben=None, holm_unten=None)
pruef(abs(g0.volume() - g1.volume()) < 1e-9, "ohne Masse = bisheriger Baukasten (Volumen gleich)")
gm = gal(schwelle_oben=11.08, holm_unten=11.64)
zs, v = front_z(gm)
def an(z): return bool(v[np.argmin(np.abs(zs - z))])
pruef(an(11.03) and not an(11.15), f"Schwelle reicht bis 11,08 (z 11,03 voll={an(11.03)}, 11,15 offen={not an(11.15)})")
pruef(an(11.70) and not an(11.58) and not an(12.02), f"Holm 11,64..11,97 (11,70 voll={an(11.70)}, 11,58 offen={not an(11.58)}, 12,02 frei={not an(12.02)})")
zs0, v0 = front_z(g0)
pruef(not bool(v0[np.argmin(np.abs(zs0 - 11.03))]) and bool(v0[np.argmin(np.abs(zs0 - 12.02))]),
      "ROTE PROBE alter Bau: Schwelle endet bei 10,87 (z 11,03 offen), Holm steht ueber die Kastenoberkante (12,02 voll)")

# 3. Bau aus vorbauten_auto.json + galerie_punkte.json
from manifold3d import Manifold as M
def vb_bau(bb, env=None):
    d = pfade.temp_ordner(); KM = dict(kasten=dict(z_unten=10.65, z_oben=11.97, u0=-3.8, u1=4.4, breite=8.2), ausladung=1.3,
                                     pfosten=[dict(u=-3.5, breite=0.26), dict(u=0.3, breite=0.26), dict(u=4.2, breite=0.26)],
                                     konsolen=dict(z_unten=10.45, anzahl=2, lage=[[-2.1, -1.8], [1.0, 1.3]], abstand=3.1), bruestung=dict(holm_unten=11.55, holm_front=1.38, schwelle_oben=10.8, knaggen=[], offen=True))
    g = dict(u0=-3.8, u1=4.4, kanten_mass=KM, galerie=dict(z_dach=15.9, pfosten=[-3.7, 0.6, 4.5], z_fuss=9.3, vordach=None))
    json.dump(dict(fassaden=[dict(id="f00", nr=0, o=[0, 0], d=[1, 0], n=[0, -1], w_wand=0.0, gruppen=[g])]), open(os.path.join(d, "vorbauten_auto.json"), "w"))
    gp = dict(id="f00", gruppe=0, streben=dict(anzahl=2, u=[-1.95, 1.15], mad=[0.02, 0.02], einig=5, fotos_gut=6, z_fuss=9.0, z_fuss_mad=0.05, konsole=None))
    if bb is not None: gp["bruestung_baender"] = bb
    json.dump(dict(fassaden=[gp]), open(os.path.join(d, "galerie_punkte.json"), "w"))
    alt = {k_: os.environ.get(k_) for k_ in (env or {})}; os.environ.update(env or {})
    try: return B.vorbauten_aus_json(M.cube((12, 1, 20)).translate((-6, 0, 0)), os.path.join(d, "vorbauten_auto.json"))
    finally:
        for k_, v_ in alt.items():
            if v_ is None: os.environ.pop(k_, None)
            else: os.environ[k_] = v_
def belege(bel): return " ".join(str(b.get("hinweis", "")) for b in bel)
BB = dict(holm_unten=11.64, schwelle_oben=11.08, holm_mad=0.04, schwelle_mad=0.02, fotos=24, gemessen=True)
try:
    k_alt, _ = vb_bau(None); k_neu, b_neu = vb_bau(BB); k_ung, _ = vb_bau(dict(BB, gemessen=False)); k_aus, _ = vb_bau(BB, {"OHNE_GALERIE_BAENDER": "1"})
    pruef(abs(k_alt.volume() - k_neu.volume()) > 1e-4, f"gemessene Baender aendern den Bau (Volumen {k_alt.volume():.4f} -> {k_neu.volume():.4f})")
    pruef("bruestung_baender" in belege(b_neu) and "11.08" in belege(b_neu), "Beleg nennt Schwelle/Holm aus Fotos")
    pruef(abs(k_alt.volume() - k_ung.volume()) < 1e-9, "gemessen=False -> alter Bau (nicht raten)")
    pruef(abs(k_alt.volume() - k_aus.volume()) < 1e-9, "OHNE_GALERIE_BAENDER=1 -> alter Bau (rote Probe)")
except Exception as x:
    import traceback; traceback.print_exc(); pruef(False, f"Bau aus JSON: {type(x).__name__} {x}")

print("ERGEBNIS:", "alle Pruefungen bestanden" if not fehler else f"{len(fehler)} Fehler")
sys.exit(1 if fehler else 0)

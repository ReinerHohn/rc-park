#!/usr/bin/env python3
"""test_laterne_sitz.py - LATERNE SITZT AUF DEM DACH (bauteile.dach_aus_profil: dach_spitze + laterne_sitz + Guard, 28.11.2026).

Anlass: Nutzer-Screenshots Schwabentor-1122 (Lauf 1127b und Bestand): Laterne/Spitze wirkt SCHWEBEND ueber einer flachen Platte z ~46 (Dachkopf abgestumpft).
Ursache im Generator: Laternenfuss (laterne_aus_fotos z_pfosten_unten) und Dachkopf (Fuss des Aufsatzes / Wolkenende) sind zwei getrennte Messungen; gekoppelt nur ueber
z_fuss = min(Messung, Dachkopf + 0,3) an der FLACHEN Platte - ohne Blick auf die Dachflaeche unter den Pfosten; die Dachflaeche endet als Platte, obwohl sie in den Fotos
zwischen den Pfosten weiter bis zur Achse laeuft.
Synthetisch (keine Werte eines echten Objekts): Pyramidendach bis zur Platte z 46 (halb 0,8 m) - seit 29.11.2026 als Foto-Dachflaeche + Fototraufe (_test_fotodach), offene 4-Pfosten-Laterne.
  T1 Pfosten innerhalb der Platte, Laternenmessung 0,8 m zu hoch: gebaut als EIN Koerper mit dem Dach, Dachkopf ueber der Platte, kein ROT.
  T2 ROT-PROBE: Pfosten ueber den Plattenrand hinaus (Umkreis 1,25 m) mit altem Weg (OHNE_LATERNENSITZ=1, OHNE_DACHKOPF=1) -> Laterne eigenes Teil (schwebt) + Beleg ROT;
     neuer Weg -> ein Koerper, Pfostenecken hoechstens 5 cm ueber der Dachflaeche (dachhoehe_an).
  T3 TAUSCHTEST anderes Vormodell (Quader bis z 40 statt Turm mit Spitze bis 55): gleicher Laternenfuss, gleicher Dachkopf, gleiches Volumen ueber z 44.
"""
import os, sys, json, math, tempfile, numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import bauteile as BT
from manifold3d import Manifold as M

F = 0


def pr(ok, txt):
    global F; F += (not ok); print(("OK   " if ok else "FEHL ") + txt)


def profil(r_pf, z_pf_unten):
    sch = [[round(z, 2), -a, a, -a, a, 200, []] for z in np.arange(30.0, 45.51, 0.5) for a in [6.5 - (z - 30.0) * (5.7 / 15.5)]]
    SF = dict(gueltig=True, achse=[0.0, 0.0], hals_halb=0.3, spitze_z=52.0, profil=[[46.0, 0.32, 8, 0.05], [47.0, 0.7, 8, 0.05], [48.5, 1.2, 8, 0.05], [50.0, 1.1, 8, 0.05], [51.2, 0.15, 8, 0.05]])
    LF = dict(gueltig=True, achse=[0.0, 0.0], familie="zwiebel", fotos=[f"foto{i}" for i in range(6)], ausreisser=[], z_fuss=z_pf_unten,
              pfosten=dict(n=4, phase=45.0, R=r_pf, breite=0.17, silh_faktor=1.0, abstand=0.1),
              zonen=dict(z_pfosten_unten=z_pf_unten, z_pfosten_oben=47.8, z_krempe=48.2, r_krempe=1.15, z_taille=48.3, z_hals=51.2, z_knauf=51.5, r_knauf=0.22, r_hals=0.14),
              profil=[[48.3, 1.1], [49.3, 1.2], [50.3, 1.0], [51.2, 0.15]], haube={})
    D = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], z0=30.0, schritt=0.5, wand_halb=[6.0, 6.0], scheiben=sch, spitze_foto=SF, laterne_foto=LF, modell_hoehe_vorher=40.0)
    from _test_fotodach import fotodach; fotodach(D, 30.3, 46.0, 0.8)     # 29.11.2026 Quelle als Feld: Dach nur aus Fotos (Pyramide wie die Scheiben)
    p = os.path.join(__import__("pfade").temp_ordner(), "dach_profil.json"); json.dump(D, open(p, "w")); return p


def turm(art):
    if art == "quader": return M.cube((12.0, 12.0, 40.0)).translate((-6.0, -6.0, 0.0))
    return M.cube((12.0, 12.0, 45.0)).translate((-6.0, -6.0, 0.0)) + M.cylinder(10.0, 3.0, 0.1, 16).translate((1.0, 0.5, 45.0))


def bau(pfad, art="turm", **env):
    alt = {k: os.environ.get(k) for k in env}; os.environ.update(env)
    try: k, bel = BT.dach_aus_profil(turm(art), pfad)
    finally:
        for k_, v in alt.items():
            if v is None: os.environ.pop(k_, None)
            else: os.environ[k_] = v
    lb = next((b for b in bel if "Laterne aus Fotokanten" in b.get("element", "")), None); return k, lb


def oben(k, z):
    return k ^ M.cube((40, 40, 40)).translate((-20, -20, z))


# T1
p1 = profil(0.66, 46.8); k1, b1 = bau(p1); s1 = b1["sitz"]
pr(b1.get("klasse") is None and s1["koerper_mit_laterne"] == s1["koerper_dach"] and s1["dachkopf"] and s1["dachkopf"][2] > 46.2 and len(k1.decompose()) == 1,
   f"T1 Pfosten innen, Messung 0,8 m zu hoch: {s1['koerper_mit_laterne']} Koerper (Dach {s1['koerper_dach']}), Dachkopf z {s1['dachkopf'][2] if s1['dachkopf'] else None:.2f}, Luecke ohne Kopplung {s1['luecke_ohne_kopplung_m']:.2f} m, Klasse {b1.get('klasse')}")

# T2 ROT-PROBE alter Weg vs neuer Weg, Pfosten ueber den Plattenrand
p2 = profil(1.25, 46.8)
k2a, b2a = bau(p2, OHNE_LATERNENSITZ="1", OHNE_DACHKOPF="1"); k2, b2 = bau(p2)
lp = dict(achse=[0.0, 0.0], n=4, phase_grad=45.0, r_pfosten=1.25, b_pfosten=0.17, z_fuss=float(b2["element"].split(" z ")[1].split("..")[0]))
rg = [np.array([[-a, -a, z], [a, -a, z], [a, a, z], [-a, a, z]]) for z in np.linspace(30.3, 46.0, 32) for a in [6.5 - (z - 30.3) * (5.7 / 15.7)]]   # Foto-Dachflaeche (_test_fotodach)
rg = rg + [np.array([b2["sitz"]["dachkopf"]])] if b2["sitz"]["dachkopf"] else rg
ecken = []
for k in range(4):
    w = math.radians(45.0 + 90.0 * k); e = np.array([math.cos(w), math.sin(w)]); t = np.array([-e[1], e[0]]); c = 1.25 * e
    ecken += [BT.dachhoehe_an(rg, c + su * 0.085 * e + sv * 0.085 * t) for su in (-1, 1) for sv in (-1, 1)]
luecke = max((lp["z_fuss"] - 0.3) - z for z in ecken)
pr(b2a.get("klasse") == "ROT" and "SCHWEBT" in b2a["hinweis"] and len(k2a.decompose()) > 1 and b2.get("klasse") is None and len(k2.decompose()) == 1 and luecke <= BT.LATERNE_SITZ_TOL,
   f"T2 ROT-Probe Pfosten ueber dem Plattenrand: alter Weg {len(k2a.decompose())} Teile + {b2a.get('klasse')}, neu {len(k2.decompose())} Teil, Pfostenfuss {luecke:+.2f} m ueber der Dachflaeche (<= {BT.LATERNE_SITZ_TOL})")

# T3 TAUSCHTEST anderes Vormodell
k3, b3 = bau(p1, art="quader"); v1, v3 = oben(k1, 44.0).volume(), oben(k3, 44.0).volume()
pr(b3["element"] == b1["element"] and b3["sitz"] == b1["sitz"] and abs(v1 - v3) < 1e-3 * v1,
   f"T3 Tauschtest Vormodell Turm+Spitze / Quader: Laterne gleich {b3['element'] == b1['element']}, Volumen ueber z 44 {v1:.3f} / {v3:.3f} m3")

print("FEHLER:", F); sys.exit(1 if F else 0)

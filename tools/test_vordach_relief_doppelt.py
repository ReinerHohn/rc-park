#!/usr/bin/env python3
"""test_vordach_relief_doppelt.py - fester synthetischer Test (25.11.2026, Befund Kette 1122zf Schwabentor audit/neben_detail_vorbau_f00.jpg:
Vordach gemessen geschweift und so gebaut - Querschnitt durch das STL in Galeriemitte folgt dem Profil aus vordach_profil.json auf 3 cm -, im Bild aber
"flache kastige Platte mit unruhiger Oberseite"). Ursache: das Netzrelief der Wand (w02_voll) behielt 5,3 m2 des DACHES SELBST als Hoehenfeld bis 0,25 m vor
der Wand, weil putz_wandbild.relief_vorbau_flach Zellen mit Kanten-Tiefensprung stehen laesst - und die triangulierten Kanten des Daches liegen vor der Wand.
Wo das gebaute Dach duenner ist (steiler Teil an der Wand, Walmgrate) stach das Raster heraus: 2,9 m2 Klumpen ueber der Dachflaeche, bis 1,4 m hoch.
Prueft:
  (1) putz_wandbild.vordach_abdeckung: Wandflaeche unter dem Walm-Vordach mit DERSELBEN Geometrie wie bauteile.vordach_walm (Walm: an den Seiten niedriger,
      seitlicher Ueberstand ausserhalb der Galeriegruppe gehoert dazu); ohne gebautes Profil / OHNE_VORDACH_PROFIL=1 -> None.
  (2) relief_vorbau_flach(dach=...): Dach-Geist (Reliefbuckel mit Tiefensprung-Kanten in der Abdeckung) -> Wandniveau; echter Block mit Kanten ausserhalb
      der Abdeckung (unter der Galerie) bleibt; ROTE PROBE OHNE_VORDACH_ABDECKUNG=1 -> Geist bleibt stehen (alter Fehler).
Laeuft in Sekunden, keine echten Daten. rc 0 = alles gut, sonst FEHLER-Zeilen.
"""
import sys, os, json, numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from pfade import temp_ordner
import putz_wandbild as PW
FEHLER = []
def pruefe(b, txt):
    print(("ok     " if b else "FEHLER ") + txt)
    if not b: FEHLER.append(txt)


td = temp_ordner("test_vordach_relief_doppelt_")
if True:
    os.makedirs(os.path.join(td, "audit"))
    # Fassade: Wand x = 0, aussen +x, u entlang +y; Galerie u 1..9, Vordach u 0,6..9,4 (seitlich 0,4 ueber), Traufe 12, Anschluss 15, Walm-Ruecksprung 1,5
    json.dump(dict(fassaden=[dict(id="f00", o=[0.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], w_wand=0.0,
                                  gruppen=[dict(u0=1.0, u1=9.0, z0=6.0, z1=15.0, galerie=dict(vordach=dict(z_traufe=12.0, z_anschluss=15.0)))])]),
              open(os.path.join(td, "audit", "vorbauten_auto.json"), "w"))
    VPd = dict(id="f00", gruppe=0, u0=0.6, u1=9.4, w_wand=0.0, w_t=1.5, z_t=12.0, z_a=15.0, c=2.0, As=1.5, profil=[[1.5, 12.0], [0.0, 15.0]])
    json.dump(dict(fassaden=[VPd]), open(os.path.join(td, "audit", "vordach_profil.json"), "w"))
    px = 0.05; H, Wd = 400, 240                                                  # u 0..12, z 0..20
    jj, ii = np.meshgrid(np.arange(Wd), np.arange(H)); uu = (jj + 0.5) * px; zz = (H - 1 - ii + 0.5) * px
    rel = np.full((H, Wd), 0.10, np.float32)
    Z = dict(rel=rel, px=px, u0=0.0, z0=0.0, a=np.array([0.0, 0.0, 0.0]), t=np.array([0.0, 1.0, 0.0]), n=np.array([1.0, 0.0, 0.0]), oeffnung=np.zeros((H, Wd), bool))

    print("(1) putz_wandbild.vordach_abdeckung")
    D = PW.vordach_abdeckung(td, Z)
    pruefe(D is not None, "Abdeckung gefunden")
    D = D if D is not None else np.zeros((H, Wd), bool)
    at = lambda u, z: bool(D[H - 1 - int(z / px), int(u / px)])
    pruefe(at(5.0, 14.8) and at(5.0, 12.0), "Mitte: Wand von der Traufe bis zum Anschluss abgedeckt")
    pruefe(not at(5.0, 15.3) and not at(5.0, 11.5), "ueber dem Anschluss / unter der Dachhaut frei")
    pruefe(at(0.7, 12.0) and not at(0.7, 13.5), "Walm: am Seitenrand nur unten abgedeckt (Seitenflaeche faellt zur Traufe)")
    pruefe(at(9.3, 12.0), "seitlicher Ueberstand (ausserhalb der Galeriegruppe u 1..9) gehoert dazu")
    os.environ["OHNE_VORDACH_PROFIL"] = "1"; pruefe(PW.vordach_abdeckung(td, Z) is None, "OHNE_VORDACH_PROFIL=1 -> kein Walm gebaut -> keine Abdeckung")
    os.environ.pop("OHNE_VORDACH_PROFIL")

    print("(2) relief_vorbau_flach mit Dach-Abdeckung")
    geist = (np.abs(uu - 5.0) < 3.0) & (zz > 13.8) & (zz < 15.0)               # Dach-Raster an der Wand (Netz sah das Dach), 0,2 m vor der Wand
    seite = (np.abs(uu - 1.0) < 0.25) & (zz > 12.1) & (zz < 12.55)             # Geist am Walmgrat (Abdeckung dort bis z 12,33), ragt < radius darueber hinaus
    block = (np.abs(uu - 5.0) < 0.6) & (np.abs(zz - 8.0) < 0.6)                # echter Vorsprung unter der Galerie (Kanten belegen ihn)
    rel[geist] += 0.20; rel[seite] += 0.20; rel[block] += 0.15
    Z["rel"] = rel; f_in = os.path.join(td, "w_voll.npz"); np.savez_compressed(f_in, **Z)
    rng = np.random.default_rng(5); K = []
    for _ in range(400): K.append((rng.uniform(2.0, 8.0), rng.uniform(13.8, 15.0), 0.20 + rng.normal(0, 0.01)))     # Dachkanten vor der Wand = "Tiefensprung"
    for _ in range(80): K.append((rng.uniform(0.8, 1.2), rng.uniform(12.1, 12.55), 0.20 + rng.normal(0, 0.01)))
    for _ in range(200):
        s_ = rng.uniform(-0.6, 0.6); K.append((5 + rng.choice([-0.6, 0.6]), 8 + s_, 0.15 + rng.normal(0, 0.01))); K.append((5 + s_, 8 + rng.choice([-0.6, 0.6]), 0.15 + rng.normal(0, 0.01)))
    for _ in range(800): K.append((rng.uniform(1, 9), rng.uniform(6, 15), rng.normal(0.0, 0.01)))                  # Wandebene
    K = np.array(K); zon = PW.vorbau_zonen(td, Z)
    D = PW.vordach_abdeckung(td, Z)
    inf = PW.relief_vorbau_flach(f_in, os.path.join(td, "neu.npz"), zon, K, dach=D); N = np.load(os.path.join(td, "neu.npz"))["rel"]; print("      ", inf)
    pruefe(np.abs(N[geist] - 0.10).max() < 0.02, "Dach-Geist in der Abdeckung -> Wandniveau, obwohl Kanten ihn 'belegen' (es sind Dachkanten)")
    pruefe(np.abs(N[seite] - 0.10).max() < 0.02, "Geist am Walmgrat (ragt bis 'radius' ueber die Abdeckung) -> Wandniveau")
    pruefe(np.median(N[block]) > 0.22, "echter Block unter der Galerie mit Kanten bleibt")
    pruefe(inf.get("vordach_m2", 0) > 3.0, f"Beleg nennt die Flaeche unter dem Vordach ({inf.get('vordach_m2')} m2)")
    os.environ["OHNE_VORDACH_ABDECKUNG"] = "1"
    inf0 = PW.relief_vorbau_flach(f_in, os.path.join(td, "alt.npz"), zon, K, dach=D); N0 = np.load(os.path.join(td, "alt.npz"))["rel"]
    os.environ.pop("OHNE_VORDACH_ABDECKUNG")
    pruefe(np.median(N0[geist]) > 0.25, "ROTE PROBE OHNE_VORDACH_ABDECKUNG=1: Dach-Geist bleibt stehen (alter Fehler 1122zf)")

print("FEHLER: %d" % len(FEHLER) if FEHLER else "alle Pruefungen bestanden")
sys.exit(1 if FEHLER else 0)

#!/usr/bin/env python3
"""test_zonen_kameras.py [--alt] - synthetischer Test KAMERAWAHL JE ZONE (25.11.2026, Befund Galerie 1122zd: Pfosten kurz, Vordach schief, Vorbau-Ebene mit
der Haelfte der Kantenpunkte von 1120, obwohl die Galerie-Fotos vorhanden waren).
Verwandt/Vorlaeufer: tools/test_ebenen_kam_ergaenzen.py (frontale Ergaenzung je Wand), tools/kantenstufe.py waehlen (globale Wahl), REZEPT L11 (Sichtbarkeit vor Platzvergabe).

Szene (Testgeometrie, keine Objektwerte): Turmkoerper x -4..4, y 0..8, z 0..12; Vorbau-Ebene 1 m VOR der Wand (y = -1), Zone u -3..3, z 4..8 mit
unregelmaessigem Kantenmuster (4 waagrechte, 5 senkrechte Linien). Kameras f 1500 px, 1500 x 2000:
  10 FRONT     14-18 m vor der Wand, Blick auf die Zone, Karte = Kantenmuster              -> muessen in den Satz
  16 HINTEN    16-22 m HINTER dem Turm (Gegenseite), Zone liegt im Bildfeld (Turm dazwischen), Karte = Rueckwandmuster -> duerfen keinen Platz bekommen
   6 VERDECKT  4,5 m vor der Wand (Nahfotos), geometrisch frei, Karte = Gestruepp (Baum davor) -> duerfen keinen Platz bekommen (Falle L11)
Alter Weg (--alt, rote Probe): kantenstufe.waehlen (global, 16 Plaetze) + frontal_kameras + Sweep ohne Nachbarfilter -> HINTEN/VERDECKT im Satz, wenige Punkte.
Neuer Weg: ebenen_bauplan.zonen_satz (Geometrie -> Vorlauf -> Sicht am Foto) + Sweep mit --nb_seite/--nb_geo.
Pruefungen: Satz ohne HINTEN/VERDECKT, >= 8 FRONT; Punkte auf der Ebene (+-5 cm) >= 2 x alter Weg und >= 1500; Anteil auf der Ebene >= 0,8.
CPU, ~1 min. Exit 0 = bestanden, 1 = Fehler (mit --alt erwartet: 1)."""
import os, sys, json, subprocess, tempfile, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pfade import temp_ordner; import testgeraet as TG   # 10.12.2026 (WER170): Geraet = GPU wenn sichtbar, Faeden <= 2
import numpy as np, cv2
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
ALT = "--alt" in sys.argv
fehler = []
def pruef(b, t):
    print(("ok    " if b else "FEHLER ") + t, flush=True)
    if not b: fehler.append(t)


def kam(C, ziel, f=1500.0, W=1500, H_=2000):
    C = np.array(C, float); z = np.array(ziel, float) - C; z /= np.linalg.norm(z); up = np.array([0, 0, 1.0])
    x = np.cross(z, up); x /= np.linalg.norm(x); y = np.cross(z, x); R = np.stack([x, y, z])
    return dict(Rn=R.tolist(), tn=(-R @ C).tolist(), C=C.tolist(), f=f, cx=W / 2, cy=H_ / 2, W=W, H=H_, modell="SIMPLE_RADIAL", params=[f, W / 2, H_ / 2, 0.0])


def linien_vorbau():
    L = [((-3, -1, z), (3, -1, z)) for z in (4.2, 5.0, 6.1, 7.3)] + [((u, -1, 4), (u, -1, 8)) for u in (-2.6, -1.1, 0.4, 1.7, 2.8)]
    return [np.array(l, float) for l in L]


def linien_rueck():                                                               # Rueckwand des Turms (y = 8), von hinten sichtbar
    L = [((-4, 8, z), (4, 8, z)) for z in (2.5, 5.5, 9.0)] + [((u, 8, 0), (u, 8, 12)) for u in (-3.0, 0.7, 2.2)]
    return [np.array(l, float) for l in L]


def karte(k, linien, gestruepp=None):
    im = np.zeros((k["H"], k["W"]), np.uint8); R = np.array(k["Rn"]); t = np.array(k["tn"])
    for a_, b_ in linien:
        P = a_[None] + np.linspace(0, 1, 300)[:, None] * (b_ - a_)[None]; X = P @ R.T + t
        if (X[:, 2] <= 0.5).any(): continue
        uv = np.c_[k["f"] * X[:, 0] / X[:, 2] + k["cx"], k["f"] * X[:, 1] / X[:, 2] + k["cy"]]
        cv2.polylines(im, [np.round(uv).astype(np.int32)], False, 255, 2)
    if gestruepp is not None:                                                     # Baum vor der Kamera: viele zufaellige Aeste, die Zone selbst ist unsichtbar
        im[:] = 0; rg = np.random.default_rng(gestruepp)
        for _ in range(260):
            p = rg.uniform([0, 0], [k["W"], k["H"]]); q = p + rg.normal(0, 60, 2); cv2.line(im, tuple(int(v) for v in p), tuple(int(v) for v in q), 255, 2)
    return im


K = {}
for i, x in enumerate(np.linspace(-7, 7, 10)): K[f"front_{i:02d}.jpg"] = kam([x, -14 - (i % 3) * 2, 1.5 + (i % 2)], [0, -1, 6])
for i, x in enumerate(np.linspace(-9, 9, 16)): K[f"hinten_{i:02d}.jpg"] = kam([x, 16 + (i % 4) * 2, 2.0], [0, -1, 6])
for i, x in enumerate(np.linspace(-3, 3, 6)): K[f"verdeckt_{i:02d}.jpg"] = kam([x, -4.5, 1.6], [0, -1, 6])
TMP = temp_ordner("test_zonen_kam_"); SD = os.path.join(TMP, "stabil"); os.makedirs(SD)
for f, k in K.items():
    im = karte(k, linien_vorbau()) if f.startswith("front") else karte(k, linien_rueck()) if f.startswith("hinten") else karte(k, [], gestruepp=int(f[-6:-4]) + 7)
    cv2.imwrite(os.path.join(SD, os.path.splitext(f)[0] + ".png"), im)
pruef(cv2.imread(os.path.join(SD, "front_05.png"), 0).mean() > 0.5, "Testkarte FRONT zeigt das Kantenmuster")

e = dict(id="t_vb0", art="vorbau", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], w=1.0, zone=[-3.2, 3.2, 3.8, 8.2], band=0.5)
import trimesh
V = np.array([[-3.2, -1, 3.8], [3.2, -1, 3.8], [3.2, -1, 8.2], [-3.2, -1, 8.2]]); stl = os.path.join(TMP, "ebene.stl"); trimesh.Trimesh(V, [[0, 1, 2], [0, 2, 3]]).export(stl)
box = ",".join(f"{x:.2f}" for x in np.r_[V.min(0) - 1.5, V.max(0) + 1.5])


def sweep(namen, neu, aus):
    kj = os.path.join(TMP, "kam_" + aus + ".json"); json.dump({f: K[f] for f in namen}, open(kj, "w")); sw = os.path.join(TMP, aus + ".npz")
    r = subprocess.run([sys.executable, "-I", os.path.join(H, "kanten_tiefe_sweep_flaeche.py"), kj, SD, sw, "--flaeche", stl, "--flaeche_skala", "1.0", "--box3", box, "--band", "0.5",
                        "--ziel_auto", "--nbdist", "80", "--refs", str(len(namen)), "--nb_rel", "1.3", "--nb", "12", "--maxpx", "3000", "--geraet", TG.geraet()]
                       + (["--nb_seite", "0.26", "--nb_geo", "15"] if neu else []), capture_output=True, text=True, env=TG.env_cpu())
    if r.returncode != 0: print(r.stderr[-600:])
    return np.load(sw)["P"].astype(float) if os.path.exists(sw) else np.zeros((0, 3))


def auf_ebene(P): return int((np.abs(P[:, 1] + 1.0) < 0.05).sum())


# ALTER WEG: globale Wahl (kantenstufe.waehlen: 30-Grad-Sektoren um den Koerper, Rang Sicht/sqrt(Abstand)) + frontale Ergaenzung (ebenen_bauplan.frontal_kameras)
from kantenstufe import waehlen
from ebenen_bauplan import frontal_kameras, zonen_satz, zonen_kameras
koerper = trimesh.creation.box(extents=[8, 8, 12]); koerper.apply_translation([0, 4, 6]); Vk = koerper.sample(3000, seed=0) if hasattr(koerper, "sample") else koerper.vertices
wahl, _ = waehlen(K, np.asarray(Vk), 16); alt = list(wahl) + [f for f in frontal_kameras(K, e, set(wahl), n_max=24) if f not in wahl]
P_alt = sweep(alt, False, "alt"); n_alt = auf_ebene(P_alt)
print(f"alter Weg: {len(alt)} Kameras (front {sum(f.startswith('front') for f in alt)}, hinten {sum(f.startswith('hinten') for f in alt)}, verdeckt {sum(f.startswith('verdeckt') for f in alt)}), "
      f"{len(P_alt)} Punkte, {n_alt} auf der Ebene", flush=True)

if ALT:
    satz, P_neu = alt, P_alt                                                      # rote Probe: der alte Weg muss an denselben Pruefungen scheitern
else:
    zk, _ = zonen_kameras(K, e, n_max=100, vorrang=set(wahl), koerper=koerper)
    pruef(not any(f.startswith("hinten") for f in zk), f"Geometrie: keine Kamera HINTER dem Turm unter den Kandidaten ({sum(f.startswith('hinten') for f in zk)})")
    pruef(sum(f.startswith("front") for f in zk) == 10, f"Geometrie: alle 10 FRONT-Kameras Kandidaten ({sum(f.startswith('front') for f in zk)})")
    satz, info = zonen_satz(K, e, set(wahl), SD, lambda namen: sweep(namen, True, "vorlauf"), n_max=100, n_min=8, treffer=0.12, koerper=koerper)
    print("zonen_satz:", {k_: v_ for k_, v_ in info.items() if k_ != "treffer"}, flush=True)
    print("  Treffer:", {k_: v_ for k_, v_ in sorted((info.get("treffer") or {}).items())}, flush=True)
    P_neu = sweep(satz, True, "neu")
n_neu = auf_ebene(P_neu)
print(f"{'alter' if ALT else 'neuer'} Weg (geprueft): {len(satz)} Kameras, {len(P_neu)} Punkte, {n_neu} auf der Ebene", flush=True)
pruef(not any(f.startswith("hinten") for f in satz), f"kein Platz fuer Kameras HINTER dem Turm ({sum(f.startswith('hinten') for f in satz)})")
pruef(not any(f.startswith("verdeckt") for f in satz), f"kein Platz fuer VERDECKTE Nahfotos ({sum(f.startswith('verdeckt') for f in satz)}) - L11")
pruef(sum(f.startswith("front") for f in satz) >= 8, f"Mindestzahl guter Frontkameras >= 8 ({sum(f.startswith('front') for f in satz)})")
pruef(n_neu >= 1500 and (ALT or n_neu >= 2 * max(n_alt, 1)), f"Kantenpunkte auf der Ebene {n_neu} >= 1500 und >= 2 x alter Weg ({n_alt})")
pruef(len(P_neu) > 0 and n_neu / len(P_neu) >= 0.8, f"Anteil auf der Ebene {n_neu / max(len(P_neu), 1):.2f} >= 0,8")
shutil.rmtree(TMP, ignore_errors=True)
print("FEHLER:", len(fehler)) if fehler else print("alle Pruefungen bestanden")
sys.exit(1 if fehler else 0)

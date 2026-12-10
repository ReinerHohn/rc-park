#!/usr/bin/env python3
"""test_zonen_nachfuellen.py [--alt] - synthetischer Test NACHFUELLEN der Kamerawahl je Zone (28.11.2026, Befund Kette 1128g: Bestand-Tor ROT,
EINGANG f02_wand:kantenpunkte 50153 -> 22234). Ursache (Probe auf den Kettendaten, Doku/projekt/kanten-messen.md Versucht 28.11.): zonen_kameras stellte 55 nahe
Handyfotos vom 26.11. in die ersten 100 Plaetze, die Sicht am Foto (foto_uebereinstimmung) verwarf 55 der 100 - die freien Plaetze blieben leer, der Hauptlauf lief
mit 45 Kameras. Nachfuellen aus den naechsten Kandidaten der Rangfolge (gleiche Pruefung je Kamera) -> 100 Kameras, 53 303 Kantenpunkte.
Verwandt: tools/test_zonen_kameras.py (Kamerawahl je Zone, Sicht am Foto), tools/ebenen_bauplan.py zonen_satz.

Szene (Testgeometrie, keine Objektwerte): Wand y = 0, Zone u -3..3, z 2..8, 90 kurze Kantenstuecke (lange Linien waeren entlang der Linie verschiebungsblind). Kameras f 1500 px, 1500 x 2000:
   5 NAH_VERSETZT  7 m vor der Wand (Rang vorn), Karte mit der WAHREN Pose gezeichnet, gespeicherte Pose um 2 Grad gedreht,
                   je Kamera eine EIGENE Drehachse (unabhaengige Fehler wie die Handyposen an f02: Vorlauf nur aus Handys -> flache Tiefenverteilung)
  11 NAH_GUT       7,5 m vor der Wand, Pose richtig
  14 FERN_GUT      13-16 m vor der Wand (Rang hinten), Pose richtig
n_max = 16: die ersten 16 Plaetze = alle nahen. Alter Weg (--alt = nachfuellen 1, rote Probe): 5 Plaetze bleiben leer.
GRENZE (Offen): sind >= 8 der 16 Vorlauf-Kameras versetzt, kippt der Vorlauf selbst (wenige Punkte, Versetzte bestaetigen sich gegenseitig) - das loest Nachfuellen nicht.
Pruefungen: kein NAH_VERSETZT im Satz; Satz voll (16) mit >= 14 guten; Kantenpunkte auf der Ebene >= 1,5 x alter Weg;
TAUSCHTEST (Feedback 'Tauschtest gegen zirkulaere Messung'): anderer Vorlauf (Punkte nur aus FERN statt aus den 16 nahen) -> gleicher Satz (Jaccard >= 0,8), Punkte +-25 %.
CPU, ~1-2 min. Exit 0 = bestanden, 1 = Fehler (mit --alt erwartet: 1)."""
import os, sys, json, subprocess, shutil
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from pfade import temp_ordner; import testgeraet as TG   # 10.12.2026 (WER170): Geraet = GPU wenn sichtbar, Faeden <= 2
import numpy as np, cv2, trimesh
ALT = "--alt" in sys.argv; NF = 1 if ALT else 4
fehler = []
def pruef(b, t):
    print(("ok    " if b else "FEHLER ") + t, flush=True)
    if not b: fehler.append(t)


def kam(C, ziel, f=1500.0, W=1500, H_=2000, dreh=0.0, achse_grad=0.0):
    C = np.array(C, float); z = np.array(ziel, float) - C; z /= np.linalg.norm(z); up = np.array([0, 0, 1.0])
    x = np.cross(z, up); x /= np.linalg.norm(x); y = np.cross(z, x); R = np.stack([x, y, z])
    if dreh:                                                                      # Pose-Fehler: Drehung um eine Achse in der Bildebene (Richtung achse_grad), je Kamera eigene Richtung
        a = np.radians(dreh); th = np.radians(achse_grad); ax = np.array([np.cos(th), np.sin(th), 0.0]); Kx = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
        R = (np.eye(3) + np.sin(a) * Kx + (1 - np.cos(a)) * Kx @ Kx) @ R
    return dict(Rn=R.tolist(), tn=(-R @ C).tolist(), C=C.tolist(), f=f, cx=W / 2, cy=H_ / 2, W=W, H=H_, modell="SIMPLE_RADIAL", params=[f, W / 2, H_ / 2, 0.0])


_rg = np.random.default_rng(3); _m = _rg.uniform([-3, 2], [3, 8], (90, 2)); _a = _rg.uniform(0, np.pi, 90)     # kurze Kantenstuecke (Quaderfugen-artig): jede Verschiebung > 3 px trifft daneben
LIN = [np.array([[m[0] - 0.15 * np.cos(a), 0, m[1] - 0.15 * np.sin(a)], [m[0] + 0.15 * np.cos(a), 0, m[1] + 0.15 * np.sin(a)]]) for m, a in zip(_m, _a)]


def karte(k):
    im = np.zeros((k["H"], k["W"]), np.uint8); R = np.array(k["Rn"]); t = np.array(k["tn"])
    for a_, b_ in LIN:
        P = a_[None] + np.linspace(0, 1, 300)[:, None] * (b_ - a_)[None]; X = P @ R.T + t
        if (X[:, 2] <= 0.5).any(): continue
        uv = np.c_[k["f"] * X[:, 0] / X[:, 2] + k["cx"], k["f"] * X[:, 1] / X[:, 2] + k["cy"]]; cv2.polylines(im, [np.round(uv).astype(np.int32)], False, 255, 2)
    return im


K, WAHR = {}, {}
N_V, DREH = 5, 2.0                                                               # 5 von 16 nahen mit Pose-Fehler (bei 8/16 kippt der Vorlauf, s. Doku Offen)
for i, x in enumerate(np.linspace(-1.5, 1.5, N_V)):
    WAHR[f"nah_versetzt_{i:02d}.jpg"] = kam([x, -7.0, 1.6 + 0.2 * (i % 2)], [0, 0, 5]); K[f"nah_versetzt_{i:02d}.jpg"] = kam([x, -7.0, 1.6 + 0.2 * (i % 2)], [0, 0, 5], dreh=DREH, achse_grad=360.0 / N_V * i)
for i, x in enumerate(np.linspace(-1.8, 1.8, 16 - N_V)): K[f"nah_gut_{i:02d}.jpg"] = kam([x, -7.5, 1.5 + 0.3 * (i % 3)], [0, 0, 5])
for i, x in enumerate(np.linspace(-6, 6, 14)): K[f"fern_gut_{i:02d}.jpg"] = kam([x, -13.0 - (i % 4), 1.5 + 0.4 * (i % 2)], [0, 0, 5])
TMP = temp_ordner("test_zonen_nachf_"); SD = os.path.join(TMP, "stabil"); os.makedirs(SD)
for f, k in K.items(): cv2.imwrite(os.path.join(SD, os.path.splitext(f)[0] + ".png"), karte(WAHR.get(f, k)))
e = dict(id="t_wand", art="wand", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], w=0.0, zone=[-3.2, 3.2, 1.8, 8.2], band=0.5)
V = np.array([[-3.2, 0, 1.8], [3.2, 0, 1.8], [3.2, 0, 8.2], [-3.2, 0, 8.2]]); stl = os.path.join(TMP, "ebene.stl"); trimesh.Trimesh(V, [[0, 1, 2], [0, 2, 3]]).export(stl)
box = ",".join(f"{x:.2f}" for x in np.r_[V.min(0) - 1.5, V.max(0) + 1.5])


def sweep(namen, aus):
    kj = os.path.join(TMP, "kam_" + aus + ".json"); json.dump({f: K[f] for f in namen}, open(kj, "w")); sw = os.path.join(TMP, aus + ".npz")
    r = subprocess.run([sys.executable, "-I", os.path.join(H, "kanten_tiefe_sweep_flaeche.py"), kj, SD, sw, "--flaeche", stl, "--flaeche_skala", "1.0", "--box3", box, "--band", "0.5",
                        "--ziel_auto", "--nbdist", "80", "--refs", str(len(namen)), "--nb_rel", "1.3", "--nb", "12", "--maxpx", "3000", "--geraet", TG.geraet(), "--nb_seite", "0.26", "--nb_geo", "15"],
                       capture_output=True, text=True, env=TG.env_cpu())
    if r.returncode != 0: print(r.stderr[-600:])
    return np.load(sw)["P"].astype(float) if os.path.exists(sw) else np.zeros((0, 3))


def auf_ebene(P): return int((np.abs(P[:, 1]) < 0.05).sum())


def vorl(namen, aus):                                                             # wie ebenen_bauplan.vorlauf_: (Punkte, Referenzfoto je Punkt)
    P = sweep(namen, aus); S = np.load(os.path.join(TMP, aus + ".npz")); return P, np.asarray(S["fotos"])[S["ref"]]


from ebenen_bauplan import zonen_satz, zonen_kameras
zk, _ = zonen_kameras(K, e, n_max=16)
pruef(sum(f.startswith("nah") for f in zk) == 16, f"Testszene: die ersten 16 Rangplaetze sind die nahen Kameras ({sum(f.startswith('nah') for f in zk)})")
zl, _ = zonen_kameras(K, e, n_max=64); pruef(zl[:16] == zk, "Rangfolge mit groesserem n_max beginnt mit derselben Liste (Vorlauf unveraendert)")
gut_ = lambda s: sum(not f.startswith("nah_versetzt") for f in s)
satz, info = zonen_satz(K, e, set(), SD, lambda nm: vorl(nm, "vorlauf"), n_max=16, n_min=8, treffer=0.12, nachfuellen=NF)
print("zonen_satz:", {k_: v_ for k_, v_ in info.items() if k_ != "treffer"}, flush=True); print("  Treffer:", dict(sorted((info.get("treffer") or {}).items())), flush=True)
P_neu = sweep(satz, "haupt"); n_neu = auf_ebene(P_neu)
satz_alt, _ = zonen_satz(K, e, set(), SD, lambda nm: vorl(nm, "vorlauf"), n_max=16, n_min=8, treffer=0.12, nachfuellen=1); n_alt = auf_ebene(sweep(satz_alt, "haupt_alt"))
print(f"{'alter' if ALT else 'neuer'} Weg: {len(satz)} Kameras ({gut_(satz)} gut), {n_neu} Punkte auf der Ebene; alter Weg {len(satz_alt)} Kameras, {n_alt}", flush=True)
pruef(not any(f.startswith("nah_versetzt") for f in satz), f"keine Kamera mit gemessenem Pose-Fehler im Satz ({sum(f.startswith('nah_versetzt') for f in satz)})")
pruef(len(satz) == 16 and gut_(satz) >= 14, f"Satz voll: {len(satz)} von 16 Plaetzen, {gut_(satz)} gute (>= 14)")
pruef(n_neu >= 1.5 * max(n_alt, 1), f"Kantenpunkte auf der Ebene {n_neu} >= 1,5 x alter Weg ({n_alt})")
VF = [f for f in K if f.startswith("fern")]; P_fern = vorl(VF, "vorlauf_fern")          # anderes 'Vormodell': Vorlaufpunkte nur aus den fernen Kameras, Rangfolge gleich
satz_t, info_t = zonen_satz(K, e, set(), SD, lambda nm: P_fern, n_max=16, n_min=8, treffer=0.12, nachfuellen=NF)
n_t = auf_ebene(sweep(satz_t, "haupt_t")); j = len(set(satz) & set(satz_t)) / max(len(set(satz) | set(satz_t)), 1)
print(f"Tausch (Vorlauf nur FERN): {len(satz_t)} Kameras, {n_t} Punkte, Jaccard {j:.2f}", flush=True)
pruef(j >= 0.8 and abs(n_t - n_neu) <= 0.25 * max(n_neu, 1), f"Tauschtest: anderer Vorlauf -> gleicher Satz (Jaccard {j:.2f} >= 0,8), Punkte {n_t} vs {n_neu} (+-25 %)")
shutil.rmtree(TMP, ignore_errors=True)
print("FEHLER:", len(fehler)) if fehler else print("alle Pruefungen bestanden")
sys.exit(1 if fehler else 0)

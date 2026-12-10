#!/usr/bin/env python3
"""test_wandlage_sweep_ebene.py - fester synthetischer Test (26.11.2026, Befund Freiraum-Tor Schwabentor-1122: Flanke f02 ~0,36 m zu weit aussen) fuer
tools/ebenen_bauplan.py wand_mitte (Suchmitte aus dem NICHT belastbaren fassade_tiefe-Wert) und tools/wandlage_fotokanten.py ebene_aus_sweep (Ebene aus den Sweep-Punkten
ohne RANSAC-'neigung').
Ursache (Laufdaten 1122): fassade_tiefe f02 -0,40, Wandanteil 0,32 < 0,35 -> 'nicht belastbar' -> ebenen_bauplan w = 0 -> Suchband +-0,5 ENTLANG DES STRAHLS um w = 0;
oberhalb z 9 blickten die Kameras so schraeg, dass das Band senkrecht nur noch +-0,29..0,10 m reichte -> Wand (-0,36) unerreichbar, Sweep-Modus dort 0..+0,1 (Fremdkanten),
unten Sockel -0,10 + Randhaufen -0,42..-0,46; wandlage_fotokanten verlangte 'neigung' -> 'nein'.
Synthetik: Fassade u -5..5, z 0..30, Kamera 9,5 m vor der Wand in 1,6 m Hoehe; Sweep-Simulator: Halbband senkrecht = band * |cos(Blick)|, Punkte ausserhalb -> Randhaufen.
  W wand_mitte: belastbar / schwach im Suchbereich / schwach am Rand / schwach geneigt / Altdatei ohne Merkmal.
  A (ROT vorher) Wand -0,35, Sockel -0,10 (z < 4, dreifach dicht), fassade_tiefe nicht belastbar, Suchmitte -0,40, Wolke -0,35 -> VERSCHOBEN auf -0,35 +- 0,03.
  B Gleiche Wand, Sweep um w = 0 (alter Weg) mit Fremdkanten bei 0 oben (wie 1122 f02) -> Schaetzung nahe 0 / Randmodi ungueltig, Wolke widerspricht -> NICHT verschoben.
  C Wolke zeigt die Gegenseite (+0,30) -> Veto.   D Wand liegt wirklich auf LoD2 (0), Wolke 0 -> nicht verschoben (Versatz unter min_versatz).
  E Nullkontrolle: Wand MIT RANSAC-'neigung' (f00/f01-Weg) -> Ergebnis gleich dem alten Weg (w aus ebenen.json, kanten_beleg), kein Hoehenband-Beleg.
  F Kettenlog-Zeile + Korrektur 'wandversatz' ueber das Werkzeug (Fall A), Quelle im Beleg 'sweep_hoehenbaender'.
Werte sind Testgeometrie, kein Objektmass. < 10 s."""
import os, sys, json, subprocess
# GERAET-CPU: reine numpy-/trimesh-Rechnung ohne Torch-Pfad (nichts auf die GPU portierbar); Rechenfaeden auf 2 begrenzt (WER170, 10.12.2026: Last 64 auf 28 Threads)
os.environ.update({k: min(os.environ.get(k, "2"), "2") for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")})   # vor dem numpy-Import
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from pfade import temp_ordner
import wandlage_fotokanten as WL

fehler = []
def pruef(b, t):
    print(("ok    " if b else "FEHLER ") + t, flush=True)
    if not b: fehler.append(t)

T = temp_ordner("test_wl_sweep_"); OB = os.path.join(T, "obj"); EB = os.path.join(T, "ebenen"); FO = os.path.join(T, "fassade")
for p_ in (os.path.join(OB, "audit"), EB, FO): os.makedirs(p_, exist_ok=True)
json.dump(dict(name="test"), open(os.path.join(OB, "objekt.json"), "w"))
F = dict(id="f02", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], u=[-5.0, 5.0], z=[0.0, 30.0])
json.dump(dict(fassaden=[F]), open(os.path.join(FO, "fassaden.json"), "w"))
o = np.array(F["o"]); d = np.array(F["d"]); n = np.array(F["n"]); BAND = 0.5; D_KAM, Z_KAM = 9.5, 1.6


def welt(u, z, w): return np.c_[o[0] + u * d[0] + w * n[0], o[1] + u * d[1] + w * n[1], z]


def sweep_sim(rng, mitte, w_wand, sockel=-0.10, z_sockel=4.0, fremd_oben=None, n_wand=6000, n_sockel=6000, n_clutter=1500):
    """Kantenpunkte wie kanten_tiefe_sweep_flaeche: Suchband +-BAND entlang des Strahls um die Ebene w = mitte -> senkrecht +-BAND*cos; ausserhalb -> Randhaufen."""
    u = rng.uniform(-4.8, 4.8, n_wand); z = rng.uniform(z_sockel, 29.5, n_wand); wt = np.full(n_wand, w_wand)
    us = rng.uniform(-4.8, 4.8, n_sockel); zs = rng.uniform(0.2, z_sockel, n_sockel); u = np.r_[u, us]; z = np.r_[z, zs]; wt = np.r_[wt, np.full(n_sockel, sockel)]
    if fremd_oben is not None:      # Fremdkanten (1122 f02 oberhalb z 9: Sweep-Modus 0..+0,1)
        nf = n_wand // 2; u = np.r_[u, rng.uniform(-4.8, 4.8, nf)]; z = np.r_[z, rng.uniform(9.0, 29.5, nf)]; wt = np.r_[wt, np.full(nf, fremd_oben)]
    r = BAND * D_KAM / np.sqrt(D_KAM ** 2 + (z - Z_KAM) ** 2)
    rel = wt - mitte; drin = np.abs(rel) <= r
    w = np.where(drin, wt + rng.normal(0, 0.02, len(wt)), mitte + np.sign(rel) * r * rng.uniform(0.9, 1.0, len(wt)))
    uc = rng.uniform(-4.8, 4.8, n_clutter); zc = rng.uniform(0.2, 29.5, n_clutter); rc = BAND * D_KAM / np.sqrt(D_KAM ** 2 + (zc - Z_KAM) ** 2)
    w = np.r_[w, mitte + rng.uniform(-1, 1, n_clutter) * rc]; u = np.r_[u, uc]; z = np.r_[z, zc]
    return welt(u, z, w)


def ebene(name, P, w=0.0, neigung=None, w_such=None, w_quelle=None):
    sw = os.path.join(EB, name + "_sweep.npz"); np.savez(sw, P=P.astype(np.float32))
    e = dict(id=name, art="wand", fassade=F["id"], o=F["o"], d=F["d"], n=F["n"], w=w, neigung=neigung, zone=F["u"] + F["z"], band=BAND, sweep=sw, punkte=int(len(P)))
    if w_such is not None: e["w_such"] = w_such; e["w_quelle"] = w_quelle
    return e


def wolke(rng, w_w, n_=20000): return welt(rng.uniform(-4.5, 4.5, n_), rng.uniform(0.6, 29.4, n_), w_w + rng.normal(0, 0.03, n_))


# W wand_mitte (ebenen_bauplan)
try:
    import ebenen_bauplan as EBP; wm = EBP.wand_mitte
    pruef(wm(dict(belastbar=True, wand_versatz_m=-0.358, wand_ebene=dict(a=-0.358))) == (-0.358, dict(a=-0.358), -0.358, "fassade_tiefe"), "W belastbar: w = Suchmitte = wand_versatz_m, Neigung bleibt (f00/f01-Weg unveraendert)")
    pruef(wm(dict(belastbar=False, wand_versatz_m=-0.40, wand_im_suchbereich=True, wand_ebene=None)) == (0.0, None, -0.40, "fassade_tiefe_schwach"), "W nicht belastbar, echtes Minimum: w 0 (keine Uebernahme), Suchmitte -0,40")
    pruef(wm(dict(belastbar=False, wand_versatz_m=-0.70, wand_im_suchbereich=False))[2:] == (0.0, "lod2"), "W nicht belastbar AM RAND des Suchbereichs: Suchmitte 0 (LoD2)")
    pruef(wm(dict(belastbar=False, wand_versatz_m=-0.40, wand_im_suchbereich=True, wand_ebene=dict(a=-0.4)))[2:] == (0.0, "lod2"), "W nicht belastbar, geneigt: Suchmitte 0 (konstante Mitte waere falsch)")
    pruef(wm(dict(belastbar=False, wand_versatz_m=-0.40))[2:] == (0.0, "lod2") and wm({})[2:] == (0.0, "lod2"), "W Altdatei ohne 'wand_im_suchbereich' / fehlende Datei: alter Weg")
except Exception as x: pruef(False, f"W wand_mitte fehlt/Fehler: {type(x).__name__}: {str(x)[:120]}")

rng = np.random.default_rng(11)
WO_A = wolke(rng, -0.35)
# A: Suchmitte aus fassade_tiefe_schwach, Wand -0,35, Sockel -0,10
eA = ebene("A_wand", sweep_sim(rng, -0.40, -0.35), w_such=-0.40, w_quelle="fassade_tiefe_schwach")
wwA, _ = WL.wolke_modus(WO_A, eA); RA = WL.entscheiden(eA, wwA)
pruef(RA["uebernommen"] and abs(RA["neu_w"] + 0.35) <= 0.03, f"A (rot vorher) Wand -0,35 trotz Sockel -0,10 und ohne RANSAC verschoben: neu {RA['neu_w']} ({RA['grund'][:140]})")
pruef(RA["beleg"].get("w_quelle") == "sweep_hoehenbaender" and (RA["beleg"].get("baender") or {}).get("baender_einig", 0) >= 2, f"A Beleg: Quelle Hoehenbaender, mehrere Baender einig: {RA['beleg'].get('baender')}")
# B: alter Weg (Suchmitte 0) mit Fremdkanten oben
eB = ebene("B_wand", sweep_sim(rng, 0.0, -0.35, fremd_oben=0.05))
wwB, _ = WL.wolke_modus(WO_A, eB); RB = WL.entscheiden(eB, wwB)
pruef(not RB["uebernommen"] and RB["neu_w"] == 0.0, f"B Sweep um 0, Wand oben unerreichbar, Fremdkanten 0: NICHT verschoben ({RB['grund'][:140]})")
mB = RB["beleg"].get("modi") or []
pruef(any((not x["gueltig"]) and "Rand" in x["grund"] for x in mB), "B Randhaufen (Wand ausserhalb des erreichbaren Bands) gilt nicht als Modus")
# C: Wolke Gegenseite
RC = WL.entscheiden(eA, WL.wolke_modus(wolke(rng, 0.30), eA)[0])
pruef(not RC["uebernommen"] and "Wolke widerspricht" in RC["grund"], f"C Wolke auf der Gegenseite -> Veto ({RC['grund'][:100]})")
# D: Wand wirklich auf LoD2
eD = ebene("D_wand", sweep_sim(rng, 0.0, 0.0, sockel=0.0))
RD = WL.entscheiden(eD, WL.wolke_modus(wolke(rng, 0.0), eD)[0])
pruef(not RD["uebernommen"] and RD["neu_w"] == 0.0, f"D Wand auf LoD2 -> nicht verschoben ({RD['grund'][:100]})")
# E: Nullkontrolle RANSAC-Weg
NE = dict(a=-0.3, b_u=0.0, c_z=0.0, u_ref=0.0, z_ref=0.0)
eE = ebene("E_wand", sweep_sim(rng, -0.30, -0.30, sockel=-0.30), w=-0.30, neigung=NE); eE["auf_ebene_anteil"] = 0.9
wwE = WL.wolke_modus(wolke(rng, -0.30), eE)[0]; RE = WL.entscheiden(eE, wwE)
n_, an_, st_, wl_ = WL.kanten_beleg(eE)                                       # 28.11. (merge-1128e): w = lotrechter Kanten-Median, Wolke nur Veto
pruef(RE["uebernommen"] and RE["neu_w"] == wl_ and abs(wl_ + 0.3) <= 0.02 and RE["beleg"] == dict(w_fotokanten=wl_, w_ebene_bezug=-0.3, punkte=n_, auf_ebene_anteil=0.9, streuung=st_, ransac=True, w_wolke=wwE) and RE["grund"].startswith("Fotokanten belastbar, Wolke vereinbar"),
      f"E Nullkontrolle mit RANSAC-'neigung': Ergebnis und Beleg wie bisher ({RE['neu_w']}, {RE['grund']})")

# F Werkzeug-Lauf (Fall A + Nullkontrolle E)
json.dump(dict(ebenen=[eA, dict(eE, id="E2_wand", fassade="f02x")]), open(os.path.join(EB, "ebenen.json"), "w"))
WP = os.path.join(T, "wolke.npy"); np.save(WP, WO_A.astype(np.float32))
r = subprocess.run([sys.executable, "-I", os.path.join(H, "wandlage_fotokanten.py"), os.path.join(OB, "objekt.json"), EB, "--wolke", WP, "--fassade", FO], capture_output=True, text=True)
print(r.stdout.strip()[-700:]); print(r.stderr.strip()[-500:])
zl = [z for z in r.stdout.splitlines() if z.startswith("WANDLAGE f02:")]
pruef(r.returncode == 0 and len(zl) == 1 and "uebernommen ja" in zl[0] and "Hoehenbaendern" in zl[0], f"F Kettenlog-Zeile f02 'uebernommen ja (... Hoehenbaendern)': {zl[0][:160] if zl else '-'}")
KO = json.load(open(os.path.join(OB, "audit", "schleife_korrekturen.json")))["korrekturen"]
kA = [k for k in KO if k["fassade"] == "f02" and k["art"] == "wandversatz"]
pruef(len(kA) == 1 and abs(kA[0]["w_soll"] + 0.35) <= 0.03, f"F Korrektur wandversatz f02 w_soll {kA[0]['w_soll'] if kA else None}")

print("FEHLER:" if fehler else "ALLE PRUEFUNGEN BESTANDEN", *fehler, sep="\n  "); sys.exit(1 if fehler else 0)

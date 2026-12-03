#!/usr/bin/env python3
"""Test Dachform-Erkennung + Dachwandbild (28.11.2026, synthetisch, Sekunden, ohne Vorwissen ueber ein Objekt):
 1. dachflaeche_aus_umriss.profil_form: synthetische Silhouetten h(z) einer EBENEN und einer GEKRUEMMTEN (konkav, Pfeil 1,2 m ueber die ganze Hoehe; sichtbar ist nur der Teil ueber dem Traufschatten) Dachseite aus Kameras verschiedener
    Hoehenwinkel, Traufschatten unten (Breite konstant bis z_t + r tan(elev)) -> 'eben' bzw. 'gekruemmt/konkav'; ohne Traufschatten-Schnitt waere die ebene Seite
    'konkav' (Gegenprobe: genau der Fehler der c-Familie 55/92). Zu wenige Fotos -> 'unbestimmt'.
 2. dach_wandbild.seiten_geometrie/verzerrung: ebene Pyramide -> 4 Seiten, abwickelbar, Bogen = Sehne; gekruemmtes Profil c=2 -> Bogen > Sehne, weiterhin abwickelbar;
    Traufring nicht mittig -> Scherung gemeldet.
 3. dach_wandbild Ortho + Sweep an synthetischen Kameras: Schachbrett auf einer ebenen Dachseite in 4 Lochkameras gerendert -> Wandbild deckungsgleich, Tiefe ~ 0.
 4. neben_details.dachflaeche_zonen: Zonen 'dachflaeche' und 'traufe' aus flaeche_foto; ohne Traufring keine Zone (kein Ersatzwert)."""
import os, sys, math, json, tempfile
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dachflaeche_aus_umriss as DU, dach_wandbild as WB, neben_details as ND

F = 0
def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text); F += 0 if ok else 1


# 1. Profilform
def silhouette(kurve, elev, z_t=10.0, z_f=18.0, r_t=6.0, r_f=0.8, r_ecke=8.5, rausch=0.02, seed=0):
    rng = np.random.default_rng(seed); zs = np.round(np.arange(z_t, z_f + 1e-9, 0.1), 2); t = (zs - z_t) / (z_f - z_t)
    h = r_t - (r_t - r_f) * t + (kurve * 4 * t * (1 - t) if kurve else 0)      # kurve > 0: Mitte weiter aussen = konvex (gewoelbt); < 0 konkav
    h = np.maximum(h, np.where(zs <= z_t + r_ecke * math.tan(math.radians(elev)), r_t + 0.4, 0))           # Traufschatten: Achsenzeile zeigt die Traufkante
    return dict(hz={round(float(z), 2): float(x + rng.normal(0, rausch)) for z, x in zip(zs, h)}, elev=elev, mpp=0.03, stuetz=1.0)

el = [5, 10, 15, 20, 25, 30, 35]
for nm, k, soll in (("eben", 0.0, "eben"), ("konkav", -1.2, "gekruemmt")):
    M = [dict(foto=f"f{i}", **silhouette(k, e, seed=i)) for i, e in enumerate(el)]
    P = DU.profil_form(M, 10.0, 8.5, 18.0)
    pruef(P["form"] == soll and (soll == "eben" or P["kruemmung"] == "konkav"), f"Profilform {nm}: erkannt {P['form']} {P.get('kruemmung') or ''} (Pfeil {P.get('pfeil_median')} m, Toleranz {P.get('tol_median')})")
M = [dict(foto=f"f{i}", **silhouette(0.0, e, seed=i)) for i, e in enumerate(el)]
P0 = DU.profil_form(M, 10.0, 0.0, 18.0)                                       # ohne Traufschatten-Schnitt (r_ecke 0): Schatten wird als Profil gelesen
pruef(P0["form"] != "eben", f"Gegenprobe ohne Traufschatten-Schnitt: ebene Seite NICHT eben ({P0['form']} {P0.get('kruemmung') or ''}) - Ursache der alten 55/92")
P1 = DU.profil_form(M[:2], 10.0, 8.5, 18.0)
pruef(P1["form"] == "unbestimmt", f"zu wenige Fotos -> unbestimmt ({P1.get('grund')})")

# 2. Geometrie/Verzerrung
def profil(c, tr=(10.0, -6.0, 6.0, -6.0, 6.0), halb=0.8, achse=(0.0, 0.0)):
    return dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], flaeche_foto=dict(gueltig=True, familie="gerade" if c == 0 else "geschweift", c=c, traufring=list(tr), achse=list(achse),
                z_fuss=18.0, fuss=dict(halb=halb, theta=None)))
GS = WB.seiten_geometrie(profil(0.0))
pruef(sorted(g["name"] for g in GS) == ["+d", "+n", "-d", "-n"], f"4 Seiten nach Rahmen benannt {[g['name'] for g in GS]}")
V = [WB.verzerrung(g) for g in GS]
pruef(all(v["abwickelbar"] and not v["verzerrt"] and abs(v["hoehe_bogen_m"] - v["sehne_m"]) < 1e-3 for v in V), f"ebene Pyramide: abwickelbar, Bogen = Sehne ({V[0]})")
Vc = WB.verzerrung(WB.seiten_geometrie(profil(2.0))[0])
pruef(Vc["hoehe_bogen_m"] > Vc["sehne_m"] + 0.05 and Vc["abwickelbar"], f"gekruemmtes Profil c=2: Bogen {Vc['hoehe_bogen_m']} > Sehne {Vc['sehne_m']}, abwickelbar")
Vs = max(WB.verzerrung(g)["scherung_grad"] for g in WB.seiten_geometrie(profil(0.0, tr=(10.0, -8.0, 4.0, -6.0, 6.0))))
pruef(Vs > 5.0, f"Traufring 2 m aussermittig -> Scherung {Vs} Grad gemeldet")

# 3. Synthetische Kameras: Schachbrett auf Seite '-n' (Normale -y, nach oben geneigt)
from pfade import temp_ordner; td = temp_ordner("test_dach_wandbild_"); G = [g for g in GS if g["name"] == "-n"][0]
class A_: zelle = 0.1; n_fotos = 4; max_winkel = 80.0; max_mpp = 0.2; sweep = [-0.3, 0.3, 0.1]
X, N, innen, us, ss = WB.raster(G, 0.1)
def textur(P): return np.where(((np.floor(P[..., 0] / 0.5) + np.floor(P[..., 2] / 0.5)) % 2) > 0, 200.0, 60.0)
cams = {}
class FOs:
    projektion = staticmethod(__import__("flaeche_ortho").projektion)
for i, (cx_, cz_) in enumerate(((-6, 4), (6, 4), (0, 2), (-3, 8))):
    C = np.array([cx_, -30.0, cz_]); ziel = np.array([0.0, -3.0, 14.0]); f_ = ziel - C; f_ /= np.linalg.norm(f_); r_ = np.cross(f_, [0, 0, 1.0]); r_ /= np.linalg.norm(r_); u_ = np.cross(f_, r_)
    R = np.stack([r_, u_, f_]); rv = cv2.Rodrigues(R)[0].ravel().tolist(); t = (-R @ C).tolist(); W, H = 1600, 1200
    c = dict(rvec=rv, t=t, f_px=1800.0, cx=W / 2, cy=H / 2, bild=[W, H])
    # Bild rendern: je Pixel Strahl mit der Flaechenebene schneiden
    yy, xx = np.mgrid[0:H, 0:W].astype(float); d_ = np.stack([(xx - W / 2) / 1800, (yy - H / 2) / 1800, np.ones_like(xx)], -1) @ R
    P0_ = G["M"][0]; n_ = np.cross(G["e"][0], G["M"][-1] - G["M"][0]); lam = ((P0_ - C) @ n_) / (d_ @ n_); Pp = C + lam[..., None] * d_
    im = np.where(lam > 0, textur(Pp), 128).astype(np.uint8); pf = os.path.join(td, f"k{i}.png"); cv2.imwrite(pf, im); cams[f"k{i}"] = (c, pf)
wahl, _aus = WB.fotos_fuer_seite(G, X, N, innen, cams, FOs, A_); print("    Fotowahl raus:", _aus)
pruef(len(wahl) == 4, f"alle 4 synthetischen Kameras sehen die Seite ({len(wahl)})")
e = WB.seite_rechnen(G, cams, FOs, A_, td)
img = cv2.imread(os.path.join(td, "wandbild_mn.png"), 0)[::-1].astype(float); soll = textur(X)
ok_ = innen & (img > 0); korr = float(np.corrcoef(img[ok_], soll[ok_])[0, 1]) if ok_.sum() > 50 else 0
pruef(korr > 0.8, f"Wandbild deckungsgleich mit der Textur (Korrelation {korr:.2f})")
pruef(e.get("tiefe") and abs(e["tiefe"]["median_m"]) <= 0.1, f"Tiefe je Zelle auf der Ebene ~ 0 (Median {e.get('tiefe')})")

# 4. Zonen
Z = ND.dachflaeche_zonen(profil(0.0))
pruef([z["name"] for z in Z] == ["dachflaeche", "traufe"] and abs(Z[0]["z0"] - 10.0) < 1e-6 and abs(Z[0]["z1"] - 18.0) < 1e-6, f"Zonen dachflaeche/traufe aus flaeche_foto ({[(z['name'], round(z['r'], 2)) for z in Z]})")
D2 = profil(0.0); del D2["flaeche_foto"]["traufring"]
pruef(ND.dachflaeche_zonen(D2) == [], "ohne Traufring keine Zone (kein Ersatzwert)")
import shutil; shutil.rmtree(td, ignore_errors=True)
print("FEHLER", F); sys.exit(1 if F else 0)

#!/usr/bin/env python3
"""test_gelaende_fuss.py - Klasse 'Modellboden = eine Ebene' (17.12.2026, P-W): Drehkoerper auf Gelaende UNTER z 0 endet im Modell ueber dem Boden.
Synthetische Fotos (analytisch gerenderter Zylinder auf einer Bodenebene in Hoehe zg, Kameras im Format flaeche_ortho), DGM1 als Stub, ohne GPU.
 G1  Boden 0,3 m unter z 0 (DGM1 und Fotos einig): Fotokante bei -0,30 +-0,05, gepaart neu > alt, Urteil fuss, z_fuss -0,30.
 G2  NULLKONTROLLE ebener Boden z 0: Urteil eben, nichts gebaut, Fotokante bei 0 +-0,05.
 G3  DGM1 sagt -0,3, die Fotos zeigen den Boden bei 0: NICHT gebaut (Fotobeleg fehlt).
 G4  Guard: Gelaende 1,5 m unter z 0 -> zu_tief, nicht gebaut.
 G5  Wolken-Gegenprobe uneinig (Sektor -1,1 m) wird gemeldet, entscheidet nicht.
 G6  nur 2 Fotos -> kein Fotobeleg, nicht gebaut.
 G7  Generator: bauteile.drehkoerper_aus_wolkenrest baut den Schaft bis H['z_fuss'] (vorher z 0), ohne z_fuss unveraendert; Guard z_fuss ausserhalb -> z 0.
 G8  Kette: gesamtkette ruft tools/gelaende_fuss.py als Stufe vor dem Bau auf.
"""
import sys, os, math, json, tempfile, numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import cv2
import flaeche_ortho as FO
import gelaende_fuss as GF
import fuss_aus_silhouette as FS

FEHLER = []
def pruef(b, text):
    print(("  ok    " if b else "  FEHLER ") + text)
    if not b: FEHLER.append(text)


def kamera(C, ziel, f=900.0, W=640, H=800):
    C = np.asarray(C, float); fw = np.asarray(ziel, float) - C; fw /= np.linalg.norm(fw)
    re = np.cross(fw, [0, 0, 1.0]); re /= np.linalg.norm(re); do = np.cross(fw, re)
    R = np.vstack([re, do, fw]); t = -R @ C
    return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=t.tolist(), f_px=f, cx=W / 2, cy=H / 2), R


def rendern(c, R, C, r, zg, seed=0):
    """Zylinder r (Achse 0,0) von zg bis 6 m auf Bodenebene z = zg (Kopfsteinpflaster-Schachbrett) + Hintergrundwand."""
    W, H = int(c["cx"] * 2), int(c["cy"] * 2); u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    d = np.stack([(u - c["cx"]) / c["f_px"], (v - c["cy"]) / c["f_px"], np.ones_like(u)], -1) @ R; d /= np.linalg.norm(d, axis=-1, keepdims=True)
    rng = np.random.default_rng(seed); az = np.degrees(np.arctan2(d[..., 1], d[..., 0]))
    img = 120 + 25 * np.sin(az * 0.7) + rng.normal(0, 3, d.shape[:2]); tbest = np.full(d.shape[:2], np.inf)
    tb = np.where(d[..., 2] < -1e-6, (zg - C[2]) / np.where(d[..., 2] < -1e-6, d[..., 2], -1), np.inf); Pb = C + tb[..., None] * d; bo = np.isfinite(tb)
    img[bo] = 80 + 12 * ((np.floor(Pb[bo][:, 0] * 5) + np.floor(Pb[bo][:, 1] * 5)) % 2); tbest[bo] = tb[bo]
    a = d[..., 0] ** 2 + d[..., 1] ** 2; b = 2 * (C[0] * d[..., 0] + C[1] * d[..., 1]); cc = C[0] ** 2 + C[1] ** 2 - r * r
    disc = b * b - 4 * a * cc; ok = disc > 0; t = np.where(ok, (-b - np.sqrt(np.maximum(disc, 0))) / (2 * np.maximum(a, 1e-12)), np.inf)
    z = C[2] + t * d[..., 2]; hit = ok & (t > 0) & (z >= zg) & (z <= 6.0) & (t < tbest)
    with np.errstate(invalid="ignore"): nx = (C[0] + t * d[..., 0]) / r; ny = (C[1] + t * d[..., 1]) / r; sh = 175 + 45 * (0.6 * nx + 0.8 * ny)
    img[hit] = sh[hit] + rng.normal(0, 2, hit.sum())
    return np.clip(img, 0, 255).astype(np.uint8)


def szene(zg, azimute, r=1.5, D=8.0):
    bilder = []
    for i, az in enumerate(azimute):
        C = np.array([D * math.cos(math.radians(az)), D * math.sin(math.radians(az)), 1.4]); c, R = kamera(C, [0, 0, 0.6])
        I, sk = FS.bild_vorbereiten(rendern(c, R, C, r, zg, seed=i), c, r * c["f_px"] / D); bilder.append((I, c, sk, f"k{i:02d}"))
    return bilder


OBJ = dict(rahmen=dict(mitte_utm=[0.0, 0.0], xhat_utm=[1.0, 0.0], yhat_utm=[0.0, 1.0], gelaende=100.0))
def dgm(zg): return lambda E, N, art: np.full(np.shape(E), 100.0 + zg)
RUND8 = [0, 40, 85, 130, 180, 225, 270, 315]
pts, nrm = GF.kreis_punkte([0.0, 0.0], 1.5)


def lauf(zg_foto, zg_dgm, az=RUND8, wolke=None):
    kurven, zs = GF.messen(szene(zg_foto, az), pts, nrm, FO.projektion)
    lage = GF.lage_sektoren(OBJ, pts, nrm, 0.0, hoehe=dgm(zg_dgm)); ko = GF.foto_konsens(kurven, zs)
    gp = GF.gepaart(kurven, zs, 0.0, min(lage.values())); return GF.entscheiden(lage, wolke or {}, ko, gp), ko, gp


# G1
E1, k1, g1 = lauf(-0.3, -0.3)
pruef(k1.get("gilt") and abs(k1["z"] + 0.3) <= 0.05, f"G1 Fotokante am Fuss {k1.get('z')} ~ -0,30 ({k1.get('fotos')} Fotos)")
pruef(g1["kante_neu"] > g1["kante_alt"] + 0.2, f"G1 gepaart neu > alt: {g1}")
pruef(E1["urteil"] == "fuss" and E1["bauen"] and abs(E1["z_fuss"] + 0.3) < 1e-6, f"G1 Urteil {E1['urteil']} z_fuss {E1['z_fuss']} ({E1['grund'][:120]})")
# G2 Nullkontrolle
E2, k2, _ = lauf(0.0, 0.0)
pruef(E2["urteil"] == "eben" and not E2["bauen"] and E2["z_fuss"] == 0.0, f"G2 Nullkontrolle ebener Boden ruhig ({E2['urteil']})")
pruef(k2.get("gilt") and abs(k2["z"]) <= 0.05, f"G2 Fotokante bei {k2.get('z')} ~ 0")
# G3 DGM1 falsch, Fotos zeigen Boden bei 0
E3, k3, g3 = lauf(0.0, -0.3)
pruef(not E3["bauen"], f"G3 DGM1 -0,3 / Fotos 0 -> nicht gebaut ({E3['urteil']}: {E3['grund'][:120]})")
# G4 zu tief
E4 = GF.entscheiden({0: -1.5, 1: -1.4}, {}, dict(gilt=True, z=-1.5, fotos=8, sektoren=[0, 1, 2]), dict(n=8, kante_alt=0.1, kante_neu=0.9, anteil_neu_besser=1.0, anteil_neu_schlechter=0.0))
pruef(E4["urteil"] == "zu_tief" and not E4["bauen"], f"G4 Guard zu tief ({E4['urteil']})")
# G5 Wolke uneinig gemeldet, entscheidet nicht
E5, _, _ = lauf(-0.3, -0.3, wolke={2: (-1.1, 150), 0: (-0.28, 900)})
pruef(E5["bauen"] and 2 in E5["wolke_uneinig"] and 0 not in E5["wolke_uneinig"], f"G5 Wolke Sektor 2 uneinig gemeldet ({E5['wolke_uneinig']}), gebaut {E5['bauen']}")
# G6 zu wenig Fotos
E6, k6, _ = lauf(-0.3, -0.3, az=[0, 90])
pruef(not E6["bauen"] and not k6.get("gilt"), f"G6 2 Fotos -> kein Fotobeleg ({E6['urteil']})")

# G7 Generator
import bauteile as BT
from manifold3d import Manifold as M
def bau(extra):
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "audit", "koerper_auto.json"); os.makedirs(os.path.dirname(p))
        Hf = dict(id="t", form="rund", kreis=dict(x=0.0, y=0.0, r=1.5, rest=0.01), profil=[[z, 1.5, 9] for z in np.arange(1.25, 6.0, 0.5)], punkte=100, **extra)
        json.dump(dict(haufen=[Hf]), open(p, "w"))
        k, _ = BT.drehkoerper_aus_wolkenrest(M.cube([0.1, 0.1, 0.1]).translate([20, 20, 0]), p)
        return float(np.asarray(k.to_mesh().vert_properties)[:, 2].min())
z_ohne, z_mit, z_guard = bau({}), bau(dict(z_fuss=-0.3)), bau(dict(z_fuss=-3.0))
pruef(abs(z_ohne) < 1e-6, f"G7 ohne z_fuss Schaft ab z {z_ohne:.3f} (wie bisher 0)")
pruef(abs(z_mit + 0.3) < 1e-6, f"G7 mit z_fuss -0,3 Schaft ab z {z_mit:.3f}")
pruef(abs(z_guard) < 1e-6, f"G7 Guard z_fuss -3 (> TIEF_MAX) -> z {z_guard:.3f}")
# G8 Kette
gk = open(os.path.join(H_, "gesamtkette.py")).read()
i_ = gk.find("tools/gelaende_fuss.py"); j_ = gk.find('bauen(B, "bauen_mit_wolkenkoerpern"', max(i_, 0))
pruef(i_ > 0 and j_ > i_ and "--uebernehmen" in gk[i_:j_] and 'gf_ == 0: rh_ = 0' in gk[i_:j_], "G8 gesamtkette: Stufe bauplan_gelaende_fuss (--uebernehmen) vor bauen_mit_wolkenkoerpern, Aenderung -> neu bauen")

print("FEHLER:", len(FEHLER)) if FEHLER else print("alle Pruefungen bestanden")
sys.exit(1 if FEHLER else 0)

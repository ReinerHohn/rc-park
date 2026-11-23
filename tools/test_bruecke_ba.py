#!/usr/bin/env python3
"""Test bruecke_ba (23.11.2026), synthetisch, CPU, Sekunden: Ring von Kameras um einen Quader, Teil A = eine Haelfte, Teil B = andere Haelfte (eigener Rahmen,
Massstabsverformung 5 % ueber die Laenge), Bruecke = Zwischenmodell E aus 3 + 3 Bildern an EINER Naht. Prueft:
 (1) zusammenfuehren: Brueckenspuren 'ab' ueber E entstehen, direkte Zuordnungen (ALIKED-Indizes) werden als Bildpunkte angehaengt und bilden 'ab'-Spuren;
 (2) gemeinsamer BA (A fest) holt das ferne Ende von B mindestens auf die Haelfte zurueck (die Sim3-Startkopplung kann es nicht) und urteilt 'gut';
 (3) unverformtes B wird nicht verschlechtert; (4) Pflicht-Negativfall: Startkopplung 0,5 m / 2 Grad falsch -> nie 'gut' UND 'start_bestaetigt';
 (5) teil_ba laeuft und senkt den Rueckprojektionsfehler eines verformten Teils; (6) modus 'frei' haelt A auf seinem Lager."""
import os, sys, numpy as np
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import pycolmap, bruecke_ba as BB, bruecke_hebel as BH, seiten_eck_koppeln as EK
from sim3_robust import matrix, anwenden, umeyama
fehler = []
def pruef(ok, text): print(("ok   " if ok else "FEHL ") + text); ok or fehler.append(text)
rng = np.random.default_rng(7)
W, H, F = 800, 600, 700.0
# Quader 20 x 12 x 10 m, Punkte auf den 4 Waenden
P = []
for _ in range(2500):
    w = rng.integers(4); u = rng.uniform(-1, 1); z = rng.uniform(0, 10)
    P.append([[10 * u, -6, z], [10, 6 * u, z], [10 * u, 6, z], [-10, 6 * u, z]][w] + [0, 0, 0]); P[-1].append(w)
P = np.array(P); NRM = np.array([[0, -1, 0], [1, 0, 0], [0, 1, 0], [-1, 0, 0]], float)[P[:, 3].astype(int)]; P = P[:, :3]
NK = 28; AZ = np.linspace(0, 2 * np.pi, NK, endpoint=False) + 0.05
def kamera(az):
    C = np.array([24 * np.cos(az), 18 * np.sin(az), 1.7]); z = -C.copy(); z[2] = 5 - C[2]; z /= np.linalg.norm(z); x = np.cross(z, [0, 0, 1.0]); x /= np.linalg.norm(x); y = np.cross(z, x)
    R = np.array([x, y, z]); return R, -R @ C
POSEN = [kamera(a) for a in AZ]
def sicht(R, t):
    Xc = P @ R.T + t; C = -R.T @ t; uv = F * Xc[:, :2] / np.maximum(Xc[:, 2:], 1e-9) + [W / 2, H / 2]
    vis = (Xc[:, 2] > 0.5) & (uv[:, 0] > 2) & (uv[:, 0] < W - 2) & (uv[:, 1] > 2) & (uv[:, 1] < H - 2) & (np.einsum("ij,ij->i", NRM, C - P) > 0)
    return uv, vis
KP = []   # je Bild: Merkmale (SIFT) = sichtbare Punkte + 0,3 px Rauschen, Index je Bild fest ("eine DB")
for R, t in POSEN:
    uv, vis = sicht(R, t); ix = np.flatnonzero(vis); KP.append((ix, uv[ix] + rng.normal(0, 0.3, (len(ix), 2))))
NA = list(range(0, NK // 2)); NB = list(range(NK // 2, NK)); BRUECKE = NA[-3:] + NB[:3]
def modell(bilder, M=None, feld=None):
    """Rekonstruktion aus Bildern (wahre Posen, Punkte >= 2 Sichten), optional Sim3 M und Verformungsfeld (auf Punkte + Kamerazentren, vor M)."""
    r = pycolmap.Reconstruction(); obs = {}
    for k, b in enumerate(bilder):
        cam = pycolmap.Camera(model="PINHOLE", width=W, height=H, params=[F, F, W / 2, H / 2], camera_id=k + 1); r.add_camera_with_trivial_rig(cam)
        R, t = POSEN[b]; C = -R.T @ t
        if feld is not None: C = feld(C[None])[0]
        if M is not None: s, Rm, tm = EK.zerlegen(M); R = R @ Rm.T; C = anwenden(M, C[None])[0]
        im = pycolmap.Image(name=f"b{b:02d}", keypoints=KP[b][1], camera_id=k + 1, image_id=k + 1); r.add_image_with_trivial_frame(im, BB._rigid(R, -R @ C))
        for j, p in enumerate(KP[b][0]): obs.setdefault(p, []).append((k + 1, j))
    for p, el in obs.items():
        if len(el) < 2: continue
        X = P[p] if feld is None else feld(P[p][None])[0]; X = X if M is None else anwenden(M, X[None])[0]
        r.add_point3D(X, pycolmap.Track([pycolmap.TrackElement(i, j) for i, j in el]))
    return r
CB = np.array([-POSEN[b][0].T @ POSEN[b][1] for b in NB]); ach = CB[-1] - CB[0]; ach /= np.linalg.norm(ach); m0 = CB.mean(0)
def massstab(a):
    def f(X):
        u = np.clip(((X - m0) @ ach) / 40.0, -0.5, 0.5); return m0 + (X - m0) * (1 + a * u)[:, None]
    return f
MB_wahr = matrix(0.8, BH._rot(np.array([0.3, -0.2, 0.5])), [3.0, -1.0, 2.0])   # Rahmen von B (eigener Massstab, eigene Lage)
ME_wahr = matrix(1.3, BH._rot(np.array([-0.1, 0.4, 0.2])), [-2.0, 1.0, 0.5])
rA = modell(NA); rE = modell(BRUECKE, ME_wahr)
WAHR = {f"b{b:02d}": -POSEN[b][0].T @ POSEN[b][1] for b in range(NK)}
def kopplung_e(rB):
    E, A, B = BH.Modell(rE), BH.Modell(rA), BH.Modell(rB); XA, YA, _, _ = BH.punkte(E, A); XB, YB, _, _ = BH.punkte(E, B)
    return matrix(*umeyama(XA, YA)) @ np.linalg.inv(matrix(*umeyama(XB, YB)))
def ende(zent, M=np.eye(4)):
    n = [f"b{b:02d}" for b in NB[-5:]]; return float(np.median([np.linalg.norm(anwenden(M, zent[k][None])[0] - WAHR[k]) for k in n]))
def lauf(rB, M0, direkt=(), mit_e=True, modus="a_fest"):
    rec, info = BB.zusammenfuehren(rA, rB, M0, rE, direkt, mit_e=mit_e); erg = BB.ausgleichen(rec, info, modus=modus)
    gut, sb, gr = BB.urteil(erg, M0, BH.Modell(rB).P, np.radians(0.3)); return rec, info, erg, gut, sb, gr

# (1)+(2) verformtes B (5 % Massstab ueber die Laenge)
rB5 = modell(NB, MB_wahr, massstab(0.05)); M0 = kopplung_e(rB5); zB = BB.zentren(rB5)
e_start = ende(zB, M0); rec, info, erg, gut, sb, gr = lauf(rB5, M0)
e_ba = ende(BB.zentren(rec, sorted(info["ids_b"])))
pruef(info["zaehler"]["ab"] >= 100, f"zusammenfuehren: Brueckenspuren ueber E {info['zaehler']['ab']}")
pruef(e_ba <= 0.5 * e_start, f"gemeinsamer BA: Ende {e_start:.3f} -> {e_ba:.3f} m (mind. halbiert)")
pruef(gut, f"gemeinsamer BA verformt: Urteil gut ({gr['gruende']}, Fehler {erg['fehler_px_nachher']})")
pruef(erg["b_verformung_rel"]["median"] > 0.003, f"BA korrigiert B nicht starr (Verformungsanteil {erg['b_verformung_rel']})")
# (3) unverformtes B
rB0 = modell(NB, MB_wahr); M00 = kopplung_e(rB0); e0 = ende(BB.zentren(rB0), M00); rec0, info0, erg0, gut0, sb0, _ = lauf(rB0, M00)
e0b = ende(BB.zentren(rec0, sorted(info0["ids_b"])))
pruef(e0b <= e0 + 0.02 and gut0 and sb0, f"unverformt: Ende {e0:.3f} -> {e0b:.3f} m, gut {gut0}, start bestaetigt {sb0}")
# (1b) direkte Zuordnungen ohne E: Paare Naht-A x Naht-B ueber gemeinsam sichtbare Punkte, ALIKED-Indizes = 10000 + Punktindex
dz = []
for a in NA[-3:]:
    for b in NB[:3]:
        ga = dict(zip(KP[a][0], KP[a][1])); gb = dict(zip(KP[b][0], KP[b][1])); g = sorted(set(ga) & set(gb))
        if len(g) >= 15: dz.append((f"b{a:02d}", f"b{b:02d}", np.array([ga[p] for p in g]) + 0.2, np.array([gb[p] for p in g]) - 0.2, np.array(g) + 10000, np.array(g) + 10000))
recd, infod, ergd, gutd, sbd, _ = lauf(rB0, M00, direkt=dz, mit_e=False)
n_ext = sum(recd.images[infod["bild_id"][n]].num_points2D() - infod["n_sift"][n] for n in infod["bild_id"])
pruef(len(dz) >= 3 and n_ext > 0 and infod["zaehler"]["ab"] >= 100 and gutd, f"direkte Zuordnungen: {len(dz)} Paare, {n_ext} Bildpunkte angehaengt, ab {infod['zaehler']['ab']}, gut {gutd}")
# (4) Negativfall: Startkopplung 2 Grad um die B-Mitte + 0,5 m daneben (ohne direkte Spuren, nur E)
cB = anwenden(M00, BH.Modell(rB0).P).mean(0); Rf = BH._rot(np.radians([0.0, 0.0, 2.0])); Mf = matrix(1.0, Rf, cB - Rf @ cB + [0.5, 0.0, 0.0]) @ M00
recf, infof, ergf, gutf, sbf, grf = lauf(rB0, Mf)
pruef(not (gutf and sbf), f"Negativfall 0,5 m / 2 Grad: gut {gutf}, start bestaetigt {sbf} ({grf['start']})")
# (5) teil_ba
rBt = modell(NB, MB_wahr, massstab(0.05)); f0 = BB.fehler(rBt, dict(klasse={}, ids_b=set()))["a"]; tb = BB.teil_ba(rBt)
pruef(tb["fehler_px_nachher"] < np.median(f0), f"teil_ba: Rueckprojektion {np.median(f0):.2f} -> {tb['fehler_px_nachher']:.2f} px")
# (6) modus frei
recr, infor, ergr, gutr, sbr, _ = lauf(rB5, M0, modus="frei")
pruef(ergr["a_bewegung_rel"] < 0.01 and ende(BB.zentren(recr, sorted(infor["ids_b"]))) <= 0.5 * e_start, f"modus frei: A-Bewegung {ergr['a_bewegung_rel']}, Ende {ende(BB.zentren(recr, sorted(infor['ids_b']))):.3f} m")
print("FEHLER:", fehler if fehler else "keine"); sys.exit(1 if fehler else 0)

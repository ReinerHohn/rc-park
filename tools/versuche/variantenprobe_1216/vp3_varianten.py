"""Schritt 3: Varianten A (Kette), B (Kette + Netz-Hochpass nur in Kettenluecken), B* (Zusatz: Netz-Hochpass ueberall, Tiefpass Kette), C (V3).
Lage-Versatz je Hoehenfeld gegen das Foto (Fugenbild), Kennzahlen, Bilder, STL. Nur CPU."""
import json, numpy as np, cv2
from scipy import ndimage as ndi
AUS = "/media/oem/rcdaten/tmp/variantenprobe_1216"
H = np.load(AUS + "/hoehen.npz"); px = float(H["px"]); NZ, NU = H["A"].shape
FOTO = cv2.imread(AUS + "/foto_w00_z0-12.jpg")[::-1].copy()          # Zeile 0 = z 0 (wie Hoehenfelder)
SIG_LP = 0.24 / px                                                    # Tiefpass wie relief_aus_fotos_mono (trenn/2,5 = 0,24 m)
KLEMME = (-0.10, 0.15)                                                # V3-Klemme (schwab_v3_gen Beleg 'geklemmt -0,10..+0,15 m'), nur Ausreisser, keine Druckgrenze


def gmask(x, m, s):
    a = ndi.gaussian_filter(np.where(m, x, 0.0), s); w = ndi.gaussian_filter(m.astype(float), s)
    return a / np.maximum(w, 1e-6)


def fuell(h):
    m = np.isfinite(h)
    return np.where(m, h, gmask(np.nan_to_num(h), m, 5)), m


def hp(h):
    hf, m = fuell(h); lp = gmask(hf, m, SIG_LP); return hf - lp, lp, m


def fugen_relief(h):                      # Rillen: wie tief liegt die Zelle unter ihrer 10-cm-Umgebung
    hf, _ = fuell(h); return np.maximum(ndi.gaussian_filter(hf, 0.10 / px / 2) - hf, 0)


g = cv2.cvtColor(FOTO, cv2.COLOR_BGR2GRAY).astype(np.float32)
J_FOTO = cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))   # dunkle Linien <= 9 cm = Fugen
hsv = cv2.cvtColor(FOTO, cv2.COLOR_BGR2HSV)
STEIN_FOTO = ndi.binary_opening((hsv[..., 1] > 60) & (hsv[..., 2] > 40), iterations=3)                    # roter Sandstein (Putz ist weiss/grau)
STEIN_FOTO = ndi.binary_closing(STEIN_FOTO, iterations=8)
PUTZ_FOTO = (hsv[..., 1] < 35) & (hsv[..., 2] > 150)
ZONE = ndi.binary_erosion(STEIN_FOTO, iterations=20)   # sichere Steinzone fuer Lage-Schaetzung


def versatz(h, maxs=25):
    """Lage-Versatz (du, dz in Zellen) des Rillenbilds gegen das Foto-Fugenbild (Korrelation in der Steinzone)."""
    J = fugen_relief(h); y0, y1 = np.where(ZONE.any(1))[0][[0, -1]]; x0, x1 = np.where(ZONE.any(0))[0][[0, -1]]
    T = (J * ZONE)[y0 + maxs:y1 - maxs, x0 + maxs:x1 - maxs].astype(np.float32); S = (J_FOTO * ZONE)[y0:y1, x0:x1].astype(np.float32)
    r = cv2.matchTemplate(S, T, cv2.TM_CCOEFF_NORMED); _, mx, _, loc = cv2.minMaxLoc(r)
    r0 = r[maxs, maxs]
    return (loc[0] - maxs, loc[1] - maxs), float(mx), float(r0)


def schieben(h, d):
    return ndi.shift(h, (d[1], d[0]), order=0, mode="nearest") if tuple(d) != (0, 0) else h


erg = {}
A, C, M = H["A"].astype(float), H["C"].astype(float), H["M"].astype(float)
for k, h in (("A", A), ("C", C), ("M", M)):
    d, r, r0 = versatz(h); erg["versatz_" + k] = dict(du_cm=d[0], dz_cm=d[1], korr=round(r, 3), korr_ohne=round(r0, 3)); print(k, "Versatz", d, "korr %.3f (ohne %.3f)" % (r, r0), flush=True)
# Kette und Netz liegen gleich zum Foto versetzt (siehe Versatz A/M) -> das FOTO wird auf die Modelle gelegt, Netz bleibt im Kettenrahmen.
dA = (erg["versatz_A"]["du_cm"], erg["versatz_A"]["dz_cm"]); dM = (0, 0)
FOTO = ndi.shift(FOTO, (-dA[1], -dA[0], 0), order=0, mode="nearest"); J_FOTO = ndi.shift(J_FOTO, (-dA[1], -dA[0]), order=0, mode="nearest")
STEIN_FOTO = ndi.shift(STEIN_FOTO, (-dA[1], -dA[0]), order=0, mode="nearest"); PUTZ_FOTO = ndi.shift(PUTZ_FOTO, (-dA[1], -dA[0]), order=0, mode="nearest"); ZONE = ndi.shift(ZONE, (-dA[1], -dA[0]), order=0, mode="nearest")
dC = (erg["versatz_C"]["du_cm"] - dA[0], erg["versatz_C"]["dz_cm"] - dA[1]); # V3 NICHT verschoben: Korrelation zu schwach (0,19 gegen 0,18 ohne), Versatzschaetzung unzuverlaessig
erg["foto_auf_modell_geschoben_cm"] = [-dA[0], -dA[1]]; erg["v3_nachgeschoben_cm"] = [0, 0]
for k, h in (("A", A), ("C", C), ("M", M)):
    d, r, r0 = versatz(h); erg["nachher_versatz_" + k] = dict(du_cm=d[0], dz_cm=d[1], korr=round(r, 3), korr_ohne=round(r0, 3))
cv2.imwrite(AUS + "/foto_w00_ausgerichtet.jpg", FOTO[::-1])

hpA, lpA, mA = hp(A); hpM, lpM, mM = hp(M)
# Kettenluecke: im 41-cm-Fenster kein Relief (Spannweite Hochpass < 1 cm) und keine Oeffnung (nicht > 15 cm hinter dem Tiefpass)
spann = ndi.maximum_filter(hpA, 41) - ndi.minimum_filter(hpA, 41)
LUECKE = (spann < 0.01) & (hpA > -0.15)
ausr = (hpM < KLEMME[0]) | (hpM > KLEMME[1]); hpMk = np.where(ausr, 0, hpM)           # Ausreisser (Spitzen, Laub, Raeder) = 0, nicht abgeschnitten
w = ndi.gaussian_filter((LUECKE & mM).astype(float), 1.5) * (LUECKE & mM)
Af, _ = fuell(A)
B = Af + w * hpMk
Bs = np.where(mM, lpA + hpMk, Af)                                                        # Zusatz B*: Netz-Hochpass statt Ketten-Hochpass
Cf, _ = fuell(C)
erg.update(luecke_anteil=round(float(LUECKE.mean()), 3), luecke_mit_netz=round(float((LUECKE & mM).mean()), 3), netz_ausreisser_anteil=round(float(ausr[mM].mean()), 4),
           netz_hp_p1_p99_cm=[round(float(x) * 100, 1) for x in np.percentile(hpM[mM], [1, 99])], netz_versatz_angewandt_cm=dM,
           foto_stein_anteil=round(float(STEIN_FOTO.mean()), 3), foto_putz_anteil=round(float(PUTZ_FOTO.mean()), 3),
           luecke_auf_foto_putz=round(float((LUECKE & PUTZ_FOTO).sum() / max(LUECKE.sum(), 1)), 3),
           luecke_auf_foto_stein=round(float((LUECKE & STEIN_FOTO).sum() / max(LUECKE.sum(), 1)), 3))
V = {"A": Af, "B": B, "B*": Bs, "C": Cf}
np.savez_compressed(AUS + "/varianten.npz", **{k.replace("*", "s"): v.astype(np.float32) for k, v in V.items()}, luecke=LUECKE, stein_foto=STEIN_FOTO, putz_foto=PUTZ_FOTO, w=w.astype(np.float32))

# Flaechenanteil mit Steinrelief je Aufloesungsgrenze g (Mindestmerkmal 0,2/0,4/0,8 mm H0)
GR = {"0,2mm=1,7cm": 0.017, "0,4mm=3,5cm": 0.035, "0,8mm=7cm": 0.07}
def anteile(h):
    hh = h - ndi.gaussian_filter(h, 0.10 / px); o = {}   # Steinskala: Hochpass 10 cm (Stein 30-60 cm, Fuge 2-4 cm)
    for nm, gg in GR.items():
        s = max(int(round(gg / px)), 1)
        se = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (s, s))
        geb = cv2.morphologyEx(cv2.morphologyEx(hh.astype(np.float32), cv2.MORPH_OPEN, se), cv2.MORPH_CLOSE, se)   # nur Merkmale >= g breit bleiben
        rb = ndi.percentile_filter(geb, 95, 15) - ndi.percentile_filter(geb, 5, 15)
        rt = ndi.percentile_filter(hh, 95, 15) - ndi.percentile_filter(hh, 5, 15)
        o[nm] = dict(breite_ge_g_tiefe_ge_1cm=round(float((rb >= 0.01).mean()), 3), tiefe_ge_g=round(float((rt >= gg).mean()), 3),
                     tiefe_ge_g_auf_foto_putz=round(float(((rt >= gg) & PUTZ_FOTO).sum() / max(PUTZ_FOTO.sum(), 1)), 3),
                     tiefe_ge_g_auf_foto_stein=round(float(((rt >= gg) & STEIN_FOTO).sum() / max(STEIN_FOTO.sum(), 1)), 3))
    return o
erg["steinrelief"] = {k: anteile(v) for k, v in V.items()}

# Fugen gegen Foto: Korrelation Rillenbild <-> Foto-Fugenbild in 10 Stichproben (50x50 cm) aus der Kettenluecke mit Netz und 10 aus der Steinzone
rng = np.random.default_rng(16)
def stich(maske, n=10, s=50, abstand=80):
    ii, jj = np.where(ndi.binary_erosion(maske, iterations=s // 2 + 1)); out = []
    for q in rng.permutation(len(ii)):
        if all(abs(ii[q] - a) + abs(jj[q] - b) >= abstand for a, b in out): out.append((int(ii[q]), int(jj[q])))
        if len(out) >= n: break
    return out
JV = {k: fugen_relief(v) for k, v in V.items()}
def korr(a, b):
    a = a - a.mean(); b = b - b.mean(); d = np.sqrt((a * a).sum() * (b * b).sum()); return float((a * b).sum() / d) if d > 0 else 0.0
proben = {"luecke": stich(LUECKE & mM & (w > 0.5), s=30), "steinzone": stich(ZONE)}
erg["fugen_stichprobe"] = {}
for nm, pl in proben.items():
    erg["fugen_stichprobe"][nm] = [dict(u_m=round(j * px, 2), z_m=round(i * px, 2), **{k: round(korr(JV[k][i - 25:i + 25, j - 25:j + 25], J_FOTO[i - 25:i + 25, j - 25:j + 25]), 2) for k in V}) for i, j in pl]
json.dump(dict(proben=proben), open(AUS + "/stichproben.json", "w"))
json.dump(erg, open(AUS + "/kennzahlen.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps({k: v for k, v in erg.items() if k not in ("steinrelief", "fugen_stichprobe")}, ensure_ascii=False))

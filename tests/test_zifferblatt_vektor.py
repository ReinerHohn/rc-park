#!/usr/bin/env python3
"""test_zifferblatt_vektor.py - fester synthetischer Test (25.11.2026, Nutzer: Uhr der Kette 1122zd "immer noch ziemlich verrauscht, ein bisschen verpixelt";
der gedruckte Stand 17.11. war glatt) fuer die VEKTORKONTUR des Zifferblatts: tools/uhren_wandbild.konturen_aus_maske / foto_toleranz / konturen_guard und
tools/relief_einsatz.koerper_uhr. < 60 s, CPU. Verwandt: tests/test_zifferblatt_gestalt.py (Gestalt der Maske), tools/test_putz_uhr.py.

Befund (Kette 1122zd, Uhr f00/f01): das Zifferblatt wurde als HOEHENFELD im Relief-Raster 2,32 cm (0,27 mm H0) gebaut - jeder Zeichenrand eine Treppe
(21 Ecken > 30 Grad je m Kontur = alle 0,55 mm H0 eine Stufe) mit schraegen Dreiecken zwischen den Zellen (20 % der Oberflaeche schraeg).
Wahrheit hier: 12 Ziffern aus je drei geraden Strichen (5 cm, radial, also unter allen Winkeln zum Raster), druckbar auf 0,8 mm H0 verbreitert.
Teile:
  1 TOLERANZ  aus den Fotos (Streuung der Raender bzw. Kantenverwaschung), zwischen Rasterzelle und d_min/2 - nicht fest.
  2 TREUE     Konturpunkte im Mittel <= 1,2 cm, 95 % <= 2,5 cm vom Rand der (druckbar verbreiterten) Wahrheit; Guard ok.
  3 GLAETTE   Ecken > 30 Grad je Wahrheitsecke <= 2,5; Konturlaenge / Wahrheitslaenge <= 1,10.
  4 KOERPER   koerper_uhr: ein wasserdichter Koerper, Zeichen ohne schraege Flaechen (< 1 %), jede Ziffer erhaben, Striche >= d_min breit.
  5 FALLBACK  Guard verletzt bei leerer Kontur bzw. erfundenem Teil; ohne Konturen im npz liefert koerper_uhr None (Bau nimmt das Hoehenfeld).
  6 ROT-PROBE der bisherige Weg (Hoehenfeld im Relief-Raster) besteht Teil 3 bzw. 4 NICHT.
Werte sind Testgeometrie, kein Objektmass."""
import sys, os, json, numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.join(os.path.dirname(HIER), "tools"); sys.path.insert(0, TOOLS)
from pfade import temp_ordner
import uhren_wandbild as UW, relief_einsatz as RE

F = 0
def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text); F += 0 if ok else 1

c = 0.01; R = dict(u0=0.0, z1=5.0, nu=500, nz=500, zelle=c)
uu = R["u0"] + (np.arange(R["nu"]) + 0.5) * c; zz = R["z1"] - (np.arange(R["nz"]) + 0.5) * c; UU, ZZ = np.meshgrid(uu, zz)
UC, ZC, RA, RI = 2.5, 2.5, 1.5, 1.0; DM = 0.8 * 87 / 1000.0
TAN = (-0.11, 0.0, 0.11); R0, R1 = RI + 0.08, RA - 0.10                     # Strichmitten tangential, radiale Enden (m)


def bild(seed, dx=0.0, dz=0.0, zeiger=0.5):
    rng = np.random.default_rng(seed); B = np.zeros((R["nz"], R["nu"], 3), np.float32); B[:] = (225, 228, 230)
    u_, z_ = UC + dx, ZC + dz; rr = np.hypot(UU - u_, ZZ - z_); ph = np.arctan2(UU - u_, ZZ - z_)
    B[rr <= RA] = (40, 36, 34); B[rr <= RI] = (160, 115, 70)
    for n_ in range(12):
        a_ = np.radians(30 * n_ + 15 * (n_ % 2) * 0.2); t_ = np.sin(ph - a_) * rr; r_ = np.cos(ph - a_) * rr       # ungerade Stunden 3 Grad gedreht: kein Strich nur achsparallel
        for o_ in TAN: B[(np.abs(t_ - o_) < 0.025) & (r_ > R0) & (r_ < R1)] = (60, 200, 235)
    B[(np.abs(np.sin(ph - zeiger)) * rr < 0.03) & (rr < 0.85 * RI) & (np.cos(ph - zeiger) > 0)] = (60, 200, 235)
    B += rng.normal(0, 4, B.shape)
    return cv2.GaussianBlur(B.clip(0, 255).astype(np.uint8), (0, 0), 0.8 if seed == 0 else 1.3)


def wahrheit_abstand(P):
    """Abstand jedes (dicht nachabgetasteten) Konturpunkts im Ziffernband (im_band; sonst 99) zum Rand der naechsten Wahrheits-Figur (Strich auf max(5 cm, d_min) Breite verbreitert)."""
    Q = []
    for p in P:
        d = np.diff(np.r_[p, p[:1]], axis=0); L = np.linalg.norm(d, axis=1)
        for a, v, l in zip(p, d, L): Q.append(a + np.outer(np.arange(0, 1, 0.005 / max(l, 1e-9)), v))
    Q = np.vstack(Q); x, y = Q[:, 0], Q[:, 1]; rr = np.hypot(x, y); ph = np.arctan2(x, y); hb = 0.5 * max(0.05, DM); best = np.full(len(Q), np.inf)
    for n_ in range(12):
        a_ = np.radians(30 * n_ + 15 * (n_ % 2) * 0.2); t_ = np.sin(ph - a_) * rr; r_ = np.cos(ph - a_) * rr
        for o_ in TAN:
            dt = np.abs(t_ - o_) - hb; dr = np.maximum(R0 - r_, r_ - R1)          # Rechteck-Abstand (innen negativ)
            sd = np.where((dt > 0) | (dr > 0), np.hypot(np.maximum(dt, 0), np.maximum(dr, 0)), np.maximum(dt, dr)); best = np.minimum(best, np.abs(sd))
    return np.where(im_band(Q), best, 99.0)


def im_band(q):                                                            # Ziffernband ohne Wulst-Kreise und ohne Zeiger
    r = np.hypot(q[:, 0], q[:, 1]); return (r > RI + 0.05) & (r < RA - DM - 0.01)


def glaette(P, grad=30):
    """Ecken > grad und Konturlaenge, nur an Konturpunkten im Ziffernband (Treppenstufen zaehlen je Zellecke)."""
    e = L = 0.0
    for p in P:
        d = np.diff(np.r_[p, p[:1]], axis=0); a = np.arctan2(d[:, 1], d[:, 0]); w = np.abs((np.diff(np.r_[a, a[:1]]) + np.pi) % (2 * np.pi) - np.pi)
        b = im_band(p); bn = b & np.roll(b, -1)
        e += ((w > np.radians(grad)) & np.roll(b, -1)).sum(); L += np.linalg.norm(d, axis=1)[bn].sum()
    return e, L


def schraeg_anteil(m, n):
    M = m.to_mesh(); V = np.asarray(M.vert_properties)[:, :3].astype(float); T = V[np.asarray(M.tri_verts)]
    N_ = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); ar = 0.5 * np.linalg.norm(N_, axis=1); c_ = np.abs(N_ @ n) / np.maximum(2 * ar, 1e-15)
    return float(ar[(c_ > 0.05) & (c_ < 0.95)].sum() / ar.sum())


T_ = temp_ordner("test_zifferblatt_vektor_"); FF = os.path.join(T_, "fassade_fein"); os.makedirs(os.path.join(FF, "ortho_f00_einzeln"))
FR = dict(id="f00", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], raster=R); json.dump(dict(fassaden=[FR]), open(os.path.join(FF, "fassaden.json"), "w"))
for k, v in enumerate([dict(), dict(dx=0.05, dz=0.03, zeiger=0.7), dict(dx=-0.04, dz=-0.05, zeiger=0.9), dict(dx=0.03, dz=0.05, zeiger=1.1)]):
    cv2.imwrite(os.path.join(FF, "ortho_f00_einzeln", f"foto{k}.png"), bild(k, **v))
U = dict(u=UC, z=ZC, d_aussen=2 * RA, d_innen=2 * RI); J = {"f00": dict(o=FR["o"], d=FR["d"], n=FR["n"], uhren=[U])}
os.makedirs(os.path.join(T_, "audit")); n_ = UW.zifferblaetter(T_, FF, J)
pruef(n_ == 1 and U.get("zifferblatt"), "Zifferblatt aus 4 Einzelfotos gerechnet")
Z = np.load(os.path.join(T_, "audit", U["zifferblatt"])); KU = U.get("kontur", {})
tol = float(Z["toleranz"]) if "toleranz" in Z.files else -1
soll_t = float(np.clip(max(KU.get("streuung_m", 0), KU.get("unschaerfe_fwhm_m", 0), c), c, 0.5 * DM))
pruef(c - 1e-9 <= tol <= 0.5 * DM + 1e-9 and abs(tol - soll_t) < 2e-4 and KU.get("unschaerfe_fwhm_m", 0) > 0,
      f"1 TOLERANZ aus den Fotos: {tol * 100:.2f} cm (Streuung {KU.get('streuung_m', 0) * 100:.2f}, Unschaerfe {KU.get('unschaerfe_fwhm_m', 0) * 100:.2f} cm, Zelle {c * 100:.0f} cm)")
pruef(bool(KU.get("ok")) and "kontur_xy" in Z.files, f"2 TREUE: Guard ok ({KU})")
if "kontur_xy" in Z.files:
    P = np.split(Z["kontur_xy"].astype(float), np.cumsum(Z["kontur_n"])[:-1])
    d = wahrheit_abstand(P); d = d[d < 9]
    pruef(d.mean() <= 0.012 and np.percentile(d, 95) <= 0.025, f"2 TREUE: {len(P)} Polygone, Abstand zur Wahrheit im Mittel {d.mean() * 100:.2f} cm, 95 % {np.percentile(d, 95) * 100:.2f} cm (Soll <= 1,2 / 2,5)")
    L_w = 36 * 2 * ((R1 - R0) + max(0.05, DM)); e, L = glaette(P)
    pruef(e / 144 <= 2.5 and L / L_w <= 1.10, f"3 GLAETTE: {e:.0f} Ecken > 30 Grad auf 144 Wahrheitsecken ({e / 144:.2f}, Soll <= 2,5), Laenge {L / L_w:.3f} x Wahrheit (Soll <= 1,10)")
    # 4 Koerper
    n_w = np.array([0.0, -1.0, 0.0]); m = RE.koerper_uhr(os.path.join(T_, "audit", U["zifferblatt"]), tiefe=0.05)
    sa = schraeg_anteil(m, n_w); tl = m.decompose()
    pruef(m is not None and len(tl) == 1 and m.volume() > 0 and sa < 0.01, f"4 KOERPER: {len(tl)} Koerper, Volumen {m.volume():.3f} m3, schraege Flaechen {sa * 100:.2f} % (Soll < 1)")
    V = UW.konturen_raster(P, Z["rel"].shape[0] * 4, float(Z["px"]) / 4)      # Ziffern erhaben: jede Strichmitte in der Vektorflaeche
    N4 = V.shape[0]; p4 = float(Z["px"]) / 4; treffer = 0
    for n2 in range(12):
        a_ = np.radians(30 * n2 + 15 * (n2 % 2) * 0.2)
        for o_ in TAN:
            x = 0.5 * (R0 + R1) * np.sin(a_) + o_ * np.cos(a_); y = 0.5 * (R0 + R1) * np.cos(a_) - o_ * np.sin(a_)
            treffer += bool(V[int((0.5 * N4 * p4 - y) / p4), int((x + 0.5 * N4 * p4) / p4)])
    k = max(3, int(round(0.95 * DM / p4)) | 1)
    sel = UW.konturen_raster(P, N4, p4); X4 = (np.arange(N4) + .5) * p4 - .5 * N4 * p4; sel &= im_band(np.c_[np.tile(X4, N4), np.repeat(-X4, N4)]).reshape(N4, N4); ob = cv2.morphologyEx(sel.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))).astype(bool)
    pruef(treffer == 36 and ob.sum() / max(sel.sum(), 1) >= 0.90, f"4 KOERPER: {treffer}/36 Strichmitten erhaben, {ob.sum() / max(sel.sum(), 1) * 100:.0f} % der Ziffernflaeche uebersteht 0,95 d_min (Soll >= 90)")
    # 5 Fallback
    gz = UW.konturen_raster(P, Z["rel"].shape[0], float(Z["px"]))
    g0 = UW.konturen_guard([], gz, float(Z["px"])); er = [np.array([[-0.3, -0.3], [0.3, -0.3], [0.3, 0.3], [-0.3, 0.3]])]
    g1 = UW.konturen_guard(P + er, gz, float(Z["px"]))
    pruef(not g0["ok"] and not g1["ok"], f"5 FALLBACK: Guard verletzt bei leerer Kontur ({g0['grund'][:40]}) und erfundenem Teil ({g1['grund'][:60]})")
    Zo = {k_: Z[k_] for k_ in Z.files if not k_.startswith("kontur")}; po = os.path.join(T_, "audit", "ohne.npz"); np.savez_compressed(po, **Zo)
    pruef(RE.koerper_uhr(po) is None, "5 FALLBACK: npz ohne Konturen -> koerper_uhr None (Bau nimmt das Hoehenfeld)")
    # 6 Rot-Probe: bisheriger Weg = Hoehenfeld im Relief-Raster
    rel = Z["rel"]; px = float(Z["px"]); N = rel.shape[0]; g_ = (np.arange(N) + .5) * px - .5 * N * px; X, Y = np.meshgrid(g_, -g_); rr = np.hypot(X, Y)
    alt = rel > np.where(rr > RI, float(Z["w_ring"]), float(Z["w_feld"])) + 0.5 * float(Z["hoch"])
    cs, _ = cv2.findContours(alt.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    PA = ([np.c_[(q[:, 0] + .5) * px - .5 * N * px, .5 * N * px - (q[:, 1] + .5) * px] for q in (c_.reshape(-1, 2).astype(float) for c_ in cs) if len(q) >= 4])
    ea, La = glaette(PA); ma = RE.koerper(os.path.join(T_, "audit", U["zifferblatt"]), tiefe=0.05, rand_auslauf=False, kontur=False); saa = schraeg_anteil(ma, n_w)
    pruef(ea / 144 > 2.5 or La / L_w > 1.10, f"6 ROT-PROBE: Hoehenfeld-Kontur besteht Teil 3 NICHT ({ea / 144:.1f} Ecken je Wahrheitsecke, Laenge {La / L_w:.2f} x)")
    pruef(saa >= 0.01, f"6 ROT-PROBE: Hoehenfeld-Koerper hat {saa * 100:.1f} % schraege Flaechen (Teil 4 verlangt < 1)")
print("FEHLER: %d" % F if F else "ALLE BESTANDEN (Zifferblatt-Vektorkontur: Toleranz aus Fotos, treu, glatt, ein Koerper ohne Treppen, druckbar, Fallback, Rot-Probe)")
sys.exit(1 if F else 0)

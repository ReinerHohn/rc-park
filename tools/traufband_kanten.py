#!/usr/bin/env python3
"""traufband_kanten.py <objekt.json> [--seite -y] [--kam kam.json] [--bilder DIR] [--massliste audit/turm_massliste.json] [--stl STL] [--aus audit/traufband_kanten.json]
TRAUFBAND IN EINZELKANTEN ZERLEGEN und jede Kante aus SfM-Kameras TRIANGULIEREN (Paket A 06.12.2026, Flecken 1/6 Ost: der Abweichungsfinder meldet das Band
Wandoberkante .. Dachfuss als EINEN Sammelfleck 'versetzt' - welche Kante wie weit falsch liegt, sagt er nicht).

Methode (OBERSTE REGEL: Gestalt nur aus Fotokanten; Modell/Wolke nur Vergleich):
  1. Je Wand des Turmumrisses (turm_massliste.json 'ecken' = Schnitt der Foto-Wandebenen) eine waagrechte Hypothesenlinie (w, z): w = Abstand vor der
     Wandebene (+ = aussen, Traufe ~ +1 m; - = Ruecksprung), z = Hoehe; Mittelteil der Wand (Eckquader/Eckpfosten aussen vor).
  2. Jede Kamera, die die Wand von vorn sieht (kam.json der Kantenstufe = alle registrierten Kameras), misst je (w, z) die Kantenstaerke = Mittel des
     Bildgradienten SENKRECHT zur projizierten Linie, mit Vorzeichen (+ = unten heller). Je Kamera robust normiert (MAD der Karte).
  3. Kanten = Spitzen der Kamerasumme. Je Spitze TRIANGULATION: jede Kamera mit eigener Spitze liefert eine Gerade z + t_c * w = b_c (t_c = Blickhoehe
     H/D zur Wand), Ausgleich ueber alle Kameras (Huber) -> z, w mit Streuung; Tiefe nur belegt, wenn die Blickhoehen der Kameras genug streuen.
  4. Vergleich mit dem Modell (optional --stl): waagrechte Kanten des STL-Querschnitts derselben Wand (Aussenlage je Hoehe) -> naechste Modellkante je Fotokante.
Ergebnis: audit/traufband_kanten.json {waende: [{seite, kameras, kanten: [{z, w, sz, sw, n_kam, kameras, vorzeichen, belegt, ...}], modell_kanten, vergleich}]}.
Unter MIN_KAM Kameras oder ohne Tiefenbeleg: Kante 'unbelegt' + Fotoauftrag (Standpunkt/Hoehe), nie geschaetzt.
Verwandt: bauteile.umgang_riegel_aus_kanten + turm_vektor.stirn_aus_kanten (LESEN diese Datei: Schwelle/Raehm, Stirn/Untersicht; Kette Stufe bauplan_traufband_kanten), tools/umgang_aus_fotos.py (Zone auf EINER Ebene je Foto), tools/kantenstufe.py (Punkt-Sweep, Wahl 88 Kameras), tools/hoehen_angleich.py (Linien gegen
Kantenpunkte), tools/turm_vektor.py (Traufkasten), tools/abweichungsfinder.py (Flecken).
"""
import sys, os, json, argparse, time
from collections import OrderedDict
if __name__ == "__main__":
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # 10.12.2026 M2: (n,3)@(3,3) mit 1 Faden 0,47 -> 0,16 s (Faeden-Start teurer als die Rechnung); Ergebnis gleich (K = 3)
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Schwellen (Register tools/schwellen_register.json)
MIN_KAM = 3            # Kante gilt erst ab 3 Kameras (Formfamilie >= 3 Fotos, KERNMETHODE)
SPITZE_MIN = 3.0       # Kameraspitze >= 3 robuste Sigma der eigenen Karte (Rauschen der Wandflaeche)
T_STREU_MIN = 0.25     # Tiefe belegt erst, wenn die Blickhoehen tan(e) der Kameras >= 0,25 streuen (sonst w nicht trennbar: 1 m Tiefe = < 0,25 m Hoehe)
MPP_MAX = 0.06         # Kamera nur, wenn 1 Pixel <= 6 cm auf der Wand (Kante muss aufgeloest sein; Traufbauteile >= 0,07 m = H0-Druckmass)
COS_MIN = 0.25         # Kamera sieht die Wand von vorn (Winkel zur Normalen <= 75 Grad)
RAND = 0.15            # Wandmittelteil 15..85 % (Eckquader, Eckpfosten, Gratsparren aussen vor)


def lade_kam(p):
    K = json.load(open(p))
    return {n: dict(R=np.array(k["Rn"], float), t=np.array(k["tn"], float), C=np.array(k["C"], float), f=float(k["f"]), cx=float(k["cx"]), cy=float(k["cy"]),
                    W=int(k["W"]), H=int(k["H"]), k1=float((k.get("params") or [0, 0, 0, 0])[3] if len(k.get("params") or []) > 3 else 0.0)) for n, k in K.items()}


def projizieren(k, X, s=1.0):
    p = X @ k["R"].T + k["t"]; z = p[..., 2]; zs = np.where(np.abs(z) < 1e-6, 1e-6, z)
    x = p[..., 0] / zs; y = p[..., 1] / zs; r = 1 + k["k1"] * (x * x + y * y)
    return (k["f"] * x * r + k["cx"]) * s, (k["f"] * y * r + k["cy"]) * s, z


def waende_aus_ecken(E):
    """Ecken (Polygon) -> Liste dict(o, d, n, L, seite) mit n = Aussennormale (horizontal)."""
    E = np.asarray(E, float); M = E.mean(0); out = []
    for i in range(len(E)):
        a, b = E[i], E[(i + 1) % len(E)]; d = b - a; L = float(np.linalg.norm(d)); d = d / L; n = np.array([d[1], -d[0]])
        if (a + b) / 2 @ n - M @ n < 0: n = -n
        ax = int(np.argmax(np.abs(n))); seite = ("+" if n[ax] > 0 else "-") + "xy"[ax]
        out.append(dict(o=a, d=d, n=n, L=L, seite=seite))
    return out


def kamera_wahl(K, W, z_mitte, mpp_max=MPP_MAX, cos_min=COS_MIN):
    """Kameras vor der Wand W: (name, D, mpp, cos, hoehe)."""
    P = np.r_[W["o"] + W["d"] * W["L"] / 2, z_mitte]; out = []
    for n, k in K.items():
        v = k["C"] - P; dist = float(np.linalg.norm(v)); D = float(v[:2] @ W["n"])
        if D <= 1.0: continue
        cw = D / dist                                            # cos(Winkel Blick - Wandnormale)
        if cw < cos_min: continue
        mpp = dist / k["f"] / max(cw, 1e-3)
        if mpp > mpp_max: continue
        out.append((n, D, mpp, cw, float(k["C"][2])))
    return out


def gradient_bild(pfad, max_px):
    import cv2
    im = cv2.imread(pfad, cv2.IMREAD_GRAYSCALE)
    if im is None: return None
    s = min(1.0, max_px / max(im.shape)); im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else im
    g = cv2.GaussianBlur(im.astype(np.float32) / 255.0, (0, 0), 1.0)
    return cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3), s


VRAM_FREI_MIN_MIB = 1200   # wie tools/testgeraet.py: darunter CPU (Kette 2500 + Agenten, Summe <= 7000)
ZAEHLER = {}               # welcher Weg rechnete (gpu / cpu / gpu_fehler) - Test und Messung
_GERAET = []


def geraet():
    """10.12.2026 M2 WEICHE (Doku/projekt/betrieb/laufzeit-gpu.md): RCPARK_TRAUFBAND_GPU=gpu|cpu|auto (Standard auto = kante_gpu.geraet_flexibel + mind.
    VRAM_FREI_MIN_MIB frei). -> torch.device oder None (CPU-Weg, gleiches Ergebnis). Entscheidung einmal je Prozess; jeder Rueckfall LAUT."""
    if _GERAET: return _GERAET[0]
    m = (os.environ.get("RCPARK_TRAUFBAND_GPU") or "auto").strip().lower(); dev = None
    if m not in ("cpu", "aus", "0"):
        try:
            import kante_gpu
            dev = kante_gpu.geraet_flexibel("traufband_karte", "RCPARK_TRAUFBAND_GPU")
            if dev is not None and m not in ("gpu", "an", "1"):
                import torch
                frei = torch.cuda.mem_get_info()[0] / 2 ** 20
                if frei < VRAM_FREI_MIN_MIB:
                    print(f"WARNUNG traufband_kanten: nur {frei:.0f} MiB VRAM frei (< {VRAM_FREI_MIN_MIB}) - karte() auf der CPU (gleiches Ergebnis, langsamer)", flush=True); dev = None
        except Exception as ex:
            print(f"WARNUNG traufband_kanten: GPU-Weiche nicht nutzbar ({type(ex).__name__}: {str(ex)[:100]}) - CPU (gleiches Ergebnis)", flush=True); dev = None
    _GERAET.append(dev); return dev


def _proj_t(k, X, s):
    """projizieren() auf der GPU BITGLEICH: X @ R.T (numpy/OpenBLAS, K = 3) = FMA-Kette x2*R2 + (x1*R1 + x0*R0) (addcmul = fma; belegt 51 Mio. Werte 0 Abweichung,
    tools/test_traufband_gpu.py), Rest elementweise in derselben Reihenfolge wie projizieren (je Operation eigener Kern, keine Zusammenziehung)."""
    import torch
    R, t = k["_Rt"]; x0, x1, x2 = X[..., 0], X[..., 1], X[..., 2]
    p = [torch.addcmul(torch.addcmul(x0 * R[i, 0], x1, R[i, 1]), x2, R[i, 2]) + t[i] for i in range(3)]
    z = p[2]; zs = torch.where(torch.abs(z) < 1e-6, torch.full_like(z, 1e-6), z)
    x = p[0] / zs; y = p[1] / zs; r = 1 + k["k1"] * (x * x + y * y)
    return (k["f"] * x * r + k["cx"]) * s, (k["f"] * y * r + k["cy"]) * s, z


def _karte_gpu(k, G, W, ws, zs, nu, a_, b_, dev):
    """karte() auf der GPU (Projektion, remap, nanmedian float64), Ergebnis BITGLEICH zum CPU-Weg; np.hypot bleibt auf der CPU (CUDA-hypot bis 2 ulp daneben).
    G = (gx, gy, s) mit gx/gy als torch-Tensoren auf dev. Zurueck zur CPU gehen lx/ly (hypot) und die kleine Karte S."""
    import torch, kante_gpu, nanmedian_gpu
    gx, gy, s = G; H, Wd = gx.shape
    if "_Rt" not in k: k["_Rt"] = (torch.from_numpy(k["R"]).to(dev), torch.from_numpy(k["t"]).to(dev))
    us = np.linspace(a_ * W["L"], b_ * W["L"], nu)
    Wg, Zg, Ug = torch.meshgrid(torch.from_numpy(ws).to(dev), torch.from_numpy(zs).to(dev), torch.from_numpy(us).to(dev), indexing="ij")
    o, d, nn = (torch.from_numpy(np.asarray(v, float)).to(dev) for v in (W["o"], W["d"], W["n"]))
    xy = o + Ug[..., None] * d + Wg[..., None] * nn
    X = torch.cat([xy, Zg[..., None]], -1); del xy
    u0, v0, zc = _proj_t(k, X, s)
    u1, v1, _ = _proj_t(k, X + torch.from_numpy(np.r_[W["d"] * 0.05, 0.0]).to(dev), s)
    ud, vd, _ = _proj_t(k, X - torch.from_numpy(np.array([0, 0, 0.05])).to(dev), s); del X
    lx, ly = u1 - u0, v1 - v0; del u1, v1
    ln = torch.from_numpy(np.hypot(lx.cpu().numpy(), ly.cpu().numpy()) + 1e-9).to(dev)
    mx, my = -ly / ln, lx / ln; del lx, ly, ln
    sg = torch.sign(mx * (ud - u0) + my * (vd - v0)); mx, my = mx * sg, my * sg; del ud, vd, sg
    ok = (zc > 0.5) & (u0 >= 1) & (u0 < Wd - 2) & (v0 >= 1) & (v0 < H - 2)
    ui = torch.clamp(u0, 0, Wd - 2).float(); vi = torch.clamp(v0, 0, H - 2).float(); del u0, v0, zc
    gn = kante_gpu.remap_lin(gx, ui, vi).double() * mx + kante_gpu.remap_lin(gy, ui, vi).double() * my; del ui, vi, mx, my
    gn = torch.where(ok, gn, torch.full_like(gn, float("nan")))
    frac = ok.sum(-1).double() / nu
    S = nanmedian_gpu.nanmedian_letzte_t(gn)
    S = torch.where(frac < 0.7, torch.full_like(S, float("nan")), S)
    return S.cpu().numpy()


def karte(k, G, W, ws, zs, nu=48, u_ber=None, dev=None):
    """Kantenkarte S[w, z] (Vorzeichen + = unten heller) einer Kamera; NaN wo < 70 % der Linie im Bild.
    u_ber = (a, b) Anteil der Wandlaenge (Standard RAND .. 1 - RAND); Teilstuecke messen die Neigung einer Kante (06.12.2026 Paket A3, Traufecken-Schiefe).
    dev = torch.device -> GPU-Weg (_karte_gpu, bitgleich; G mit gx/gy als Tensoren auf dev); CUDA-Fehler -> LAUT CPU fuer diese Karte."""
    if dev is not None:
        a_, b_ = u_ber or (RAND, 1 - RAND)
        try:
            S = _karte_gpu(k, G, W, ws, zs, nu, a_, b_, dev); ZAEHLER["gpu"] = ZAEHLER.get("gpu", 0) + 1; return S
        except RuntimeError as ex:
            print(f"WARNUNG traufband_kanten.karte: GPU gescheitert ({type(ex).__name__}: {str(ex)[:120]}) - diese Karte auf der CPU (gleiches Ergebnis)", flush=True)
            ZAEHLER["gpu_fehler"] = ZAEHLER.get("gpu_fehler", 0) + 1
            try:
                import torch; torch.cuda.empty_cache()
            except Exception: pass
            G = (G[0].cpu().numpy() if hasattr(G[0], "cpu") else G[0], G[1].cpu().numpy() if hasattr(G[1], "cpu") else G[1], G[2])
    ZAEHLER["cpu"] = ZAEHLER.get("cpu", 0) + 1
    gx, gy, s = G; H, Wd = gx.shape
    a_, b_ = u_ber or (RAND, 1 - RAND)
    us = np.linspace(a_ * W["L"], b_ * W["L"], nu)
    Wg, Zg, Ug = np.meshgrid(ws, zs, us, indexing="ij")
    xy = W["o"] + Ug[..., None] * W["d"] + Wg[..., None] * W["n"]
    X = np.concatenate([xy, Zg[..., None]], -1)
    u0, v0, zc = projizieren(k, X, s)
    u1, v1, _ = projizieren(k, X + np.r_[W["d"] * 0.05, 0.0], s)          # Linienrichtung im Bild
    ud, vd, _ = projizieren(k, X - np.array([0, 0, 0.05]), s)               # "unten" im Bild
    lx, ly = u1 - u0, v1 - v0; ln = np.hypot(lx, ly) + 1e-9; mx, my = -ly / ln, lx / ln
    sg = np.sign(mx * (ud - u0) + my * (vd - v0)); mx, my = mx * sg, my * sg   # Normale zeigt nach unten (Welt)
    ok = (zc > 0.5) & (u0 >= 1) & (u0 < Wd - 2) & (v0 >= 1) & (v0 < H - 2)
    ui = np.clip(u0, 0, Wd - 2).astype(np.float32); vi = np.clip(v0, 0, H - 2).astype(np.float32)
    import cv2
    gxs = cv2.remap(gx, ui.reshape(-1, nu), vi.reshape(-1, nu), cv2.INTER_LINEAR).reshape(ui.shape)
    gys = cv2.remap(gy, ui.reshape(-1, nu), vi.reshape(-1, nu), cv2.INTER_LINEAR).reshape(ui.shape)
    gn = gxs * mx + gys * my                                                   # d(Helligkeit)/d(unten) - + = unten heller
    gn = np.where(ok, gn, np.nan)
    frac = ok.mean(-1)
    S = np.nanmedian(gn, -1)                                                    # Median ueber die Linie: Pfosten/Fenster stoeren nicht
    S[frac < 0.7] = np.nan
    return S


def robust_norm(S):
    v = S[np.isfinite(S)]
    if v.size < 20: return None
    sd = 1.4826 * float(np.median(np.abs(v - np.median(v)))) + 1e-6
    return S / sd


def triangulieren(z_c, t_c, w0):
    """Geraden z + t_c w = b_c (b_c = z_c(w0) + t_c w0) -> (z, w, sz, sw, rest_mad, innen-Maske). Huber-artig: 2 Durchgaenge, Ausreisser > 3 MAD raus."""
    z_c = np.asarray(z_c, float); t_c = np.asarray(t_c, float); b = z_c + t_c * w0; m = np.ones(len(b), bool)
    for _ in range(3):
        A = np.c_[np.ones(m.sum()), t_c[m]]
        if m.sum() < 2 or np.std(t_c[m]) < 1e-6: return None
        x, *_ = np.linalg.lstsq(A, b[m], rcond=None); r = b - (x[0] + x[1] * t_c)
        mad = 1.4826 * float(np.median(np.abs(r[m]))) + 0.01
        m_neu = np.abs(r) <= max(3 * mad, 0.05)
        if (m_neu == m).all(): break
        m = m_neu
    A = np.c_[np.ones(m.sum()), t_c[m]]; dof = max(1, m.sum() - 2); s2 = float((r[m] ** 2).sum()) / dof
    cov = s2 * np.linalg.inv(A.T @ A)
    return dict(z=float(x[0]), w=float(x[1]), sz=float(np.sqrt(cov[0, 0])), sw=float(np.sqrt(cov[1, 1])), rest_mad=float(1.4826 * np.median(np.abs(r[m]))),
                innen=m, r=r)


def modell_kanten(stl, W, zs, skala=0.087, nx=5):
    """Waagrechte Kanten des STL an der Wand W: Aussenlage w(z) je Hoehe (Median ueber nx Schnitte im Mittelteil) -> Spruenge/Knicke als Kanten."""
    import trimesh
    from trimesh.intersections import mesh_plane
    m = trimesh.load(stl); m.apply_scale(skala); F = m.triangles
    lo, hi = zs[0] - 0.5, zs[-1] + 0.5; sel = (F[:, :, 2].max(1) > lo) & (F[:, :, 2].min(1) < hi)
    V = F[sel].reshape(-1, 3); sub = trimesh.Trimesh(V, np.arange(len(V)).reshape(-1, 3), process=False)
    prof = []
    for u in np.linspace(0.25 * W["L"], 0.75 * W["L"], nx):
        p0 = W["o"] + W["d"] * u; seg = mesh_plane(sub, np.r_[W["d"], 0.0], np.r_[p0, 0.0])
        a, b = seg[:, 0], seg[:, 1]; wa = (a[:, :2] - W["o"]) @ W["n"]; wb = (b[:, :2] - W["o"]) @ W["n"]; col = []
        for z in zs:
            c = (np.minimum(a[:, 2], b[:, 2]) <= z) & (np.maximum(a[:, 2], b[:, 2]) >= z) & (np.abs(a[:, 2] - b[:, 2]) > 1e-6)
            if not c.any(): col.append(np.nan); continue
            t = (z - a[c, 2]) / (b[c, 2] - a[c, 2]); col.append(float((wa[c] + t * (wb[c] - wa[c])).max()))
        prof.append(col)
    wz = np.nanmedian(np.array(prof), 0)
    kanten = []
    for i in range(1, len(zs)):
        if np.isfinite(wz[i]) and np.isfinite(wz[i - 1]) and abs(wz[i] - wz[i - 1]) >= 0.05:
            kanten.append(dict(z=round(float((zs[i] + zs[i - 1]) / 2), 3), w_unten=round(float(wz[i - 1]), 3), w_oben=round(float(wz[i]), 3)))
    return [round(float(x), 3) if np.isfinite(x) else None for x in wz], kanten


SUCH_Z = 0.2           # Auswahl der Kameraspitze um die vorhergesagte Hoehe +- 0,2 m (Triangulation; naechste Spitze gewinnt, kleinster Kantenabstand Ost 0,12 m)
TOL_Z = 0.05           # Kamera stimmt fuer (w, z), wenn ihre eigene Spitze in z +- 5 cm liegt (2 Rasterzellen; Kantenbreite im Foto bei MPP_MAX ~ 1 px)


def konsens(A, spitze_min=SPITZE_MIN, tol_z=TOL_Z, dz=0.025):
    """A [kam, w, z] (robust normiert, Vorzeichen) -> (Cp, Cn, PK): Zahl der Kameras mit eigener Spitze gleichen Vorzeichens in z +- tol_z je (w, z).
    Nur dort schneiden sich die Sichtgeraden aller Kameras (Triangulation); eine Kante, die nur EINE Blickrichtung sieht, verschmiert entlang ihrer Geraden."""
    from scipy.ndimage import maximum_filter1d
    B = np.abs(np.nan_to_num(A)); r = max(1, int(round(tol_z / dz)))
    pk = (B >= spitze_min) & (B == maximum_filter1d(B, 5, axis=2))
    sg = np.sign(np.nan_to_num(A))
    Vp = maximum_filter1d((pk & (sg > 0)).astype(np.uint8), 2 * r + 1, axis=2)
    Vn = maximum_filter1d((pk & (sg < 0)).astype(np.uint8), 2 * r + 1, axis=2)
    return Vp.sum(0), Vn.sum(0), pk


def kanten_aus_konsens(A, ws, zs, info, n_max=12, min_kam=MIN_KAM):
    """Spitzen der Konsenskarte (je Vorzeichen) -> Kanten mit Ausgleichs-Triangulation ueber die zustimmenden Kameras."""
    from scipy.ndimage import maximum_filter
    Cp, Cn, PK = konsens(A); out = []
    for vz, C in ((1, Cp), (-1, Cn)):
        loc = (C == maximum_filter(C, size=(9, 9))) & (C >= min_kam)
        ii, jj = np.nonzero(loc); o = np.argsort(-C[ii, jj])
        for q in o[:3 * n_max]:
            i, j = int(ii[q]), int(jj[q]); w0, z0 = float(ws[i]), float(zs[j])
            if any(abs(k["z_raster"] - z0) < 0.1 and abs(k["w_raster"] - w0) < 0.4 and k["vorzeichen"] == vz for k in out): continue
            zc, tc, nm, hz_ = [], [], [], []
            wk, zk = w0, z0
            for _it in range(4):                     # Auswahl -> Ausgleich -> neue Auswahl am Ausgleichspunkt (gegen Auswahl-Zirkel bei enger Toleranz)
                iw = int(np.clip(np.searchsorted(ws, wk), 0, len(ws) - 1)); wcol = float(ws[iw])
                zc, tc, nm, hz_ = [], [], [], []
                for c, (n, D, mpp, cw, hz) in enumerate(info):
                    t_ = (zk - hz) / (D - wk); zpred = zk - t_ * (wcol - wk)
                    pj = [jx for jx in np.nonzero(PK[c, iw])[0] if np.sign(A[c, iw, jx]) == vz and abs(zs[jx] - zpred) <= SUCH_Z]
                    if not pj: continue
                    jx = min(pj, key=lambda x: abs(zs[x] - zpred)); col = A[c, iw]
                    if 0 < jx < len(zs) - 1 and np.isfinite(col[jx - 1:jx + 2]).all():
                        y0, y1, y2 = abs(col[jx - 1]), abs(col[jx]), abs(col[jx + 1]); den = y0 - 2 * y1 + y2
                        off = 0.5 * (y0 - y2) / den if den < 0 else 0.0
                    else: off = 0.0
                    zc.append(float(zs[jx] + off * (zs[1] - zs[0]))); tc.append(t_); nm.append(n); hz_.append(hz)
                if len(zc) < min_kam: break
                tr0 = triangulieren(zc, tc, wcol)
                if not tr0 or abs(tr0["w"] - wk) < 0.02 and abs(tr0["z"] - zk) < 0.01: break
                wk, zk = float(np.clip(tr0["w"], ws[0], ws[-1])), float(tr0["z"])
            w0_tri = wcol
            k = dict(z_raster=z0, w_raster=w0, vorzeichen=vz, n_kam=len(zc), kameras=nm,
                     art="unten heller" if vz > 0 else "unten dunkler")
            if len(zc) >= min_kam:
                tr = triangulieren(zc, tc, w0_tri); tin = np.asarray(tc)[tr["innen"]] if tr else np.asarray(tc)
                st = float(np.std(tin)) if len(tin) else 0.0; k["t_streuung"] = round(st, 3)
                hz_a = np.asarray(hz_)
                k["gruppen"] = dict(strasse=int((hz_a < 15).sum()), erhoeht=int((hz_a >= 15).sum()))
                if tr and st >= T_STREU_MIN and tr["innen"].sum() >= min_kam and abs(tr["w"] - w0) <= 0.6:
                    k.update(belegt=True, z=round(tr["z"], 3), w=round(tr["w"], 3), sz=round(tr["sz"], 3), sw=round(tr["sw"], 3), rest_mad=round(tr["rest_mad"], 3),
                             n_innen=int(tr["innen"].sum()))
                    # Streuung ehrlich: Bootstrap ueber die Kameras (formale Kovarianz unterschaetzt korrelierte Kamerafamilien) + je Gruppe die Hoehe an der Ausgleichstiefe
                    zc_a, tc_a = np.asarray(zc)[tr["innen"]], np.asarray(tc)[tr["innen"]]; rng = np.random.default_rng(0); bz, bw = [], []
                    for _ in range(200):
                        ix = rng.integers(0, len(zc_a), len(zc_a)); tb = triangulieren(zc_a[ix], tc_a[ix], w0_tri)
                        if tb: bz.append(tb["z"]); bw.append(tb["w"])
                    if len(bz) >= 50: k.update(sz_boot=round(float(np.std(bz)), 3), sw_boot=round(float(np.std(bw)), 3))
                    zw_ = zc_a + tc_a * (w0_tri - tr["w"]); hz_in = np.asarray(hz_)[tr["innen"]]
                    for g_, m_ in (("strasse", hz_in < 15), ("erhoeht", hz_in >= 15)):
                        if m_.sum() >= 1: k["z_" + g_] = dict(median=round(float(np.median(zw_[m_])), 3), mad=round(float(1.4826 * np.median(np.abs(zw_[m_] - np.median(zw_[m_])))), 3), n=int(m_.sum()))
                else:
                    zz = np.asarray(zc); k.update(belegt=False, z=round(float(np.median(zz)), 3), w=w0, sz=round(float(1.4826 * np.median(np.abs(zz - np.median(zz)))), 3),
                                                  grund=("Blickhoehen streuen zu wenig (Tiefe nicht trennbar, tan-Streuung %.2f < %.2f)" % (st, T_STREU_MIN)) if st < T_STREU_MIN
                                                  else "Triangulation weicht > 0,6 m von der Konsensspitze ab oder < 3 Kameras nach Ausreissern")
            else: k.update(belegt=False, grund=f"nur {len(zc)} Kameras mit eigener Spitze (< {min_kam})")
            out.append(k)
            if len(out) >= 3 * n_max: break
    return zusammenfassen(out)


PHASEN = 3             # TOR132 09.12.2026: Konsens auf 3 Rasterphasen (z-Raster um 0, 1/3, 2/3 Zelle verschoben) - Kante muss in der Mehrheit wiederkehren (Register)


def phasen_vereinen(listen, dz_max=0.1, w_spanne=0.3, k_sigma=2):
    """TOR132 (09.12.2026): Kantenlisten DERSELBEN Wand aus PHASEN um Bruchteile einer Rasterzelle verschobenen z-Rastern zusammenfassen.
    Ursache-Klasse: Spitzensuche + Triangulation auf EINEM Raster; 1,2 cm anderer Rasterursprung (Wandkopf der Massliste) machte im Lauf kurz_20261209_121041
    die Sued-Rueckwand 37,39/-0,66 'eindeutig' (in der Nachbarphase tiefe_mehrdeutig bis -1,08) und verlor die Kante 37,80/-1,12 -> Ruecksprung 0,96 -> 0,66.
    Regeln (Schwellen = die von zusammenfassen: dz_max 0,1 = gleiche Kante, w_spanne 0,3 = Tiefe mehrdeutig):
      gleiche Kante = gleiches Vorzeichen, |dz| < max(dz_max, k_sigma x kleinere Bootstrap-Streuung sz_boot), |dw| <= 2 x w_spanne (weiter auseinander = zwei
      Kanten in gleicher Hoehe, z. B. Vorderkante + Rueckwand); naechste Paare zuerst (reihenfolgefrei),
      je Gruppe hoechstens eine Kante je Phase;
      Werte = Medoid der Mitglieder (naechstes am Median z/w - keine Phase ist Bezug, sonst haengt das Ergebnis wieder am Rasterursprung);
      Spanne der TRIANGULIERTEN Tiefen w aller Mitglieder > w_spanne -> tiefe_mehrdeutig; Nebenspitzen-Mehrdeutigkeit (zusammenfassen) nur, wenn die MEHRHEIT
      der Phasen sie hat (die Vereinigung aller w_bereich machte auch stabile Kanten wie Ost 38,07/-1,20 mehrdeutig);
      in nur der Minderheit der Phasen (2 x n_phasen <= Phasenzahl) -> phasen_instabil + tiefe_mehrdeutig (Tiefe unbewiesen), Grund sichtbar.
    Kanten ohne 'z' (unbelegt) kommen nur aus der ersten Liste. Minderheitskanten anderer Phasen fallen weg (gemeldet als Zaehler).
    -> Liste der Kanten (Felder wie kanten_aus_konsens + n_phasen, phasen_dz, phasen_dw)."""
    P = len(listen)
    alle = [(p, k) for p, L_ in enumerate(listen) for k in L_ if "z" in k]
    gid = list(range(len(alle))); gruppen = {i: {p: k} for i, (p, k) in enumerate(alle)}
    paare = []                                                   # naechste Paare zuerst (reihenfolgefrei), je Gruppe hoechstens eine Kante je Phase
    for i in range(len(alle)):
        for j in range(i + 1, len(alle)):
            (p, a_), (q, b_) = alle[i], alle[j]
            if p == q or a_["vorzeichen"] != b_["vorzeichen"] or abs(float(a_["w"]) - float(b_["w"])) > 2 * w_spanne: continue   # Ost 36,28: -0,15 und +1,52 = zwei Kanten
            dz = abs(float(a_["z"]) - float(b_["z"])); tol = max(dz_max, k_sigma * min(float(a_.get("sz_boot") or 0), float(b_.get("sz_boot") or 0)))
            if dz < tol: paare.append((dz, i, j))
    for dz, i, j in sorted(paare):
        gi, gj = gid[i], gid[j]
        if gi == gj or set(gruppen[gi]) & set(gruppen[gj]): continue
        gruppen[gi].update(gruppen.pop(gj))
        for x in range(len(gid)):
            if gid[x] == gj: gid[x] = gi
    gruppen = list(gruppen.values())
    out = [dict(k) for k in listen[0] if "z" not in k] if P else []
    for g in gruppen:
        n_ph = len(g); M_ = list(g.values())
        zs_ = [float(m["z"]) for m in M_]; wm_ = [float(m["w"]) for m in M_]; zmed, wmed = float(np.median(zs_)), float(np.median(wm_))
        bez = min(M_, key=lambda m: (abs(float(m["z"]) - zmed) + abs(float(m["w"]) - wmed), -int(m.get("n_kam", 0))))   # Medoid: kein Bezug auf Phase 0
        k = dict(bez); k.pop("tiefe_mehrdeutig", None); k.pop("grund_phasen", None)
        n_md = sum(1 for m in M_ if m.get("tiefe_mehrdeutig"))
        wb_ = [float(x) for m in M_ for x in (m.get("w_bereich") or [m["w"], m["w"]])] if 2 * n_md > n_ph else wm_
        k.update(n_phasen=n_ph, w_bereich=[min(wb_), max(wb_)], phasen_dz=round(max(zs_) - min(zs_), 3), phasen_dw=round(max(wm_) - min(wm_), 3))
        if 2 * n_ph <= P:
            if 0 not in g: continue
            k.update(phasen_instabil=True, tiefe_mehrdeutig=True, grund_phasen=f"nur in {n_ph} von {P} Rasterphasen - Spitze haengt am Rasterursprung, Tiefe unbewiesen")
        elif max(wm_) - min(wm_) > w_spanne:
            k.update(tiefe_mehrdeutig=True, tiefe_phasen_uneinig=True, grund_phasen=f"Tiefe ueber {n_ph} Rasterphasen {min(wm_):+.2f}..{max(wm_):+.2f} (> {w_spanne})")
        elif 2 * n_md > n_ph:
            k.update(tiefe_mehrdeutig=True, grund_phasen=f"in {n_md} von {n_ph} Rasterphasen Nebenspitzen {min(wb_):+.2f}..{max(wb_):+.2f} (zusammenfassen)")
        out.append(k)
    return out


def stuetze_eintragen(kanten, A, ws, zs, info, t_waag=T_STREU_MIN, spitze_min=SPITZE_MIN):
    """TOR132 (09.12.2026): RUECKPROJEKTION jeder Kante an ihrer triangulierten Lage (w, z) in die Kantenkarten (robust normiert, Vorzeichen) aller Kameras
    der Wand - rasterfrei bis auf die naechste Zelle, unabhaengig davon, in welcher Rasterphase die Spitze gefunden wurde.
      stuetze   = Median ueber alle Kameras von Vorzeichen x Karte (Kantenstaerke in Rausch-Sigma);
      waagrecht = dieselbe Groesse nur ueber WAAGRECHTE Blicke (|Blickneigung| <= t_waag = T_STREU_MIN: 1 m Tiefe verschiebt die Kante dort < 0,25 m, eine
                  Vorderkante sieht man also unabhaengig von der Tiefentriangulation); gesehen = Median >= spitze_min (SPITZE_MIN, wie jede Kameraspitze).
    Beleg Sued-Raehm 37,16 (Lauf kurz_20261209_121041): waagrecht 16 Kameras Median 0,7 (keine Kante; Leerlinie 36,9: 1,5), Schwelle 36,26: 12,8.
    A [kam, w, z] = Karten EINER Phase (zs); info wie kanten_aus_konsens."""
    for k in kanten:
        if "z" not in k or "w" not in k: continue
        iw = int(np.argmin(np.abs(ws - float(k["w"])))); iz = int(np.argmin(np.abs(zs - float(k["z"])))); vz = k["vorzeichen"]
        alle, waag = [], []
        for c, (n, D, mpp, cw, hz) in enumerate(info):
            v = A[c, iw, iz]
            if not np.isfinite(v): continue
            alle.append(vz * float(v))
            if abs((float(k["z"]) - hz) / (D - float(k["w"]))) <= t_waag: waag.append(vz * float(v))
        k["stuetze"] = round(float(np.median(alle)), 2) if alle else None
        k["waagrecht"] = dict(n=len(waag), median=round(float(np.median(waag)), 2) if waag else None, gesehen=bool(waag) and float(np.median(waag)) >= spitze_min)
    return kanten


def zusammenfassen(kanten, dz_max=0.1, jacc_min=0.5):
    """Spitzen DERSELBEN Kante zusammenfassen: gleiches Vorzeichen, |dz| < dz_max und dieselben Kameras (Jaccard >= jacc_min) - entlang der Sichtgeraden
    der Mehrheitsgruppe entstehen Nebenspitzen (zwei Blickhoehen-Familien kreuzen zwei echte Kanten). Behalten wird die Spitze mit den meisten Kameras;
    die Spanne der Tiefen steht als w_bereich im Ergebnis (> 0,3 m = Tiefe mehrdeutig, ehrlich gemeldet)."""
    ks = sorted(kanten, key=lambda q: -q["n_kam"]); out = []
    for k in ks:
        if "z" not in k: out.append(k); continue
        s_ = set(k["kameras"]); hit = None
        for q in out:
            if "z" not in q or q["vorzeichen"] != k["vorzeichen"] or abs(q["z"] - k["z"]) >= dz_max: continue
            s2 = set(q["kameras"]); j = len(s_ & s2) / max(1, len(s_ | s2))
            if j >= jacc_min: hit = q; break
        if hit is None:
            k["w_bereich"] = [k["w"], k["w"]]; out.append(k)
        else:
            hit["w_bereich"] = [min(hit["w_bereich"][0], k["w"]), max(hit["w_bereich"][1], k["w"])]; hit["nebenspitzen"] = hit.get("nebenspitzen", 0) + 1
    for k in out:
        if k.get("w_bereich") and k["w_bereich"][1] - k["w_bereich"][0] > 0.3: k["tiefe_mehrdeutig"] = True
    return out


CACHE_MB = float(os.environ.get("RCPARK_TRAUFBAND_CACHE_MB", "1500"))   # 10.12.2026 M2: Gradienten-Cache (gx/gy float32 je Bild, ~35 MB bei 2400 px) war bis 200 Bilder = 7,1 GB RAM-Spitze


class GradientCache:
    """Gradientenbilder je Kamera, LRU mit fester RAM-Grenze (Bytes der Felder). Nur Laufzeit: gradient_bild ist deterministisch, ein verdraengtes Bild
    wird neu gerechnet -> gleiches Ergebnis (Test tools/test_traufband_gpu.py). Vorher: dict bis > 200 Eintraege nach einer Wand, dann ganz geleert."""
    def __init__(self, grenze_mb=None):
        self.grenze_mb = CACHE_MB if grenze_mb is None else float(grenze_mb); self.d = OrderedDict(); self.bytes = 0; self.spitze = 0; self.neu = 0

    @staticmethod
    def _groesse(G): return 0 if G is None else int(getattr(G[0], "nbytes", 0) + getattr(G[1], "nbytes", 0))

    def holen(self, n, rechnen):
        if n in self.d: self.d.move_to_end(n); return self.d[n]
        G = rechnen(); self.neu += 1; b = self._groesse(G)
        while self.d and self.bytes + b > self.grenze_mb * 2 ** 20:
            _, alt = self.d.popitem(last=False); self.bytes -= self._groesse(alt)
        if b <= self.grenze_mb * 2 ** 20: self.d[n] = G; self.bytes += b; self.spitze = max(self.spitze, self.bytes)
        return G


def bild_pfad(bd, n):
    p = os.path.join(bd, n)
    if os.path.exists(p): return p
    try:
        import kantenstufe as KS
        f = KS.bild_finden(bd, os.path.splitext(n)[0]); return os.path.join(bd, f) if f else None
    except Exception: return None


def wand_kanten(W, K, bd, ws, zs, ub=None, max_kam=80, max_px=2400, G_cache=None, dev=None, band="Traufband"):
    """Waagrechte Fotokanten EINER Wand-/Hypothesenlinie W (dict o, d, n, L, seite) im Raster ws x zs: Kamerawahl, Karte je Kamera und Rasterphase,
    Konsens + Triangulation, Stuetze waagrechter Blicke. 11.12.2026 aus main() herausgezogen (gleiches Ergebnis), damit tools/vorbau_raehm_kanten.py
    dieselbe Messung auf die Frontlinie eines Vorbaus legt. -> wd dict(seite, o, d, n, L, kameras, kanten, phasen_instabil, kamera_liste) bzw. mit 'fotoauftrag'."""
    G_cache = G_cache if G_cache is not None else GradientCache()
    kand = sorted(kamera_wahl(K, W, float(zs.mean())), key=lambda q: q[2])[:max_kam]
    # TOR132: je Rasterphase eigene Karten (Phase 0 = altes Raster). 10.12.2026 M2: Kamera aussen, Phase innen (jedes Bild einmal je Wand laden/hochladen);
    # die Listen je Phase bleiben in Kamera-Reihenfolge -> Ergebnis gleich wie Phase aussen.
    zs_ph = [zs + ph * (zs[1] - zs[0]) / PHASEN for ph in range(PHASEN)]; karten_ph = [(zp, [], []) for zp in zs_ph]
    for n, D, mpp, cw, hz in kand:
        p = bild_pfad(bd, n)
        if not p: continue
        G = G_cache.holen(n, lambda: gradient_bild(p, max_px))
        if G is None: continue
        if dev is not None and isinstance(G[0], np.ndarray):
            import torch
            G = (torch.from_numpy(G[0]).to(dev), torch.from_numpy(G[1]).to(dev), G[2])
        for zs_p, karten, info in karten_ph:
            S = karte(K[n], G, W, ws, zs_p, u_ber=ub, dev=dev)
            Sn = robust_norm(S)
            if Sn is None: continue
            karten.append(Sn); info.append((n, D, mpp, cw, hz))
        del G
    zs_p, karten, info = karten_ph[0]
    wd = dict(seite=W["seite"], o=np.asarray(W["o"]).round(3).tolist(), d=np.asarray(W["d"]).round(4).tolist(), n=np.asarray(W["n"]).round(4).tolist(), L=round(W["L"], 2), kameras=len(karten), kanten=[])
    if len(karten) < MIN_KAM:
        wd["fotoauftrag"] = f"Wand {W['seite']}: nur {len(karten)} Kameras sehen das {band} (< {MIN_KAM}) - Fotos von vorn, verschiedene Hoehen (Strasse + erhoeht)"
        return wd
    listen = [kanten_aus_konsens(np.stack(kp), ws, zp, ip) for zp, kp, ip in karten_ph if len(kp) >= MIN_KAM]   # [kam, w, z] je Phase
    wd["kanten"] = phasen_vereinen(listen)
    wd["phasen_instabil"] = sum(1 for k in wd["kanten"] if k.get("phasen_instabil"))
    stuetze_eintragen(wd["kanten"], np.stack(karten), ws, zs_p, info)
    wd["kanten"].sort(key=lambda q: -q.get("z", q["z_raster"]))
    wd["kamera_liste"] = [dict(n=n, D=round(D, 1), mpp=round(mpp, 3), cos=round(cw, 2), hoehe=round(hz, 1)) for n, D, mpp, cw, hz in info]
    return wd


def main(argv=None):
    import pfade
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--seite", action="append", help="+x/-x/+y/-y (mehrfach); Standard alle")
    ap.add_argument("--kam"); ap.add_argument("--bilder"); ap.add_argument("--massliste"); ap.add_argument("--stl"); ap.add_argument("--aus")
    ap.add_argument("--z_unter", type=float, default=3.0, help="Band beginnt so weit unter dem Wandkopf (m)")
    ap.add_argument("--z_ueber", type=float, default=1.5, help="Band endet so weit ueber der hoechsten Traufecke (m)")
    ap.add_argument("--w_min", type=float, default=-1.2); ap.add_argument("--w_max", type=float, default=1.6)
    ap.add_argument("--max_kam", type=int, default=80); ap.add_argument("--max_px", type=int, default=2400)
    ap.add_argument("--u_bereich", default=None, help="a,b: nur dieses Stueck der Wand (Anteil der Laenge, Standard RAND..1-RAND) - Neigung einer Kante aus zwei Teilstuecken")
    a = ap.parse_args(argv); ub = tuple(float(x) for x in a.u_bereich.split(",")) if a.u_bereich else None
    t0 = time.time(); od = os.path.dirname(os.path.abspath(a.objekt)); name = os.path.basename(od)
    kd = os.path.join(pfade.daten_dir(name), "kanten")
    K = lade_kam(a.kam or os.path.join(kd, "kam.json")); bd = a.bilder or os.path.join(kd, "zusatz", "bilder")
    T = json.load(open(a.massliste or os.path.join(od, "audit", "turm_massliste.json")))
    zk = float(T["wandkopf"]["z"]); ztr = max(p[2] for p in T["dach"]["traufecken"])
    zs = np.round(np.arange(zk - a.z_unter, ztr + a.z_ueber + 1e-9, 0.025), 4); ws = np.round(np.arange(a.w_min, a.w_max + 1e-9, 0.05), 4)
    erg = dict(werkzeug="traufband_kanten.py", zeit=time.strftime("%Y-%m-%d %H:%M"), objekt=name, massliste=T.get("zeit"), wandkopf_modell=zk,
               traufecken_modell=T["dach"]["traufecken"], schwellen=dict(MIN_KAM=MIN_KAM, SPITZE_MIN=SPITZE_MIN, T_STREU_MIN=T_STREU_MIN, MPP_MAX=MPP_MAX, COS_MIN=COS_MIN, RAND=RAND),
               raster=dict(z=[float(zs[0]), float(zs[-1]), 0.025], w=[float(ws[0]), float(ws[-1]), 0.05]), u_bereich=list(ub) if ub else [RAND, 1 - RAND], phasen=PHASEN, waende=[])
    G_cache = GradientCache(); dev = geraet()
    print(f"karte(): {'GPU ' + str(dev) if dev is not None else 'CPU'}; Gradienten-Cache <= {G_cache.grenze_mb:.0f} MB", flush=True)
    for W in waende_aus_ecken(T["ecken"]):
        if a.seite and W["seite"] not in a.seite: continue
        wd = wand_kanten(W, K, bd, ws, zs, ub=ub, max_kam=a.max_kam, max_px=a.max_px, G_cache=G_cache, dev=dev)
        if wd.get("fotoauftrag"):
            erg["waende"].append(wd); continue
        if a.stl:
            try:
                wz, mk = modell_kanten(a.stl, W, zs[::2]); wd["modell_kanten"] = mk
                for k in wd["kanten"]:
                    if not mk or "z" not in k: continue
                    b = min(mk, key=lambda q: abs(q["z"] - k["z"]) + abs(max(q["w_unten"], q["w_oben"]) - k["w"]))   # Modellkante = aeussere Ecke des Sprungs
                    k["modell"] = dict(z=b["z"], dz=round(b["z"] - k["z"], 3), w=max(b["w_unten"], b["w_oben"]), dw=round(max(b["w_unten"], b["w_oben"]) - k["w"], 3),
                                      w_unten=b["w_unten"], w_oben=b["w_oben"])
            except Exception as e: wd["modell_fehler"] = repr(e)
        erg["waende"].append(wd)
        print(f"WAND {W['seite']}: {wd['kameras']} Kameras, Kanten:")
        for k in wd["kanten"]:
            print("   z %.2f w %+.2f %s %s n %d %s %s%s" % (k.get("z", k["z_raster"]), k.get("w", k["w_raster"]), ("+-%.2f/%.2f boot %.2f/%.2f" % (k.get("sz", 0), k.get("sw", 0), k.get("sz_boot", -1), k.get("sw_boot", -1))) if k.get("belegt") else "",
                                                   k["art"], k["n_kam"], k.get("gruppen", ""), ("BELEGT" + (" (Tiefe mehrdeutig %+.2f..%+.2f)" % tuple(k["w_bereich"]) if k.get("tiefe_mehrdeutig") else "")) if k.get("belegt") else ("unbelegt: " + k.get("grund", "")),
                                                   (" | Modell z %.2f w %+.2f (dz %+.2f dw %+.2f)" % (k["modell"]["z"], k["modell"]["w"], k["modell"]["dz"], k["modell"]["dw"])) if k.get("modell") else ""))
    print(f"karte(): Wege {dict(sorted(ZAEHLER.items()))}; Gradienten-Cache Spitze {G_cache.spitze / 2 ** 20:.0f} MB, {G_cache.neu} Bilder gerechnet", flush=True)
    erg["sek"] = round(time.time() - t0, 1)
    aus = a.aus or os.path.join(od, "audit", "traufband_kanten.json")
    json.dump(erg, open(aus, "w"), indent=1, ensure_ascii=False); print("->", aus, erg["sek"], "s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

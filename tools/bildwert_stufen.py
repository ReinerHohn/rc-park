#!/usr/bin/env python3
"""bildwert_stufen.py - WERT JE BILD als Grenznutzen fuer die DICHTE Wolke + Stufe 1 (Sweet Spot) / Stufe 2 (Rest).   (Nutzeridee 24.11.2026)
Nutzer: "Beim Kaufhaus 60 Bilder und ein geiles Bild, beim Schwabentor 600 - viele nutzlos. Bilder nach Wert bewerten; die wenig bringen, hoechstens in eine
zweite Genauigkeitsstufe. Sweet Spot: nur die gewinnbringendsten in die erste Stufe."

Abgrenzung zu den alten Werkzeugen (nicht doppelt): tools/bildwert.py (06.11., SPEC_S7) bewertet NEUE Kandidatenbilder gegen die Luecken eines Modells (Embree,
Bedarfskarte) - kein Rang der VORHANDENEN SfM-Bilder fuer PatchMatch. tools/foto_wichtigkeit.py (07.11.) zaehlt nur Spurpunkte (>= 3 Bilder), ohne Aufloesung,
Blickwinkel, Schaerfe, Triangulationswinkel und ohne Schicht-/Seitenschutz. Register BM/BN (02.11., Martinstor): Foto-Teilmengen (11/16 von 27) VERLOREN Tuermchen,
Zinnen, Helm (obere Schichten) -> hier ist die Mindestabdeckung JE HOEHENSCHICHT UND SEITE Teil der Stufe-1-Regel (nicht nur global), und die Nullprobe
(gleich grosse Zufallsauswahl) ist Pflicht. BS6: Greedy-Auswahl bisher nur fuer Messschleifen erlaubt - deshalb hier nur OPTION (dicht_bildwahl --stufe1).

VERFAHREN (alle Schwellen unten, ANNAHME wo ohne Quelle):
  1. Objektkern = Zylinder um die Lotachse wie tools/dicht_bildwahl.py (objektkern(): Mitte = Median der Spurpunkte >= 5, Radius = --kern-Perzentil).
  2. Oberflaeche in ZELLE_M-Zellen (0,25 m) aus der dichten Wolke (--wolke, .npy/.ply im Rahmen des --sparse-Modells) oder aus den SfM-Punkten; Normale je Zelle (PCA).
     Gruppe je Zelle = Seite (Normale waagerecht; Namen NUR aus objekt.json seiten_konvention, wenn --objekt und der Rahmen der Modellrahmen ist; sonst
     Richtung R1..R4) bzw. "Dach" (|n.Lot| > DACH_COS) x Hoehenschicht (N_SCHICHT gleich hohe Baender ueber p1..p99 der Zellhoehen; oberste = Dach/Laterne/Helm).
  3. Sicht je Bild: dichte Wolke -> Z-Puffer (lange Seite SICHT_PX, Verdeckung tol max(SICHT_TOL_M, 1,5 % Tiefe)), Zelle gesehen ab MIN_PKT sichtbaren Punkten;
     SfM-Modus -> Spuren (Zelle gesehen ab MIN_PKT eigener Spurpunkte).
  4. Gute Beobachtung (Bild, Zelle): Aufloesung am Objekt gsd = Tiefe / f(bei --max_px) <= GSD_MAX, Blickwinkel zur Normalen <= WINKEL_MAX, Bild scharf
     (Laplace-Varianz auf 1000 px >= SCHARF_MIN x Median seiner Gruppe: Videoclip bzw. Fotos). Gewicht q = min(1, GSD_GUT/gsd).
  5. GUT GESEHENE ZELLE = >= N_ZIEL gute Beobachtungen UND groesster Winkel zwischen zwei Blickstrahlen >= TRI_MIN (Basis/Triangulation; tiefe_lokal 15.11.:
     Fotos vom selben Fleck < 3 Grad = 73 % Loecher).
  6. Greedy (lazy, CELF) auf Phi = Summe_Zellen min(Summe q, N_ZIEL)/N_ZIEL * (0,5 + 0,5 min(1, Spreizung/TRI_MIN)): jeweils das Bild mit dem groessten
     Zugewinn. Der Mengenteil ist submodular, der Spreizungsteil nicht streng (zweites Bild ist erst Basis) -> CELF ist hier eine Heuristik (ANNAHME, gemessen).
  7. Stufe 1 = kleinste Greedy-Vorsilbe mit Knie (Kneedle auf der Kurve "gut gesehene Zellen") UND >= ZIEL x Vollmenge global; danach AUFFUELLEN, bis jede
     Gruppe (Seite x Schicht mit >= MIN_GRUPPE gut gesehenen Zellen in der Vollmenge) >= ZIEL_GRUPPE x ihres Vollwerts hat (Lehre BM/BN: obere Schichten).
     Stufe 2 = Rest in Greedy-Reihenfolge.
  8. NULLPROBE: N_ZUFALL gleich grosse Zufallsauswahlen + gleichmaessige Auswahl (jedes k-te Bild nach Name) - Wert bringt nur etwas, wenn Stufe 1 klar besser.
Ausgabe (--aus DIR): bildwert_stufen.json (Rang, Wert, Stufe, Kurve, Gruppen, Nullprobe), stufe1.txt, stufe2.txt, bildwert_kurve.jpg, bildwert_karte.jpg (Abdeckung
je Seite: Vollmenge | Stufe 1 | Zufall; Farbe = gute Beobachtungen, gruen = gut gesehen).
  --vergleich A B  (zwei Wolken .npy/.ply): Punkte je Gruppe + Anteil der Zellen von A, die B belegt (>= MIN_PKT) -> Punktdichte je Wand Stufe 1 vs. alle.
  /media/oem/scan/venv-colmap/bin/python -I tools/bildwert_stufen.py --sparse DICHT/sparse --wolke punkte.npy --objekt objekt.json --bilder DICHT/images --nur fusion.cfg --aus DIR
"""
import os, sys, re, json, math, time, heapq, argparse
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
ZELLE_M = 0.25; MIN_PKT = 3; SICHT_PX = 480; SICHT_TOL_M = 0.3; MAX_PX = 1600
GSD_MAX = 0.04          # ANNAHME: 4 cm/px - PatchMatch-Fenster 11 px ~ 0,44 m, gerade noch eine 0,25-m-Zelle
GSD_GUT = 0.015         # ANNAHME: ab 1,5 cm/px volles Gewicht (Druckmindestmass 0,8 mm x 87 = 7 cm = ~5 px)
WINKEL_MAX = 70.0       # wie tools/bildwert.py einfall_max_deg (Spec 2)
SCHARF_MIN = 0.35       # ANNAHME: Laplace-Varianz < 35 % des Gruppenmedians = verwackelt
N_ZIEL = 3              # wie foto_wichtigkeit/bildwert: Zelle braucht >= 3 Bilder
TRI_MIN = 5.0           # ANNAHME (tiefe_lokal 15.11.: Stereo 4-35 Grad, < 3 Grad = 73 % Loecher)
DACH_COS = 0.7; N_SCHICHT = 4; MIN_GRUPPE = 20
ZIEL = 0.95; ZIEL_GRUPPE = 0.90   # ANNAHME: Auftrag "Formsitz/Abdeckung >= 95 % der Vollmenge"; je Gruppe 90 % (kleine Gruppen streuen)
N_ZUFALL = 20; KD = 8
KERN_REF_M = 11.0       # ANNAHME (nur SfM-Rahmen ohne Massstab): Kernradius (80. Perzentil waagerecht); Schwabentor 1122 im Modellrahmen gemessen 11,2 m (24.11.)


# ------------------------------------------------------------------ Objektkern (gleiche Regel wie dicht_bildwahl, dort aufgerufen)
def objektkern(r, kern=80.0):
    """pycolmap.Reconstruction -> (mitte, lot, radius, ids, XYZ, hor) : Zylinder um die Lotachse durch den Median der Spurpunkte >= 5 (Regeln siehe dicht_bildwahl)."""
    P = np.array([p.xyz for p in r.points3D.values() if p.track.length() >= 5]); mitte = np.median(P, 0)
    Cc = np.array([np.asarray(r.images[i].projection_center()) for i in r.reg_image_ids()]); cmed = np.median(Cc, 0); dk = np.linalg.norm(Cc - cmed, axis=1); kk = dk <= np.percentile(dk, 70)
    up = np.linalg.svd(Cc[kk] - Cc[kk].mean(0))[2][2]
    Xa = np.array([np.asarray(r.images[i].cam_from_world().rotation.matrix())[0] for i in r.reg_image_ids()]); inl = np.ones(len(Xa), bool)
    for _ in range(5):
        ub = np.linalg.svd(Xa[inl], full_matrices=False)[2][2]; inl = np.abs(Xa @ ub) < np.sin(np.radians(15))
        if inl.sum() < 8: break
    if inl.sum() >= 8 and inl.mean() >= 0.5 and np.degrees(np.arccos(min(1.0, abs(float(up @ ub))))) > 15:
        print(f"ACHTUNG LOT (Bildwahl): Kameraebene und Kamerablick widersprechen sich um {np.degrees(np.arccos(min(1.0, abs(float(up @ ub))))):.0f} Grad - es gilt das Lot aus dem Kamerablick"); up = ub
    # Lot nach OBEN: Kameras stehen meist unter der Objektmitte (Strasse)
    if np.median((Cc - mitte) @ up) > 0: up = -up
    hor = lambda X: np.linalg.norm((X - mitte) - np.outer((X - mitte) @ up, up), axis=1)
    rk = float(np.percentile(hor(P), kern)); return mitte, up, rk, hor


# ------------------------------------------------------------------ Kameras / Bilder
def kameras(r, namen=None):
    out = []
    for iid in r.reg_image_ids():
        im = r.images[iid]
        if namen is not None and im.name not in namen: continue
        c = r.cameras[im.camera_id]; p = np.asarray(c.params, float); m = str(c.model).split(".")[-1]
        f = float(p[0]) if m in ("SIMPLE_PINHOLE", "SIMPLE_RADIAL", "RADIAL", "SIMPLE_RADIAL_FISHEYE") else float(np.sqrt(p[0] * p[1]))
        cx, cy = (float(p[1]), float(p[2])) if m.startswith("SIMPLE") or m == "RADIAL" else (float(p[2]), float(p[3]))
        R = np.asarray(im.cam_from_world().rotation.matrix(), float); t = np.asarray(im.cam_from_world().translation, float)
        out.append(dict(id=iid, name=im.name, R=R, t=t, C=-R.T @ t, f=f, cx=cx, cy=cy, W=int(c.width), H=int(c.height)))
    return out


def schaerfe(bilder_dir, namen):
    """Laplace-Varianz je Bild (Graustufen, lange Seite 1000 px), relativ zum Median seiner Gruppe (Videoclip '<clip>__vf_NNN' bzw. 'foto'). Fehlt das Bild: 1.0."""
    import cv2
    roh = {}
    for n in namen:
        p = os.path.join(bilder_dir, n) if bilder_dir else ""
        g = cv2.imread(p, cv2.IMREAD_GRAYSCALE) if p and os.path.isfile(p) else None
        if g is None: continue
        s = 1000.0 / max(g.shape); g = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else g
        roh[n] = float(cv2.Laplacian(g, cv2.CV_32F).var())
    gruppe = lambda n: (re.match(r"(.+)__vf_\d+", n).group(1) if re.match(r"(.+)__vf_\d+", n) else "foto")
    med = {}
    for n, v in roh.items(): med.setdefault(gruppe(n), []).append(v)
    med = {k: float(np.median(v)) for k, v in med.items()}
    return {n: (roh[n] / max(med[gruppe(n)], 1e-9) if n in roh else 1.0) for n in namen}, len(roh)


# ------------------------------------------------------------------ Wolke / Zellen
def wolke_laden(p, max_n=None, saat=0):
    if p.endswith(".npy"): X = np.load(p, mmap_mode="r")
    else:
        sys.path.insert(0, HIER); import teilfusion as TF; A = TF.ply_lesen(p); X = np.stack([A["x"], A["y"], A["z"]], 1)
    return np.asarray(X, np.float64)


def basis(up):
    a = np.array([1.0, 0, 0]) if abs(up[0]) < 0.9 else np.array([0, 1.0, 0]); e1 = a - (a @ up) * up; e1 /= np.linalg.norm(e1); e2 = np.cross(up, e1); return np.stack([e1, e2, up])


def zellen(P, mitte, B, zelle=ZELLE_M, min_pkt=MIN_PKT):
    """Punkte (im Kern) -> dict(z=Zellindex je Punkt (-1 = zu duenn), X=Mitte, N=Normale (nach aussen bzw. oben), n=Punkte, h=Hoehe ueber mitte)."""
    L = (P - mitte) @ B.T; g = np.floor(L / zelle).astype(np.int64); g -= g.min(0)
    key = (g[:, 0] * (g[:, 1].max() + 1) + g[:, 1]) * (g[:, 2].max() + 1) + g[:, 2]
    u, inv, cnt = np.unique(key, return_inverse=True, return_counts=True); ok = cnt >= min_pkt; neu = -np.ones(len(u), np.int64); neu[ok] = np.arange(ok.sum()); zi = neu[inv]
    m = zi >= 0; Z = int(ok.sum()); w = np.bincount(zi[m], minlength=Z).astype(float)
    S = np.stack([np.bincount(zi[m], weights=L[m, k], minlength=Z) for k in range(3)], 1); M = S / w[:, None]
    C = np.zeros((Z, 3, 3))
    for a in range(3):
        for b in range(a, 3):
            C[:, a, b] = C[:, b, a] = np.bincount(zi[m], weights=L[m, a] * L[m, b], minlength=Z) / w - M[:, a] * M[:, b]
    ev, evec = np.linalg.eigh(C); N = evec[:, :, 0]                                      # kleinster Eigenwert = Normale (im Lot-Rahmen)
    rad = M[:, :2] / np.maximum(np.linalg.norm(M[:, :2], axis=1, keepdims=True), 1e-9)
    dach = np.abs(N[:, 2]) > DACH_COS; flip = np.where(dach, N[:, 2] < 0, (N[:, :2] * rad).sum(1) < 0); N[flip] *= -1
    return dict(z=zi, Xl=M, Nl=N, X=M @ B + mitte, N=N @ B, n=w.astype(np.int64), dach=dach)


def gruppen(Z, B, seiten=None):
    """Gruppe je Zelle: (Seite, Schicht). seiten = {'+x': 'Nord', ...} gilt nur im Modellrahmen (B = Einheitsbasis, Lot = z)."""
    h = Z["Xl"][:, 2]; lo, hi = np.percentile(h, 1), np.percentile(h, 99); sch = np.clip(((h - lo) / max(hi - lo, 1e-6) * N_SCHICHT).astype(int), 0, N_SCHICHT - 1)
    Nw = Z["N"]; ax = np.where(np.abs(Nw[:, 0]) >= np.abs(Nw[:, 1]), np.where(Nw[:, 0] >= 0, 0, 1), np.where(Nw[:, 1] >= 0, 2, 3)) if seiten else None
    if seiten: namen = [seiten.get(k, k) for k in ("+x", "-x", "+y", "-y")]
    else:
        a = np.degrees(np.arctan2(Z["Nl"][:, 1], Z["Nl"][:, 0])) % 360; ax = ((a + 45) // 90).astype(int) % 4; namen = ["R1", "R2", "R3", "R4"]
    seite = np.array([namen[i] for i in ax], object); seite[Z["dach"]] = "Dach"
    grenzen = [round(float(lo + (hi - lo) * k / N_SCHICHT), 2) for k in range(N_SCHICHT + 1)]
    return seite, sch, grenzen


# ------------------------------------------------------------------ Beobachtungen
def beobachtungen_wolke(cams, P, zi, Z, scharf, max_px=MAX_PX):
    """Z-Puffer je Bild -> je Bild (Zellen, q) der GUTEN Beobachtungen (Schwellen oben)."""
    out = []; m = zi >= 0; P = P[m].astype(np.float32); zi = zi[m]
    for c in cams:
        s = SICHT_PX / max(c["W"], c["H"]); W, H = max(8, int(c["W"] * s)), max(8, int(c["H"] * s))
        Xc = P @ c["R"].T.astype(np.float32) + c["t"].astype(np.float32); z = Xc[:, 2]
        with np.errstate(divide="ignore", invalid="ignore"): u = (c["f"] * Xc[:, 0] / z + c["cx"]) * s; v = (c["f"] * Xc[:, 1] / z + c["cy"]) * s
        ok = (z > 0.5) & (u >= 0) & (u < W) & (v >= 0) & (v < H); idx = np.nonzero(ok)[0]
        if not len(idx): out.append((np.zeros(0, np.int64), np.zeros(0, np.float32))); continue
        pix = v[idx].astype(np.int64) * W + u[idx].astype(np.int64); zz = z[idx]
        D = np.full(W * H, np.inf, np.float32); np.minimum.at(D, pix, zz)
        sicht = zz <= D[pix] + np.maximum(SICHT_TOL_M, 0.015 * zz)
        zc, cnt = np.unique(zi[idx[sicht]], return_counts=True); zc = zc[cnt >= MIN_PKT]
        out.append(_guete(c, zc, Z, scharf, max_px))
    return out


def beobachtungen_spur(r, cams, pid2zelle, Z, scharf, max_px=MAX_PX):
    out = []
    for c in cams:
        z = [pid2zelle.get(p.point3D_id, -1) for p in r.images[c["id"]].points2D if p.has_point3D()]
        z = np.asarray([x for x in z if x >= 0], np.int64)
        if not len(z): out.append((z, np.zeros(0, np.float32))); continue
        zc, cnt = np.unique(z, return_counts=True); out.append(_guete(c, zc[cnt >= MIN_PKT], Z, scharf, max_px))
    return out


def _guete(c, zc, Z, scharf, max_px):
    if not len(zc) or scharf.get(c["name"], 1.0) < SCHARF_MIN: return np.zeros(0, np.int64), np.zeros(0, np.float32)
    d = c["C"] - Z["X"][zc]; t = np.linalg.norm(d, axis=1); d /= t[:, None]
    f = c["f"] * min(1.0, max_px / max(c["W"], c["H"])); gsd = t / f; cw = np.abs((d * Z["N"][zc]).sum(1))
    ok = (gsd <= GSD_MAX) & (cw >= math.cos(math.radians(WINKEL_MAX)))
    return zc[ok], np.minimum(1.0, GSD_GUT / gsd[ok]).astype(np.float32)


# ------------------------------------------------------------------ Greedy
class Stand:
    def __init__(s, nz):
        s.nq = np.zeros(nz); s.ng = np.zeros(nz, np.int32); s.dirs = np.zeros((nz, KD, 3), np.float32); s.nd = np.zeros(nz, np.int32); s.spr = np.zeros(nz)

    def phi(s, nq, spr): return np.minimum(nq, N_ZIEL) / N_ZIEL * (0.5 + 0.5 * np.minimum(1.0, spr / TRI_MIN))

    def _neu(s, c, zc, q, X):
        d = c["C"] - X[zc]; d = (d / np.linalg.norm(d, axis=1, keepdims=True)).astype(np.float32)
        dots = np.einsum("mkj,mj->mk", s.dirs[zc], d); dots[np.arange(KD)[None, :] >= s.nd[zc][:, None]] = 1.0
        spr = np.maximum(s.spr[zc], np.degrees(np.arccos(np.clip(dots.min(1), -1, 1)))); return d, spr

    def gewinn(s, c, zc, q, X, maske=None):
        if not len(zc): return 0.0
        _, spr = s._neu(c, zc, q, X); g = s.phi(s.nq[zc] + q, spr) - s.phi(s.nq[zc], s.spr[zc])
        return float(g.sum() if maske is None else g[maske[zc]].sum())

    def add(s, c, zc, q, X):
        if not len(zc): return
        d, spr = s._neu(c, zc, q, X); s.spr[zc] = spr; s.nq[zc] += q; s.ng[zc] += 1
        k = s.nd[zc]; frei = k < KD; s.dirs[zc[frei], k[frei]] = d[frei]; s.nd[zc[frei]] += 1

    def gut(s): return (s.ng >= N_ZIEL) & (s.spr >= TRI_MIN)


def greedy(cams, obs, X, nz, start=(), maske=None, nur=None):
    """CELF ab Stand nach 'start'; liefert (Stand, Reihenfolge, Gewinne, Kurve gut gesehener Zellen)."""
    S = Stand(nz); folge, gew, kurve = [], [], []
    for i in start: gew.append(S.gewinn(cams[i], *obs[i], X)); S.add(cams[i], *obs[i], X); folge.append(i); kurve.append(int(S.gut().sum()))
    kand = [i for i in (range(len(cams)) if nur is None else nur) if i not in set(start)]
    heap = [(-S.gewinn(cams[i], *obs[i], X, maske), i) for i in kand]; heapq.heapify(heap)
    while heap:
        g0, i = heapq.heappop(heap); g = S.gewinn(cams[i], *obs[i], X, maske)
        if heap and g < -heap[0][0] - 1e-9: heapq.heappush(heap, (-g, i)); continue
        S.add(cams[i], *obs[i], X); folge.append(i); gew.append(g); kurve.append(int(S.gut().sum()))
    return S, folge, gew, kurve


def knie(kurve):
    y = np.asarray(kurve, float); n = len(y)
    if n < 3 or y[-1] <= 0: return n
    x = np.arange(1, n + 1) / n; yn = y / y[-1]; return int(np.argmax(yn - x)) + 1


def gruppen_gut(gut, seite, sch, schl):
    return {k: int((gut & (seite == k[0]) & (sch == k[1])).sum()) for k in schl}


def stufen(cams, obs, X, seite, sch, ziel=ZIEL, ziel_gruppe=ZIEL_GRUPPE):
    nz = len(X); n = len(cams)
    Sall = Stand(nz)
    for i in range(n): Sall.add(cams[i], *obs[i], X)
    gut_all = Sall.gut(); schl = sorted(set(zip(seite.tolist(), sch.tolist())))
    g_all = gruppen_gut(gut_all, seite, sch, schl)
    _, folge1, gew1, kurve1 = greedy(cams, obs, X, nz)
    kk = knie(kurve1); kz = next((k + 1 for k, v in enumerate(kurve1) if v >= ziel * gut_all.sum()), n); k0 = max(kk, kz)
    start = list(folge1[:k0]); S = Stand(nz)
    for i in start: S.add(cams[i], *obs[i], X)
    gross = [k for k in schl if g_all[k] >= MIN_GRUPPE]; aufgefuellt = []
    while True:
        gg = gruppen_gut(S.gut(), seite, sch, gross); fehl = [k for k in gross if gg[k] < ziel_gruppe * g_all[k]]
        if not fehl: break
        maske = np.zeros(nz, bool)
        for k in fehl: maske |= (seite == k[0]) & (sch == k[1]) & gut_all
        rest = [i for i in range(n) if i not in set(start)]; g = [S.gewinn(cams[i], *obs[i], X, maske) for i in rest]
        if not rest or max(g) <= 1e-9: break
        j = rest[int(np.argmax(g))]; S.add(cams[j], *obs[j], X); start.append(j); aufgefuellt.append(j)
    k1 = len(start); Sfin, folge, gew, kurve = greedy(cams, obs, X, nz, start=start)
    return dict(folge=folge, gewinn=gew, kurve=kurve, kurve_rein=kurve1, knie=kk, k_ziel=kz, k1=k1, aufgefuellt=aufgefuellt, gut_all=gut_all, g_all=g_all, schl=schl,
                stand1=S, nz=nz)


def menge_bewerten(cams, obs, X, wahl, seite, sch, schl):
    S = Stand(len(X))
    for i in wahl: S.add(cams[i], *obs[i], X)
    g = S.gut(); return S, int(g.sum()), gruppen_gut(g, seite, sch, schl)


# ------------------------------------------------------------------ Bilder
def kurvenbild(pfad, E, n_alle):
    import cv2
    W, H, R = 1100, 520, 70; img = np.full((H, W, 3), 255, np.uint8); y = np.asarray(E["kurve"], float); ym = max(1.0, y.max())
    X_ = lambda k: int(R + (W - 2 * R) * k / max(1, len(y))); Y_ = lambda v: int(H - R - (H - 2 * R) * v / ym)
    cv2.line(img, (R, H - R), (W - R, H - R), (0, 0, 0), 1); cv2.line(img, (R, H - R), (R, R), (0, 0, 0), 1)
    for nz, farbe in ((E.get("zufall_kurve"), (160, 160, 160)), (E["kurve"], (200, 90, 20))):
        if nz is None: continue
        pts = np.array([[X_(k + 1), Y_(v)] for k, v in enumerate(nz)], np.int32); cv2.polylines(img, [pts], False, farbe, 2, cv2.LINE_AA)
    for k, txt, f in ((E["k1"], f"Stufe 1: {E['k1']} Bilder", (0, 140, 0)), (E["knie"], f"Knie {E['knie']}", (0, 0, 200))):
        cv2.line(img, (X_(k), R), (X_(k), H - R), f, 1); cv2.putText(img, txt, (X_(k) + 5, R + 20 + (25 if f == (0, 0, 200) else 0)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, f, 2)
    cv2.line(img, (R, Y_(ZIEL * y[-1])), (W - R, Y_(ZIEL * y[-1])), (0, 140, 0), 1)
    cv2.putText(img, f"gut gesehene Zellen ({ZELLE_M} m) gegen Bildzahl (Greedy), grau = Zufallsfolge; alle {n_alle} Bilder: {int(y[-1])}", (R, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 1)
    cv2.putText(img, "0", (R - 15, H - R + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1); cv2.putText(img, str(len(y)), (W - R - 20, H - R + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
    cv2.putText(img, str(int(ym)), (5, R + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1); cv2.imwrite(pfad, img)


def kartenbild(pfad, Z, seite, staende, titel):
    """Je Seite eine Abwicklung (waagerecht entlang der Wand, senkrecht Hoehe); Spalten = staende (Vollmenge, Stufe 1, Zufall). Farbe: rot 0 .. gelb .. gruen = gut gesehen."""
    import cv2
    seiten = [s for s in dict.fromkeys(seite.tolist()) if (seite == s).sum() >= 20]; px = 4; bl = []
    for s in sorted(seiten):
        m = seite == s; Xl = Z["Xl"][m]
        if s == "Dach": a, b = Xl[:, 0], Xl[:, 1]
        else:
            nn = Z["Nl"][m][:, :2].mean(0); nn /= max(np.linalg.norm(nn), 1e-9); tang = np.array([-nn[1], nn[0]]); a, b = Xl[:, :2] @ tang, Xl[:, 2]
        ia = ((a - a.min()) / ZELLE_M).astype(int); ib = ((b.max() - b) / ZELLE_M).astype(int); w, h = ia.max() + 1, ib.max() + 1
        if w * h > 4e6: continue
        reihe = []
        for st in staende:
            im = np.full((h, w, 3), 40, np.uint8); ng = st.ng[m]; gut = st.gut()[m]
            col = np.where(gut[:, None], [40, 200, 40], np.where((ng >= 1)[:, None], [0, 200, 255], [40, 40, 230]))
            col = np.where(((ng >= N_ZIEL) & ~gut)[:, None], [0, 140, 255], col); im[ib, ia] = col.astype(np.uint8)
            im = cv2.resize(im, (w * px, h * px), interpolation=cv2.INTER_NEAREST); reihe.append(im)
        hh = max(r.shape[0] for r in reihe); reihe = [cv2.copyMakeBorder(r, 30, hh - r.shape[0] + 6, 4, 4, cv2.BORDER_CONSTANT, value=(255, 255, 255)) for r in reihe]
        for r_, t in zip(reihe, titel): cv2.putText(r_, f"{s}: {t}", (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 1)
        bl.append(np.hstack(reihe))
    if not bl: return
    Wm = max(b.shape[1] for b in bl); bl = [cv2.copyMakeBorder(b, 0, 0, 0, Wm - b.shape[1], cv2.BORDER_CONSTANT, value=(255, 255, 255)) for b in bl]
    out = np.vstack(bl); leg = np.full((40, out.shape[1], 3), 255, np.uint8)
    cv2.putText(leg, "gruen = gut gesehen (>=3 gute Bilder, Basis >= 5 Grad)  orange = >=3 ohne Basis  gelb = 1-2  rot = 0  (gute Beob.: gsd, Winkel, scharf)", (6, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
    out = np.vstack([leg, out]); s = min(1.0, 3000 / out.shape[1], 6000 / out.shape[0]); out = cv2.resize(out, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else out
    cv2.imwrite(pfad, out, [cv2.IMWRITE_JPEG_QUALITY, 88])


# ------------------------------------------------------------------ Haupt
def rechnen(r, cams, P=None, seiten=None, scharf=None, kern=80.0, modellrahmen=False, saat=0, max_pkt=3_000_000, kern_fest=None):
    """Kern, Zellen, Beobachtungen, Stufen, Nullprobe. P None = SfM-Modus (Spuren). kern_fest = (mitte, lot, radius) statt objektkern(r) (Test)."""
    if kern_fest is None: mitte, up, rk, hor = objektkern(r, kern)
    else:
        mitte, up, rk = (np.asarray(kern_fest[0], float), np.asarray(kern_fest[1], float), float(kern_fest[2]))
        hor = lambda X: np.linalg.norm((X - mitte) - np.outer((X - mitte) @ up, up), axis=1)
    if modellrahmen: up = np.array([0, 0, 1.0])
    B = basis(up); scharf = scharf or {}
    if P is None:
        ids = np.array(list(r.points3D.keys())); P_ = np.array([r.points3D[i].xyz for i in ids]); m = hor(P_) <= rk; Z = zellen(P_[m], mitte, B, min_pkt=MIN_PKT)
        pid2 = {int(p): int(z) for p, z in zip(ids[m], Z["z"]) if z >= 0}; obs = beobachtungen_spur(r, cams, pid2, Z, scharf); quelle = "sfm_spuren"
    else:
        m = hor(P) <= rk; Pk = P[m]
        if len(Pk) > max_pkt: Pk = Pk[np.random.default_rng(saat).choice(len(Pk), max_pkt, replace=False)]
        Z = zellen(Pk, mitte, B); obs = beobachtungen_wolke(cams, Pk, Z["z"], Z, scharf); quelle = "dichte_wolke"
    seite, sch, grenzen = gruppen(Z, B, seiten if modellrahmen else None)
    E = stufen(cams, obs, Z["X"], seite, sch); n = len(cams); k1 = E["k1"]
    rng = np.random.default_rng(saat); zuf = []
    for _ in range(N_ZUFALL):
        w = rng.choice(n, k1, replace=False); _, g, gg = menge_bewerten(cams, obs, Z["X"], w, seite, sch, E["schl"]); zuf.append((g, gg, w))
    perm = rng.permutation(n); Sz = Stand(len(Z["X"])); zk = []
    for i in perm: Sz.add(cams[i], *obs[i], Z["X"]); zk.append(int(Sz.gut().sum()))
    E["zufall_kurve"] = zk
    ordn = sorted(range(n), key=lambda i: cams[i]["name"]); gleich = [ordn[int(j)] for j in np.linspace(0, n - 1, k1).round().astype(int)]
    _, g_gl, gg_gl = menge_bewerten(cams, obs, Z["X"], gleich, seite, sch, E["schl"])
    _, g1, gg1 = menge_bewerten(cams, obs, Z["X"], E["folge"][:k1], seite, sch, E["schl"])
    return dict(E=E, Z=Z, seite=seite, sch=sch, grenzen=grenzen, obs=obs, zuf=zuf, gleich=(g_gl, gg_gl), stufe1=(g1, gg1), quelle=quelle, mitte=mitte, up=up, rk=rk, B=B)


def bericht(cams, A, aus, n_scharf=0, bild=True):
    E = A["E"]; n = len(cams); k1 = E["k1"]; ga = int(E["gut_all"].sum()); g1, gg1 = A["stufe1"]; zg = np.array([z[0] for z in A["zuf"]])
    def anteil(gg): return {f"{s}/{k}": round(gg[(s, k)] / max(1, E["g_all"][(s, k)]), 3) for (s, k) in E["schl"] if E["g_all"][(s, k)] >= MIN_GRUPPE}
    def min_gr(gg): v = list(anteil(gg).values()); return min(v) if v else None
    oben = N_SCHICHT - 1; ob = lambda gg: round(sum(v for (s, k), v in gg.items() if k == oben) / max(1, sum(v for (s, k), v in E["g_all"].items() if k == oben)), 3)
    dach = lambda gg: round(sum(v for (s, k), v in gg.items() if s == "Dach") / max(1, sum(v for (s, k), v in E["g_all"].items() if s == "Dach")), 3)
    zmin = [min_gr(z[1]) for z in A["zuf"]]
    stufe = {cams[i]["name"]: (1 if r < k1 else 2) for r, i in enumerate(E["folge"])}
    rang = [dict(rang=r + 1, name=cams[i]["name"], stufe=stufe[cams[i]["name"]], zugewinn=(None if E["gewinn"][r] is None else round(E["gewinn"][r], 2)),
                 zellen=int(len(A["obs"][i][0])), aufgefuellt=bool(i in E["aufgefuellt"])) for r, i in enumerate(E["folge"])]
    erg = dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), quelle=A["quelle"], bilder=n, zellen=int(len(A["Z"]["X"])), zelle_m=ZELLE_M, kern_radius=round(A["rk"], 2),
               schwellen=dict(GSD_MAX=GSD_MAX, GSD_GUT=GSD_GUT, WINKEL_MAX=WINKEL_MAX, SCHARF_MIN=SCHARF_MIN, N_ZIEL=N_ZIEL, TRI_MIN=TRI_MIN, ZIEL=ZIEL, ZIEL_GRUPPE=ZIEL_GRUPPE, MAX_PX=MAX_PX),
               schaerfe_gemessen=n_scharf, schichtgrenzen_m=A["grenzen"],
               gut_gesehen_alle=ga, stufe1=dict(bilder=k1, knie=E["knie"], k_ziel=E["k_ziel"], aufgefuellt=len(E["aufgefuellt"]), gut_gesehen=g1, anteil=round(g1 / max(1, ga), 3),
               anteil_min_gruppe=min_gr(gg1), anteil_oberste_schicht=ob(gg1), anteil_dach=dach(gg1), gruppen=anteil(gg1)),
               nullprobe=dict(zufall_n=len(zg), zufall_anteil_median=round(float(np.median(zg)) / max(1, ga), 3), zufall_anteil_max=round(float(zg.max()) / max(1, ga), 3),
                              zufall_min_gruppe_median=(round(float(np.median([z for z in zmin if z is not None])), 3) if any(z is not None for z in zmin) else None),
                              zufall_oberste_schicht_median=round(float(np.median([ob(z[1]) for z in A["zuf"]])), 3), zufall_dach_median=round(float(np.median([dach(z[1]) for z in A["zuf"]])), 3),
                              gleichmaessig_anteil=round(A["gleich"][0] / max(1, ga), 3), gleichmaessig_min_gruppe=min_gr(A["gleich"][1]),
                              bilder_zufall_fuer_ziel=next((k + 1 for k, v in enumerate(E["zufall_kurve"]) if v >= ZIEL * ga), n)),
               zeit_schaetzung=dict(patchmatch_s_je_bild=4.6, alle_min=round(n * 4.6 / 60, 1), stufe1_min=round(k1 * 4.6 / 60, 1), ersparnis_prozent=round(100 * (1 - k1 / max(1, n)), 1)),
               gruppen_alle={f"{s}/{k}": v for (s, k), v in E["g_all"].items()}, kurve=E["kurve"], rang=rang)
    os.makedirs(aus, exist_ok=True); json.dump(erg, open(os.path.join(aus, "bildwert_stufen.json"), "w"), indent=1, ensure_ascii=False)
    open(os.path.join(aus, "stufe1.txt"), "w").write("".join(r["name"] + "\n" for r in rang if r["stufe"] == 1))
    open(os.path.join(aus, "stufe2.txt"), "w").write("".join(r["name"] + "\n" for r in rang if r["stufe"] == 2))
    if bild:
        kurvenbild(os.path.join(aus, "bildwert_kurve.jpg"), E, n)
        zi = int(np.argsort([z[0] for z in A["zuf"]])[len(A["zuf"]) // 2]); Sz, _, _ = menge_bewerten(cams, A["obs"], A["Z"]["X"], A["zuf"][zi][2], A["seite"], A["sch"], E["schl"])
        Sa = Stand(len(A["Z"]["X"]))
        for i in range(n): Sa.add(cams[i], *A["obs"][i], A["Z"]["X"])
        kartenbild(os.path.join(aus, "bildwert_karte.jpg"), A["Z"], A["seite"], [Sa, E["stand1"], Sz], [f"alle {n} Bilder", f"Stufe 1 ({k1})", f"Zufall ({k1}, Median)"])
    s1 = erg["stufe1"]; nu = erg["nullprobe"]
    print(f"BILDWERT: {n} Bilder, {erg['zellen']} Zellen, gut gesehen alle {ga} | STUFE 1 = {k1} Bilder (Knie {E['knie']}, Ziel {E['k_ziel']}, +{len(E['aufgefuellt'])} Schicht/Seite): "
          f"{s1['anteil']:.1%} der Vollmenge, schwaechste Gruppe {s1['anteil_min_gruppe']}, oberste Schicht {s1['anteil_oberste_schicht']}, Dach {s1['anteil_dach']} | "
          f"ZUFALL {k1}: Median {nu['zufall_anteil_median']:.1%} (max {nu['zufall_anteil_max']:.1%}), schwaechste Gruppe {nu['zufall_min_gruppe_median']}, oberste Schicht {nu['zufall_oberste_schicht_median']}; "
          f"Zufall braucht {nu['bilder_zufall_fuer_ziel']} Bilder fuer {ZIEL:.0%}", flush=True)
    return erg


def vergleich(a, b, mitte_von, aus):
    """Zwei Wolken (gleicher Rahmen): Zellen von A (Kern aus --sparse) -> Punkte je Gruppe in A und B, Anteil der A-Zellen, die B belegt."""
    r, seiten = mitte_von; import pycolmap  # noqa
    mitte, up, rk, hor = objektkern(r); up = np.array([0, 0, 1.0]) if seiten else up; B = basis(up)
    PA = wolke_laden(a); PA = PA[hor(PA) <= rk]; PB = wolke_laden(b); PB = PB[hor(PB) <= rk]
    Z = zellen(PA, mitte, B); seite, sch, grenzen = gruppen(Z, B, seiten)
    LB = (PB - mitte) @ B.T; LA = (PA - mitte) @ B.T; lo = np.floor(LA.min(0) / ZELLE_M)
    def schluessel(L): g = (np.floor(L / ZELLE_M) - lo).astype(np.int64); return (g[:, 0] * 100003 + g[:, 1]) * 100003 + g[:, 2]
    kA = schluessel(LA); m = Z["z"] >= 0; zell_key = {}
    for k, z in zip(kA[m], Z["z"][m]): zell_key.setdefault(int(k), int(z))
    kB = schluessel(LB); u, c = np.unique(kB, return_counts=True); belegt = np.zeros(len(Z["X"]), np.int64)
    for k, n in zip(u, c):
        z = zell_key.get(int(k))
        if z is not None: belegt[z] = n
    out = {}
    for s in sorted(set(seite.tolist())):
        for k in range(N_SCHICHT):
            mm = (seite == s) & (sch == k)
            if mm.sum() < MIN_GRUPPE: continue
            out[f"{s}/{k}"] = dict(zellen=int(mm.sum()), punkte_a=int(Z["n"][mm].sum()), punkte_b=int(belegt[mm].sum()), belegt_b=round(float((belegt[mm] >= MIN_PKT).mean()), 3))
    ges = dict(punkte_a=int(len(PA)), punkte_b=int(len(PB)), zellen=int(len(Z["X"])), belegt_b=round(float((belegt >= MIN_PKT).mean()), 3))
    erg = dict(a=a, b=b, gesamt=ges, gruppen=out, schichtgrenzen_m=grenzen); os.makedirs(aus, exist_ok=True)
    json.dump(erg, open(os.path.join(aus, "bildwert_vergleich.json"), "w"), indent=1, ensure_ascii=False)
    print("VERGLEICH:", ges); [print(f"  {k}: Zellen {v['zellen']}, Punkte A {v['punkte_a']} B {v['punkte_b']}, B belegt {v['belegt_b']:.1%}") for k, v in out.items()]
    return erg


def ausrichten(r, pfad):
    """SfM-Modell in den Modellrahmen (Meter, z = Lot) bringen: messprotokoll/SFM-AUSRICHTUNG-*.json (X_sfm = s R X_modell + t, R als rvec oder R)."""
    import pycolmap, cv2
    T = json.load(open(pfad)); T = T.get("transformation", T); s = float(T["s"])
    R = np.asarray(T["R"], float) if "R" in T else cv2.Rodrigues(np.asarray(T["rvec"], float))[0]; t = np.asarray(T["t"], float)
    M = np.hstack([R.T / s, (-R.T @ t / s)[:, None]]); r.transform(pycolmap.Sim3d(M))
    Cz = np.array([np.asarray(r.images[i].projection_center())[2] for i in r.reg_image_ids()]); print(f"Ausrichtung {os.path.basename(pfad)}: Massstab 1/{s:.4f}, Kamerahoehe Median {np.median(Cz):.2f} m")
    return r


def massstab_setzen(r, meter_je_einheit=0.0, kern=80.0):
    """SfM-Rahmen ohne Massstab: Modell so skalieren, dass Meter-Schwellen gelten. meter_je_einheit > 0 = bekannt, sonst ANNAHME Kernradius = KERN_REF_M."""
    import pycolmap
    m = meter_je_einheit if meter_je_einheit > 0 else KERN_REF_M / objektkern(r, kern)[2]
    r.transform(pycolmap.Sim3d(np.hstack([np.eye(3) * m, np.zeros((3, 1))]))); print(f"Massstab: {m:.4g} m je SfM-Einheit ({'gegeben' if meter_je_einheit > 0 else f'ANNAHME Kernradius {KERN_REF_M} m'})")
    return m


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("--sparse", required=True); ap.add_argument("--wolke"); ap.add_argument("--objekt")
    ap.add_argument("--bilder", help="Bildordner fuer die Schaerfe (Laplace); fehlt er, zaehlt jedes Bild als scharf"); ap.add_argument("--nur", help="Datei mit Bildnamen (z. B. fusion.cfg)")
    ap.add_argument("--aus", required=True); ap.add_argument("--kern", type=float, default=80.0); ap.add_argument("--ohne-bild", action="store_true")
    ap.add_argument("--vergleich", nargs=2, metavar=("WOLKE_A", "WOLKE_B"))
    ap.add_argument("--in_modell", nargs=2, metavar=("PLY", "NPY"), help="mit --ausrichtung: Wolke aus dem SfM-Rahmen in den Modellrahmen umrechnen (.npy)")
    ap.add_argument("--ausrichtung", help="SFM-AUSRICHTUNG-*.json: --sparse liegt im SfM-Rahmen, --wolke im Modellrahmen (Meter) -> Kameras in den Modellrahmen")
    ap.add_argument("--meter_je_einheit", type=float, default=0.0, help="ohne Ausrichtung: Massstab des SfM-Rahmens (0 = ANNAHME Kernradius 10 m)"); a = ap.parse_args(argv)
    import pycolmap
    r = pycolmap.Reconstruction(a.sparse); seiten = None
    if a.ausrichtung: r = ausrichten(r, a.ausrichtung)
    elif not a.objekt: massstab_setzen(r, a.meter_je_einheit, a.kern)
    if a.objekt:
        sk = (json.load(open(a.objekt)).get("seiten_konvention") or {}); seiten = {k: v for k, v in sk.items() if k in ("+x", "-x", "+y", "-y")} or None
    if a.in_modell:                                     # fused.ply (SfM-Rahmen) -> .npy im Modellrahmen (nach --ausrichtung, die r schon umgerechnet hat)
        import cv2
        T = json.load(open(a.ausrichtung)); T = T.get("transformation", T); s_ = float(T["s"]); R_ = np.asarray(T["R"], float) if "R" in T else cv2.Rodrigues(np.asarray(T["rvec"], float))[0]
        X = wolke_laden(a.in_modell[0]); X = ((X - np.asarray(T["t"], float)) @ R_) / s_; np.save(a.in_modell[1], X); print(f"{len(X)} Punkte -> {a.in_modell[1]}"); return 0
    if a.vergleich: vergleich(a.vergleich[0], a.vergleich[1], (r, seiten), a.aus); return 0
    nur = None
    if a.nur: nur = set(l.strip() for l in open(a.nur) if l.strip() and not l.startswith("__") and not l.strip().startswith("#"))
    cams = kameras(r, nur)
    if len(cams) < 4: print(f"ABBRUCH: nur {len(cams)} Bilder"); return 1
    t0 = time.time(); sch_, n_s = schaerfe(a.bilder, [c["name"] for c in cams]) if a.bilder else ({}, 0)
    P = wolke_laden(a.wolke) if a.wolke else None
    A = rechnen(r, cams, P, seiten, sch_, a.kern, modellrahmen=bool(seiten and a.wolke))
    erg = bericht(cams, A, a.aus, n_s, bild=not a.ohne_bild); print(f"Zeit {time.time() - t0:.0f} s, Ausgabe {a.aus}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

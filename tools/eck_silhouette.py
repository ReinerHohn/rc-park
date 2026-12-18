#!/usr/bin/env python3
"""eck_silhouette.py - QUERSCHNITT EINER SENKRECHTEN GEBAEUDEECKE aus den FOTO-SILHOUETTEN (Tangenten gegen Himmel), gegen den Modellschnitt (18.12.2026, P0-C).

Anlass: Befund randzone-eckquader-1218 - Turmecke f00/f03 (Schwabentor NO) z 29-36: Modell-Aussenkante 20-35 cm im Himmel neben der Turmkante von
IMG_20261106_113205; Kantenparallaxe dort 'Fotos uneinig'. Frage: welche FORMKLASSE hat die Ecke (scharf / Flaeche(n) dazwischen / gerundet / Wand falsch /
Pose falsch)? Der Kanten-Sweep sieht Silhouetten schlecht (Umriss wandert mit dem Blick); eine Ecke vor Himmel ist aber je Foto eine TANGENTE im Grundriss.

Geometrie: je Kamera C und Hoehe z ist die Ecke Umriss, wenn der Extrempunkt des Modellschnitts (Winkel um C) nahe der Ecke P0 liegt (Seite sigma).
Auf der Geraden X(s) = P0 + s * p_sigma (p quer zur Blickrichtung, nach aussen) wird das ORIGINALFOTO abgetastet (Farbabstand zum Himmel, Lab);
s_foto = aeusserster Punkt, der nicht Himmel ist (Himmel gleichfoermig belegt, Kontrast Pflicht, sonst keine Beobachtung). s_modell = Schnittpunkt der
Modell-Tangente mit derselben Geraden. delta = s_modell - s_foto (> 0: Modell steht im Himmel). Je Foto ein Strahl C -> P0 + s_foto p = Halbebene;
Schnitt aller Halbebenen je Hoehenband = Foto-Huelle der Ecke (Gestalt NUR aus Fotokanten; Modell nur Vergleich, P0 nur Suchort).
Formklasse aus delta(Blickwinkel): scharfe Ecke an anderer Stelle -> delta = e . p_sigma (Kosinus im Blickwinkel, Kreuzpruefung Rest);
Flaeche/Rundung -> Rest gross bei Diagonalblick; Pose -> nur ein Foto weicht ab (Median/MAD ueber Fotos).

Eckpunkt je Hoehenband (eckpunkt): Schnitt aller Foto-Tangenten (robust) = triangulierte Lage der Ecke im Grundriss; Seitenreste zeigen Fase/Rundung.
Befund 18.12. (Schwabentor, Doku/projekt/kanten-messen/eckumriss_f00f03_1218.md): Ecke scharf, ueber dem Gesims (z ~28,8) Absatz 0,1-0,35 m je Wand.
Test: tools/test_eck_silhouette.py (synthetischer Turm, Nullkontrolle Modell = Wahrheit, Positivkontrolle Dosen, unruhiger Himmel = keine Beobachtung).

Aufruf: tools/py tools/eck_silhouette.py OBJEKT.json --stl STL --ecke X Y --z 17 36 [--dz 0.5] [--mpp_max 0.015] [--aus x.json] [--nur foto1,foto2]
        [--baender 23,28.4,29,34.8]
Exit 0 = Beobachtungen, 3 = zu wenig Fotos, 2 = Eingabefehler.
"""
import sys, os, json, math, argparse
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

MPP_MAX = 0.015     # m/px an der Ecke (Auftrag P0-C: nur Fotos <= 1,5 cm/px)
R_ECKE = 0.9        # Modell-Extrempunkt hoechstens so weit von P0 = die Ecke ist der Umriss (halbe Ortsteinlaenge + Vorsprung)
SUCH = (-0.8, 0.8)  # Abtastung um s_modell (m)
DS = 0.005
FERN_MIN = 0.1              # Himmel-Referenz beginnt mind. so weit ausserhalb des Modellumrisses (m); liegt die Fotokante weiter aussen, ist das
                            # Himmelfenster unruhig (Stein darin) -> verworfen, nie falsch gemessen
HIMMEL_SD_MAX = 6.0         # Lab-Streuung im Himmelfenster: groesser = Hintergrund (Baum, Haus, Kran) -> keine Beobachtung
KONTRAST_MIN = 18.0         # Lab-Abstand Gebaeude - Himmel


def schnitt_polys(mesh, z):
    s = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if s is None: return None
    return [s.vertices[e.points][:, :2] for e in s.entities]


def tangente(V, C, v):
    """Winkelkoordinate aller Punkte V (2D) um C, relativ zur Blickrichtung v -> (a_max, i_max, a_min, i_min)."""
    q = V - C; a = np.arctan2(v[0] * q[:, 1] - v[1] * q[:, 0], q @ v)
    return a, int(np.argmax(a)), int(np.argmin(a))


def s_auf_gerade(C, ang, v, P0, p):
    """Strahl von C mit Winkel ang (relativ v) schneidet Gerade P0 + s p -> s."""
    ca, sa = math.cos(ang), math.sin(ang); dr = np.array([v[0] * ca - v[1] * sa, v[0] * sa + v[1] * ca])
    A = np.c_[dr, -p]; t = np.linalg.solve(A, P0 - C); return float(t[1])


def beobachten(img_lab, cam, proj, P0, p, v, s_m, z, ds=DS):
    ss = np.arange(s_m + SUCH[0], s_m + SUCH[1] + 1e-9, ds)
    X = np.c_[P0[0] + ss * p[0], P0[1] + ss * p[1], np.full(len(ss), z)]
    px, zc, _ = proj(X, cam)
    H, W = img_lab.shape[:2]
    if (zc <= 1).any(): return None
    drin = (px[:, 0] >= 3) & (px[:, 1] >= 3) & (px[:, 0] <= W - 4) & (px[:, 1] <= H - 4)
    if not drin.any(): return None
    i0, i1 = int(np.flatnonzero(drin)[0]), int(np.flatnonzero(drin)[-1])
    if not drin[i0:i1 + 1].all(): return None
    ss, X, px = ss[i0:i1 + 1], X[i0:i1 + 1], px[i0:i1 + 1]
    if ss[-1] < s_m + FERN_MIN + 0.15 or ss[0] > s_m - 0.5: return None        # Himmelfenster bzw. Gebaeudeseite ausserhalb des Bildes
    # 5 parallele Linien (+-2 px senkrecht im Bild) mitteln: Rauschen, Fugen
    prof = []
    for dy in (-2, -1, 0, 1, 2):
        mx = (px[:, 0] - 0.5).reshape(1, -1).astype(np.float32); my = (px[:, 1] - 0.5 + dy).reshape(1, -1).astype(np.float32)
        prof.append(cv2.remap(img_lab, mx, my, cv2.INTER_LINEAR)[0].astype(float))
    L = np.median(np.array(prof), 0)                                   # (n, 3)
    fern = (ss >= max(s_m + FERN_MIN, ss[-1] - 0.3))                    # aeusserste 0,3 m im Bild, mind. FERN_MIN ausserhalb des Modellumrisses
    if fern.sum() < 10: return None
    himmel = np.median(L[fern], 0); d = np.linalg.norm(L - himmel, axis=1)
    sd = float(np.std(d[fern]))
    innen = ss <= s_m - 0.4
    kontrast = float(np.median(d[innen])) if innen.sum() > 5 else 0.0
    schw = max(4 * sd, 0.5 * kontrast)
    if sd > HIMMEL_SD_MAX or kontrast < KONTRAST_MIN: return dict(ok=False, grund="himmel_unruhig" if sd > HIMMEL_SD_MAX else "kontrast", sd=sd, kontrast=kontrast)
    # von aussen nach innen: erste Stelle mit d > schw, die mind. 3 cm lang anhaelt (kein Einzelpixel)
    ueber = d > schw; n_hal = max(3, int(0.03 / ds))
    i_start = int(np.flatnonzero(fern)[0])
    for i in range(i_start, n_hal, -1):
        if ueber[i - n_hal + 1:i + 1].all():
            # Unterpixel: lineare Interpolation zwischen i und i+1
            j = min(i + 1, len(d) - 1); f = 0.0 if d[i] == d[j] else (d[i] - schw) / (d[i] - d[j])
            s_f = float(ss[i] + np.clip(f, 0, 1) * ds)
            pxm = np.linalg.norm(px[-1] - px[0]) / (ss[-1] - ss[0])          # px je m
            return dict(ok=True, s_foto=s_f, kontrast=kontrast, sd=sd, px_je_m=float(pxm))
    return dict(ok=False, grund="keine_kante", sd=sd, kontrast=kontrast)


def messen(objekt, stl, ecke, z0, z1, dz=0.5, mpp_max=MPP_MAX, nur=None, log=print, cams=None, mesh=None):
    import flaeche_ortho as FO, fotokanten_tor as FK
    obj = json.load(open(objekt))
    if mesh is None: mesh = FK.stl_laden(stl, obj.get("stl_massstab", 87) / 1000.0)
    if cams is None: _, cams = FO.kameras_laden(objekt)
    P0 = np.asarray(ecke, float); zs = np.arange(z0, z1 + 1e-9, dz)
    polys = {}
    for z in zs:
        P = schnitt_polys(mesh, z)
        if P: polys[round(float(z), 2)] = np.vstack(P)
    log(f"Kameras {len(cams)}, Hoehen {len(polys)}")
    beob = []; zaehl = dict(zu_grob=0, keine_ecke=0, ohne_bild=0, verworfen=0)
    for nr, (cam, pfad) in sorted(cams.items()):
        if nur and nr not in nur: continue
        Xz = np.c_[np.full(len(zs), P0[0]), np.full(len(zs), P0[1]), zs]; px, zc, Cw = FO.projektion(Xz, cam)
        W, H = cam["cx"] * 2, cam["cy"] * 2
        sicht = (zc > 1) & (px[:, 0] >= -100) & (px[:, 0] < W + 100) & (px[:, 1] >= 0) & (px[:, 1] < H)     # Ecke in mind. einer Hoehe im Bild
        if not sicht.any(): continue
        Xm = Xz[int(np.flatnonzero(sicht)[len(np.flatnonzero(sicht)) // 2])][None]
        dist = float(np.linalg.norm(Cw - Xm[0])); mpp = dist / cam["f_px"]
        if mpp > mpp_max: zaehl["zu_grob"] += 1; continue
        C = Cw[:2].astype(float); v = P0 - C; v /= np.linalg.norm(v); pl = np.array([-v[1], v[0]])   # pl = links (positiver Winkel)
        kand = []
        for z, V in polys.items():
            a, imax, imin = tangente(V, C, v)
            for sig, i in ((1, imax), (-1, imin)):
                if np.linalg.norm(V[i] - P0) <= R_ECKE:
                    p = sig * pl; s_m = s_auf_gerade(C, a[i], v, P0, p)
                    kand.append((z, sig, p, s_m, V[i]))
        if not kand: zaehl["keine_ecke"] += 1; continue
        im = cv2.imread(pfad)
        if im is None: zaehl["ohne_bild"] += 1; continue
        if im.shape[1] != int(W):
            sc_ = im.shape[1] / W; cam = dict(cam, f_px=cam["f_px"] * sc_, cx=cam["cx"] * sc_, cy=cam["cy"] * sc_)
        lab = cv2.cvtColor(cv2.GaussianBlur(im, (3, 3), 0), cv2.COLOR_BGR2LAB)
        az = math.degrees(math.atan2(-v[1], -v[0])) % 360                     # Richtung Ecke -> Kamera (Grundriss, 0 = +x/Ost, 90 = +y/Nord)
        for z, sig, p, s_m, Vi in kand:
            b = beobachten(lab, cam, FO.projektion, P0, p, v, s_m, z)
            if b is None: continue
            if not b["ok"]: zaehl["verworfen"] += 1; continue
            beob.append(dict(foto=nr, z=z, seite=sig, az=round(az, 1), C=[round(float(C[0]), 3), round(float(C[1]), 3)], p=[round(float(p[0]), 4), round(float(p[1]), 4)],
                             s_modell=round(s_m, 4), s_foto=round(b["s_foto"], 4), delta=round(s_m - b["s_foto"], 4), mpp=round(mpp, 4),
                             kontrast=round(b["kontrast"], 1), himmel_sd=round(b["sd"], 2), klasse=(cam.get("sfm_guete") or {}).get("klasse")))
        del im, lab
    log(f"Beobachtungen {len(beob)} aus {len(set(b['foto'] for b in beob))} Fotos; {zaehl}")
    return dict(ecke=list(map(float, P0)), z=[z0, z1], dz=dz, mpp_max=mpp_max, beobachtungen=beob, zaehlung=zaehl)


GRAZ_GRAD = 15.0    # Tangenten fast parallel zu einer Wand (Streiflicht) beruehren nicht sicher DIESE Ecke -> nicht im Eckpunkt-Schnitt


def eckpunkt(beob, P0, z_lo, z_hi, art="s_foto", wand_richtungen=(0.0, 90.0), graz=GRAZ_GRAD, boot=200):
    """Senkrechte Ecke im Band [z_lo, z_hi) als SCHNITTPUNKT der Foto-Tangenten (je Foto und Seite Median ueber die Hoehen), robust (Huber-IRLS).
    Scharfe Ecke -> alle Tangenten laufen durch einen Punkt: Rest klein und die Seiten (+/-) ohne Gegen-Versatz; Fase/Rundung -> Seitenreste
    gegensinnig (je Seite eine andere Beruehrstelle). art='s_modell' = dieselbe Rechnung mit den Modell-Tangenten (Gegenprobe).
    -> dict(x, y, sd [Bootstrap ueber Linien], linien, rest_mad, rest_seite_plus/minus [Median |Rest| je Seite]) oder None (< 4 Linien)."""
    je = {}
    for b in beob:
        if z_lo <= b["z"] < z_hi: je.setdefault((b["foto"], b["seite"]), []).append(b)
    L = []
    for (fo, sg), bs in je.items():
        if len(bs) < 2: continue
        C = np.array(bs[0]["C"]); p = np.array(bs[0]["p"]); s = float(np.median([x[art] for x in bs])); Q = np.asarray(P0, float) + s * p
        d = (Q - C) / np.linalg.norm(Q - C); ang = math.degrees(math.atan2(d[1], d[0])) % 180
        if min(min(abs(ang - a) % 180, 180 - abs(ang - a) % 180) for a in wand_richtungen) < graz: continue
        L.append((Q, d, sg))
    if len(L) < 4: return None

    def loese(idx, w):
        A = np.zeros((2, 2)); b_ = np.zeros(2)
        for i in idx:
            Q, d, _ = L[i]; M = np.eye(2) - np.outer(d, d); A += w[i] * M; b_ += w[i] * M @ Q
        return np.linalg.solve(A, b_)
    w = np.ones(len(L)); idx = np.arange(len(L))
    for _ in range(10):
        X = loese(idx, w); r = np.array([(X - Q) @ np.array([-d[1], d[0]]) for Q, d, _ in L])
        sc = max(1.4826 * float(np.median(np.abs(r))), 0.01); w = 1.0 / np.maximum(1.0, np.abs(r) / (1.5 * sc))
    rng = np.random.default_rng(0); Xs = []
    for _ in range(boot):
        try: Xs.append(loese(rng.integers(0, len(L), len(L)), w))
        except np.linalg.LinAlgError: pass
    sd = np.std(np.array(Xs), 0) if Xs else np.array([np.nan, np.nan])
    r = np.array([(X - Q) @ np.array([-d[1], d[0]]) for Q, d, _ in L])
    sp = [abs(ri) for ri, (_, _, s) in zip(r, L) if s == 1]; sm = [abs(ri) for ri, (_, _, s) in zip(r, L) if s == -1]
    return dict(x=round(float(X[0]), 3), y=round(float(X[1]), 3), sd=[round(float(v), 3) for v in sd], linien=len(L),
                rest_mad=round(1.4826 * float(np.median(np.abs(r))), 3),
                rest_seite_plus=round(float(np.median(sp)), 3) if sp else None, rest_seite_minus=round(float(np.median(sm)), 3) if sm else None,
                n_plus=len(sp), n_minus=len(sm))


def huelle(beob, P0, z_lo, z_hi, halb=1.5):
    """Foto-Huelle der Ecke im Band: Schnitt der Halbebenen (Gebaeude-Seite jeder Foto-Tangente) mit einem Quadrat +-halb um P0 -> Polygon."""
    poly = np.array([[P0[0] - halb, P0[1] - halb], [P0[0] + halb, P0[1] - halb], [P0[0] + halb, P0[1] + halb], [P0[0] - halb, P0[1] + halb]])
    bs = [b for b in beob if z_lo <= b["z"] < z_hi]
    # je Foto Median ueber die Hoehen im Band (eine Tangente je Foto und Seite)
    je = {}
    for b in bs: je.setdefault((b["foto"], b["seite"]), []).append(b)
    linien = []
    for (fo, sig), L in je.items():
        C = np.array(L[0]["C"]); p = np.array(L[0]["p"]); s = float(np.median([x["s_foto"] for x in L]))
        Q = P0 + s * p; dr = Q - C; nrm = np.array([-dr[1], dr[0]]); nrm /= np.linalg.norm(nrm)
        if nrm @ p < 0: nrm = -nrm                                           # Normale nach aussen (Himmel)
        linien.append((Q, nrm, fo, sig, s))
    for Q, nrm, *_ in linien:
        out = []; n = len(poly)
        for i in range(n):
            A, B = poly[i], poly[(i + 1) % n]; da, db = (A - Q) @ nrm, (B - Q) @ nrm
            if da <= 0: out.append(A)
            if da * db < 0: out.append(A + (B - A) * (da / (da - db)))
        poly = np.array(out) if out else poly[:0]
        if len(poly) < 3: break
    return poly, linien


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--stl", required=True)
    ap.add_argument("--ecke", nargs=2, type=float, required=True); ap.add_argument("--z", nargs=2, type=float, required=True)
    ap.add_argument("--dz", type=float, default=0.5); ap.add_argument("--mpp_max", type=float, default=MPP_MAX)
    ap.add_argument("--nur"); ap.add_argument("--aus")
    ap.add_argument("--baender", help="Hoehenbaender fuer den Eckpunkt-Schnitt, Paare z0,z1,z0,z1 (z. B. 23,28.4,29,34.8)")
    a = ap.parse_args()
    if not os.path.exists(a.objekt) or not os.path.exists(a.stl): sys.exit(2)
    E = messen(a.objekt, a.stl, a.ecke, a.z[0], a.z[1], a.dz, a.mpp_max, set(a.nur.split(",")) if a.nur else None)
    if a.baender:
        g = [float(x) for x in a.baender.split(",")]; E["eckpunkte"] = {}
        for lo, hi in zip(g[0::2], g[1::2]):
            E["eckpunkte"][f"{lo}-{hi}"] = dict(foto=eckpunkt(E["beobachtungen"], a.ecke, lo, hi), modell=eckpunkt(E["beobachtungen"], a.ecke, lo, hi, "s_modell"))
            print(f"ECKPUNKT z {lo}-{hi}: {json.dumps(E['eckpunkte'][f'{lo}-{hi}'], ensure_ascii=False)}")
    if a.aus: json.dump(E, open(a.aus, "w"), indent=1, ensure_ascii=False)
    sys.exit(0 if len(set(b["foto"] for b in E["beobachtungen"])) >= 3 else 3)


if __name__ == "__main__":
    main()

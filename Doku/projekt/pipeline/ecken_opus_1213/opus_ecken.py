#!/usr/bin/env python3
"""Hilfsskript Blindversuch Ecken per Opus-Auge (13.12.2026). Nur Lesen von SfM-Kameras (K-*.json) und Fotos.

  liste  X Y Z [--n 40]                  Kameras, die den Punkt im Bild haben (Name, px, Abstand, Azimut, Hoehenwinkel)
  bild   NAME X Y Z --aus a.jpg [--halb 250] [--marken m.json]  Ausschnitt um die Projektion mit Pixelgitter (Originalpixel)
  tri    klicks.json                     Triangulation je Punkt (DLT auf entzerrten Strahlen + LM), Restfehler je Foto
klicks.json: {"PUNKT": {"FOTONAME": [u, v], ...}, ...} in verzeichneten Originalpixeln.
"""
import sys, os, glob, json, math, argparse
import numpy as np, cv2
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
import fassade_ein_foto as FE  # noqa: E402
LAUF = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261213_003812"
MP = os.path.join(LAUF, "repo/modelle/schwabentor-1122/messprotokoll")
FD = "/media/oem/rcdaten/rc-park_daten/schwabentor-1122/fotos"


def kam(n):
    return FE.kamera(os.path.join(MP, f"K-{n}.json"))


def proj(K, P):
    R = cv2.Rodrigues(np.array(K["rvec"], float))[0]; t = np.array(K["t"], float)
    X = (np.atleast_2d(P) @ R.T) + t; x, y = X[:, 0] / X[:, 2], X[:, 1] / X[:, 2]; k1 = float(K.get("k1") or 0.0); s = 1 + k1 * (x * x + y * y)
    return K["f_px"] * x * s + K["cx"], K["f_px"] * y * s + K["cy"], X[:, 2]


def strahl(K, u, v):
    xd = (u - K["cx"]) / K["f_px"]; yd = (v - K["cy"]) / K["f_px"]; k1 = float(K.get("k1") or 0.0); xu, yu = xd, yd
    for _ in range(10):
        s = 1 + k1 * (xu * xu + yu * yu); xu, yu = xd / s, yd / s
    R = cv2.Rodrigues(np.array(K["rvec"], float))[0]; t = np.array(K["t"], float); C = -R.T @ t
    d = R.T @ np.array([xu, yu, 1.0]); return C, d / np.linalg.norm(d)


def foto(n):
    p = sorted(glob.glob(os.path.join(FD, glob.escape(n) + ".*"))) or sorted(glob.glob(os.path.join(FD, glob.escape(n) + "_*")))
    return p[0] if p else None


def liste(P, nmax):
    P = np.array(P, float); out = []
    for kf in sorted(glob.glob(os.path.join(MP, "K-*.json"))):
        n = os.path.basename(kf)[2:-5]; K = FE.kamera(kf)
        if K is None or str((K.get("sfm_guete") or {}).get("klasse")) == "schlecht" or not foto(n): continue
        u, v, z = proj(K, P); W, H = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[:2]
        if z[0] < 0.5 or not (50 <= u[0] < W - 50 and 50 <= v[0] < H - 50): continue
        C = strahl(K, K["cx"], K["cy"])[0]; az = math.degrees(math.atan2(C[1] - P[1], C[0] - P[0])); el = math.degrees(math.atan2(C[2] - P[2], math.hypot(*(C[:2] - P[:2]))))
        out.append((float(z[0]), n, round(float(u[0])), round(float(v[0])), round(az), round(el), round(K["f_px"] / z[0], 1)))
    out.sort(key=lambda r: -r[6])
    for r in out[:nmax]: print(f"{r[1]:40s} u{r[2]:5d} v{r[3]:5d} dist {r[0]:5.1f} m az {r[4]:4d} el {r[5]:3d} px/m {r[6]}")
    print("sehen:", len(out))


def bild(n, P, aus, halb, marken):
    K = kam(n); im = cv2.imread(foto(n))
    if len(P) == 2: u, v = int(P[0]), int(P[1])          # Pixelmitte direkt
    else: u, v, _ = proj(K, np.array(P, float)); u, v = int(u[0]), int(v[0])
    x0, y0 = max(0, u - halb), max(0, v - halb); c = im[y0:v + halb, x0:u + halb].copy(); s = 800 / max(c.shape[:2]); c = cv2.resize(c, None, fx=s, fy=s)
    step = 50 if halb >= 200 else (20 if halb >= 80 else 10)
    for g in range((x0 // step + 1) * step, x0 + int(c.shape[1] / s), step):
        X = int((g - x0) * s); cv2.line(c, (X, 0), (X, c.shape[0]), (0, 255, 255) if g % (step * 2) == 0 else (0, 140, 140), 1)
        if g % (step * 2) == 0: cv2.putText(c, str(g), (X + 2, 12), 0, 0.4, (0, 255, 255), 1)
    for g in range((y0 // step + 1) * step, y0 + int(c.shape[0] / s), step):
        Y = int((g - y0) * s); cv2.line(c, (0, Y), (c.shape[1], Y), (0, 255, 255) if g % (step * 2) == 0 else (0, 140, 140), 1)
        if g % (step * 2) == 0: cv2.putText(c, str(g), (2, Y - 2), 0, 0.4, (0, 255, 255), 1)
    for nm, (mu, mv, col) in (marken or {}).items():
        X, Y = int((mu - x0) * s), int((mv - y0) * s); cv2.circle(c, (X, Y), 7, col, 2); cv2.putText(c, nm, (X + 9, Y - 6), 0, 0.8, col, 2)
    cv2.imwrite(aus, c, [cv2.IMWRITE_JPEG_QUALITY, 85]); print(aus, "Ausschnitt x", x0, "y", y0, "Skala", round(s, 3), "Projektion", u, v)


def kachel(namen, P, aus, halb, marken=None):
    """2x2-Kacheln (je 400 px) um die Projektion von P; Gitter alle 10 Originalpixel, Beschriftung alle 50."""
    tiles = []
    for n in namen[:4]:
        K = kam(n); im = cv2.imread(foto(n)); u, v, _ = proj(K, np.array(P, float)); u, v = int(u[0]), int(v[0])
        print("KACHEL", n, "mitte", u, v, "skala", 200 / halb)
        x0, y0 = u - halb, v - halb; c = np.zeros((2 * halb, 2 * halb, 3), np.uint8)
        sx0, sy0 = max(0, x0), max(0, y0); sub = im[sy0:v + halb, sx0:u + halb]; c[sy0 - y0:sy0 - y0 + sub.shape[0], sx0 - x0:sx0 - x0 + sub.shape[1]] = sub
        s = 400 / (2 * halb); c = cv2.resize(c, (400, 400), interpolation=cv2.INTER_CUBIC)
        for g in range((x0 // 10 + 1) * 10, x0 + 2 * halb, 10):
            X = int((g - x0) * s); cv2.line(c, (X, 0), (X, 399), (0, 255, 255) if g % 50 == 0 else (0, 110, 110), 1)
            if g % 50 == 0: cv2.putText(c, str(g), (X + 2, 10), 0, 0.33, (0, 255, 255), 1)
        for g in range((y0 // 10 + 1) * 10, y0 + 2 * halb, 10):
            Y = int((g - y0) * s); cv2.line(c, (0, Y), (399, Y), (0, 255, 255) if g % 50 == 0 else (0, 110, 110), 1)
            if g % 50 == 0: cv2.putText(c, str(g), (1, Y - 2), 0, 0.33, (0, 255, 255), 1)
        for nm, uv in ((marken or {}).get(n) or {}).items():
            X, Y = int((uv[0] - x0) * s), int((uv[1] - y0) * s); cv2.circle(c, (X, Y), 5, (255, 0, 255), 1); cv2.putText(c, nm, (X + 6, Y - 4), 0, 0.5, (255, 0, 255), 1)
        cv2.putText(c, n[-22:], (4, 394), 0, 0.42, (255, 255, 255), 1); tiles.append(c)
    while len(tiles) < 4: tiles.append(np.zeros((400, 400, 3), np.uint8))
    cv2.imwrite(aus, np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:])]), [cv2.IMWRITE_JPEG_QUALITY, 88]); print(aus)


def tri(kl):
    D = json.load(open(kl)); erg = {}
    for p, obs in D.items():
        if p.startswith("_"): continue
        Ks = {n: kam(n) for n in obs}; S = [strahl(Ks[n], *map(float, obs[n])) for n in obs]
        A = np.zeros((3, 3)); b = np.zeros(3)
        for C, d in S:
            M = np.eye(3) - np.outer(d, d); A += M; b += M @ C
        X = np.linalg.solve(A, b)
        for _ in range(20):  # Gauss-Newton auf Pixelfehler
            J = []; r = []
            for n in obs:
                u, v, _ = proj(Ks[n], X); r += [u[0] - obs[n][0], v[0] - obs[n][1]]
                for e in np.eye(3) * 1e-4:
                    u2, v2, _ = proj(Ks[n], X + e); J.append(((u2[0] - u[0]) / 1e-4, (v2[0] - v[0]) / 1e-4))
            J = np.array(J).reshape(len(obs), 3, 2).transpose(0, 2, 1).reshape(-1, 3); dx = np.linalg.lstsq(J, -np.array(r), rcond=None)[0]; X = X + dx
            if np.linalg.norm(dx) < 1e-6: break
        res = {}
        for n in obs:
            u, v, _ = proj(Ks[n], X); res[n] = round(float(math.hypot(u[0] - obs[n][0], v[0] - obs[n][1])), 2)
        Cs = [s[0] for s in S]; spr = max(math.degrees(math.acos(np.clip(np.dot((a - X) / np.linalg.norm(a - X), (c - X) / np.linalg.norm(c - X)), -1, 1))) for a in Cs for c in Cs)
        erg[p] = dict(punkt=[round(float(v), 3) for v in X], fehler_px=res, median_px=round(float(np.median(list(res.values()))), 2), spreizung_grad=round(spr, 1), n=len(obs))
        print(p, erg[p]["punkt"], "Median", erg[p]["median_px"], "px, Spreizung", erg[p]["spreizung_grad"], "Grad, je Foto", res)
    return erg


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("modus"); a.add_argument("rest", nargs="*"); a.add_argument("--n", type=int, default=40)
    a.add_argument("--aus"); a.add_argument("--halb", type=int, default=250); a.add_argument("--marken"); a.add_argument("--json_aus")
    o = a.parse_args()
    if o.modus == "liste": liste([float(x) for x in o.rest[:3]], o.n)
    elif o.modus == "bild":
        mk = {k: tuple(v) for k, v in json.load(open(o.marken)).items()} if o.marken else None
        bild(o.rest[0], [float(x) for x in o.rest[1:]], o.aus, o.halb, mk)
    elif o.modus == "kachel":  # kachel X Y Z NAME1 NAME2 ...
        kachel(o.rest[3:], [float(x) for x in o.rest[:3]], o.aus, o.halb, json.load(open(o.marken)) if o.marken else None)
    elif o.modus == "tri":
        e = tri(o.rest[0])
        if o.json_aus: json.dump(e, open(o.json_aus, "w"), indent=1)
        if o.marken:  # Klick (k) + Rueckprojektion (p) je Foto fuer kachel --marken
            D = json.load(open(o.rest[0])); m = {}
            for p, r in e.items():
                for n, uv in D[p].items():
                    u, v, _ = proj(kam(n), np.array(r["punkt"])); m.setdefault(n, {})[p + "k"] = uv; m[n][p + "p"] = [float(u[0]), float(v[0])]
            json.dump(m, open(o.marken, "w"))

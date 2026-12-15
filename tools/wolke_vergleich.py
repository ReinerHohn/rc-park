#!/usr/bin/env python3
"""wolke_vergleich.py - zwei dichte Wolken (Rahmen "modell", z oben) in GLEICHER Ansicht, gleicher Punktzahl-Stichprobe
(Seed fest) und gleicher Punktgroesse nebeneinander rendern + Streuung senkrecht zu einer lokalen Ebene messen.
NUR Messung/Bild (Anzeige-Vergleich, Gegenprobe) - nie Quelle der Gestalt (OBERSTE REGEL).
Speicher: nur np.load(mmap_mode='r') + Stichprobe (< 1 GB).
Aufruf: python3 -I tools/wolke_vergleich.py bild --a A.npy [--ca A_farben.npy] --b B.npy [--cb ..] --aus ORDNER
        --mitte x y z --abstand m --az grad --el grad [--zoom m] [--n 250000] [--px 2]
        python3 -I tools/wolke_vergleich.py ebene --a A.npy --b B.npy --mitte x y z --radius 2.0   (Streuung senkrecht zur Ebene, cm)
az: Blickrichtung von der Mitte zur Kamera, 0 = +x (Nord), 90 = +y (West); NW = 45."""
import argparse, os, sys
import numpy as np


def stichprobe(pfad, farben, n, seed=1, box=None):  # box + n>0: n zufaellige aus dem Kasten (Seed fest)
    X = np.load(pfad, mmap_mode="r"); C = np.load(farben, mmap_mode="r") if farben else None
    rng = np.random.default_rng(seed)
    if box is not None:  # Stichprobe nur aus dem Kasten (Zaehlung blockweise, wenig RAM) - fuer Zoom
        lo, hi = box; idx = []
        for s in range(0, len(X), 2_000_000):
            b = np.asarray(X[s:s + 2_000_000]); m = np.all((b >= lo) & (b <= hi), axis=1); idx.append(np.nonzero(m)[0] + s)
        idx = np.concatenate(idx); tot = len(idx)
        if n and len(idx) > n: idx = np.sort(rng.choice(idx, n, replace=False))
        return np.asarray(X[idx]), (np.asarray(C[idx]) if C is not None else None), tot
    i = np.sort(rng.choice(len(X), min(n, len(X)), replace=False))
    return np.asarray(X[i]), (np.asarray(C[i]) if C is not None else None), len(X)


def render(P, C, mitte, abstand, az, el, fov=40.0, W=1100, H=800, px=2):
    a, e = np.radians(az), np.radians(el)
    d = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])      # Mitte -> Kamera
    cam = np.asarray(mitte) + d * abstand
    f = -d; r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    Q = (P - cam) @ np.stack([r, u, f], 1); z = Q[:, 2]; ok = z > 0.5
    fl = 0.5 * H / np.tan(np.radians(fov / 2))
    xs = (W / 2 + fl * Q[:, 0] / np.where(ok, z, 1)).astype(int); ys = (H / 2 - fl * Q[:, 1] / np.where(ok, z, 1)).astype(int)
    ok &= (xs >= 0) & (xs < W) & (ys >= 0) & (ys < H)
    idx = np.nonzero(ok)[0]; idx = idx[np.argsort(-z[idx])]                        # fern -> nah, nahe schreibt zuletzt
    img = np.full((H, W, 3), 255, np.uint8)
    if C is None:
        zz = P[:, 2]; t = np.clip((zz - zz.min()) / max(np.ptp(zz), 1e-6), 0, 1)
        C = (np.stack([t, 0.4 + 0.5 * (1 - abs(2 * t - 1)), 1 - t], 1) * 255).astype(np.uint8)
    for dy in range(px):
        for dx in range(px):
            img[np.clip(ys[idx] + dy, 0, H - 1), np.clip(xs[idx] + dx, 0, W - 1)] = C[idx]
    return img, int(ok.sum())


def ebene_streuung(P, mitte, radius):
    """Punkte im Kugelradius um mitte; beste Ebene (SVD); Streuung senkrecht (Std und robust 1,4826*MAD) in cm."""
    m = np.linalg.norm(P - mitte, axis=1) < radius; Q = P[m]
    if len(Q) < 50: return dict(n=int(len(Q)))
    c = Q.mean(0); _, s, vt = np.linalg.svd(Q - c, full_matrices=False); n = vt[2]
    dist = (Q - c) @ n; med = np.median(dist)
    return dict(n=int(len(Q)), normale=n.round(3).tolist(), std_cm=round(float(dist.std() * 100), 2),
                mad_cm=round(float(1.4826 * np.median(abs(dist - med)) * 100), 2), p5_p95_cm=round(float((np.percentile(dist, 95) - np.percentile(dist, 5)) * 100), 2))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("modus", choices=["bild", "ebene"])
    ap.add_argument("--a"); ap.add_argument("--ca", default=""); ap.add_argument("--b"); ap.add_argument("--cb", default="")
    ap.add_argument("--na", default="A"); ap.add_argument("--nb", default="B")
    ap.add_argument("--aus", default="."); ap.add_argument("--name", default="neben_wolke.jpg")
    ap.add_argument("--mitte", type=float, nargs=3, default=[0, 12, 12]); ap.add_argument("--abstand", type=float, default=90)
    ap.add_argument("--az", type=float, default=45); ap.add_argument("--el", type=float, default=20); ap.add_argument("--fov", type=float, default=40)
    ap.add_argument("--n", type=int, default=250000); ap.add_argument("--px", type=int, default=2); ap.add_argument("--box", type=float, default=0, help="Zoom: nur Punkte im Kasten +-box m um mitte (alle, keine Stichprobe)")
    ap.add_argument("--radius", type=float, default=2.0)
    a = ap.parse_args(); os.makedirs(a.aus, exist_ok=True); mi = np.asarray(a.mitte)
    import json
    if a.modus == "ebene":
        out = {}
        for nm, p in ((a.na, a.a), (a.nb, a.b)):
            X = np.load(p, mmap_mode="r"); box = (mi - a.radius, mi + a.radius); P, _, _ = stichprobe(p, "", 0, box=box)
            out[nm] = ebene_streuung(P, mi, a.radius)
        print(json.dumps(out)); return
    from PIL import Image, ImageDraw
    tiles = []
    for nm, p, c in ((a.na, a.a, a.ca), (a.nb, a.b, a.cb)):
        if a.box:
            P, C, N = stichprobe(p, c, a.n, box=(mi - a.box, mi + a.box)); n_ = len(P)
        else:
            P, C, N = stichprobe(p, c, a.n); n_ = len(P)
        img, sicht = render(P, C, mi, a.abstand, a.az, a.el, a.fov, px=a.px)
        im = Image.fromarray(img); ImageDraw.Draw(im).text((8, 8), f"{nm}: {n_} von {N} Punkten, {sicht} im Bild, px {a.px}", fill=(0, 0, 0)); tiles.append(im)
    W, H = tiles[0].size; o = Image.new("RGB", (2 * W + 6, H), (120, 120, 120)); o.paste(tiles[0], (0, 0)); o.paste(tiles[1], (W + 6, 0))
    o.save(os.path.join(a.aus, a.name), quality=90); print(os.path.join(a.aus, a.name))


if __name__ == "__main__":
    main()

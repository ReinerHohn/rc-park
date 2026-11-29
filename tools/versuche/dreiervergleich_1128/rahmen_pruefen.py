#!/usr/bin/env python3
"""rahmen_pruefen.py - liegen mehrere STL im selben Rahmen (Lage, Massstab, Drehung um z)? (Dreiervergleich 28.11.2026)

Warum: hand_vergleich.json sagt fuer schwab_v3 'anderer Rahmen, Schaft x 0,933, u-Lagen NICHT vergleichbar'. Bevor Foto-F1 je Zone verglichen
wird, muss feststehen, ob ein STL in den Kamerarahmen des Objekts passt - sonst misst die F1 nur den Versatz.
Methode (reproduzierbar, kein Handwert): Aehnlichkeits-ICP (Massstab s, Drehung um z, Verschiebung 3D) des STL gegen die DICHTE WOLKE des Objekts
(Wolke = Lage-Veto/Hoehe/Gegenprobe - erlaubt; die GESTALT wird hier nicht beruehrt). Richtung Wolke -> Modell (das Modell ist vollstaendig, die Wolke
lueckenhaft), getrimmt (nur Wolkenpunkte naeher als r am Modell, r schrumpft 1,0 -> 0,25 m), Boden (z < 0,5 m) und Fremdes ausserhalb des
Modellkastens +2 m weg. Drehpunkt = Modellachse (x=y=0), Massstab um z=0 (Boden bleibt Boden).
KONTROLLE (Tauschtest): dieselbe Rechnung fuer Kettenstaende, die nachweislich im Rahmen liegen, muss s ~ 1, Versatz ~ 0 geben - sonst ist die
Methode selbst verzerrt (Wolke gegen das Modell, aus dem sie nicht stammt, ist unabhaengig; gegen die eigene Kette fast zirkulaer -> nur Kontrolle).
Aufruf: tools/py gen rahmen_pruefen.py --wolke W.npy --stl name=pfad [--stl ...] [--aus rahmen.json] [--ausgerichtet_dir D (schreibt <name>_ausgerichtet.stl)]
"""
import sys, os, json, argparse
import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import neben_details as ND  # stl_laden


def flaechenpunkte(T, n=400000, seed=0):
    """Gleichverteilte Punkte auf der Oberflaeche (Dreiecke (m,3,3), Meter)."""
    a = 0.5 * np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
    rng = np.random.default_rng(seed); i = rng.choice(len(T), n, p=a / a.sum())
    u, v = rng.random(n), rng.random(n); m = u + v > 1; u[m], v[m] = 1 - u[m], 1 - v[m]
    return T[i, 0] + u[:, None] * (T[i, 1] - T[i, 0]) + v[:, None] * (T[i, 2] - T[i, 0])


def transform(P, s, phi, t):
    c, sn = np.cos(phi), np.sin(phi); R = np.array([[c, -sn, 0], [sn, c, 0], [0, 0, 1.0]])
    return s * P @ R.T + t


def icp(M, W, radien=(1.0, 0.6, 0.4, 0.25), it=12):
    """Aehnlichkeit Modell M -> Wolke W (Wolke->Modell-Paare). Rueckgabe s, phi, t, rest (Median Abstand), n Paare."""
    s, phi, t = 1.0, 0.0, np.zeros(3)
    for r in radien:
        for _ in range(it):
            Mt = transform(M, s, phi, t); kd = cKDTree(Mt); d, j = kd.query(W, distance_upper_bound=r)
            ok = np.isfinite(d)
            if ok.sum() < 1000: break
            A, B = M[j[ok]], W[ok]                       # B ~ s R A + t
            # geschlossene Loesung (Umeyama) mit Drehung nur um z: xy-Teil 2D-Umeyama, z nur s und tz
            ma, mb = A.mean(0), B.mean(0); A0, B0 = A - ma, B - mb
            H = A0[:, :2].T @ B0[:, :2]; phi_n = np.arctan2(H[0, 1] - H[1, 0], H[0, 0] + H[1, 1])
            c, sn = np.cos(phi_n), np.sin(phi_n); R = np.array([[c, -sn, 0], [sn, c, 0], [0, 0, 1.0]])
            s_n = float(np.sum(B0 * (A0 @ R.T)) / np.sum(A0 * A0)); t_n = mb - s_n * ma @ R.T
            fertig = abs(s_n - s) < 1e-5 and abs(phi_n - phi) < 1e-6 and np.abs(t_n - t).max() < 1e-4
            s, phi, t = s_n, phi_n, t_n
            if fertig: break
    Mt = transform(M, s, phi, t); d, _ = cKDTree(Mt).query(W, distance_upper_bound=radien[-1]); ok = np.isfinite(d)
    return s, phi, t, float(np.median(d[ok])) if ok.any() else None, int(ok.sum())


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--wolke", required=True); ap.add_argument("--stl", action="append", required=True)
    ap.add_argument("--massstab", type=float, default=87.0); ap.add_argument("--aus"); ap.add_argument("--ausgerichtet_dir")
    ap.add_argument("--n_wolke", type=int, default=600000)
    a = ap.parse_args(argv); fk = a.massstab / 1000.0
    Wv = np.load(a.wolke, mmap_mode="r"); rng = np.random.default_rng(1)
    Wv = np.asarray(Wv[np.sort(rng.choice(len(Wv), min(len(Wv), 4 * a.n_wolke), replace=False))], float)
    out = dict(wolke=a.wolke, methode=__doc__.split("\n")[4].strip(), stl={})
    for e in a.stl:
        nm, p = e.split("=", 1); T = ND.stl_laden(p, fk); lo, hi = T.reshape(-1, 3).min(0), T.reshape(-1, 3).max(0)
        W = Wv[(Wv[:, 2] > 0.5) & np.all(Wv[:, :2] > lo[:2] - 2, 1) & np.all(Wv[:, :2] < hi[:2] + 2, 1) & (Wv[:, 2] < hi[2] + 2)]
        if len(W) > a.n_wolke: W = W[rng.choice(len(W), a.n_wolke, replace=False)]
        M = flaechenpunkte(T); s, phi, t, rest, n = icp(M, W)
        # Rest OHNE Ausrichtung zum Vergleich (wie gut passt das STL so, wie es ist?)
        d0, _ = cKDTree(M).query(W, distance_upper_bound=0.25); ok0 = np.isfinite(d0)
        ein = dict(s=round(s, 4), drehung_grad=round(float(np.degrees(phi)), 3), t_m=[round(float(x), 3) for x in t], rest_median_m=round(rest, 4) if rest else None,
                   paare=n, rest_ohne_ausrichtung_m=round(float(np.median(d0[ok0])), 4), paare_ohne_ausrichtung=int(ok0.sum()), kasten_m=[lo.round(2).tolist(), hi.round(2).tolist()])
        out["stl"][nm] = ein; print(nm, json.dumps(ein), flush=True)
        if a.ausgerichtet_dir:
            os.makedirs(a.ausgerichtet_dir, exist_ok=True); V = transform(T.reshape(-1, 3), s, phi, t).reshape(-1, 3, 3) / fk
            A = np.zeros(len(V), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])); A["v"] = V.astype("<f4")
            q = os.path.join(a.ausgerichtet_dir, f"{nm}_ausgerichtet.stl")
            with open(q, "wb") as fh: fh.write(b"\0" * 80 + np.uint32(len(V)).tobytes() + A.tobytes())
            ein["ausgerichtet_stl"] = q
    if a.aus: json.dump(out, open(a.aus, "w"), indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())

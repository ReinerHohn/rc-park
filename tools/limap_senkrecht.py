#!/usr/bin/env python3
"""limap_senkrecht.py - TEST T2 (28.11.2026): SENKRECHTE Kanten (Eckquader, Lisenen, Fugen) LIMAP gegen A-Sweep, am Holdout belegt.
Gesims-Referenz (linien_auto) kennt nur Waagerechte; hier entstehen die senkrechten Vergleichslinien aus beiden Quellen selbst:
 - LIMAP: 3D-Segmente in der Zone, <= 5 Grad zur Lotrechten, >= 0,3 m.
 - Sweep: A-Sweep-Punkte in Saeulen (u 4 cm, w 6 cm) -> Laeufe entlang z (Zellen 10 cm mit >= 2 Punkten, Luecke <= 1 Zelle, >= 0,3 m).
 Beide gleich am Holdout geprueft (limap_zone.foto_beleg: Score - Zufall >= 0,3 in >= 3 B-Fotos).
 K_L_v / K_S_v = belegte Laenge (Zellen 10 cm in z je u/w-Saeule 5 cm, keine Doppelzaehlung). Gemeinsam = belegte LIMAP-Linie mit beiden
 Endpunkten <= 5 cm (in u,w) von einer belegten Sweep-Linie, die in z ueberlappt.
 --vergleich LAUF2: N3-Lagevergleich (belegte Senkrechte aus LAUF gegen LAUF2: Anteil wiedergefunden, Median-Versatz u/w).
Nur Messung. Aufruf (venv-limap): limap_senkrecht.py ZONE.json LAUF SWEEP_A.npz AUS.json [--vergleich LAUF2] [--bild BILD.jpg]
Verwandt: tools/limap_draufsicht.py (Bild dazu), tools/limap_trichter.py (Diagnose T1), tools/limap_zone.py (Messversuch je Zone) - hier T2 senkrechte Kanten
"""
import sys, os, json
from pathlib import Path
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from limap_zone import foto_beleg, opt, proj, abdeckung_punkte  # noqa: E402


def rahmen(zone):
    ax = np.array(zone["box_ax"], float); c = np.array(zone["box_c"], float); h = np.array(zone["box_h"], float)
    return ax, c, h, (lambda X: (np.asarray(X, float) - c) @ ax.T)


def limap_senk(zone, L, wink=5.0, lmin=0.3):
    ax, c, h, loc = rahmen(zone); out = []
    for s in L:
        q = loc(s)
        if not (np.abs(q) <= h).all(): continue
        d = q[1] - q[0]; l = np.linalg.norm(d)
        if l < lmin or np.degrees(np.arccos(min(1.0, abs(d[1]) / l))) > wink: continue
        out.append(s)
    return np.array(out).reshape(-1, 2, 3)


def sweep_senk(zone, P, du=0.04, dw=0.06, dz=0.10, minp=2, lmin=0.3):
    ax, c, h, loc = rahmen(zone); q = loc(P); q = q[(np.abs(q) <= h).all(1)]; out = []
    if not len(q): return np.zeros((0, 2, 3))
    iu = np.floor(q[:, 0] / du).astype(int); iw = np.floor(q[:, 2] / dw).astype(int)
    for key in set(zip(iu.tolist(), iw.tolist())):
        m = (iu == key[0]) & (iw == key[1])
        if m.sum() < 6: continue
        z = q[m, 1]; iz = np.floor(z / dz).astype(int); cnt = np.bincount(iz - iz.min()); okz = np.nonzero(cnt >= minp)[0]
        laeufe = []
        for k_ in okz:                                                    # Laeufe mit Luecke <= 1 Zelle
            if laeufe and k_ - laeufe[-1][1] <= 2: laeufe[-1][1] = k_
            else: laeufe.append([k_, k_])
        for i, j in laeufe:
            z0 = (iz.min() + i) * dz; z1 = (iz.min() + j + 1) * dz
            if z1 - z0 >= lmin:
                sel = m.copy(); sel[m] = (z >= z0) & (z < z1); u_ = float(np.median(q[sel, 0])); w_ = float(np.median(q[sel, 2]))
                out.append([c + u_ * ax[0] + z0 * ax[1] + w_ * ax[2], c + u_ * ax[0] + z1 * ax[1] + w_ * ax[2]])
    return np.array(out).reshape(-1, 2, 3)


def zellen(zone, segs, du=0.05, dz=0.10):
    loc = rahmen(zone)[3]; Z = set()
    for s in segs:
        q = loc(s); u = q[:, 0].mean(); w = q[:, 2].mean(); a, b = sorted(q[:, 1])
        for k in range(int(np.floor(a / dz)), int(np.floor(b / dz)) + 1): Z.add((int(np.floor(u / du)), int(np.floor(w / 0.1)), k))
    return Z


def passt(zone, s, t, tol=0.05):
    """beide Endpunkte von s <= tol (u,w) von der Senkrechten t und z-Ueberlappung > 0."""
    loc = rahmen(zone)[3]; qs = loc(s); qt = loc(t); ut, wt = qt[:, 0].mean(), qt[:, 2].mean()
    if max(np.hypot(qs[:, 0] - ut, qs[:, 2] - wt)) > tol: return False
    a0, a1 = sorted(qs[:, 1]); b0, b1 = sorted(qt[:, 1]); return min(a1, b1) - max(a0, b0) > 0


def bild(zone, LB, SB, aus, foto=None):
    import cv2
    K = zone["kameras"]; n = foto or sorted(zone["B"], key=lambda x: abs(zone["azimut"][x]))[0]; k = K[n]; s = 1600 / max(k["W"], k["H"])
    g = cv2.imread(os.path.join(zone["fotos_dir"], n)); g = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    for segs, col, w in ((SB, (0, 0, 255), 3), (LB, (0, 230, 0), 2)):
        for seg in segs:
            uv, z = proj(k, np.asarray(seg, float))
            if (z > 0.5).all(): cv2.line(g, tuple(int(v) for v in uv[0] * s), tuple(int(v) for v in uv[1] * s), col, w, cv2.LINE_AA)
    cv2.rectangle(g, (0, 0), (g.shape[1], 28), (0, 0, 0), -1)
    cv2.putText(g, "%s | Senkrechte belegt: LIMAP gruen %d, Sweep rot %d" % (n[:34], len(LB), len(SB)), (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    cv2.imwrite(aus, g, [cv2.IMWRITE_JPEG_QUALITY, 85]); return n


def main():
    zone = json.load(open(sys.argv[1])); lauf = Path(sys.argv[2]); SA = np.load(sys.argv[3])["P"]; aus = sys.argv[4]
    L = np.load(lauf / "linien.npy"); LV = limap_senk(zone, L); SV = sweep_senk(zone, SA)
    if "--zber" in sys.argv:                                              # nur Hoehenband (absolutes z), z. B. wo der Sweep ueberhaupt Punkte hat
        i_ = sys.argv.index("--zber"); za, zb = float(sys.argv[i_ + 1]), float(sys.argv[i_ + 2]); zm = lambda S: np.array([s[:, 2].mean() for s in S]) if len(S) else np.zeros(0)
        LV = LV[(zm(LV) >= za) & (zm(LV) <= zb)] if len(LV) else LV; SV = SV[(zm(SV) >= za) & (zm(SV) <= zb)] if len(SV) else SV
    fl = foto_beleg(zone, LV); fs = foto_beleg(zone, SV)
    LB = LV[[f["beleg"] >= 3 for f in fl]] if len(LV) else LV; SB = SV[[f["beleg"] >= 3 for f in fs]] if len(SV) else SV
    gem = [s for s in LB if any(passt(zone, s, t) for t in SB)]
    sc = lambda F: (round(float(np.mean([f["score"] for f in F if f["score"] is not None])), 3) if any(f["score"] is not None for f in F) else None,
                    round(float(np.mean([f["basis"] for f in F if f["basis"] is not None])), 3) if any(f["basis"] is not None for f in F) else None)
    zl, zs, zg = zellen(zone, LB), zellen(zone, SB), zellen(zone, gem)
    erg = dict(lauf=str(lauf), limap_senk=int(len(LV)), limap_belegt=int(len(LB)), sweep_senk=int(len(SV)), sweep_belegt=int(len(SB)),
               K_L_v=round(len(zl) * 0.1, 2), K_S_v=round(len(zs) * 0.1, 2), gemeinsam_m=round(len(zg) * 0.1, 2), nur_limap_m=round(len(zl - zs) * 0.1, 2),
               limap_score_basis=sc(fl), sweep_score_basis=sc(fs),
               # wie K_S beim Gesims: belegte LIMAP-Senkrechte als Referenz, Sweep-PUNKTE (<= 5 cm, >= 2 je 10 cm) decken sie ab
               sweep_punkte_auf_limap_m=round(sum(abdeckung_punkte(s_, SA)[0] for s_ in LB), 2), limap_belegt_laenge_m=round(sum(float(np.linalg.norm(s_[1] - s_[0])) for s_ in LB), 2))
    if "--vergleich" in sys.argv:
        L2 = np.load(Path(opt("--vergleich", "")) / "linien.npy"); LV2 = limap_senk(zone, L2)
        if "--zber" in sys.argv: LV2 = LV2[(zm(LV2) >= za) & (zm(LV2) <= zb)] if len(LV2) else LV2; f2 = foto_beleg(zone, LV2)
        LB2 = LV2[[f["beleg"] >= 3 for f in f2]] if len(LV2) else LV2; loc = rahmen(zone)[3]; treff = []; dv = []
        for s in LB:
            best = None
            for t in LB2:
                qs, qt = loc(s), loc(t); d = np.hypot(qs[:, 0].mean() - qt[:, 0].mean(), qs[:, 2].mean() - qt[:, 2].mean())
                a0, a1 = sorted(qs[:, 1]); b0, b1 = sorted(qt[:, 1])
                if min(a1, b1) - max(a0, b0) > 0 and (best is None or d < best): best = d
            if best is not None and best <= 0.20: dv.append(best)
            treff.append(best is not None and best <= 0.05)
        erg["N3"] = dict(belegt_1=int(len(LB)), belegt_2=int(len(LB2)), wiedergefunden_5cm=int(sum(treff)), anteil=round(float(np.mean(treff)), 3) if treff else None,
                         versatz_median_cm=round(100 * float(np.median(dv)), 1) if dv else None)
    if "--bild" in sys.argv: erg["bild"] = opt("--bild", ""); erg["bild_foto"] = bild(zone, LB, SB, opt("--bild", ""))
    np.save(str(Path(aus).with_suffix("")) + "_LB.npy", LB); np.save(str(Path(aus).with_suffix("")) + "_SB.npy", SB)
    json.dump(erg, open(aus, "w"), indent=1); print(json.dumps(erg))


if __name__ == "__main__":
    main()

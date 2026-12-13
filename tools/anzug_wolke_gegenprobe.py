#!/usr/bin/env python3
"""anzug_wolke_gegenprobe.py - WAND-ANZUG JE SEITE AUS DER DICHTEN WOLKE (Gegenprobe zur Foto-Peilung tools/wandebenen.py, 13.12.2026, Ursachen-Auftrag E).

Warum: wandebenen peilt je Seite einen Anzug (Nord f00 -6,7 mm/m, West f03 -10,2 mm/m); der Finder misst das danach geneigt gebaute Modell schlechter.
Wer hat recht? Unabhaengige LAGE-Gegenprobe (nie Gestalt, CLAUDE.md): die dichte Wolke im selben Modellrahmen (punkte_modell_*.npy).
Messung je Wand der turm_massliste (n, o, w): Wolkenpunkte im Streifen +-STREIFEN um w_gebaut, u im Wandbereich (Rand weg), je HOEHE_BAND-Band der Gipfel
der geglaetteten Abstandsverteilung (Wandmodus) -> dw(z) = Modus - w_gebaut; Neigung = Theil-Sen ueber Bandpaare >= PAAR_DZ; Bootstrap-Unsicherheit ueber Baender.
Dasselbe wird fuer die Peilpunkte (audit/wandebenen.json, in_ebene) je Band gemessen -> Vergleich Hoehenverlauf Wolke gegen Peilung.
Aufruf: tools/py tools/anzug_wolke_gegenprobe.py --wolke X.npy --massliste turm_massliste.json --wandebenen wandebenen.json [--aus out.json] [--bild out.png]
rc 0 = geschrieben, rc 2 = Eingaben fehlen. Kein Urteil, nur Messung.
Verwandt: tools/lot_wandneigung.py (Wandmodus je Hoehenband aus der Wolke, Rahmenkippung), tools/wandebenen.py (Foto-Peilung + wandprofil, Quelle der Gestalt).
Vorlaeufer: keiner (Gegenprobe nachgetragen im Zweig wand-stufe-1213).
"""
import os, sys, json, argparse
import numpy as np

STREIFEN = 0.8     # m um die gebaute Wand (Peilung liegt 0,0-0,6 m daneben; Relief/Vorbau bis 0,5 m)
HOEHE_BAND = 2.0   # m
U_RAND = 0.8       # m Rand an den Wandenden weg (Eckquader, Nachbarwand)
MIN_PKT = 300      # Punkte je Band, sonst Band leer
PAAR_DZ = 6.0


def modus(d, lo, hi, bin_=0.02):
    h, e = np.histogram(d, bins=np.arange(lo, hi + bin_, bin_)); hs = np.convolve(h, np.ones(3) / 3, "same"); i = int(np.argmax(hs))
    m = (d > e[i] - 0.03) & (d < e[i + 1] + 0.03)
    return float(np.median(d[m])) if m.any() else float(e[i])


def theil_sen(z, w, dz=PAAR_DZ):
    s = [(w[j] - w[i]) / (z[j] - z[i]) for i in range(len(z)) for j in range(i + 1, len(z)) if z[j] - z[i] >= dz]
    return (float(np.median(s)), len(s), s) if s else (None, 0, [])


def messen(P, wand, ebenen_seite=None):
    n = np.array(wand["n"], float); o = np.array(wand["o"], float); t = np.array([-n[1], n[0]]); wg = float(wand["w"])
    u = (P[:, :2] - o) @ t; w = (P[:, :2] - o) @ n; z = P[:, 2]
    if ebenen_seite:
        pu = np.array([p["u"] for p in ebenen_seite["punkte"]]); u0, u1 = pu.min() + U_RAND, pu.max() - U_RAND
    else:
        u0, u1 = -5.0, 5.0
    ok = (np.abs(w - wg) < STREIFEN) & (u > u0) & (u < u1) & (z > 0.5)
    u, w, z = u[ok], w[ok], z[ok]
    bands = []
    for z0 in np.arange(0.5, 36.0, HOEHE_BAND):
        m = (z >= z0) & (z < z0 + HOEHE_BAND)
        if m.sum() < MIN_PKT: continue
        bands.append((float(z0 + HOEHE_BAND / 2), modus(w[m] - wg, -STREIFEN, STREIFEN), int(m.sum()), float(np.median(w[m] - wg))))
    return bands, (u0, u1)


def peil_baender(S, wg, hb=HOEHE_BAND):
    P = [p for p in S.get("punkte", []) if p.get("in_ebene")]; out = []
    for z0 in np.arange(0.5, 36.0, hb):
        q = [p["w"] - wg for p in P if z0 <= p["z"] < z0 + hb]
        if len(q) >= 2: out.append((float(z0 + hb / 2), float(np.median(q)), len(q)))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--wolke", required=True); ap.add_argument("--massliste", required=True); ap.add_argument("--wandebenen", required=True)
    ap.add_argument("--aus"); ap.add_argument("--bild"); a = ap.parse_args()
    for p in (a.wolke, a.massliste, a.wandebenen):
        if not os.path.exists(p): print("fehlt:", p); return 2
    X = np.load(a.wolke, mmap_mode="r"); T = json.load(open(a.massliste)); WE = json.load(open(a.wandebenen))["seiten"]
    # Vorfilter grob: Turmbereich
    E = np.array(T["ecken"], float); lo = E.min(0) - 3; hi = E.max(0) + 3
    teile = []
    for i in range(0, len(X), 4000000):
        B = np.asarray(X[i:i + 4000000]); teile.append(B[(B[:, 0] > lo[0]) & (B[:, 0] < hi[0]) & (B[:, 1] > lo[1]) & (B[:, 1] < hi[1])])
    P = np.concatenate(teile)
    print("Wolkenpunkte im Turmbereich:", len(P))
    erg = {}
    for wand in T["waende"]:
        f = wand["fassade"]; S = WE.get(f) or {}; bands, ur = messen(P, wand, S if S.get("punkte") else None)
        z = np.array([b[0] for b in bands]); d = np.array([b[1] for b in bands])
        sl, npaar, ss = theil_sen(z, d) if len(z) >= 3 else (None, 0, [])
        # Bootstrap ueber Baender
        rng = np.random.default_rng(1); bs = []
        for _ in range(300):
            ii = rng.integers(0, len(z), len(z)) if len(z) else []
            if len(set(ii)) < 3: continue
            s_, k_, _ = theil_sen(z[ii], d[ii]);
            if s_ is not None: bs.append(s_)
        pb = peil_baender(S, float(wand["w"])) if S.get("punkte") else []
        pe = S.get("ebene") or {}
        erg[f] = dict(w_gebaut=wand["w"], u_bereich=[round(ur[0], 2), round(ur[1], 2)], wolke_baender=[[round(b[0], 1), round(b[1], 3), b[2]] for b in bands],
                      wolke_neigung_mm_m=None if sl is None else round(sl * 1000, 2), wolke_sigma_mm_m=round(float(np.std(bs)) * 1000, 2) if bs else None, paare=npaar,
                      peilung_c_z_mm_m=None if not pe else round(float(pe["c_z"]) * 1000, 2), peil_baender=[[round(b[0], 1), round(b[1], 3), b[2]] for b in pb],
                      peilung_z_spanne=pe.get("z_spanne"))
        print(f, "Wolke Neigung", erg[f]["wolke_neigung_mm_m"], "+-", erg[f]["wolke_sigma_mm_m"], "mm/m (Paare", npaar, ") Peilung", erg[f]["peilung_c_z_mm_m"], "mm/m")
        print("   Wolke dw(z):", " ".join(f"{b[0]:.0f}:{b[1]*100:+.0f}" for b in bands), "cm")
        print("   Peil  dw(z):", " ".join(f"{b[0]:.0f}:{b[1]*100:+.0f}" for b in pb), "cm")
    if a.aus: json.dump(erg, open(a.aus, "w"), indent=1)
    if a.bild:
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 4, figsize=(22, 8), sharey=True)
        for k, (f, r) in enumerate(sorted(erg.items())):
            A = ax[k]
            if r["wolke_baender"]: A.plot([b[1] * 100 for b in r["wolke_baender"]], [b[0] for b in r["wolke_baender"]], "b-o", label="Wolke (Modus)")
            if r["peil_baender"]: A.plot([b[1] * 100 for b in r["peil_baender"]], [b[0] for b in r["peil_baender"]], "r-s", label="Foto-Peilung (Median)")
            A.axvline(0, color="k", lw=1)
            if r["peilung_c_z_mm_m"] is not None and r["peil_baender"]:
                zz = np.array([0, 37]); A.plot(r["peilung_c_z_mm_m"] / 10 * (zz - np.mean([b[0] for b in r["peil_baender"]])) / 100 + np.mean([b[1] for b in r["peil_baender"]]) * 100, zz, "r--", label="Peilgerade")
            A.set_title(f"{f}: Wolke {r['wolke_neigung_mm_m']} mm/m, Peilung {r['peilung_c_z_mm_m']} mm/m", fontsize=15); A.set_xlabel("dw gegen gebaute Wand (cm)", fontsize=14); A.grid(alpha=.3)
            A.tick_params(labelsize=13)
        ax[0].set_ylabel("Hoehe z (m)", fontsize=14); ax[0].legend(fontsize=13); plt.tight_layout(); plt.savefig(a.bild, dpi=70)
    return 0


if __name__ == "__main__":
    sys.exit(main())

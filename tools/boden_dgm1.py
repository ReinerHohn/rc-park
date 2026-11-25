#!/usr/bin/env python3
"""boden_dgm1.py <objekt.json> [--wolke <punkte_modell.npy>] [--aus <audit/boden_dgm1.json>] [--tol 0.3] [--ring 6 30]
Z-NULL-TOR: STRASSENBODEN DER DICHTEN WOLKE GEGEN DAS AMTLICHE DGM1 (25.11.2026, Befund hand_vergleich 1122zd: Kette im Median +0,41 m ueber der Hand,
11 Hoehenmasse, Spanne +0,12..+0,76 - wer liegt daneben, Kette oder Hand?). Synonyme: z-Null, Hoehenbezug, Hoehenversatz, Gelaendehoehe, Bodenhoehe, Schwelle.
Verwandt/Vorlaeufer: tools/lage_proben.py boden_versatz (Wolkenboden unter KAMERAS, 10-%-Hoehe, nur zum Angleichen der Bezugslage),
  tools/kamera_gelaende.py (Kameras > 1,5 m unter Gelaende), tools/teil_gelaende_tor.py (Teilmodell > 1 m im Boden), tools/hoehe_gegen_dom1.py (Dachflaechen,
  tol 0,5 m; in der Kette ist das Dach DOM1-geprueft gebaut, misst also die z-Null nicht), tools/hoehen_angleich.py (nur relative Hoehen je Bauteil).
WARUM: die z-Null jeder Kette setzt EIN Feinfit (tools/sfm_lod2_ausrichten.py: Punkt-zu-Flaeche LoD2 + DGM1, Kamerahoehe 1,6 m ANNAHME Huber). Kein Tor pruefte
  sie unter 0,5 m: 1120 lag 0,4-0,7 m (Kamerahoehe 1,06 m), der Handrahmen schwab_v3 0,32 m unter dem Gelaende, ohne dass es eine Stufe meldete.
VERFAHREN: je 1-m-DGM1-Zelle (UTM) im Ring --ring um die Turmmitte (Mitte von rahmen_wand, sonst Rahmenursprung): nur OFFENER Boden (DOM1 - DGM1 < OFFEN_M:
  der Laser sah dort den Boden, keine Gebaeude/Baeume/Autos), Wolkenpunkte innerhalb +-FENSTER_M um DGM1, Bodenhoehe = UNTERSTE Spitze (>= 30 % der hoechsten) des 5-cm-Histogramms
  (robust gegen Autos, Leute, Rauschen unter der Strasse). Versatz = Median ueber Zellen (Wolke - DGM1), Unsicherheit = 1,25 * 1,4826 * MAD / sqrt(n).
  rc 0 = |Versatz| <= tol, 3 = z-Null daneben (Bericht + Logzeile), 2 = nicht pruefbar (< MIN_ZELLEN Zellen, keine Kachel, keine Wolke).
PAARVERGLEICH (paar()): zwei Berichte in GEMEINSAMEN Zellen -> Versatz A - B; die DGM1-Unsicherheit (ANNAHME +-0,15..0,2 m absolut) faellt dort heraus.
  Genutzt von tools/hand_vergleich.py: belegter Hoehenbezug Kette gegen den Rahmen der Handreferenz (statt Median der Handabweichungen).
Test: tools/test_boden_dgm1.py. Python: tools/py (numpy; DOM1/DGM1-Kacheln ueber tools/dom1_kachel.py).
"""
import os, sys, json, argparse, statistics
try: import numpy as np            # hand_vergleich.py (Kettenende, nacktes python3) nutzt nur paar()/kennzahl() - die kommen ohne numpy aus
except ImportError: np = None

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
OFFEN_M = 0.3          # DOM1 - DGM1 darunter = offener Boden
FENSTER_M = 2.5        # Wolkenpunkte so nah am DGM1 zaehlen
MIN_PUNKTE = 20        # je Zelle
MIN_ZELLEN = 20        # je Bericht / Paar
SPITZE_ANTEIL = 0.3    # Bodenspitze: unterste Histogrammspitze mit >= 30 % der hoechsten
TOL_M = 0.3            # ANNAHME: DGM1 +-0,15..0,2 m absolut + Bodenmodus 0,05 m; groesser = z-Null daneben - nur FALLBACK: tol_aus_daten() (25.11., tools/schwellen_beleg.py)
DGM1_ABS_M = 0.2       # Quellangabe (Klasse A): LGL-ALS-DGM1 absolut +-0,15..0,2 m (keine Angabe in den Metadaten -> obere Grenze); faellt im Paarvergleich heraus
TOL_K = 3.0            # 3 x Unsicherheit des Medians (wie tools/tauschtest.py TOL_K)
SCHRITT_M = 0.05       # Histogrammschritt des Bodenmodus (boden_modus)


def mitte(obj):
    W = obj.get("rahmen_wand") or {}
    if all(k in W for k in ("u0", "u1", "v0", "v1")): return np.array([(W["u0"] + W["u1"]) / 2, (W["v0"] + W["v1"]) / 2])
    return np.zeros(2)


def boden_modus(z, schritt=SCHRITT_M, anteil=SPITZE_ANTEIL):
    """Bodenhoehe einer Zelle: UNTERSTE Spitze des 5-cm-Histogramms mit >= anteil der hoechsten Spitze (Autos/Leute/Wandfuss ueber dem Boden haben oft
    mehr Punkte als die Strasse - der reine Modus griff in 1120 deren Seiten, IQR -0,8..+1,5 m). Rauschen unter der Strasse bildet keine Spitze."""
    z = np.asarray(z, float); b = np.arange(z.min() - schritt, z.max() + 2 * schritt, schritt); h, b = np.histogram(z, bins=b)
    hs = np.convolve(h, [1, 2, 1], "same") / 4.0; s = hs.max()
    for k in range(len(hs)):
        if hs[k] >= anteil * s and (k == 0 or hs[k] >= hs[k - 1]) and (k == len(hs) - 1 or hs[k] >= hs[k + 1]): return float(b[k] + schritt / 2)
    return float(b[int(np.argmax(hs))] + schritt / 2)


def zellen(P, obj, ring=(6.0, 30.0), hoehe=None):
    """Je offene DGM1-Zelle: (E-Zelle, N-Zelle, Wolkenboden - DGM1). P = Punkte im Modellrahmen (z = absolut - rahmen.gelaende).
    hoehe(E, N, art) -> absolute Hoehe (Standard: dom1_kachel.dom1_hoehe; zum Testen ersetzbar)."""
    if hoehe is None:
        import dom1_kachel as DK; hoehe = DK.dom1_hoehe
    R = obj["rahmen"]; c0 = np.array(R["mitte_utm"], float); xh, yh = np.array(R["xhat_utm"], float), np.array(R["yhat_utm"], float); g0 = float(R["gelaende"])
    m0 = mitte(obj); P = np.asarray(P)
    P = P[np.abs(P[:, 2]) < 15.0]; r = np.hypot(P[:, 0] - m0[0], P[:, 1] - m0[1]); P = np.asarray(P[(r >= ring[0] - 1) & (r < ring[1] + 1)], float)
    if not len(P): return []
    E = c0[0] + P[:, 0] * xh[0] + P[:, 1] * yh[0]; N = c0[1] + P[:, 0] * xh[1] + P[:, 1] * yh[1]
    ce, cn = np.floor(E).astype(np.int64), np.floor(N).astype(np.int64)
    u, inv = np.unique(np.c_[ce, cn], axis=0, return_inverse=True); inv = inv.ravel()
    em, nm = u[:, 0] + 0.5, u[:, 1] + 0.5
    g = hoehe(em, nm, "dgm1"); d = hoehe(em, nm, "dom1")
    xm = (em - c0[0]) * xh[0] + (nm - c0[1]) * xh[1]; ym = (em - c0[0]) * yh[0] + (nm - c0[1]) * yh[1]; rz = np.hypot(xm - m0[0], ym - m0[1])
    ok = np.isfinite(g) & np.isfinite(d) & (d - g < OFFEN_M) & (rz >= ring[0]) & (rz < ring[1])
    o = np.argsort(inv, kind="stable"); z = P[o, 2] + g0; iv = inv[o]; st = np.searchsorted(iv, np.arange(len(u) + 1))
    aus = []
    for i in np.nonzero(ok)[0]:
        zz = z[st[i]:st[i + 1]]; zz = zz[np.abs(zz - g[i]) < FENSTER_M]
        if len(zz) < MIN_PUNKTE: continue
        aus.append((int(u[i, 0]), int(u[i, 1]), round(boden_modus(zz) - float(g[i]), 3)))
    return aus


def kennzahl(dz):
    """Median, Unsicherheit des Medians (1,25 * 1,4826 * MAD / sqrt n, mind. 0,01 m), IQR, n - reines Python."""
    dz = sorted(float(x) for x in dz)
    if len(dz) < MIN_ZELLEN: return None
    med = statistics.median(dz); mad = statistics.median(abs(x - med) for x in dz); q = statistics.quantiles(dz, n=4, method="inclusive")
    return dict(versatz_m=round(med, 3), unsicherheit_m=round(max(0.01, 1.25 * 1.4826 * mad / len(dz) ** 0.5), 3), iqr_m=[round(q[0], 3), round(q[2], 3)], n=len(dz))


def tol_aus_daten(k):
    """Toleranz der z-Null AUS DEN DATEN (25.11.2026; vorher feste TOL_M 0,3): absolute Genauigkeit der Quelle DGM1 (DGM1_ABS_M, Klasse A) und Messunsicherheit
    DIESER Wolke (TOL_K x Unsicherheit des Medians ueber die offenen Zellen, aus deren Streuung) quadratisch addiert, plus halber Histogrammschritt des Bodenmodus.
    -> (tol, quelle) bzw. (TOL_M, None) ohne Kennzahl."""
    if not k or k.get("unsicherheit_m") is None: return TOL_M, None
    t = (DGM1_ABS_M ** 2 + (TOL_K * float(k["unsicherheit_m"])) ** 2) ** 0.5 + SCHRITT_M / 2
    return round(t, 3), f"sqrt(DGM1 {DGM1_ABS_M} m^2 + ({TOL_K:g} x Unsicherheit {k['unsicherheit_m']} m aus {k['n']} Zellen)^2) + Modus-Schritt/2 {SCHRITT_M / 2} m"


def bericht(Z, tol=None, wolke=None, ring=(6.0, 30.0)):
    """tol None = aus den Daten (tol_aus_daten), Zahl = vorgegeben (--tol)."""
    k = kennzahl([z for _, _, z in Z])
    if k is None: return dict(werkzeug="boden_dgm1.py", urteil="NICHT PRUEFBAR", grund=f"nur {len(Z)} offene Bodenzellen (< {MIN_ZELLEN})", zellen=Z, wolke=wolke, ring_m=list(ring)), 2
    if tol is None: tol, tq = tol_aus_daten(k); ta = None if tq else "keine Unsicherheit messbar"
    else: tol, tq, ta = float(tol), "vorgegeben (--tol)", None
    import schwellen_beleg as SB
    ok = abs(k["versatz_m"]) <= tol
    return dict(werkzeug="boden_dgm1.py", urteil="PASST" if ok else "Z-NULL DANEBEN", tol_m=tol, ring_m=list(ring), wolke=wolke,
                schwellen_herleitung=[SB.herleitung_eintrag("TOL_M", tol, tq, TOL_M, ta)],
                bedeutung="Versatz = Strassenboden der Wolke minus DGM1 (m); negativ = Wolke/Modellrahmen liegt zu TIEF: alle gemessenen Hoehen (z ueber rahmen.gelaende) um |Versatz| zu niedrig",
                annahme="ANNAHME: DGM1 absolut +-0,15..0,2 m (LGL ALS, keine Angabe in den Metadaten); im Paarvergleich gemeinsamer Zellen faellt sie heraus",
                zellen=Z, **k), (0 if ok else 3)


def paar(A, B):
    """Versatz A - B in gemeinsamen Zellen zweier Berichte (Listen [E, N, dz]); None bei < MIN_ZELLEN gemeinsamen Zellen."""
    b = {(e, n): z for e, n, z in (B.get("zellen") or [])}
    d = [z - b[(e, n)] for e, n, z in (A.get("zellen") or []) if (e, n) in b]
    k = kennzahl(d)
    if k: k["gemeinsame_zellen"] = k.pop("n")
    return k


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--wolke"); ap.add_argument("--aus"); ap.add_argument("--tol", type=float, default=None, help="feste Toleranz (Standard: aus den Daten, tol_aus_daten)")
    ap.add_argument("--ring", nargs=2, type=float, default=[6.0, 30.0]); a = ap.parse_args()
    obj = json.load(open(a.objekt)); od = os.path.dirname(os.path.abspath(a.objekt)); aus = a.aus or os.path.join(od, "audit", "boden_dgm1.json")
    w = a.wolke
    if not w:
        import glob; L = sorted(glob.glob(os.path.join(od, "sfm", "punkte_modell_*.npy")), key=lambda p: (os.path.basename(p) != f"punkte_modell_{os.path.basename(od)}.npy", p)); w = L[0] if L else None
    if not w or not os.path.exists(w) or not obj.get("rahmen"):
        print(f"BODEN-DGM1: nicht pruefbar (Wolke {w} / rahmen fehlt)"); return 2
    Z = zellen(np.load(w, mmap_mode="r"), obj, tuple(a.ring)); E, rc = bericht(Z, a.tol, os.path.abspath(w), tuple(a.ring))
    os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True); json.dump(E, open(aus, "w"), indent=0, ensure_ascii=False)
    if rc == 2: print(f"BODEN-DGM1: NICHT PRUEFBAR - {E['grund']}")
    else: print(f"BODEN-DGM1: Strassenboden der Wolke {E['versatz_m']:+.2f} +- {E['unsicherheit_m']:.2f} m gegen DGM1 ({E['n']} offene Zellen, Ring {a.ring[0]:.0f}-{a.ring[1]:.0f} m, "
                f"IQR {E['iqr_m'][0]:+.2f}..{E['iqr_m'][1]:+.2f}) -> {E['urteil']}" + ("" if rc == 0 else f" (|Versatz| > {E['tol_m']} m: z-Null der Ausrichtung pruefen, alle Hoehen ueber Boden betroffen)"))
    return rc


if __name__ == "__main__": sys.exit(main())

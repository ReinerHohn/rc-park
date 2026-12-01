#!/usr/bin/env python3
"""test_kantenstufe_zusatzanteil.py - Waechter fuer den Zusatzfoto-Anteil der Kamerawahl in tools/kantenstufe.py (CPU, ohne Daten, < 5 s; 28.11.2026).

Befund (Schwabentor 28.11.): waehlen() nahm aus 1302 Kameras 80, die 72 Handyfotos vom 28.11. (57 zugelassen, weiter weg) kamen auf 0 Plaetze;
Nahaufnahmen (kleiner Sichtanteil) fallen am Filter Sicht >= 0,2 und am Rang Sicht/Wurzel(Abstand) heraus.
Fix: --zusatz_anteil A reserviert round(A x n) Plaetze fuer Quelle 'zusatz:*' (waehlen_zusatz), je Sektor im Rundlauf, Rang f/Abstand x Wurzel(Sicht).
Synthetische Szene: Kasten 10 x 8 x 10 m, 96 SfM-Kameras im Kreis (20-30 m), 48 Zusatzkameras weiter weg (40-60 m), 12 Zusatz-Nahaufnahmen (Zoom, Sicht < 0,2).
 A  Standard: waehlen() bitgleich zur eingefrorenen Kopie des alten Codes (Reihenfolge + Sektoren); kameras() mit/ohne Quellen-Dict gleich, Quelle nicht in K.
 B  Standardweg waehlt (wie gemessen) 0 Zusatzkameras.
 C  Anteil 0,2 / 0,3: Zusatz-Quote round(A x n) erfuellt, keine Doppelten, n Plaetze; Zusatzplaetze gleichmaessig ueber Sektoren (max - min <= 1).
 D  Nahaufnahmen (Sicht < 0,2, hohe px/m) werden im Zusatzanteil gewaehlt.
 E  Anteil groesser als der Zusatzbestand: Rest wird mit Standardkameras aufgefuellt (n Plaetze).
 F  CLI-Standard: --zusatz_anteil ohne Umgebung = 0 (alter Weg).
Verwandt: tools/test_kantenstufe_kreis.py (Kamerawahl gegen Messkoerper), tools/test_ausrichtung_zusatz.py (quelle='zusatz:<ordner>').
Vorlaeufer: keiner (Messskript sicht_zusatz.py im Scratchpad 28.11.).
rc 0 = bestanden.
"""
import sys, os, json, re
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from pfade import temp_ordner
import kantenstufe as KS
F_ = 0


def pruef(ok, t):
    global F_
    print(("  ok     " if ok else "  FEHLER ") + t, flush=True); F_ += not ok


def waehlen_alt(K, V, n):                                                   # eingefrorene Kopie von kantenstufe.waehlen vor dem 28.11.2026
    mid = V.mean(0); sek = {}
    for f, k in K.items():
        R = np.array(k["Rn"]); t = np.array(k["tn"]); X = V @ R.T + t; z = X[:, 2]; ok = z > 0.5
        u = k["f"] * X[ok, 0] / z[ok] + k["cx"]; v = k["f"] * X[ok, 1] / z[ok] + k["cy"]
        sicht = float(((u >= 0) & (u < k["W"]) & (v >= 0) & (v < k["H"])).sum()) / len(V); d = float(np.linalg.norm(np.array(k["C"]) - mid))
        if sicht < 0.2 or d > 80: continue
        az = int((np.degrees(np.arctan2(*(np.array(k["C"])[:2] - mid[:2])[::-1])) % 360) // 30); sek.setdefault(az, []).append((-sicht / max(d, 3) ** 0.5, f))
    for s in sek.values(): s.sort()
    out = []; i = 0
    while len(out) < n and any(i < len(s) for s in sek.values()):
        for s in sek.values():
            if i < len(s) and len(out) < n: out.append(s[i][1])
        i += 1
    return out, {str(a * 30): len(s) for a, s in sorted(sek.items())}


def blick(C, Z):
    """Ausrichtung im Ausrichtungsformat (R, t: X_kam = R X + t), Kamera bei C schaut auf Z, z nach vorn, y nach unten."""
    fw = Z - C; fw /= np.linalg.norm(fw); re_ = np.cross(fw, [0, 0, 1.0]); re_ /= np.linalg.norm(re_); dn = np.cross(fw, re_)
    R = np.stack([re_, dn, fw]); return R, -R @ C


def szene():
    rng = np.random.default_rng(3)
    V = np.c_[rng.uniform(-5, 5, 4000), rng.uniform(-4, 4, 4000), rng.uniform(0, 10, 4000)]
    V[:1000, 1] = -4; V[1000:2000, 1] = 4; V[2000:3000, 0] = -5; V[3000:, 0] = 5        # Wandflaechen
    A = {"kameras": {}}; mid = np.array([0, 0, 5.0])
    def neu(nm, C, Z, f, quelle=None):
        R, t = blick(np.asarray(C, float), np.asarray(Z, float))
        k = dict(R=R.tolist(), t=t.tolist(), f_px_original=f, cx=2000.0, cy=1500.0, bild_b=4000, bild_h=3000, k=[0.0])
        if quelle: k["quelle"] = quelle
        A["kameras"][nm] = k
    for i in range(96):
        w = np.radians(i * 3.75 + rng.uniform(0, 2)); r = rng.uniform(20, 30); neu(f"s{i:03d}", [r * np.cos(w), r * np.sin(w), 1.6], mid, 3000.0)
    for i in range(48):
        w = np.radians(i * 7.5 + rng.uniform(0, 3)); r = rng.uniform(40, 60); neu(f"h{i:03d}", [r * np.cos(w), r * np.sin(w), 1.6], mid, 3200.0, "zusatz:handy_a")
    for i in range(12):                                                    # Nahaufnahmen/Zoom: Blick auf einen Wandausschnitt (Uhr, Giebel ...)
        w = np.radians(i * 30 + 15); r = 16.0; C = np.array([r * np.cos(w), r * np.sin(w), 1.6]); Z = np.array([4 * np.cos(w), 3 * np.sin(w), 8.0])
        neu(f"n{i:03d}", C, Z, 9000.0, "zusatz:handy_b")
    return A, V


def main():
    import tempfile
    A, V = szene(); bd = temp_ordner("zusatzanteil_")
    try:
        for nm in A["kameras"]: open(os.path.join(bd, nm + ".jpg"), "wb").close()
        K0 = KS.kameras(A, bd); Q = {}; K = KS.kameras(A, bd, Q)
    finally:
        for f in os.listdir(bd): os.remove(os.path.join(bd, f))
        os.rmdir(bd)
    pruef(json.dumps(K0, sort_keys=False) == json.dumps(K, sort_keys=False) and all("quelle" not in k for k in K.values()), "A kameras(): K mit/ohne Quellen-Dict gleich, Quelle nicht in kam.json")
    pruef(sum(KS.ist_zusatz(q) for q in Q.values()) == 60 and Q["s000.jpg"] == "sfm", f"A Quellen gelesen: {KS.je_quelle(K, Q)}")
    n = 40
    for nn in (10, 40, 80, 200):
        alt = waehlen_alt(K, V, nn); neu = KS.waehlen(K, V, nn)
        pruef(alt == neu, f"A Standard bitgleich (n={nn}, {len(neu[0])} gewaehlt)")
    w0, _ = KS.waehlen(K, V, n); pruef(sum(KS.ist_zusatz(Q[f]) for f in w0) == 0, f"B Standardweg: Zusatz gewaehlt {sum(KS.ist_zusatz(Q[f]) for f in w0)} (erwartet 0, wie Schwabentor)")
    mid = V.mean(0)
    for ant in (0.2, 0.3):
        w, sek, info = KS.waehlen_zusatz(K, V, n, Q, ant); z = [f for f in w if KS.ist_zusatz(Q[f])]; soll = int(round(ant * n))
        pruef(len(w) == n and len(set(w)) == n, f"C Anteil {ant}: {len(w)} Plaetze, keine Doppelten")
        pruef(len(z) >= soll and info["zusatz_reserviert_gewaehlt"] == soll, f"C Anteil {ant}: Zusatz {len(z)} >= Quote {soll} ({KS.je_quelle(w, Q)})")
        zs = {}
        for f in w[:soll]: a_ = KS.sicht_abstand(K[f], V, mid)[2]; zs[a_] = zs.get(a_, 0) + 1
        alle = [zs.get(a_, 0) for a_ in range(12)]
        pruef(max(alle) - min(alle) <= 1, f"C Anteil {ant}: Zusatzplaetze je Sektor gleichmaessig {alle}")
        nah = [f for f in w[:soll] if Q[f] == "zusatz:handy_b"]
        sichten = [KS.sicht_abstand(K[f], V, mid)[0] for f in nah]
        pruef(len(nah) >= 1 and all(s < 0.2 for s in sichten), f"D Anteil {ant}: Nahaufnahmen (Sicht < 0,2) gewaehlt: {len(nah)} (Sicht {[round(s, 2) for s in sichten[:4]]})")
    w, _, info = KS.waehlen_zusatz(K, V, 80, Q, 1.0)
    pruef(len(w) == 80 and len(set(w)) == 80 and info["zusatz_reserviert_gewaehlt"] == info["zusatz_kandidaten"] < 80, f"E Anteil 1,0: {info['zusatz_kandidaten']} Zusatz, Rest aufgefuellt -> {len(w)}")
    src = open(os.path.join(H, "kantenstufe.py")).read()
    m = re.search(r'"--zusatz_anteil".*?KANTEN_ZUSATZ_ANTEIL", "0"', src, re.S)
    pruef(m is not None and "if a.zusatz_anteil > 0:" in src, "F CLI-Standard 0 = alter Weg (waehlen), Umgebung KANTEN_ZUSATZ_ANTEIL")
    print("BESTANDEN" if F_ == 0 else f"{F_} FEHLER"); return 1 if F_ else 0


if __name__ == "__main__":
    sys.exit(main())

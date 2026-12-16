#!/usr/bin/env python3
"""test_linienschnitt_tempo.py - ecken_linienschnitt.zusammenfassen (neu, Paarmatrix) == zusammenfassen_alt (O(n^3)), 15.12.2026.
Anlass: form_klickseite Durchfahrt > 5 h, Profil: 580 von 600 s in zusammenfassen (lagebeleg -> segmente_im_fenster), 128 Mio winkel_grad-Aufrufe fuer 3 Fotos.
Pruefklassen: (G) gleiches Ergebnis (Endpunkte, Reihenfolge) auf Zufallsszenen mit zerlegten Kanten, Gleichlangen, Duplikaten, Grenzfaellen an den Schwellen;
(T) neu ist bei einigen hundert Segmenten mindestens 10x schneller als alt (Laufzeit-Test, Klasse 'Stufe rechnet Stunden').
Optional: --echt <pickle-ordner> vergleicht dazu echte LSD-Eingaben (seg_*.pkl, Liste von Segment-dicts) aus einem Lauf."""
import sys, os, time, glob, pickle
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import ecken_linienschnitt as LS

FAIL = []
def pruefe(c, t):
    print(("ok   " if c else "FAIL ") + t)
    if not c: FAIL.append(t)


def szene(rng, n_kanten, stuecke, rausch=0.8):
    """Zufallskanten, jede von LSD in Stuecke zerlegt (Luecken 0-60 px, Querversatz +-rausch px, Winkelfehler), plus kurze Textur."""
    S = []
    for _ in range(n_kanten):
        a = rng.uniform(0, 1500, 2); w = rng.uniform(0, np.pi); d = np.array([np.cos(w), np.sin(w)]); L = rng.uniform(80, 900); t = 0.0
        while t < L:
            l = rng.uniform(10, 120); dw = rng.normal(0, 0.03); dd = np.array([np.cos(w + dw), np.sin(w + dw)]); q = np.array([-d[1], d[0]]) * rng.normal(0, rausch)
            p0 = a + d * t + q; S.append(LS._seg(p0, p0 + dd * l)); t += l + rng.uniform(0, 60)
            if len(S) >= stuecke: return S
    return S


def gleich(A, B):
    return len(A) == len(B) and all(np.array_equal(a["p0"], b["p0"]) and np.array_equal(a["p1"], b["p1"]) for a, b in zip(A, B))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv); rng = np.random.default_rng(1215); ok_n = 0; faelle = 0
    for k in range(25):
        S = szene(rng, int(rng.integers(2, 25)), int(rng.integers(2, 160)), rausch=float(rng.choice([0.3, 1.5, 3.0])))
        if k % 5 == 0: S = S + [dict(s) for s in S[: len(S) // 3]]                    # Duplikate
        if k % 7 == 0: S = S + [LS._seg(s["p0"] + 5, s["p0"] + 5 + s["d"] * s["L"]) for s in S[:5]]   # Gleichlange (Sortier-Gleichstand)
        faelle += 1; ok_n += gleich(LS.zusammenfassen(S), LS.zusammenfassen_alt(S))
    pruefe(ok_n == faelle, f"G1 Zufallsszenen: neu == alt in {ok_n}/{faelle} (Endpunkte + Reihenfolge)")
    # Grenzfall: genau an den Schwellen (Querabstand = MERGE_ABST_PX, Luecke = MERGE_LUECKE_PX)
    a = LS._seg([0, 0], [100, 0]); b = LS._seg([100 + LS.MERGE_LUECKE_PX, LS.MERGE_ABST_PX], [200, LS.MERGE_ABST_PX]); c = LS._seg([100 + LS.MERGE_LUECKE_PX + 1e-3, 0], [180, 0])
    pruefe(gleich(LS.zusammenfassen([a, b]), LS.zusammenfassen_alt([a, b])) and gleich(LS.zusammenfassen([a, c]), LS.zusammenfassen_alt([a, c])), "G2 Schwellen-Grenzfaelle gleich")
    pruefe(LS.zusammenfassen([]) == [] and len(LS.zusammenfassen([a])) == 1, "G3 leer / ein Segment")
    S = szene(np.random.default_rng(7), 40, 600)
    t0 = time.time(); N = LS.zusammenfassen(S); tn = time.time() - t0; t0 = time.time(); A = LS.zusammenfassen_alt(S); ta = time.time() - t0
    pruefe(gleich(N, A), f"G4 n={len(S)} Segmente: gleich ({len(N)} nach dem Verbinden)")
    pruefe(ta > 10 * tn, f"T1 Laufzeit n={len(S)}: alt {ta:.2f} s, neu {tn:.3f} s (Faktor {ta / max(tn, 1e-9):.0f}, gefordert > 10)")
    if "--echt" in argv:
        d = argv[argv.index("--echt") + 1]
        for p in sorted(glob.glob(os.path.join(d, "seg_*.pkl")))[:5]:
            S = pickle.load(open(p, "rb")); t0 = time.time(); N = LS.zusammenfassen(S); tn = time.time() - t0; t0 = time.time(); A = LS.zusammenfassen_alt(S); ta = time.time() - t0
            pruefe(gleich(N, A), f"E {os.path.basename(p)}: n={len(S)} -> {len(N)}, alt {ta:.1f} s, neu {tn:.2f} s")
    print(f"TEST_LINIENSCHNITT_TEMPO {'BESTANDEN' if not FAIL else 'FEHLER ' + str(len(FAIL))}"); return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())

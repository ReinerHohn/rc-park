#!/usr/bin/env python3
"""test_ecken_zufall.py - Zufallsprobe der per Klick gewaehlten Ecke (Zahl stuetzender Fotos am Punkt gegen Zufallspunkte im Suchfenster, z gegen ecken_peilung.ZUFALL_Z_MIN).
Synthetisch (< 5 s), rc 0 alles gruen. Regel: Doku/projekt/pipeline/ecken_gewaehlt_stufe_1214/regel_zufall.md
Verwandt: tools/anschlussdach_ecken.py, tools/ecken_peilung.py, tools/test_ecken_fotozahl.py, tools/tor_meter.py"""
import sys, os
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import numpy as np
import anschlussdach_ecken as AE, ecken_peilung as EP, tor_meter as TM

FEHLER = []
def pruefe(ok, text):
    print(("OK    " if ok else "FEHLER ") + text, flush=True)
    if not ok: FEHLER.append(text)

def hyp():
    prof = [[10.0, 1.9], [12.0, 0.1]]
    return dict(rund_id="t0", achse=[0.0, 8.5], wand=dict(fuss=[0.0, 10.0], d=[0.0, 1.0], e=[1.0, 0.0], abstand=1.5), raster=dict(z_B=[11.0, 12.4], z_E=[9.9, 10.9]),
                kegel=dict(z_traufe=10.0, r_traufe=1.9, z_spitze=12.0, profil=prof), schaft_profil=[[0.0, 1.9], [9.9, 1.9]], z_B=11.8, gueltig=False, grund="x",
                punkte=dict(L=[-1.2, 10.0, 10.6], B=[0.0, 10.0, 11.8], R=[1.5, 10.0, 10.4]), seiten=dict(L=dict(w=1.2, z_E=10.6), R=dict(w=1.5, z_E=10.4)))
def pg(punkt, n=8): return dict(gueltig=True, grund="ok", punkt=punkt, n_fotos=n, spreizung_grad=60.0, fehler_px_median=3.0, zufall=dict(z=7.0), fotos=[dict(foto=f"f{i}") for i in range(n)])
def pu(grund): return dict(gueltig=False, grund=grund, punkt=None, n_fotos=0, spreizung_grad=0.0, fehler_px_median=None, fotos=[])
def peil(d): return lambda k, E_: (d[k], [])
def wahl(**kw): return dict(ecken={k: dict(punkt=p, gewaehlt=True, kandidat=2, klicks=[dict(foto="klick1", pixel_orig=[100.0, 100.0], foto_sha256="x")]) for k, p in kw.items()})
def je(n): return [dict(foto=f"s{i}", px=3.0, m=0.05) for i in range(n)]
P0 = dict(L=pg([-1.3, 10.1, 10.55]), R=pu("mehrdeutig"), B=pu("mehrdeutig"))
rng = np.random.default_rng(7)
ZUFALL_NIEDRIG = [int(x) for x in rng.integers(0, 5, 200)]     # Mittel ~2, Streu ~1,4
ZUFALL_BREIT = [int(x) for x in rng.integers(2, 12, 200)]      # Mittel ~6,5, Streu ~2,9

def lauf(n, zaehler, hart=False):
    AE.ZUFALL_HART = hart
    try:
        E = hyp(); AE.anwenden(E, "", "", peil=peil(P0), ecken_wahl=wahl(R=[1.7, 10.0, 10.2]), stuetz_fn=lambda k, p: je(n), zufall_fn=lambda k, p: (n, zaehler), kamera_fn=lambda f: None)
    finally: AE.ZUFALL_HART = False
    return E, E["ecken"]["ecke"]["R"]

# Z1 Urteil: echter Punkt mit klarer Ueberzahl besteht, Punkt im Zufallsniveau faellt durch, Schwelle = ecken_peilung.ZUFALL_Z_MIN
u1 = AE.zufall_urteil(30, ZUFALL_NIEDRIG); u2 = AE.zufall_urteil(8, ZUFALL_BREIT)
pruefe(u1["ok"] and u1["z"] >= EP.ZUFALL_Z_MIN and u1["z_min"] == EP.ZUFALL_Z_MIN, f"Z1 echter Punkt (30 Fotos gegen Zufall {u1['erwartet']} +- {u1['streu']}): z {u1['z']} >= {EP.ZUFALL_Z_MIN}")
pruefe(not u2["ok"] and u2["z"] < EP.ZUFALL_Z_MIN, f"Z1 Zufallspunkt (8 Fotos gegen Zufall {u2['erwartet']} +- {u2['streu']}): z {u2['z']} < {EP.ZUFALL_Z_MIN}")
u3 = AE.zufall_urteil(5, [0] * 200)
pruefe(abs(u3["z"] - 5.0) < 0.01 and u3["streu"] == AE.ZUFALL_STREU_MIN, f"Z1 Streu-Untergrenze: lauter Nullen -> Streu {u3['streu']}, z {u3['z']} (nicht unendlich)")
# Z2 Zufallspunkte: >= 200, deterministisch (Seed), im Fenster, Ausschluss <= METER_TOR, anderer Seed anders
p0 = np.array([3.3, 21.5, 11.9]); q1 = AE.zufallspunkte(p0); q2 = AE.zufallspunkte(p0); q3 = AE.zufallspunkte(p0, seed=5); d = np.linalg.norm(q1 - p0, axis=1)
pruefe(len(q1) >= 200 and np.array_equal(q1, q2) and not np.array_equal(q1, q3), f"Z2 {len(q1)} Zufallspunkte, gleicher Seed identisch, anderer Seed anders")
pruefe(d.max() <= AE.WAHL_RADIUS_M and d.min() > TM.METER_TOR, f"Z2 Abstand {d.min():.3f}..{d.max():.3f} m: ausserhalb METER_TOR {TM.METER_TOR} m, im Fenster {AE.WAHL_RADIUS_M} m")
# Z3 Ecke echt: gueltig, zufall im Protokoll, keine Warnung
E, r = lauf(30, ZUFALL_NIEDRIG)
pruefe(r["gueltig"] and r["zufall"] and r["zufall"]["ok"] and r["zufall_warnung"] is None and E["gueltig"], f"Z3 echte Ecke: gueltig, zufall.z {r['zufall'] and r['zufall']['z']}, keine Warnung")
# Z4 Zufallsniveau: Standard Warnung (Ecke bleibt gueltig), mit ZUFALL_HART ungueltig mit Ursache und Zahlen
E, r = lauf(8, ZUFALL_BREIT)
pruefe(r["gueltig"] and not r["zufall"]["ok"] and "Zufallsprobe: z" in (r["zufall_warnung"] or "") and E["ecken"]["ecke"]["R"]["zufall"]["n_punkte"] == 200, f"Z4 Zufallsniveau: gueltig mit Warnung '{r['zufall_warnung']}'")
E, r = lauf(8, ZUFALL_BREIT, hart=True)
pruefe(not r["gueltig"] and "Zufallsprobe" in (r["grund"] or "") and not E["gueltig"], f"Z4 ZUFALL_HART: gueltig=false, Grund '{r['grund']}'")
# Z5 n < 3 bleibt ungueltig, auch bei sehr hohem z (z allein genuegt nicht)
E, r = lauf(2, [0] * 200)
pruefe(not r["gueltig"] and r["n_fotos"] == 2 and not E["gueltig"], f"Z5 nur 2 stuetzende Fotos: ungueltig trotz z {r['zufall'] and r['zufall']['z']}")
# Z6 ohne Zufallsquelle (Test-Lambda): Zufallsprobe nicht gerechnet -> zufall None, kein stiller Wert
E = hyp(); AE.anwenden(E, "", "", peil=peil(P0), ecken_wahl=wahl(R=[1.7, 10.0, 10.2]), stuetz_fn=lambda k, p: je(5), kamera_fn=lambda f: None); r = E["ecken"]["ecke"]["R"]
pruefe(r["zufall"] is None and r["zufall_warnung"] is None and r["gueltig"], "Z6 ohne Zufallsquelle: zufall None (nicht gerechnet), Zaehlung >= 3 gilt wie zuvor")
print("ECKEN-ZUFALL:", "alles gruen" if not FEHLER else f"{len(FEHLER)} FEHLER"); sys.exit(1 if FEHLER else 0)
